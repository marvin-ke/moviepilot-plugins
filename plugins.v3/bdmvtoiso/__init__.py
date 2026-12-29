from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.cron import CronTrigger

from app.core.event import Event, eventmanager
from app.schemas.types import EventType, MessageType as NotificationType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase


# 蓝光 BDMV 标准目录结构（PT 释放常缺少空目录，打包 ISO 前自动补齐可避免播放器不识别）
_STANDARD_BDMV_DIRS = (
    "BDMV/AUXDATA",
    "BDMV/BACKUP",
    "BDMV/BACKUP/BDJO",
    "BDMV/BACKUP/CLIPINF",
    "BDMV/BACKUP/JAR",
    "BDMV/BACKUP/PLAYLIST",
    "BDMV/BDJO",
    "BDMV/CLIPINF",
    "BDMV/JAR",
    "BDMV/META",
    "BDMV/PLAYLIST",
    "BDMV/STREAM",
    "CERTIFICATE",
    "CERTIFICATE/BACKUP",
)

# 下载未完成临时文件后缀
_INCOMPLETE_SUFFIXES = (
    ".!qb",
    ".part",
    ".aria2",
    ".crdownload",
    ".downloading",
    ".tmp",
)

_MAX_HISTORY_RECORDS = 100


def _human_size(num_bytes: int) -> str:
    size = float(max(0, int(num_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.2f} TB"


def _human_duration(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    if sec < 60:
        return f"{sec} 秒"
    minutes, rem = divmod(sec, 60)
    if minutes < 60:
        return f"{minutes} 分 {rem} 秒"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} 小时 {minutes} 分"


def _sanitize_volume_label(name: str, max_len: int = 32) -> str:
    """生成兼容 UDF/ISO9660 的安全卷标（最多 32 个 ASCII 字符）。"""
    cleaned = re.sub(r"[^A-Za-z0-9_.\- ]+", "_", name or "").strip(" ._-")
    cleaned = re.sub(r"\s+", "_", cleaned)
    if not cleaned:
        cleaned = "BLURAY_DISC"
    return cleaned[:max_len]


def _detect_iso_tool() -> Tuple[Optional[str], Optional[str]]:
    """按优先级检测可用的 ISO 打包工具。返回 (tool_name, tool_path)。"""
    for tool in ("mkisofs", "genisoimage", "xorriso"):
        path = shutil.which(tool)
        if path:
            return tool, path
    return None, None


class BdmvToIso(_PluginBase):
    """
    蓝光原盘 BDMV 自动补齐目录并打包为 UDF 2.50 ISO 插件：
    - 监听 MP 转移完成事件 + 定时扫描监控目录
    - 自动补齐缺失的标准 BDMV/CERTIFICATE 空目录（不修改/删除原有做种文件）
    - 自动调用 mkisofs / genisoimage / xorriso 打包为 ISO，原子写入目标文件夹
    - 全程在后台守护线程执行，绝不占用 MP 插件生命周期准入锁
    """

    plugin_name = "蓝光原盘转ISO助手"
    plugin_desc = (
        "自动检测下载/入库完成的蓝光 BDMV 原盘文件夹，自动补齐缺失的 BDMV/CERTIFICATE "
        "标准目录并无损打包为 ISO 写入指定文件夹，保留原文件夹不影响 PT 做种。"
    )
    plugin_icon = (
        "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/"
        "main/icons/BdmvToIso.png"
    )
    plugin_version = "3.0.0"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "bdmvtoiso_"
    plugin_order = 32
    auth_level = 2

    def __init__(self):
        super().__init__()
        self._enabled: bool = False
        self._onlyonce: bool = False
        self._cron: str = "*/10 * * * *"
        self._watch_dirs: str = ""
        self._output_dir: str = ""
        self._listen_event: bool = True
        self._autofill_dirs: bool = True
        self._overwrite: bool = False
        self._keep_source: bool = True
        self._stable_seconds: int = 120
        self._notify: bool = True
        self._custom_tool_path: str = ""

        self._lock = threading.Lock()
        self._running: bool = False
        self._current_item: str = ""
        self._current_started_at: float = 0.0
        self._last_scan_at: str = ""
        self._last_error: str = ""

    def init_plugin(self, config: dict = None):
        self.stop_service()
        if config:
            self._enabled = bool(config.get("enabled", False))
            self._onlyonce = bool(config.get("onlyonce", False))
            self._cron = str(config.get("cron") or "*/10 * * * *").strip() or "*/10 * * * *"
            self._watch_dirs = str(config.get("watch_dirs") or "").strip()
            self._output_dir = str(config.get("output_dir") or "").strip()
            self._listen_event = bool(config.get("listen_event", True))
            self._autofill_dirs = bool(config.get("autofill_dirs", True))
            self._overwrite = bool(config.get("overwrite", False))
            self._keep_source = bool(config.get("keep_source", True))
            self._stable_seconds = self._clamp_int(
                config.get("stable_seconds"), default=120, min_val=0, max_val=86400
            )
            self._notify = bool(config.get("notify", True))
            self._custom_tool_path = str(config.get("custom_tool_path") or "").strip()

        if self._onlyonce:
            # 立即清掉 onlyonce，避免重启后重复触发
            self._onlyonce = False
            self.update_config(self._build_config_dict())
            self._kick_scan(reason="manual_onlyonce")

    def _build_config_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "onlyonce": self._onlyonce,
            "cron": self._cron,
            "watch_dirs": self._watch_dirs,
            "output_dir": self._output_dir,
            "listen_event": self._listen_event,
            "autofill_dirs": self._autofill_dirs,
            "overwrite": self._overwrite,
            "keep_source": self._keep_source,
            "stable_seconds": self._stable_seconds,
            "notify": self._notify,
            "custom_tool_path": self._custom_tool_path,
        }

    @staticmethod
    def _clamp_int(value: Any, default: int, min_val: int, max_val: int) -> int:
        try:
            num = int(str(value).strip())
        except (TypeError, ValueError):
            return default
        return max(min_val, min(max_val, num))

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/status",
                "endpoint": self.api_status,
                "auth": "bear",
                "methods": ["GET"],
                "summary": "获取 BDMV 转 ISO 状态与转换记录",
            },
            {
                "path": "/scan",
                "endpoint": self.api_scan,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即触发一次 BDMV 扫描与 ISO 转换",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled or not self._cron:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.warning(f"【BdmvToIso】Cron 表达式无效 ({self._cron})，回退为每 10 分钟: {err}")
            trigger = CronTrigger.from_crontab("*/10 * * * *")
        return [
            {
                "id": "BdmvToIso.Scan",
                "name": f"{self.plugin_name}定时扫描",
                "trigger": trigger,
                # 统一走后台守护线程，绝不占用 MP 生命周期准入锁
                "func": self._kick_scan,
                "kwargs": {"reason": "cron"},
            }
        ]

    def stop_service(self):
        pass

    # -------------------- 事件监听 --------------------

    @eventmanager.register(EventType.TransferComplete)
    def on_transfer_complete(self, event: Event):
        if not self._enabled or not self._listen_event:
            return
        data = (event.event_data or {}) if event else {}
        candidates: List[str] = []
        transferinfo = data.get("transferinfo")
        if transferinfo is not None:
            for attr in ("target_diritem", "target_item", "fileitem"):
                item = getattr(transferinfo, attr, None)
                path = getattr(item, "path", None) if item is not None else None
                if path:
                    candidates.append(str(path))
            # dict 形态兼容
            if isinstance(transferinfo, dict):
                for key in ("target_path", "target_dir", "file_path", "src_path"):
                    val = transferinfo.get(key)
                    if val:
                        candidates.append(str(val))
        for key in ("target_path", "src_path", "path"):
            val = data.get(key)
            if val:
                candidates.append(str(val))

        bdmv_roots = []
        for raw_path in candidates:
            root = self._find_ancestor_bdmv_root(Path(raw_path))
            if root and str(root) not in bdmv_roots:
                bdmv_roots.append(str(root))
        if bdmv_roots:
            logger.info(f"【BdmvToIso】收到 TransferComplete 事件，检测到 BDMV: {bdmv_roots}")
            self._kick_scan(target_dirs=bdmv_roots, reason="event_transfer_complete")

    # -------------------- API --------------------

    def api_status(self) -> Dict[str, Any]:
        tool_name, tool_path = self._resolve_iso_tool()
        history = self._load_history()
        stats = self._calc_stats(history)
        return {
            "success": True,
            "enabled": self._enabled,
            "running": self._running,
            "current_item": self._current_item,
            "current_elapsed": (
                round(time.time() - self._current_started_at, 1)
                if self._running and self._current_started_at
                else 0
            ),
            "last_scan_at": self._last_scan_at,
            "last_error": self._last_error,
            "tool_name": tool_name or "",
            "tool_path": tool_path or "",
            "watch_dirs": self._parse_watch_dirs(),
            "output_dir": self._output_dir,
            "stats": stats,
            "history": history[:_MAX_HISTORY_RECORDS],
        }

    def api_scan(self) -> Dict[str, Any]:
        started = self._kick_scan(reason="api_manual")
        return {
            "success": started,
            "message": "已在后台启动 BDMV 扫描与 ISO 转换任务" if started else "已有任务正在运行中，请稍候",
        }

    # -------------------- 后台线程调度 --------------------

    def _kick_scan(
        self,
        target_dirs: Optional[List[str]] = None,
        reason: str = "manual",
    ) -> bool:
        with self._lock:
            if self._running:
                logger.info(f"【BdmvToIso】已有任务正在运行 ({self._current_item})，跳过本次触发 ({reason})")
                return False
            self._running = True
            self._current_item = "正在扫描 BDMV 目录..."
            self._current_started_at = time.time()
            self._last_error = ""

        thread = threading.Thread(
            target=self._run_scan_worker,
            kwargs={"target_dirs": target_dirs, "reason": reason},
            name="BdmvToIsoWorker",
            daemon=True,
        )
        thread.start()
        return True

    def _run_scan_worker(
        self,
        target_dirs: Optional[List[str]] = None,
        reason: str = "manual",
    ):
        try:
            self._last_scan_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            output_dir_str = self._output_dir.strip()
            if not output_dir_str:
                self._last_error = "未配置 ISO 输出目录"
                logger.warning("【BdmvToIso】未配置 ISO 输出目录，跳过本次扫描")
                return

            tool_name, tool_path = self._resolve_iso_tool()
            if not tool_name or not tool_path:
                self._last_error = (
                    "未检测到 mkisofs / genisoimage / xorriso，"
                    "请在 MoviePilot 容器内执行: apt-get update && apt-get install -y genisoimage"
                )
                logger.error(f"【BdmvToIso】{self._last_error}")
                return

            output_dir = Path(output_dir_str)
            try:
                output_dir.mkdir(parents=True, exist_ok=True)
            except Exception as err:
                self._last_error = f"无法创建输出目录 {output_dir}: {err}"
                logger.error(f"【BdmvToIso】{self._last_error}")
                return

            roots = self._discover_bdmv_roots(target_dirs)
            if not roots:
                logger.info(f"【BdmvToIso】({reason}) 未发现待处理的 BDMV 目录")
                return

            logger.info(f"【BdmvToIso】({reason}) 发现 {len(roots)} 个 BDMV 目录，使用工具: {tool_name} ({tool_path})")
            for bdmv_root in roots:
                self._process_one_bdmv(bdmv_root, output_dir, tool_name, tool_path)
        except Exception as err:
            self._last_error = str(err)
            logger.error(f"【BdmvToIso】扫描任务异常: {err}", exc_info=True)
        finally:
            with self._lock:
                self._running = False
                self._current_item = ""
                self._current_started_at = 0.0

    # -------------------- 核心检测 / 补齐 / 打包逻辑 --------------------

    def _resolve_iso_tool(self) -> Tuple[Optional[str], Optional[str]]:
        if self._custom_tool_path:
            p = Path(self._custom_tool_path)
            if p.is_file() and os.access(str(p), os.X_OK):
                name = p.name.lower()
                if "xorriso" in name:
                    return "xorriso", str(p)
                if "genisoimage" in name:
                    return "genisoimage", str(p)
                return "mkisofs", str(p)
            return None, self._custom_tool_path
        return _detect_iso_tool()

    def _parse_watch_dirs(self) -> List[str]:
        dirs: List[str] = []
        for line in (self._watch_dirs or "").replace(";", "\n").splitlines():
            text = line.strip()
            if text and text not in dirs:
                dirs.append(text)
        return dirs

    @staticmethod
    def _is_bdmv_root(folder: Path) -> bool:
        try:
            if not folder.is_dir():
                return False
            entries = {p.name.upper(): p for p in folder.iterdir()}
            bdmv_dir = entries.get("BDMV")
            if not bdmv_dir or not bdmv_dir.is_dir():
                return False
            sub_entries = {p.name.upper(): p for p in bdmv_dir.iterdir()}
            has_index = "INDEX.BDMV" in sub_entries
            has_stream = "STREAM" in sub_entries and sub_entries["STREAM"].is_dir()
            return has_index and has_stream
        except OSError:
            return False

    def _find_ancestor_bdmv_root(self, path: Path) -> Optional[Path]:
        cur = path if path.is_dir() else path.parent
        for _ in range(5):
            if self._is_bdmv_root(cur):
                return cur
            parent = cur.parent
            if parent == cur:
                break
            cur = parent
        return None

    def _discover_bdmv_roots(self, target_dirs: Optional[List[str]] = None) -> List[Path]:
        found: List[Path] = []
        seen = set()

        if target_dirs:
            for item in target_dirs:
                p = Path(item)
                if self._is_bdmv_root(p):
                    resolved = str(p.resolve())
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(p)
            return found

        for raw_dir in self._parse_watch_dirs():
            base = Path(raw_dir)
            if not base.exists() or not base.is_dir():
                logger.warning(f"【BdmvToIso】监控目录不存在或不可访问: {base}")
                continue
            if self._is_bdmv_root(base):
                resolved = str(base.resolve())
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(base)
                continue
            for root, dirs, _files in os.walk(str(base)):
                cur = Path(root)
                if self._is_bdmv_root(cur):
                    resolved = str(cur.resolve())
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(cur)
                    # 不再深入已确认的 BDMV 根目录内部
                    dirs[:] = []
                else:
                    # 跳过输出目录自身，避免递归扫描
                    if self._output_dir:
                        out_resolved = str(Path(self._output_dir).resolve())
                        dirs[:] = [
                            d for d in dirs
                            if str((cur / d).resolve()) != out_resolved
                        ]
        return found

    def _inspect_bdmv(self, bdmv_root: Path) -> Tuple[int, int, float, bool]:
        """返回 (total_size_bytes, file_count, latest_mtime, has_incomplete_file)。"""
        total_size = 0
        file_count = 0
        latest_mtime = 0.0
        has_incomplete = False
        for root, _dirs, files in os.walk(str(bdmv_root)):
            for fname in files:
                low = fname.lower()
                if any(low.endswith(suf) for suf in _INCOMPLETE_SUFFIXES):
                    has_incomplete = True
                fpath = Path(root) / fname
                try:
                    st = fpath.stat()
                except OSError:
                    continue
                total_size += st.st_size
                file_count += 1
                if st.st_mtime > latest_mtime:
                    latest_mtime = st.st_mtime
        return total_size, file_count, latest_mtime, has_incomplete

    def _autofill_standard_dirs(self, bdmv_root: Path) -> List[str]:
        """自动补齐缺失的 BDMV / CERTIFICATE 标准目录，不改动已有文件。"""
        created: List[str] = []
        for rel in _STANDARD_BDMV_DIRS:
            target = bdmv_root / rel
            if not target.exists():
                target.mkdir(parents=True, exist_ok=True)
                created.append(rel)
        return created

    def _build_iso_command(
        self,
        tool_name: str,
        tool_path: str,
        bdmv_root: Path,
        tmp_iso: Path,
        volume_label: str,
    ) -> List[str]:
        if tool_name == "xorriso":
            return [
                tool_path,
                "-as", "mkisofs",
                "-iso-level", "3",
                "-udf",
                "-allow-limited-size",
                "-V", volume_label,
                "-o", str(tmp_iso),
                str(bdmv_root),
            ]
        # mkisofs / genisoimage
        return [
            tool_path,
            "-iso-level", "3",
            "-udf",
            "-allow-limited-size",
            "-V", volume_label,
            "-o", str(tmp_iso),
            str(bdmv_root),
        ]

    def _process_one_bdmv(
        self,
        bdmv_root: Path,
        output_dir: Path,
        tool_name: str,
        tool_path: str,
    ):
        name = bdmv_root.name
        target_iso = output_dir / f"{name}.iso"
        tmp_iso = output_dir / f".{name}.iso.tmp"

        with self._lock:
            self._current_item = f"检查中: {name}"
            self._current_started_at = time.time()

        total_size, file_count, latest_mtime, has_incomplete = self._inspect_bdmv(bdmv_root)
        if has_incomplete:
            logger.info(f"【BdmvToIso】检测到未完成临时文件，跳过等待下载结束: {name}")
            return

        if self._stable_seconds > 0 and latest_mtime > 0:
            age = time.time() - latest_mtime
            if age < self._stable_seconds:
                logger.info(
                    f"【BdmvToIso】文件仍在写入/稳定期内 ({int(age)}s < {self._stable_seconds}s)，跳过: {name}"
                )
                return

        signature = f"{bdmv_root.resolve()}|{total_size}|{file_count}"
        done_map = self._load_done_map()
        if not self._overwrite:
            if signature in done_map and target_iso.exists():
                logger.debug(f"【BdmvToIso】已转换且目标 ISO 存在，跳过: {name}")
                return
            if target_iso.exists() and target_iso.stat().st_size > 0:
                logger.info(f"【BdmvToIso】目标 ISO 已存在，跳过: {target_iso}")
                return

        # 磁盘空间预检（留 5% 余量）
        try:
            free_bytes = shutil.disk_usage(str(output_dir)).free
            required_bytes = int(total_size * 1.05)
            if free_bytes < required_bytes:
                msg = (
                    f"输出目录空间不足: 剩余 {_human_size(free_bytes)}，"
                    f"需要至少 {_human_size(required_bytes)}"
                )
                logger.error(f"【BdmvToIso】{name} - {msg}")
                self._append_history({
                    "name": name,
                    "source": str(bdmv_root),
                    "target": str(target_iso),
                    "size": total_size,
                    "size_text": _human_size(total_size),
                    "filled_dirs": 0,
                    "elapsed": 0,
                    "elapsed_text": "-",
                    "status": "failed",
                    "message": msg,
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })
                return
        except OSError as err:
            logger.warning(f"【BdmvToIso】磁盘空间检测失败（继续尝试）: {err}")

        # 1. 自动补齐标准空目录
        filled_dirs: List[str] = []
        if self._autofill_dirs:
            try:
                filled_dirs = self._autofill_standard_dirs(bdmv_root)
                if filled_dirs:
                    logger.info(f"【BdmvToIso】{name} 已自动补齐 {len(filled_dirs)} 个目录: {filled_dirs}")
            except Exception as err:
                logger.warning(f"【BdmvToIso】{name} 补齐目录失败（继续尝试打包）: {err}")

        # 2. 清理残留 tmp
        if tmp_iso.exists():
            try:
                tmp_iso.unlink()
            except OSError:
                pass

        volume_label = _sanitize_volume_label(name)
        cmd = self._build_iso_command(tool_name, tool_path, bdmv_root, tmp_iso, volume_label)
        logger.info(f"【BdmvToIso】开始打包 ISO: {name} ({_human_size(total_size)}) -> {target_iso}")
        logger.info(f"【BdmvToIso】命令: {' '.join(cmd)}")

        with self._lock:
            self._current_item = f"打包中: {name} ({_human_size(total_size)})"
            self._current_started_at = time.time()

        started = time.time()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            elapsed = time.time() - started
            if proc.returncode != 0 or not tmp_iso.exists() or tmp_iso.stat().st_size == 0:
                err_tail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()[-400:]
                if tmp_iso.exists():
                    try:
                        tmp_iso.unlink()
                    except OSError:
                        pass
                logger.error(f"【BdmvToIso】{name} 打包失败: {err_tail}")
                self._last_error = f"{name}: {err_tail}"
                self._append_history({
                    "name": name,
                    "source": str(bdmv_root),
                    "target": str(target_iso),
                    "size": total_size,
                    "size_text": _human_size(total_size),
                    "filled_dirs": len(filled_dirs),
                    "elapsed": round(elapsed, 1),
                    "elapsed_text": _human_duration(elapsed),
                    "status": "failed",
                    "message": err_tail,
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })
                if self._notify:
                    self.post_message(
                        mtype=NotificationType.Manual,
                        title="❌ BDMV 转 ISO 失败",
                        text=f"片名：{name}\n错误：{err_tail}",
                    )
                return

            # 3. 原子重命名为最终 ISO
            os.replace(str(tmp_iso), str(target_iso))
            iso_size = target_iso.stat().st_size

            # 记录完成账本
            done_map[signature] = {
                "target": str(target_iso),
                "size": iso_size,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._save_done_map(done_map)

            msg = f"成功打包（补齐 {len(filled_dirs)} 个目录）" if filled_dirs else "成功打包（目录已完整）"
            if not self._keep_source:
                try:
                    shutil.rmtree(str(bdmv_root))
                    msg += "，已清理源目录"
                except Exception as err:
                    msg += f"，清理源目录失败: {err}"

            self._append_history({
                "name": name,
                "source": str(bdmv_root),
                "target": str(target_iso),
                "size": iso_size,
                "size_text": _human_size(iso_size),
                "filled_dirs": len(filled_dirs),
                "elapsed": round(elapsed, 1),
                "elapsed_text": _human_duration(elapsed),
                "status": "success",
                "message": msg,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })
            logger.info(
                f"【BdmvToIso】完成: {target_iso} ({_human_size(iso_size)})，耗时 {_human_duration(elapsed)}"
            )
            if self._notify:
                self.post_message(
                    mtype=NotificationType.Manual,
                    title="✅ BDMV 转 ISO 完成",
                    text=(
                        f"片名：{name}\n"
                        f"大小：{_human_size(iso_size)}\n"
                        f"补齐目录：{len(filled_dirs)} 个\n"
                        f"耗时：{_human_duration(elapsed)}\n"
                        f"输出：{target_iso}"
                    ),
                )
        except Exception as err:
            if tmp_iso.exists():
                try:
                    tmp_iso.unlink()
                except OSError:
                    pass
            elapsed = time.time() - started
            logger.error(f"【BdmvToIso】{name} 打包异常: {err}", exc_info=True)
            self._last_error = f"{name}: {err}"
            self._append_history({
                "name": name,
                "source": str(bdmv_root),
                "target": str(target_iso),
                "size": total_size,
                "size_text": _human_size(total_size),
                "filled_dirs": len(filled_dirs),
                "elapsed": round(elapsed, 1),
                "elapsed_text": _human_duration(elapsed),
                "status": "failed",
                "message": str(err),
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })

    # -------------------- 持久化账本 --------------------

    def _load_done_map(self) -> Dict[str, Any]:
        data = self.get_data("done_map")
        return data if isinstance(data, dict) else {}

    def _save_done_map(self, data: Dict[str, Any]):
        self.save_data("done_map", data)

    def _load_history(self) -> List[Dict[str, Any]]:
        data = self.get_data("history")
        return data if isinstance(data, list) else []

    def _append_history(self, record: Dict[str, Any]):
        history = self._load_history()
        history.insert(0, record)
        self.save_data("history", history[:_MAX_HISTORY_RECORDS])

    @staticmethod
    def _calc_stats(history: List[Dict[str, Any]]) -> Dict[str, Any]:
        success_count = sum(1 for r in history if r.get("status") == "success")
        failed_count = sum(1 for r in history if r.get("status") == "failed")
        total_bytes = sum(int(r.get("size") or 0) for r in history if r.get("status") == "success")
        return {
            "success_count": success_count,
            "failed_count": failed_count,
            "total_size_text": _human_size(total_bytes),
        }

    # -------------------- 配置表单 (Vuetify) --------------------

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        tool_name, tool_path = self._resolve_iso_tool()
        if tool_name and tool_path:
            tool_alert = {
                "component": "VAlert",
                "props": {
                    "type": "success",
                    "variant": "tonal",
                    "density": "compact",
                    "text": f"已检测到打包工具：{tool_name} ({tool_path})",
                },
            }
        else:
            tool_alert = {
                "component": "VAlert",
                "props": {
                    "type": "warning",
                    "variant": "tonal",
                    "density": "compact",
                    "text": (
                        "未检测到 mkisofs / genisoimage / xorriso！"
                        "请在 MoviePilot 容器内执行：apt-get update && apt-get install -y genisoimage"
                    ),
                },
            }

        form = [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [tool_alert],
                            }
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "enabled", "label": "启用插件"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "listen_event", "label": "监听下载/入库事件"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "autofill_dirs", "label": "自动补齐 BDMV 目录"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "onlyonce", "label": "立即扫描转换一次"},
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "watch_dirs",
                                            "label": "监控下载目录（每行一个路径）",
                                            "placeholder": "/downloads/bluray\n/downloads/movies",
                                            "rows": 3,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "output_dir",
                                            "label": "ISO 输出目录",
                                            "placeholder": "/media/iso",
                                        },
                                    },
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "cron",
                                            "label": "定时扫描 Cron",
                                            "placeholder": "*/10 * * * *",
                                        },
                                    },
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "stable_seconds",
                                            "label": "文件稳定等待（秒）",
                                            "type": "number",
                                            "placeholder": "120",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "keep_source", "label": "保留源目录（保种必开）"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "overwrite", "label": "覆盖已有 ISO"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "notify", "label": "完成/失败通知"},
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "custom_tool_path",
                                            "label": "自定义 mkisofs/genisoimage/xorriso 路径（可选，留空自动检测）",
                                            "placeholder": "/usr/bin/genisoimage",
                                        },
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "text": (
                                                "工作流：检测到含 BDMV/index.bdmv + BDMV/STREAM 的原盘目录且超过稳定等待时间后，"
                                                "自动补齐缺失的标准空目录，使用 UDF 打包为 .iso 写入输出目录（先写 .tmp 再原子改名），"
                                                "默认保留源目录完全不影响 PT 做种。"
                                            ),
                                        },
                                    }
                                ],
                            }
                        ],
                    },
                ],
            }
        ]
        return form, self._build_config_dict()

    # -------------------- 数据详情页 (Vuetify) --------------------

    def get_page(self) -> List[dict]:
        tool_name, tool_path = self._resolve_iso_tool()
        history = self._load_history()
        stats = self._calc_stats(history)

        status_text = (
            f"运行中：{self._current_item}"
            if self._running
            else ("空闲（等待下次扫描或事件）" if self._enabled else "未启用")
        )
        rows = []
        for rec in history[:30]:
            ok = rec.get("status") == "success"
            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(rec.get("time") or "-")},
                        {"component": "td", "text": str(rec.get("name") or "-")},
                        {"component": "td", "text": str(rec.get("size_text") or "-")},
                        {"component": "td", "text": f"{rec.get('filled_dirs', 0)} 个"},
                        {"component": "td", "text": str(rec.get("elapsed_text") or "-")},
                        {
                            "component": "td",
                            "content": [
                                {
                                    "component": "VChip",
                                    "props": {
                                        "size": "x-small",
                                        "color": "success" if ok else "error",
                                        "variant": "tonal",
                                    },
                                    "text": "成功" if ok else "失败",
                                }
                            ],
                        },
                        {"component": "td", "text": str(rec.get("message") or "-")},
                    ],
                }
            )

        if not rows:
            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 7, "class": "text-center text-medium-emphasis py-6"},
                            "text": "暂无 BDMV 转 ISO 记录",
                        }
                    ],
                }
            )

        return [
            {
                "component": "div",
                "props": {"class": "pa-2"},
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "当前状态"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": status_text},
                                        ],
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "打包工具"},
                                            {
                                                "component": "div",
                                                "props": {"class": "text-subtitle-1 font-weight-bold mt-1"},
                                                "text": f"{tool_name} ({tool_path})" if tool_name else "未安装",
                                            },
                                        ],
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "color": "success", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "累计成功 / 失败"},
                                            {
                                                "component": "div",
                                                "props": {"class": "text-subtitle-1 font-weight-bold mt-1"},
                                                "text": f"{stats['success_count']} / {stats['failed_count']}",
                                            },
                                        ],
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "color": "info", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "累计输出体积"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": stats["total_size_text"]},
                                        ],
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VCard",
                        "props": {"variant": "outlined", "class": "mt-4"},
                        "content": [
                            {
                                "component": "VCardTitle",
                                "props": {"class": "text-subtitle-1"},
                                "text": "最近转换记录",
                            },
                            {
                                "component": "VTable",
                                "props": {"density": "compact"},
                                "content": [
                                    {
                                        "component": "thead",
                                        "content": [
                                            {
                                                "component": "tr",
                                                "content": [
                                                    {"component": "th", "text": "时间"},
                                                    {"component": "th", "text": "原盘名称"},
                                                    {"component": "th", "text": "大小"},
                                                    {"component": "th", "text": "补齐目录"},
                                                    {"component": "th", "text": "耗时"},
                                                    {"component": "th", "text": "状态"},
                                                    {"component": "th", "text": "说明"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": rows},
                                ],
                            },
                        ],
                    },
                ],
            }
        ]
