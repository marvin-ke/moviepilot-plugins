"""Standalone Telegram Bot long-polling runner for 115 batch offline submission."""
from __future__ import annotations

import logging
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

import requests

try:
    from app.log import logger  # type: ignore
except ImportError:
    logger = logging.getLogger("JavOrganizer")


class TgOfflineBot:
    """Long-polling Telegram bot that accepts offline commands/files and drives BatchOfflineManager."""

    def __init__(
        self,
        token: str,
        command: str = "/lx",
        allowed_chat_ids: str = "",
        proxies: Optional[Dict[str, str]] = None,
        get_batch_manager: Optional[Callable[[], Any]] = None,
        get_batch_options: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        self.token = str(token or "").strip()
        cmd = str(command or "/lx").strip()
        if cmd and not cmd.startswith("/"):
            cmd = "/" + cmd
        self.command = (cmd or "/lx").lower()
        self.allowed_chat_ids: Set[str] = {
            x.strip() for x in str(allowed_chat_ids or "").replace("，", ",").split(",") if x.strip()
        }
        self.proxies = proxies
        self._get_batch_manager = get_batch_manager
        self._get_batch_options = get_batch_options

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._offset: int = 0
        self._session = requests.Session()

    @property
    def _base_url(self) -> str:
        return f"https://api.telegram.org/bot{self.token}"

    def _register_bot_commands(self) -> None:
        """Register Telegram slash command menu via setMyCommands."""
        cmd_name = self.command.lstrip("/") or "lx"
        commands = [
            {"command": cmd_name, "description": "提交磁力/ed2k离线（后跟链接或回复消息）"},
            {"command": "status", "description": "查看 115 批量离线进度"},
            {"command": "pause", "description": "暂停当前批量离线任务"},
            {"command": "resume", "description": "继续当前批量离线任务"},
            {"command": "menu", "description": "打开常用快捷菜单按钮"},
            {"command": "help", "description": "查看离线机器人使用帮助"},
        ]
        try:
            self._session.post(
                f"{self._base_url}/setMyCommands",
                json={"commands": commands},
                proxies=self.proxies,
                timeout=15,
            )
        except Exception as e:
            logger.debug(f"[JavOrganizer] 注册 TG 菜单命令失败: {e}")

    def start(self) -> None:
        if not self.token:
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._register_bot_commands()
        self._thread = threading.Thread(target=self._poll_loop, name="JavAutoOrganizerTgBot", daemon=True)
        self._thread.start()
        logger.info(f"[JavOrganizer] 独立 TG 离线机器人已启动 (command={self.command})")

    def stop(self) -> None:
        self._stop_event.set()
        try:
            self._session.close()
        except Exception:
            pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._thread = None

    def _send_message(self, chat_id: Any, text: str, with_menu: bool = False) -> None:
        if not self.token or not chat_id or not text:
            return
        payload: Dict[str, Any] = {"chat_id": chat_id, "text": text[:4000]}
        if with_menu:
            payload["reply_markup"] = {
                "keyboard": [
                    [{"text": "📊 离线进度"}, {"text": "⏸ 暂停离线"}],
                    [{"text": "▶️ 继续离线"}, {"text": "❓ 使用帮助"}],
                ],
                "resize_keyboard": True,
                "is_persistent": True,
            }
        try:
            self._session.post(
                f"{self._base_url}/sendMessage",
                json=payload,
                proxies=self.proxies,
                timeout=15,
            )
        except Exception as e:
            logger.debug(f"[JavOrganizer] TG 回复消息失败: {e}")

    def _download_document(self, file_id: str, filename: str, dest_dir: Path) -> Optional[Path]:
        try:
            r = self._session.get(
                f"{self._base_url}/getFile",
                params={"file_id": file_id},
                proxies=self.proxies,
                timeout=15,
            )
            data = r.json() if r.ok else {}
            file_path = str((data.get("result") or {}).get("file_path") or "").strip()
            if not file_path:
                return None
            dl_url = f"https://api.telegram.org/file/bot{self.token}/{file_path}"
            fr = self._session.get(dl_url, proxies=self.proxies, timeout=60)
            if not fr.ok:
                return None
            safe_name = Path(filename or "links.txt").name
            out = dest_dir / safe_name
            out.write_bytes(fr.content)
            return out
        except Exception as e:
            logger.warning(f"[JavOrganizer] TG 下载附件失败: {e}")
            return None

    def _match_command(self, text: str) -> Optional[str]:
        """If text starts with configured command (supporting /cmd@botname), return remainder."""
        s = str(text or "").strip()
        if not s:
            return None
        first_line, *rest_lines = s.splitlines()
        parts = first_line.strip().split(None, 1)
        head = parts[0].split("@", 1)[0].lower()
        if head != self.command:
            return None
        tail_first = parts[1] if len(parts) > 1 else ""
        combined = "\n".join([x for x in [tail_first, *rest_lines] if x is not None]).strip()
        return combined

    def _handle_message(self, msg: Dict[str, Any]) -> None:
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        from_id = (msg.get("from") or {}).get("id")
        if not chat_id:
            return

        if self.allowed_chat_ids:
            if str(chat_id) not in self.allowed_chat_ids and str(from_id or "") not in self.allowed_chat_ids:
                logger.warning(f"[JavOrganizer] TG 机器人拦截未授权消息: chat_id={chat_id}, from_id={from_id}")
                return

        text = str(msg.get("text") or msg.get("caption") or "").strip()
        doc = msg.get("document") or {}
        doc_name = str(doc.get("file_name") or "").lower()
        is_supported_doc = bool(doc.get("file_id")) and (doc_name.endswith(".txt") or doc_name.endswith(".zip"))

        quick_map = {
            "/start": "menu",
            "/menu": "menu",
            "菜单": "menu",
            "/status": "status",
            "📊 离线进度": "status",
            "/pause": "pause",
            "⏸ 暂停离线": "pause",
            "/resume": "resume",
            "▶️ 继续离线": "resume",
            "/help": "help",
            "❓ 使用帮助": "help",
        }
        first_token = text.split(None, 1)[0].split("@", 1)[0].lower() if text else ""
        mapped_quick = quick_map.get(text) or quick_map.get(first_token)

        arg = self._match_command(text)
        if mapped_quick is not None:
            arg = mapped_quick
        elif arg is None:
            # 支持直接私聊发送磁力/ed2k链接或 .txt/.zip 文件，无需手动敲 /lx
            if is_supported_doc or ("ed2k://" in text.lower() or "magnet:?" in text.lower()):
                arg = text
            else:
                return

        arg_str = (arg or "").strip()
        low_arg = arg_str.lower()

        if low_arg in ("menu", "菜单", "start"):
            self._send_message(
                chat_id,
                f"🤖 115 离线机器人已就绪！\n"
                f"直接发送磁力/ed2k链接、.txt/.zip 文件，或点击下方常用按钮：",
                with_menu=True,
            )
            return

        mgr = self._get_batch_manager() if self._get_batch_manager else None
        if not mgr:
            self._send_message(chat_id, "⚠️ 115 批量离线引擎未就绪，请先在插件中启用并保存。")
            return

        if low_arg in ("help", "帮助", "?"):
            self._send_message(
                chat_id,
                f"📌 115 离线机器人命令：\n"
                f"• {self.command} <ed2k或磁力链接>（或直接发送链接，支持多行）\n"
                f"• 发送 .txt / .zip 文件（说明填 {self.command}，带密码写 {self.command} 密码）\n"
                f"• /status 或 {self.command} 进度：查看进度\n"
                f"• /pause 或 {self.command} 暂停：暂停任务\n"
                f"• /resume 或 {self.command} 继续：继续任务\n"
                f"• /menu：显示底部快捷菜单按钮",
                with_menu=True,
            )
            return

        if low_arg in ("status", "进度"):
            st = mgr.get_status()
            self._send_message(
                chat_id,
                f"📊 115 批量离线状态\n"
                f"运行中: {'是' if st.get('running') else '否'} | 已暂停: {'是' if st.get('paused') else '否'}\n"
                f"进度: {st.get('next_index', 0)}/{st.get('total', 0)}\n"
                f"已提交: {st.get('submitted', 0)} | 失败: {st.get('failed', 0)}"
                + (f"\n暂停原因: {st.get('pause_reason')}" if st.get("pause_reason") else ""),
            )
            return

        if low_arg in ("pause", "暂停"):
            mgr.pause("用户通过 TG 机器人手动暂停")
            self._send_message(chat_id, "⏸ 已暂停当前 115 批量离线任务。")
            return

        if low_arg in ("resume", "继续"):
            opts = self._get_batch_options() if self._get_batch_options else {}
            res = mgr.start_or_resume(
                batch_size=int(opts.get("batch_size", 85) or 85),
                cooldown_sec=int(opts.get("cooldown_sec", 60) or 60),
                notify=bool(opts.get("notify", True)),
            )
            self._send_message(chat_id, f"▶️ {res.get('message', '已触发继续运行')}")
            return

        # 若未在文本里附带链接但回复了带链接的消息，取被回复消息文本
        reply_text = str((msg.get("reply_to_message") or {}).get("text") or "").strip()
        links_input = arg_str if ("ed2k://" in arg_str.lower() or "magnet:?" in arg_str.lower()) else ""
        if not links_input and reply_text and ("ed2k://" in reply_text.lower() or "magnet:?" in reply_text.lower()):
            links_input = reply_text

        opts = self._get_batch_options() if self._get_batch_options else {}
        ed2k_only = bool(opts.get("ed2k_only", True))
        dedup = bool(opts.get("dedup", True))
        zip_pwd = arg_str if (is_supported_doc and arg_str and not links_input) else str(opts.get("zip_pwd", "") or "")

        if is_supported_doc:
            with tempfile.TemporaryDirectory(prefix="javtg_") as tmpdir:
                saved = self._download_document(doc["file_id"], doc.get("file_name") or "links.txt", Path(tmpdir))
                if not saved:
                    self._send_message(chat_id, "❌ 下载 TG 附件失败，请检查网络或代理设置。")
                    return
                imp = mgr.import_queue(
                    links_text=links_input,
                    file_path=str(saved),
                    zip_pwd=zip_pwd,
                    ed2k_only=ed2k_only,
                    dedup=dedup,
                )
        elif links_input:
            imp = mgr.import_queue(
                links_text=links_input,
                file_path="",
                zip_pwd="",
                ed2k_only=ed2k_only,
                dedup=dedup,
            )
        else:
            self._send_message(
                chat_id,
                f"未检测到有效的 ed2k:// 或 magnet:? 链接。\n"
                f"用法：{self.command} <链接> 或发送 {self.command} 帮助",
            )
            return

        if not imp.get("success"):
            self._send_message(chat_id, f"❌ 导入失败: {imp.get('message', '未知错误')}")
            return

        start_res = mgr.start_or_resume(
            batch_size=int(opts.get("batch_size", 85) or 85),
            cooldown_sec=int(opts.get("cooldown_sec", 60) or 60),
            notify=bool(opts.get("notify", True)),
        )
        self._send_message(
            chat_id,
            f"✅ {imp.get('message')}\n🚀 {start_res.get('message', '已提交 115 批量离线队列')}",
        )

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                resp = self._session.get(
                    f"{self._base_url}/getUpdates",
                    params={"offset": self._offset, "timeout": 25, "allowed_updates": '["message"]'},
                    proxies=self.proxies,
                    timeout=35,
                )
                if not resp.ok:
                    time.sleep(5)
                    continue
                data = resp.json()
                if not data.get("ok"):
                    time.sleep(5)
                    continue
                for upd in (data.get("result") or []):
                    uid = int(upd.get("update_id", 0) or 0)
                    if uid >= self._offset:
                        self._offset = uid + 1
                    msg = upd.get("message")
                    if isinstance(msg, dict):
                        try:
                            self._handle_message(msg)
                        except Exception as he:
                            logger.warning(f"[JavOrganizer] TG 消息处理异常: {he}")
            except Exception as e:
                if not self._stop_event.is_set():
                    logger.debug(f"[JavOrganizer] TG 轮询异常: {e}")
                    time.sleep(5)
