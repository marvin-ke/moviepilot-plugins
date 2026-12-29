from datetime import datetime
from pathlib import Path
import shutil
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.cron import CronTrigger

from app.schemas.types import MessageType as NotificationType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase


_VIDEO_EXTS = {
    ".mkv", ".mp4", ".ts", ".m2ts", ".iso", ".avi", ".mov",
    ".wmv", ".flv", ".rmvb", ".webm", ".m4v", ".mpg", ".mpeg",
}

_MAX_RECORDS = 150


def _human_size(num_bytes: int) -> str:
    size = float(max(0, int(num_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.2f} TB"


def _norm_path(path: str) -> str:
    text = str(path or "").strip().replace("\\", "/")
    if not text:
        return "/"
    if not text.startswith("/"):
        text = "/" + text
    while "//" in text:
        text = text.replace("//", "/")
    return text.rstrip("/") or "/"


class UnrecognizedMover(_PluginBase):
    """
    未识别媒体分拣助手：
    - 只调用 MoviePilot 原生元数据识别链路（MetaInfoPath + MediaChain.recognize_by_meta），
      不改名、不写 NFO、不下载海报
    - 识别成功的留在源目录不动
    - 识别失败的（默认仅预览报告）可一键挪到指定的未识别文件夹，支持保留相对子目录结构
    - 支持本地目录与 P115DiskPro / P115DiskPro2 存储
    - 全程后台守护线程执行，绝不占用 MP 生命周期准入锁
    """

    plugin_name = "未识别媒体分拣助手"
    plugin_desc = (
        "对指定目录（支持本地 / 115网盘Pro / 115网盘Pro2）仅做元数据识别："
        "识别成功的留在源目录不动，未识别的自动挪入指定文件夹。"
    )
    plugin_icon = (
        "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/"
        "main/icons/UnrecognizedMover.png"
    )
    plugin_version = "3.0.1"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "unrecognizedmover_"
    plugin_order = 34
    auth_level = 2

    def __init__(self):
        super().__init__()
        self._enabled: bool = False
        self._onlyonce: bool = False
        self._cron: str = ""
        self._storage: str = "local"  # local | P115DiskPro | P115DiskPro2
        self._scan_dirs: str = ""
        self._exclude_dirs: str = ""
        self._target_dir: str = ""
        self._preserve_structure: bool = True
        self._action_mode: str = "dry_run"  # dry_run | move
        self._min_size_mb: int = 50
        self._only_video: bool = True
        self._notify: bool = True

        self._lock = threading.Lock()
        self._running: bool = False
        self._progress_text: str = ""
        self._last_scan_at: str = ""
        self._last_error: str = ""

    def init_plugin(self, config: dict = None):
        self.stop_service()
        if config:
            self._enabled = bool(config.get("enabled", False))
            self._onlyonce = bool(config.get("onlyonce", False))
            self._cron = str(config.get("cron") or "").strip()
            st = str(config.get("storage") or "local").strip()
            self._storage = st if st in ("local", "P115DiskPro", "P115DiskPro2") else "local"
            self._scan_dirs = str(config.get("scan_dirs") or "").strip()
            self._exclude_dirs = str(config.get("exclude_dirs") or "").strip()
            self._target_dir = str(config.get("target_dir") or "").strip()
            self._preserve_structure = bool(config.get("preserve_structure", True))
            am = str(config.get("action_mode") or "dry_run").strip()
            self._action_mode = am if am in ("dry_run", "move") else "dry_run"
            self._min_size_mb = self._clamp_int(config.get("min_size_mb"), 50, 0, 102400)
            self._only_video = bool(config.get("only_video", True))
            self._notify = bool(config.get("notify", True))

        if self._onlyonce:
            self._onlyonce = False
            self.update_config(self._build_config_dict())
            self._kick_scan(reason="manual_onlyonce")

    def _build_config_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "onlyonce": self._onlyonce,
            "cron": self._cron,
            "storage": self._storage,
            "scan_dirs": self._scan_dirs,
            "exclude_dirs": self._exclude_dirs,
            "target_dir": self._target_dir,
            "preserve_structure": self._preserve_structure,
            "action_mode": self._action_mode,
            "min_size_mb": self._min_size_mb,
            "only_video": self._only_video,
            "notify": self._notify,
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
                "summary": "获取识别分拣状态与最近报告",
            },
            {
                "path": "/scan",
                "endpoint": self.api_scan,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即触发一次识别与未识别分拣",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled or not self._cron:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.warning(f"【UnrecognizedMover】Cron 表达式无效 ({self._cron}): {err}")
            return []
        return [
            {
                "id": "UnrecognizedMover.Scan",
                "name": f"{self.plugin_name}定时识别",
                "trigger": trigger,
                # 统一走后台守护线程，绝不占用 MP 生命周期准入锁
                "func": self._kick_scan,
                "kwargs": {"reason": "cron"},
            }
        ]

    def stop_service(self):
        pass

    # -------------------- API --------------------

    def api_status(self) -> Dict[str, Any]:
        return {
            "success": True,
            "enabled": self._enabled,
            "running": self._running,
            "progress_text": self._progress_text,
            "last_scan_at": self._last_scan_at,
            "last_error": self._last_error,
            "report": self.get_data("last_report") or {},
        }

    def api_scan(self) -> Dict[str, Any]:
        ok = self._kick_scan(reason="api_manual")
        return {
            "success": ok,
            "message": "已在后台启动元数据识别与分拣任务" if ok else "已有任务正在运行中",
        }

    # -------------------- 后台线程 --------------------

    def _kick_scan(self, reason: str = "manual") -> bool:
        with self._lock:
            if self._running:
                logger.info(f"【UnrecognizedMover】已有任务在运行，跳过本次触发 ({reason})")
                return False
            self._running = True
            self._progress_text = "正在初始化识别..."
            self._last_error = ""
        t = threading.Thread(
            target=self._run_worker,
            args=(reason,),
            daemon=True,
            name="UnrecognizedMoverWorker",
        )
        t.start()
        return True

    def _parse_dir_list(self, text: str) -> List[str]:
        dirs: List[str] = []
        for line in (text or "").replace(";", "\n").splitlines():
            p = line.strip()
            if p:
                dirs.append(_norm_path(p))
        return dirs

    def _is_excluded(self, path: str, excludes: List[str], target_norm: str) -> bool:
        np = _norm_path(path)
        if target_norm and (np == target_norm or np.startswith(target_norm + "/")):
            return True
        for ex in excludes:
            if np == ex or np.startswith(ex + "/"):
                return True
        return False

    def _recognize_file(self, media_chain: Any, meta_cls: Any, file_path: str) -> Tuple[bool, str]:
        """仅做识别，不刮削、不改名、不写盘。返回 (recognized, media_label)。"""
        try:
            meta = meta_cls(Path(file_path))
            mediainfo = media_chain.recognize_by_meta(meta)
            if not mediainfo:
                return False, ""
            tmdb_id = getattr(mediainfo, "tmdb_id", None)
            douban_id = getattr(mediainfo, "douban_id", None)
            imdb_id = getattr(mediainfo, "imdb_id", None)
            if tmdb_id or douban_id or imdb_id:
                title = getattr(mediainfo, "title", "") or getattr(mediainfo, "cn_name", "") or ""
                year = getattr(mediainfo, "year", "") or ""
                id_tag = f"TMDB:{tmdb_id}" if tmdb_id else (f"DB:{douban_id}" if douban_id else f"IMDb:{imdb_id}")
                return True, f"{title} ({year}) [{id_tag}]".strip()
            return False, ""
        except Exception as err:
            logger.debug(f"【UnrecognizedMover】识别异常 {file_path}: {err}")
            return False, f"异常: {err}"

    def _compute_dest_path(self, scan_root: str, file_path: str, target_dir: str) -> str:
        root_n = _norm_path(scan_root)
        file_n = _norm_path(file_path)
        target_n = _norm_path(target_dir)
        if self._preserve_structure and file_n.startswith(root_n + "/"):
            rel = file_n[len(root_n) + 1 :]
            return _norm_path(f"{target_n}/{rel}")
        return _norm_path(f"{target_n}/{Path(file_n).name}")

    def _move_local(self, src: str, dest: str) -> Tuple[bool, str]:
        try:
            src_p = Path(src)
            dest_p = Path(dest)
            if dest_p.exists():
                return False, f"目标已存在: {dest_p}"
            dest_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src_p), str(dest_p))
            return True, f"已移动到 {dest_p}"
        except Exception as err:
            return False, f"移动失败: {err}"

    def _move_cloud(self, storage_chain: Any, schemas_mod: Any, fileitem: Any, dest: str) -> Tuple[bool, str]:
        try:
            dest_p = Path(dest)
            ok = storage_chain.move_file(
                fileitem,
                dest_p.parent,
                dest_p.name,
            )
            if ok:
                return True, f"已移动到 {dest}"
            # 回退尝试 rename/move 签名差异
            src_dir = storage_chain.get_file_item(self._storage, dest_p.parent)
            if not src_dir:
                storage_chain.get_folder(
                    schemas_mod.FileItem(storage=self._storage, path=str(dest_p.parent), type="dir")
                )
            return False, "StorageChain 移动返回 False（请检查目标目录是否存在及存储插件权限）"
        except Exception as err:
            return False, f"网盘移动失败: {err}"

    def _collect_local_files(self, scan_dirs: List[str], excludes: List[str], target_norm: str) -> List[Tuple[str, str, int, Any]]:
        min_bytes = int(self._min_size_mb) * 1024 * 1024
        collected: List[Tuple[str, str, int, Any]] = []
        for root_dir in scan_dirs:
            base = Path(root_dir)
            if not base.exists() or not base.is_dir():
                logger.warning(f"【UnrecognizedMover】目录不存在: {base}")
                continue
            for fp in base.rglob("*"):
                if not fp.is_file():
                    continue
                fp_str = str(fp)
                if self._is_excluded(fp_str, excludes, target_norm):
                    continue
                if self._only_video and fp.suffix.lower() not in _VIDEO_EXTS:
                    continue
                try:
                    size = fp.stat().st_size
                except OSError:
                    continue
                if size < min_bytes:
                    continue
                collected.append((root_dir, fp_str, size, None))
        return collected

    def _collect_cloud_files(
        self,
        storage_chain: Any,
        schemas_mod: Any,
        scan_dirs: List[str],
        excludes: List[str],
        target_norm: str,
    ) -> List[Tuple[str, str, int, Any]]:
        min_bytes = int(self._min_size_mb) * 1024 * 1024
        collected: List[Tuple[str, str, int, Any]] = []
        for root_dir in scan_dirs:
            if self._is_excluded(root_dir, excludes, target_norm):
                continue
            self._progress_text = f"正在列出 {self._storage} 目录: {root_dir}"
            try:
                items = storage_chain.list_files(
                    schemas_mod.FileItem(storage=self._storage, path=root_dir, type="dir"),
                    recursion=True,
                ) or []
            except Exception as err:
                logger.error(f"【UnrecognizedMover】列出 {root_dir} 失败: {err}")
                self._last_error = f"{root_dir}: {err}"
                continue
            for it in items:
                if getattr(it, "type", "") != "file":
                    continue
                fpath = str(getattr(it, "path", "") or "")
                if not fpath or self._is_excluded(fpath, excludes, target_norm):
                    continue
                if self._only_video and Path(fpath).suffix.lower() not in _VIDEO_EXTS:
                    continue
                size = int(getattr(it, "size", 0) or 0)
                if size < min_bytes:
                    continue
                collected.append((root_dir, fpath, size, it))
        return collected

    def _run_worker(self, reason: str):
        started = time.time()
        try:
            self._last_scan_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            scan_dirs = self._parse_dir_list(self._scan_dirs)
            excludes = self._parse_dir_list(self._exclude_dirs)
            target_norm = _norm_path(self._target_dir) if self._target_dir else ""

            if not scan_dirs:
                self._last_error = "未配置扫描目录"
                logger.warning("【UnrecognizedMover】未配置扫描目录，跳过")
                return
            if self._action_mode == "move" and not target_norm:
                self._last_error = "移动模式必须配置「未识别目标目录」"
                logger.warning(f"【UnrecognizedMover】{self._last_error}")
                return

            from app.chain.media import MediaChain
            from app.core.metainfo import MetaInfoPath

            media_chain = MediaChain()
            storage_chain = None
            schemas_mod = None

            if self._storage == "local":
                files = self._collect_local_files(scan_dirs, excludes, target_norm)
            else:
                from app.chain.storage import StorageChain
                from app import schemas as schemas_mod
                storage_chain = StorageChain()
                files = self._collect_cloud_files(storage_chain, schemas_mod, scan_dirs, excludes, target_norm)

            total = len(files)
            recognized_count = 0
            unrecognized_count = 0
            moved_count = 0
            move_failed_count = 0
            records: List[Dict[str, Any]] = []

            for idx, (scan_root, fpath, size, fileitem) in enumerate(files, start=1):
                fname = Path(fpath).name
                self._progress_text = f"[{idx}/{total}] 识别: {fname}"
                ok, label = self._recognize_file(media_chain, MetaInfoPath, fpath)
                if ok:
                    recognized_count += 1
                    logger.debug(f"【UnrecognizedMover】已识别保留: {fname} -> {label}")
                    continue

                unrecognized_count += 1
                dest = self._compute_dest_path(scan_root, fpath, target_norm) if target_norm else "-"
                action_status = "preview"
                note = "未识别（仅预览，未移动）"

                if self._action_mode == "move" and target_norm:
                    if self._storage == "local":
                        moved, msg = self._move_local(fpath, dest)
                    else:
                        moved, msg = self._move_cloud(storage_chain, schemas_mod, fileitem, dest)
                        # 网盘移动节流，避免大量未识别文件连续请求触发 115 风控
                        time.sleep(1.5)
                    if moved:
                        moved_count += 1
                        action_status = "moved"
                    else:
                        move_failed_count += 1
                        action_status = "failed"
                    note = msg
                elif self._storage != "local":
                    # 轻微节流，保护 TMDB / 豆瓣识别频率
                    time.sleep(0.15)

                records.append({
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "name": fname,
                    "source": fpath,
                    "dest": dest,
                    "size_text": _human_size(size),
                    "status": action_status,
                    "note": note,
                })

            elapsed = round(time.time() - started, 1)
            report = {
                "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "storage": self._storage,
                "action_mode": self._action_mode,
                "elapsed_sec": elapsed,
                "total": total,
                "recognized": recognized_count,
                "unrecognized": unrecognized_count,
                "moved": moved_count,
                "move_failed": move_failed_count,
                "records": records[:_MAX_RECORDS],
            }
            self.save_data("last_report", report)

            logger.info(
                f"【UnrecognizedMover】({reason}) 完成: 总计={total}, "
                f"已识别保留={recognized_count}, 未识别={unrecognized_count}, "
                f"已挪出={moved_count}, 失败={move_failed_count}, 耗时={elapsed}s"
            )

            if self._notify:
                self.post_message(
                    mtype=NotificationType.Manual,
                    title="📂 未识别媒体分拣完成",
                    text=(
                        f"存储：{self._storage}｜模式：{'仅预览' if self._action_mode == 'dry_run' else '挪出未识别'}\n"
                        f"扫描文件：{total} 个\n"
                        f"已识别（留在源目录）：{recognized_count} 个\n"
                        f"未识别：{unrecognized_count} 个\n"
                        f"已挪出 / 失败：{moved_count} / {move_failed_count}"
                    ),
                )
        except Exception as err:
            self._last_error = str(err)
            logger.error(f"【UnrecognizedMover】执行异常: {err}", exc_info=True)
        finally:
            with self._lock:
                self._running = False
                self._progress_text = ""

    # -------------------- 配置表单 (Vuetify) --------------------

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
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
                                "content": [
                                    {
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "text": (
                                                "只调用 MoviePilot 原生元数据识别（不改名、不写 NFO、不下载海报）："
                                                "能识别出 TMDB / 豆瓣 / IMDb ID 的文件留在源目录原封不动；"
                                                "识别不出的按策略仅预览或挪到指定「未识别目标目录」。"
                                            ),
                                        },
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enabled", "label": "启用插件"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "onlyonce", "label": "立即识别一次"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "preserve_structure", "label": "保留相对子目录"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "notify", "label": "完成后通知"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "storage",
                                            "label": "存储位置",
                                            "items": [
                                                {"title": "本地存储 (local)", "value": "local"},
                                                {"title": "115网盘Pro (P115DiskPro)", "value": "P115DiskPro"},
                                                {"title": "115网盘Pro2 (P115DiskPro2)", "value": "P115DiskPro2"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "action_mode",
                                            "label": "未识别处理方式",
                                            "items": [
                                                {"title": "仅预览报告（不动文件）", "value": "dry_run"},
                                                {"title": "自动挪到目标目录", "value": "move"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "target_dir",
                                            "label": "未识别目标目录",
                                            "placeholder": "/待人工整理",
                                        },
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
                                            "model": "scan_dirs",
                                            "label": "扫描源目录（每行一个路径）",
                                            "placeholder": "/media/movies\n/media/tv",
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
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "exclude_dirs",
                                            "label": "排除目录（每行一个路径）",
                                            "placeholder": "/待人工整理",
                                            "rows": 3,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 6, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "min_size_mb", "label": "最小体积 (MB)", "type": "number"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "cron", "label": "定时扫描 Cron（可选）", "placeholder": "0 3 * * *"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "only_video", "label": "仅识别视频文件"}}]},
                        ],
                    },
                ],
            }
        ]
        return form, self._build_config_dict()

    # -------------------- 数据详情页 (Vuetify) --------------------

    def get_page(self) -> List[dict]:
        report = self.get_data("last_report") or {}
        records = report.get("records") or []
        status_text = (
            f"运行中：{self._progress_text or '识别中...'}"
            if self._running
            else (f"上次扫描：{report.get('scan_time')}" if report.get("scan_time") else "尚未运行")
        )

        rows = []
        for rec in records[:60]:
            st = rec.get("status")
            chip_color = "success" if st == "moved" else ("error" if st == "failed" else "warning")
            chip_text = "已挪出" if st == "moved" else ("失败" if st == "failed" else "预览")
            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(rec.get("name") or "-")},
                        {"component": "td", "text": str(rec.get("size_text") or "-")},
                        {"component": "td", "text": str(rec.get("source") or "-")},
                        {"component": "td", "text": str(rec.get("dest") or "-")},
                        {
                            "component": "td",
                            "content": [
                                {
                                    "component": "VChip",
                                    "props": {"size": "x-small", "color": chip_color, "variant": "tonal"},
                                    "text": chip_text,
                                }
                            ],
                        },
                        {"component": "td", "text": str(rec.get("note") or "-")},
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
                            "props": {"colspan": 6, "class": "text-center text-medium-emphasis py-6"},
                            "text": "暂无未识别文件记录",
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "状态 / 总数"},
                                            {"component": "div", "props": {"class": "text-subtitle-2 font-weight-bold mt-1"}, "text": f"{status_text}（{report.get('total', 0)} 个）"},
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "已识别（留在源目录）"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": str(report.get("recognized", 0))},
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
                                        "props": {"variant": "tonal", "color": "warning", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "未识别"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": str(report.get("unrecognized", 0))},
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "已挪出 / 失败"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": f"{report.get('moved', 0)} / {report.get('move_failed', 0)}"},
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
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "未识别文件明细（前 60 条）"},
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
                                                    {"component": "th", "text": "文件名"},
                                                    {"component": "th", "text": "大小"},
                                                    {"component": "th", "text": "源路径"},
                                                    {"component": "th", "text": "目标路径"},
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
