import os
import shutil
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, unquote, urlparse

import requests
from apscheduler.triggers.cron import CronTrigger

from app.log import logger
from app.plugins import _PluginBase
from app.schemas.types import NotificationType


class CloudDrive2Sync(_PluginBase):
    plugin_name = "115同步助手"
    plugin_desc = "通过 CloudDrive2 本地挂载或 WebDAV 接口，实现本地目录与 115 网盘的增量同步与备份。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/CD2Sync.png"
    plugin_version = "3.0.1"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "clouddrive2sync_"
    plugin_order = 18
    auth_level = 1

    _DEFAULT_EXCLUDES = ("@eaDir", ".DS_Store", "Thumbs.db", ".tmp", ".!qB", ".part", ".downloading")

    def __init__(self):
        super().__init__()
        self._enabled = False
        self._config: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._running = False

    def init_plugin(self, config: dict = None):
        self._config = dict(config or {})
        self._enabled = bool(self._config.get("enabled", False))

        if bool(self._config.get("stop_now", False)):
            self._config["stop_now"] = False
            self._stop_event.set()
            self.update_config(self._config)
            logger.info("[CD2同步助手] 已发送停止信号，当前文件传输完成后将安全中止")

        if bool(self._config.get("run_once", False)):
            self._config["run_once"] = False
            self.update_config(self._config)
            self._stop_event.clear()
            threading.Thread(
                target=self.run_sync_job,
                kwargs={"trigger": "manual"},
                name="CD2Sync-Manual",
                daemon=True,
            ).start()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        return []

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        cron_expr = str(self._config.get("cron") or "").strip()
        if not cron_expr:
            return []
        try:
            return [
                {
                    "id": "CloudDrive2Sync",
                    "name": "CD2本地与115定时同步",
                    "func": self.run_sync_job,
                    "trigger": CronTrigger.from_crontab(cron_expr),
                    "kwargs": {"trigger": "cron"},
                }
            ]
        except Exception as e:
            logger.error(f"[CD2同步助手] Cron 表达式无效 ({cron_expr}): {e}")
            return []

    # ------------------------------------------------------------------
    # Path / WebDAV Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_pairs(raw: str) -> List[Tuple[str, str]]:
        pairs: List[Tuple[str, str]] = []
        for line in str(raw or "").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            sep = "=>" if "=>" in s else ("->" if "->" in s else (":" if s.count(":") == 1 and not s.startswith("/") else ""))
            if not sep and "=>" not in s:
                # 也支持英文分号或双竖线
                if "|" in s:
                    sep = "|"
            if not sep:
                continue
            left, right = s.split(sep, 1)
            l_clean = left.strip().rstrip("/") or "/"
            r_clean = right.strip().rstrip("/") or "/"
            if l_clean and r_clean:
                pairs.append((l_clean, r_clean))
        return pairs

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        if size_bytes <= 0:
            return "0 B"
        units = ("B", "KB", "MB", "GB", "TB")
        val = float(size_bytes)
        for u in units:
            if val < 1024 or u == units[-1]:
                return f"{val:.2f} {u}"
            val /= 1024.0
        return f"{size_bytes} B"

    def _is_excluded(self, rel_path: str, extra_excludes: List[str], include_exts: set[str]) -> bool:
        parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
        for p in parts:
            if p in self._DEFAULT_EXCLUDES:
                return True
            if any(p.endswith(suf) for suf in (".tmp", ".!qB", ".part", ".downloading")):
                return True
            low_p = p.lower()
            if any(ex in low_p for ex in extra_excludes):
                return True
        if include_exts:
            ext = Path(rel_path).suffix.lower().lstrip(".")
            if ext not in include_exts:
                return True
        return False

    # ------------------------------------------------------------------
    # WebDAV Client (Zero external dependencies, pure requests + ElementTree)
    # ------------------------------------------------------------------
    def _dav_session(self) -> Tuple[str, requests.Session]:
        base = str(self._config.get("webdav_url") or "").strip().rstrip("/")
        if base and not base.startswith(("http://", "https://")):
            base = f"http://{base}"
        user = str(self._config.get("webdav_user") or "").strip()
        pwd = str(self._config.get("webdav_pass") or "")
        sess = requests.Session()
        if user or pwd:
            sess.auth = (user, pwd)
        return base, sess

    @staticmethod
    def _dav_url(base: str, remote_path: str) -> str:
        clean = "/" + str(remote_path or "").strip("/")
        encoded = "/".join(quote(seg, safe="") for seg in clean.split("/") if seg)
        return f"{base}/{encoded}" if encoded else f"{base}/"

    def _dav_ensure_dir(self, sess: requests.Session, base: str, remote_dir: str) -> bool:
        parts = [p for p in str(remote_dir or "").strip("/").split("/") if p]
        cur = ""
        for p in parts:
            cur = f"{cur}/{p}"
            url = self._dav_url(base, cur) + "/"
            try:
                r = sess.request("MKCOL", url, timeout=15)
                # 201 Created, 405 Method Not Allowed (already exists), 301/200 ok
                if r.status_code not in (200, 201, 204, 301, 405):
                    return False
            except Exception as e:
                logger.warn(f"[CD2同步助手] WebDAV 创建目录失败 ({cur}): {e}")
                return False
        return True

    def _dav_head_size(self, sess: requests.Session, base: str, remote_file: str) -> Optional[int]:
        try:
            r = sess.head(self._dav_url(base, remote_file), timeout=15, allow_redirects=True)
            if r.status_code == 200:
                cl = r.headers.get("Content-Length")
                return int(cl) if cl and cl.isdigit() else 0
        except Exception:
            pass
        return None

    def _dav_list_files_recursive(
        self, sess: requests.Session, base: str, remote_root: str
    ) -> List[Tuple[str, int]]:
        """Walk WebDAV directory tree and return [(rel_path, size_bytes), ...]."""
        results: List[Tuple[str, int]] = []
        root_clean = "/" + str(remote_root or "").strip("/")
        base_path_prefix = urlparse(base).path.rstrip("/")
        queue = [root_clean]
        visited: set[str] = set()

        while queue and not self._stop_event.is_set():
            cur_dir = queue.pop(0)
            if cur_dir in visited:
                continue
            visited.add(cur_dir)
            url = self._dav_url(base, cur_dir) + "/"
            try:
                r = sess.request("PROPFIND", url, headers={"Depth": "1"}, timeout=30)
                if r.status_code not in (200, 207):
                    logger.warn(f"[CD2同步助手] WebDAV 列目录失败 ({cur_dir}): HTTP {r.status_code}")
                    continue
                tree = ET.fromstring(r.content)
                for resp in tree.findall(".//{DAV:}response"):
                    href_el = resp.find("{DAV:}href")
                    if href_el is None or not href_el.text:
                        continue
                    href_path = unquote(urlparse(href_el.text).path)
                    if base_path_prefix and href_path.startswith(base_path_prefix):
                        href_path = href_path[len(base_path_prefix):]
                    href_clean = "/" + href_path.strip("/")
                    if href_clean.rstrip("/") == cur_dir.rstrip("/"):
                        continue
                    is_dir = resp.find(".//{DAV:}collection") is not None
                    if is_dir:
                        queue.append(href_clean)
                    else:
                        size_el = resp.find(".//{DAV:}getcontentlength")
                        sz = int(size_el.text) if (size_el is not None and size_el.text and size_el.text.isdigit()) else 0
                        rel = href_clean[len(root_clean):].lstrip("/") if href_clean.startswith(root_clean) else href_clean.lstrip("/")
                        if rel:
                            results.append((rel, sz))
            except Exception as e:
                logger.warn(f"[CD2同步助手] WebDAV 遍历异常 ({cur_dir}): {e}")
        return results

    # ------------------------------------------------------------------
    # Core Sync Job
    # ------------------------------------------------------------------
    def run_sync_job(self, trigger: str = "manual") -> None:
        if not self._lock.acquire(blocking=False):
            logger.info("[CD2同步助手] 已有同步任务运行中，跳过本次触发")
            return
        self._running = True
        self._stop_event.clear()
        try:
            self._run_sync_inner(trigger=trigger)
        except Exception as e:
            logger.error(f"[CD2同步助手] 同步任务异常: {e}")
        finally:
            self._running = False
            self._lock.release()

    def _run_sync_inner(self, trigger: str = "manual") -> None:
        pairs = self._parse_pairs(str(self._config.get("sync_pairs") or ""))
        if not pairs:
            logger.warn("[CD2同步助手] 未配置同步目录规则（格式：本地目录 => 115目标目录）")
            return

        conn_mode = str(self._config.get("conn_mode") or "local").strip().lower()
        direction = str(self._config.get("sync_direction") or "upload").strip().lower()
        dry_run = bool(self._config.get("dry_run", False))
        skip_existing = bool(self._config.get("skip_existing", True))
        delete_source = bool(self._config.get("delete_source", False))
        notify = bool(self._config.get("notify", True))

        include_exts = {
            x.strip().lower().lstrip(".")
            for x in str(self._config.get("include_exts") or "").replace("，", ",").split(",")
            if x.strip()
        }
        extra_excludes = [
            x.strip().lower()
            for x in str(self._config.get("exclude_keywords") or "").replace("，", ",").split(",")
            if x.strip()
        ]
        try:
            file_delay = max(0.0, float(self._config.get("file_delay") or 0.5))
        except Exception:
            file_delay = 0.5

        webdav_base = ""
        sess: Optional[requests.Session] = None
        if conn_mode == "webdav":
            webdav_base, sess = self._dav_session()
            if not webdav_base:
                logger.error("[CD2同步助手] 已选择 WebDAV 模式，但未填写 WebDAV 地址")
                return

        synced_count = 0
        skipped_count = 0
        failed_count = 0
        synced_bytes = 0
        records: List[Dict[str, Any]] = []

        logger.info(
            f"[CD2同步助手] 开始同步 ({trigger}) | 模式={conn_mode} | 方向={direction} | "
            f"规则数={len(pairs)} | 试运行={dry_run}"
        )

        for local_root, remote_root in pairs:
            if self._stop_event.is_set():
                break

            if direction == "upload":
                # 本地 -> 115
                l_path = Path(local_root)
                if not l_path.exists():
                    logger.warn(f"[CD2同步助手] 本地目录不存在，跳过: {local_root}")
                    continue

                for root_dir, _, files in os.walk(local_root):
                    if self._stop_event.is_set():
                        break
                    for fname in sorted(files):
                        if self._stop_event.is_set():
                            break
                        src_file = Path(root_dir) / fname
                        rel = os.path.relpath(str(src_file), local_root).replace("\\", "/")
                        if self._is_excluded(rel, extra_excludes, include_exts):
                            continue
                        try:
                            src_size = src_file.stat().st_size
                        except Exception:
                            continue

                        if conn_mode == "local":
                            dst_file = Path(remote_root) / rel
                            if skip_existing and dst_file.exists():
                                try:
                                    if dst_file.stat().st_size == src_size:
                                        skipped_count += 1
                                        continue
                                except Exception:
                                    pass
                            if dry_run:
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": "试运行命中"})
                                continue
                            try:
                                dst_file.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(str(src_file), str(dst_file))
                                synced_count += 1
                                synced_bytes += src_size
                                if delete_source:
                                    src_file.unlink(missing_ok=True)
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": "已同步"})
                                logger.info(f"[CD2同步助手] 上传完成: {rel} ({self._format_size(src_size)})")
                            except Exception as e:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": "失败"})
                                logger.error(f"[CD2同步助手] 复制到 CD2 挂载目录失败 ({rel}): {e}")
                        else:
                            # WebDAV 上传
                            assert sess is not None
                            remote_file = f"{remote_root.rstrip('/')}/{rel}"
                            if skip_existing:
                                r_size = self._dav_head_size(sess, webdav_base, remote_file)
                                if r_size is not None and r_size == src_size:
                                    skipped_count += 1
                                    continue
                            if dry_run:
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": "试运行命中"})
                                continue
                            remote_parent = str(Path(remote_file).parent).replace("\\", "/")
                            self._dav_ensure_dir(sess, webdav_base, remote_parent)
                            try:
                                with open(src_file, "rb") as fp:
                                    ur = sess.put(self._dav_url(webdav_base, remote_file), data=fp, timeout=600)
                                if ur.status_code in (200, 201, 204):
                                    synced_count += 1
                                    synced_bytes += src_size
                                    if delete_source:
                                        src_file.unlink(missing_ok=True)
                                    records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": "已同步"})
                                    logger.info(f"[CD2同步助手] WebDAV 上传完成: {rel} ({self._format_size(src_size)})")
                                else:
                                    failed_count += 1
                                    records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": f"HTTP {ur.status_code}"})
                                    logger.warn(f"[CD2同步助手] WebDAV 上传失败 ({rel}): HTTP {ur.status_code}")
                            except Exception as e:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "本地→115", "status": "失败"})
                                logger.error(f"[CD2同步助手] WebDAV 上传异常 ({rel}): {e}")

                        if file_delay > 0 and not dry_run:
                            time.sleep(file_delay)

            else:
                # 115 -> 本地
                if conn_mode == "local":
                    r_path = Path(remote_root)
                    if not r_path.exists():
                        logger.warn(f"[CD2同步助手] CD2 挂载目录不存在，跳过: {remote_root}")
                        continue
                    for root_dir, _, files in os.walk(remote_root):
                        if self._stop_event.is_set():
                            break
                        for fname in sorted(files):
                            if self._stop_event.is_set():
                                break
                            src_file = Path(root_dir) / fname
                            rel = os.path.relpath(str(src_file), remote_root).replace("\\", "/")
                            if self._is_excluded(rel, extra_excludes, include_exts):
                                continue
                            try:
                                src_size = src_file.stat().st_size
                            except Exception:
                                continue
                            dst_file = Path(local_root) / rel
                            if skip_existing and dst_file.exists():
                                try:
                                    if dst_file.stat().st_size == src_size:
                                        skipped_count += 1
                                        continue
                                except Exception:
                                    pass
                            if dry_run:
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": "试运行命中"})
                                continue
                            try:
                                dst_file.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(str(src_file), str(dst_file))
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": "已同步"})
                                logger.info(f"[CD2同步助手] 下载完成: {rel} ({self._format_size(src_size)})")
                            except Exception as e:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": "失败"})
                                logger.error(f"[CD2同步助手] 下载到本地失败 ({rel}): {e}")
                            if file_delay > 0:
                                time.sleep(file_delay)
                else:
                    assert sess is not None
                    remote_files = self._dav_list_files_recursive(sess, webdav_base, remote_root)
                    for rel, src_size in remote_files:
                        if self._stop_event.is_set():
                            break
                        if self._is_excluded(rel, extra_excludes, include_exts):
                            continue
                        dst_file = Path(local_root) / rel
                        if skip_existing and dst_file.exists():
                            try:
                                if dst_file.stat().st_size == src_size:
                                    skipped_count += 1
                                    continue
                            except Exception:
                                pass
                        if dry_run:
                            synced_count += 1
                            synced_bytes += src_size
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": "试运行命中"})
                            continue
                        try:
                            dst_file.parent.mkdir(parents=True, exist_ok=True)
                            remote_file = f"{remote_root.rstrip('/')}/{rel}"
                            with sess.get(self._dav_url(webdav_base, remote_file), stream=True, timeout=600) as gr:
                                if gr.status_code != 200:
                                    failed_count += 1
                                    records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": f"HTTP {gr.status_code}"})
                                    continue
                                with open(dst_file, "wb") as fp:
                                    for chunk in gr.iter_content(chunk_size=1024 * 1024):
                                        if self._stop_event.is_set():
                                            break
                                        if chunk:
                                            fp.write(chunk)
                            synced_count += 1
                            synced_bytes += src_size
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": "已同步"})
                            logger.info(f"[CD2同步助手] WebDAV 下载完成: {rel} ({self._format_size(src_size)})")
                        except Exception as e:
                            failed_count += 1
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": self._format_size(src_size), "dir": "115→本地", "status": "失败"})
                            logger.error(f"[CD2同步助手] WebDAV 下载异常 ({rel}): {e}")
                        if file_delay > 0:
                            time.sleep(file_delay)

        summary = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trigger": trigger,
            "conn_mode": conn_mode,
            "direction": "本地 → 115" if direction == "upload" else "115 → 本地",
            "dry_run": dry_run,
            "synced": synced_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "size_str": self._format_size(synced_bytes),
        }
        self.save_data("last_summary", summary)
        if records:
            self.save_data("last_records", records[:200])

        logger.info(
            f"[CD2同步助手] 同步完成 | 已同步={synced_count} ({summary['size_str']}) | 跳过={skipped_count} | 失败={failed_count}"
        )

        if notify and (trigger == "manual" or synced_count > 0 or failed_count > 0):
            lines = [
                f"方式：{'CD2本地挂载' if conn_mode == 'local' else 'CD2 WebDAV'} · 方向：{summary['direction']}",
                "──────────────────",
                f"• 本次{'试运行命中' if dry_run else '已同步'}：{synced_count} 个（{summary['size_str']}）",
                f"• 跳过已存在：{skipped_count} 个",
            ]
            if failed_count > 0:
                lines.append(f"• 失败：{failed_count} 个")
            self.post_message(
                mtype=NotificationType.Plugin,
                title=f"☁️ 115同步助手{'（试运行）' if dry_run else ''}",
                text="\n".join(lines),
            )

    # ------------------------------------------------------------------
    # UI Schema & Dashboard
    # ------------------------------------------------------------------
    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        def _row(*cols):
            return {"component": "VRow", "content": list(cols)}

        def _col(comp, props=None, md=6):
            return {
                "component": "VCol",
                "props": {"cols": 12, "md": md},
                "content": [{"component": comp, "props": props or {}}],
            }

        form = [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VAlert",
                        "props": {
                            "type": "info",
                            "variant": "tonal",
                            "class": "mb-4",
                            "text": "支持「CD2 本地挂载目录」和「CD2 WebDAV 远程接口」两种模式，按文件大小增量比对跳过已同步文件，安全同步本地目录与 115 网盘。",
                        },
                    },
                    _row(
                        _col("VSwitch", {"model": "enabled", "label": "启用插件"}, md=3),
                        _col("VSwitch", {"model": "run_once", "label": "立即同步一次"}, md=3),
                        _col("VSwitch", {"model": "dry_run", "label": "试运行（仅比对不传输）"}, md=3),
                        _col("VSwitch", {"model": "stop_now", "label": "停止当前任务"}, md=3),
                    ),
                    _row(
                        _col(
                            "VSelect",
                            {
                                "model": "conn_mode",
                                "label": "CD2 连接方式",
                                "items": [
                                    {"title": "CD2 本地挂载目录（推荐，容器需挂载 CD2 路径）", "value": "local"},
                                    {"title": "CD2 WebDAV 远程接口（免挂载，直连 19798/dav）", "value": "webdav"},
                                ],
                            },
                            md=6,
                        ),
                        _col(
                            "VSelect",
                            {
                                "model": "sync_direction",
                                "label": "同步方向",
                                "items": [
                                    {"title": "本地目录 → 115 网盘（增量上传）", "value": "upload"},
                                    {"title": "115 网盘 → 本地目录（增量下载）", "value": "download"},
                                ],
                            },
                            md=6,
                        ),
                    ),
                    _row(
                        _col(
                            "VTextarea",
                            {
                                "model": "sync_pairs",
                                "label": "同步目录映射（一行一条：本地目录 => 115目录）",
                                "rows": 4,
                                "placeholder": "本地挂载模式示例：/vol3/1000/downloads/LTX => /CloudNAS/115/LTX\nWebDAV模式示例：/vol3/1000/downloads/LTX => /115/LTX",
                                "hint": "每行一条「本地路径 => 115路径」，支持多组规则",
                                "persistentHint": True,
                            },
                            md=12,
                        ),
                    ),
                    _row(
                        _col("VTextField", {"model": "webdav_url", "label": "CD2 WebDAV 地址（WebDAV模式必填）", "placeholder": "http://10.0.0.10:19798/dav"}, md=6),
                        _col("VTextField", {"model": "webdav_user", "label": "WebDAV 用户名", "placeholder": "admin"}, md=3),
                        _col("VTextField", {"model": "webdav_pass", "label": "WebDAV 密码", "type": "password"}, md=3),
                    ),
                    _row(
                        _col("VTextField", {"model": "cron", "label": "定时同步 Cron（可选）", "placeholder": "例如：0 */1 * * *（留空仅手动运行）"}, md=4),
                        _col("VTextField", {"model": "include_exts", "label": "仅同步扩展名（可选，逗号分隔）", "placeholder": "留空同步全部，例如：mp4,mkv,srt,nfo"}, md=4),
                        _col("VTextField", {"model": "exclude_keywords", "label": "排除关键词（可选，逗号分隔）", "placeholder": "例如：sample,预告"}, md=4),
                    ),
                    _row(
                        _col("VTextField", {"model": "file_delay", "label": "文件间隔秒数", "type": "number", "placeholder": "0.5"}, md=3),
                        _col("VSwitch", {"model": "skip_existing", "label": "跳过已存在且大小一致文件"}, md=3),
                        _col("VSwitch", {"model": "delete_source", "label": "上传成功后删除本地源文件"}, md=3),
                        _col("VSwitch", {"model": "notify", "label": "同步完成发送通知"}, md=3),
                    ),
                ],
            }
        ]

        defaults = {
            "enabled": False,
            "run_once": False,
            "dry_run": False,
            "stop_now": False,
            "conn_mode": "local",
            "sync_direction": "upload",
            "sync_pairs": "",
            "webdav_url": "",
            "webdav_user": "",
            "webdav_pass": "",
            "cron": "",
            "include_exts": "",
            "exclude_keywords": "",
            "file_delay": 0.5,
            "skip_existing": True,
            "delete_source": False,
            "notify": True,
        }
        return form, defaults

    def get_page(self) -> List[dict]:
        summary = self.get_data("last_summary") or {}
        records = list(self.get_data("last_records") or [])
        status_text = "同步中..." if self._running else "空闲"

        def _card(title: str, val: str, sub: str, color: str):
            return {
                "component": "VCol",
                "props": {"cols": 6, "md": 3},
                "content": [
                    {
                        "component": "VCard",
                        "props": {"variant": "tonal", "color": color, "class": "pa-3"},
                        "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": title},
                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": val},
                            {"component": "div", "props": {"class": "text-caption mt-1"}, "text": sub},
                        ],
                    }
                ],
            }

        rows = [
            {
                "component": "tr",
                "content": [
                    {"component": "td", "text": str(r.get("time") or "-")},
                    {"component": "td", "text": str(r.get("file") or "-")},
                    {"component": "td", "text": str(r.get("size") or "-")},
                    {"component": "td", "text": str(r.get("dir") or "-")},
                    {"component": "td", "text": str(r.get("status") or "-")},
                ],
            }
            for r in records[:200]
        ]

        return [
            {
                "component": "VRow",
                "props": {"class": "mb-3"},
                "content": [
                    _card("运行状态", status_text, f"方向：{summary.get('direction', '-')}", "info"),
                    _card("本次已同步", f"{summary.get('synced', 0)} 个", f"总计 {summary.get('size_str', '0 B')}", "success"),
                    _card("跳过已存在", f"{summary.get('skipped', 0)} 个", "大小一致自动跳过", "primary"),
                    _card("失败数", f"{summary.get('failed', 0)} 个", f"最近：{str(summary.get('time') or '-')[5:16]}", "warning" if summary.get("failed") else "secondary"),
                ],
            },
            {
                "component": "VTable",
                "props": {"hover": True, "density": "compact"},
                "content": [
                    {
                        "component": "thead",
                        "content": [
                            {
                                "component": "tr",
                                "content": [
                                    {"component": "th", "text": "时间"},
                                    {"component": "th", "text": "文件"},
                                    {"component": "th", "text": "大小"},
                                    {"component": "th", "text": "方向"},
                                    {"component": "th", "text": "状态"},
                                ],
                            }
                        ],
                    },
                    {"component": "tbody", "content": rows},
                ],
            },
        ]

    def stop_service(self):
        self._stop_event.set()
