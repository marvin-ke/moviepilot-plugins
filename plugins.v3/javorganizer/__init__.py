"""MoviePilot v3 plugin: JavOrganizer (成人电影刮削整理)."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple

import requests
from apscheduler.triggers.interval import IntervalTrigger

from app.chain.storage import StorageChain
from app.core.config import settings
from app.core.event import Event, eventmanager
from app.db.site_oper import SiteOper
from app.helper.downloader import DownloaderHelper
from app.helper.mediaserver import MediaServerHelper
from app.log import logger
from app.plugins import _PluginBase
from app.schemas import FileItem, RefreshMediaItem
from app.schemas.types import ChainEventType, EventType, MediaType

from .artwork import (
    WATERMARK_FONTS,
    WATERMARK_STYLES,
    _resolve_proxy,
    download_image,
    generate_artwork_files,
    list_custom_font_files,
    render_style_preview_bytes,
)
from .cloud115 import Cloud115Watcher
from .models import ActorInfo, JavMetadata, ParsedFile, SubtitleResult
from .mteam import MTeamClient, MTeamStore, detect_mteam_features, is_torrent_free
from .nfo import write_nfo
from .parser import is_video_file, parse_file
from .router import DEFAULT_ROUTING_RULES, DEFAULT_TARGET_ROOT, build_target_paths, resolve_target_dir
from .scrapers import ScraperEngine
from .subtitles import SubtitleFinder
from .translator import DEFAULT_GEMINI_MODEL, Translator

_POST_LOCK = threading.Lock()
_U115_LOCK = threading.RLock()
_U115_DIR_CACHE: Tuple[float, List[str]] = (0.0, [])


class JavOrganizer(_PluginBase):
    plugin_name = "JavOrganizer"
    plugin_desc = "qB 与 115 转存双入口自动化：番号识别、多源刮削、Gemini 中文翻译、封面裁切水印、4级字幕同步、115 分流上传、OneSTRM 与 Emby 联动。"
    plugin_icon = "mdi-movie-open-star"
    plugin_version = "1.0.8"
    plugin_author = "wei9527633"
    author_url = "https://github.com/wei9527633"
    plugin_config_prefix = "javorganizer_"
    plugin_order = 15
    auth_level = 1

    def __init__(self):
        super().__init__()
        self._enabled = False
        self._config: Dict[str, Any] = {}
        self._data_dir = Path("/config/plugins/JavOrganizer")
        self._history_db = self._data_dir / "history.db"
        self._scraper: Optional[ScraperEngine] = None
        self._translator: Optional[Translator] = None
        self._sub_finder: Optional[SubtitleFinder] = None
        self._watcher: Optional[Cloud115Watcher] = None
        self._mteam_store: Optional[MTeamStore] = None
        self._scan_lock = threading.Lock()
        self._mteam_lock = threading.Lock()
        self._cleanup_lock = threading.Lock()
        self._rescue_lock = threading.Lock()
        self._rescue_exec_lock = threading.Lock()
        self._manual_rescrape_lock = threading.Lock()
        self._batch_retranslate_lock = threading.Lock()
        self._batch_retranslate_status: Dict[str, Any] = {"running": False}
        self._rescue_inflight: set[str] = set()
        self._last_115_full_scan: float = 0.0

    def init_plugin(self, config: dict = None):
        self.stop_service()
        # Ensure local/Docker-bridge addresses (e.g. OneSTRM 172.17.0.1) never route through HTTP_PROXY
        os.environ.pop("HTTP_PROXY", None)
        for np_key in ("no_proxy", "NO_PROXY"):
            cur_np = os.environ.get(np_key, "")
            if "172.17.0.1" not in cur_np:
                os.environ[np_key] = f"{cur_np},172.17.0.1".lstrip(",")

        self._data_dir.mkdir(parents=True, exist_ok=True)
        (self._data_dir / "fonts").mkdir(parents=True, exist_ok=True)
        self._init_history_db()
        self._mteam_store = MTeamStore(self._data_dir / "mteam.db")

        cfg = dict(config or {})
        self._config = cfg
        self._enabled = bool(cfg.get("enabled", False))

        use_mp_proxy = bool(cfg.get("use_mp_proxy", True))
        proxy = str(cfg.get("proxy", "") or "").strip()
        sources_raw = cfg.get("sources") or ["r18dev", "dmm", "javbus", "javdb", "avbase", "mgstage", "fc2"]
        if isinstance(sources_raw, str):
            sources_raw = [s.strip() for s in sources_raw.split(",") if s.strip()]

        self._scraper = ScraperEngine(
            cache_dir=self._data_dir,
            proxy=proxy or None,
            use_mp_proxy=use_mp_proxy,
            javdb_cookie=str(cfg.get("javdb_cookie", "") or "").strip(),
            enabled_sources=list(sources_raw),
        )
        self._translator = Translator(
            provider=str(cfg.get("ai_provider", "gemini") or "gemini"),
            api_key=str(cfg.get("ai_api_key", "") or ""),
            model=str(cfg.get("ai_model", DEFAULT_GEMINI_MODEL) or DEFAULT_GEMINI_MODEL),
            base_url=str(cfg.get("ai_base_url", "") or ""),
            proxy=proxy or None,
            use_mp_proxy=use_mp_proxy,
            plot_translate_mode=str(cfg.get("plot_translate_mode", "follow_ai") or "follow_ai"),
        )
        self._sub_finder = SubtitleFinder(
            local_sub_dir=str(cfg.get("local_sub_dir", "") or "").strip(),
            enable_thunder=bool(cfg.get("sub_thunder", True)),
            enable_subtitlecat=bool(cfg.get("sub_subtitlecat", True)),
            translate_foreign_sub=bool(cfg.get("sub_translate_foreign", False)),
            translator=self._translator,
            proxy=proxy or None,
            use_mp_proxy=use_mp_proxy,
        )
        self._watcher = Cloud115Watcher(self._data_dir / "cloud115.db")

        if self._enabled:
            logger.info(
                f"JavOrganizer 已启用 | 默认115目录={self._default_target_root()} | "
                f"AI={self._translator.provider}:{self._translator.model}"
            )
            if bool(cfg.get("mteam_run_once", False)):
                cfg["mteam_run_once"] = False
                self._config = cfg
                self.update_config(cfg)
                threading.Thread(target=self.run_mteam_batch, daemon=True).start()
            if bool(cfg.get("manual_rescrape_run_once", False)):
                manual_dirs = str(cfg.get("manual_rescrape_dir", "") or "").strip()
                manual_num = str(cfg.get("manual_rescrape_number", "") or "").strip()
                refresh_art = bool(cfg.get("manual_rescrape_refresh_artwork", True))
                sync_emby = bool(cfg.get("manual_rescrape_sync_emby", True))
                cfg["manual_rescrape_run_once"] = False
                self._config = cfg
                self.update_config(cfg)
                if manual_dirs:
                    threading.Thread(
                        target=self.run_manual_rescrape_dirs,
                        args=(manual_dirs,),
                        kwargs={
                            "override_number": manual_num,
                            "refresh_artwork": refresh_art,
                            "sync_emby": sync_emby,
                            "force_scrape": True,
                        },
                        daemon=True,
                    ).start()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/test_scrape",
                "endpoint": self.api_test_scrape,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "测试番号刮削与翻译",
                "description": "输入番号测试多源刮削、翻译与分流路径",
            },
            {
                "path": "/scan_115",
                "endpoint": self.api_scan_115,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "立即扫描 115 转存目录",
                "description": "扫描自定义 115 转存目录中的新增成人影片",
            },
            {
                "path": "/list_115_dirs",
                "endpoint": self.api_list_115_dirs,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "列出 115 子目录",
                "description": "读取 u115 指定路径下的子目录",
            },
            {
                "path": "/history",
                "endpoint": self.api_history,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取整理历史",
                "description": "返回最近的成人电影刮削整理历史",
            },
            {
                "path": "/move_115",
                "endpoint": self.api_move_115,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "云端迁移 115 目录文件",
                "description": "将 115 指定目录下的文件迁移到目标目录并清理空目录",
            },
            {
                "path": "/retranslate",
                "endpoint": self.api_retranslate,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "用当前 AI 重新翻译并更新 NFO",
                "description": "强制用当前配置的翻译引擎重译指定番号并更新 115 与本地 NFO",
            },
            {
                "path": "/watermark_preview",
                "endpoint": self.api_watermark_preview,
                "methods": ["GET"],
                "allow_anonymous": True,
                "summary": "获取角标水印风格预览图",
                "description": "实时渲染指定角标风格、位置和字体的 JPEG 预览图",
            },
            {
                "path": "/mteam_preview",
                "endpoint": self.api_mteam_preview,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "预览馒头待下载 LTX 列表",
                "description": "按当前筛选条件试搜馒头站点（不推种）",
            },
            {
                "path": "/mteam_run",
                "endpoint": self.api_mteam_run,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "立即拉取一批馒头 LTX 到 qB",
                "description": "检索馒头免费 LTX 种子并推送到 qB /pt/小姐姐/ 目录",
            },
            {
                "path": "/qb_cleanup",
                "endpoint": self.api_qb_cleanup,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "查看或执行 qB 自动删种队列",
                "description": "查看待清理列表，传 run=true 时立即清理到期已完成任务",
            },
            {
                "path": "/sync_emby_actors",
                "endpoint": self.api_sync_emby_actors,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "同步演员头像到 Emby",
                "description": "使用代理下载高清女优头像并直接推送到 Emby 人物库",
            },
            {
                "path": "/trigger_onestrm",
                "endpoint": self.api_trigger_onestrm,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "补发 OneSTRM 通知生成 STRM",
                "description": "扫描本地镜像目录中缺少 .strm 的影片文件夹并向 OneSTRM 补发入库通知",
            },
            {
                "path": "/rescue_local",
                "endpoint": self.api_rescue_local,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "补救整理本地下载目录中未入库的影片",
                "description": "自动接管被 TMDB 误判或整理失败而滞留在本地 /pt/小姐姐/ 的影片",
            },
            {
                "path": "/notify_strm",
                "endpoint": self.api_notify_strm,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "按指定 115 路径补发 STRM 通知",
                "description": "解析指定 115 视频文件或目录的 fileid 并向 OneSTRM 补发完整 TransferComplete Webhook",
            },
            {
                "path": "/manual_rescrape",
                "endpoint": self.api_manual_rescrape,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "手动指定 115 目录重新识别与刮削",
                "description": "根据手动输入的 115 影片目录（或父目录）重新识别/指定番号、强制刮削翻译、生成封面与 NFO 上传到 115 并同步刷新 Emby",
            },
            {
                "path": "/batch_retranslate",
                "endpoint": self.api_batch_retranslate,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "批量用当前 AI 重译历史入库影片并同步 NFO 与 Emby",
                "description": "使用当前配置的 AI（如 Gemini）批量重译指定时间后的入库影片（带 115 锁、断点续跑，并可选重刮缺失简介），更新 NFO 与 Emby",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        services: List[Dict[str, Any]] = []
        if not self._enabled:
            return services
        if bool(self._config.get("cloud115_enabled", True)):
            interval_mins = max(1, int(self._config.get("cloud115_interval", 3) or 3))
            services.append(
                {
                    "id": "JavOrganizer115Watch",
                    "name": "115转存成人影片监控整理",
                    "trigger": IntervalTrigger(minutes=interval_mins),
                    "func": self.run_cloud115_watch,
                    "kwargs": {},
                }
            )
        if bool(self._config.get("mteam_enabled", False)):
            mt_mins = max(1, int(self._config.get("mteam_interval", 5) or 5))
            services.append(
                {
                    "id": "JavOrganizerMTeamBatch",
                    "name": "馒头 LTX 滚动批量下载",
                    "trigger": IntervalTrigger(minutes=mt_mins),
                    "func": self.run_mteam_batch,
                    "kwargs": {},
                }
            )
        if bool(self._config.get("qb_auto_delete_enabled", True)):
            services.append(
                {
                    "id": "JavOrganizerQbCleanup",
                    "name": "qB 已整理成人种自动清理",
                    "trigger": IntervalTrigger(minutes=2),
                    "func": self.run_qb_cleanup,
                    "kwargs": {},
                }
            )
        return services

    # ------------------------------------------------------------------
    # History SQLite
    # ------------------------------------------------------------------
    def _init_history_db(self) -> None:
        with sqlite3.connect(self._history_db) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS organize_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entry_type TEXT NOT NULL,
                    number TEXT NOT NULL,
                    title TEXT,
                    src_path TEXT NOT NULL,
                    dest_path TEXT NOT NULL,
                    badges TEXT,
                    subtitle_source TEXT,
                    status TEXT NOT NULL,
                    message TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _add_history(
        self,
        entry_type: str,
        number: str,
        title: str,
        src_path: str,
        dest_path: str,
        badges: List[str],
        subtitle_source: str,
        status: str,
        message: str = "",
    ) -> None:
        try:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with sqlite3.connect(self._history_db) as conn:
                conn.execute(
                    """
                    INSERT INTO organize_history
                    (entry_type, number, title, src_path, dest_path, badges, subtitle_source, status, message, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry_type,
                        number,
                        title,
                        src_path,
                        dest_path,
                        ",".join(badges),
                        subtitle_source,
                        status,
                        message,
                        now_str,
                    ),
                )
                conn.commit()
        except Exception as e:
            logger.debug(f"写入 JavOrganizer 历史失败: {e}")

    def _get_history(self, limit: int = 30) -> List[Dict[str, Any]]:
        try:
            with sqlite3.connect(self._history_db) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT * FROM organize_history ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    # ------------------------------------------------------------------
    # Config helpers
    # ------------------------------------------------------------------
    def _watch_local_dirs(self) -> List[str]:
        raw = str(self._config.get("watch_local_dirs", "/pt/小姐姐/") or "/pt/小姐姐/")
        return ["/" + x.strip().strip("/") for x in raw.replace("\n", ",").split(",") if x.strip()]

    def _default_target_root(self) -> str:
        raw = str(self._config.get("target_115_root", DEFAULT_TARGET_ROOT) or DEFAULT_TARGET_ROOT)
        return "/" + raw.strip().strip("/")

    def _routing_rules_text(self) -> str:
        return str(self._config.get("routing_rules", DEFAULT_ROUTING_RULES) or DEFAULT_ROUTING_RULES)

    def _cloud115_watch_dirs(self) -> List[str]:
        raw = str(self._config.get("cloud115_watch_dirs", "/云下载") or "/云下载")
        return ["/" + x.strip().strip("/") for x in raw.replace("\n", ",").split(",") if x.strip()]

    def _cloud115_exclude_dirs(self) -> List[str]:
        raw = str(
            self._config.get("cloud115_exclude_dirs", "remux,4k特效remux,纪录片,种子文件")
            or "remux,4k特效remux,纪录片,种子文件"
        )
        return [x.strip() for x in raw.replace("\n", ",").split(",") if x.strip()]

    def _is_in_local_watch(self, path_str: str) -> bool:
        if not path_str:
            return False
        norm = "/" + str(path_str).strip().lstrip("/")
        for d in self._watch_local_dirs():
            if norm.startswith(d + "/") or norm == d:
                return True
        return False

    # ------------------------------------------------------------------
    # Scrape + Translate helper
    # ------------------------------------------------------------------
    def _scrape_and_translate(self, parsed: ParsedFile, force_refresh: bool = False) -> Optional[JavMetadata]:
        if not self._scraper or not self._translator:
            return None
        meta = self._scraper.scrape(parsed, force_refresh=force_refresh)
        if not meta:
            return JavMetadata(
                number=parsed.number,
                title=parsed.number,
                original_title=parsed.number,
                source="local",
                category=parsed.category,
            )
        if parsed.category == "domestic":
            from .translator import to_simplified
            meta.title_zh = to_simplified(meta.title_zh or meta.title)
            if meta.plot and not meta.plot_zh:
                meta.plot_zh = to_simplified(meta.plot)
            self._scraper.save_cache(meta)
            return meta

        import re as _re
        has_kana = bool(_re.search(r"[\u3040-\u30ff]", meta.title_zh or ""))
        plot_mode = getattr(self._translator, "plot_translate_mode", "follow_ai")
        need_plot_zh = bool(meta.plot and not meta.plot_zh and plot_mode != "off")
        if plot_mode == "off" and meta.plot_zh:
            meta.plot_zh = ""
        if not meta.title_zh or has_kana or need_plot_zh:
            meta = self._translator.translate_metadata(meta)
            self._scraper.save_cache(meta)
        return meta

    # ------------------------------------------------------------------
    # MP Native Chain Hooks: MediaRecognize -> TransferRename -> TransferComplete
    # ------------------------------------------------------------------
    @eventmanager.register(ChainEventType.MediaRecognize)
    def handle_media_recognize(self, event: Event):
        if not self._enabled or not event or not event.event_data:
            return
        data = event.event_data
        # If another plugin already provided mediainfo, skip
        if isinstance(data.get("mediainfo"), dict):
            return
        raw_title = str(data.get("title") or "").strip()
        meta_obj = data.get("meta")
        org_str = str(getattr(meta_obj, "org_string", "") or "").strip() if meta_obj else ""
        if not raw_title and not org_str:
            return

        parsed = parse_file(raw_title + ".mp4") if raw_title else None
        if not parsed and org_str:
            parsed = parse_file(org_str + ".mp4")
        if not parsed:
            return

        meta = self._scrape_and_translate(parsed)
        if not meta or meta.source == "local":
            return

        logger.info(f"[JavOrganizer] 补充识别命中番号: {parsed.number} (原标题: {raw_title})")

        data["mediainfo"] = {
            "media_source": "jav",
            "media_id": parsed.number,
            "type": MediaType.MOVIE.value,
            "title": f"{parsed.number} {meta.display_title}".strip(),
            "original_title": meta.original_title or meta.title,
            "year": meta.year or "",
            "overview": meta.display_plot,
            "poster_path": meta.cover_url,
            "backdrop_path": meta.cover_url,
            "release_date": meta.release_date,
            "vote_average": meta.rating,
        }

    @eventmanager.register(ChainEventType.TransferRename)
    def handle_transfer_rename(self, event: Event):
        if not self._enabled or not event or not event.event_data:
            return
        ed = event.event_data
        source_path = str(getattr(ed, "source_path", "") or "")
        rename_dict = getattr(ed, "rename_dict", None) or {}
        in_watch = self._is_in_local_watch(source_path)

        # Only intercept files in watched local AV dirs or explicitly recognized by this plugin
        parsed = parse_file(source_path or str(rename_dict.get("original_name") or ""))
        if not parsed:
            return
        if not in_watch and not (self._scraper and self._scraper.get_cached(parsed.number)):
            return
        parsed = self._enrich_parsed_from_mteam(parsed)

        meta = self._scraper.get_cached(parsed.number) if self._scraper else None
        dest_base = getattr(ed, "path", None)
        preserve_suffix = bool(self._config.get("preserve_suffix", True))

        _, _, rename_str = build_target_paths(
            parsed=parsed,
            default_root=self._default_target_root(),
            raw_rules=self._routing_rules_text(),
            preserve_suffix=preserve_suffix,
            meta=meta,
            library_root=str(dest_base) if dest_base else None,
        )

        # If target_115_root differs from MP directory setting root, keep relative fallback for MP
        if rename_str.startswith("/") and dest_base:
            stem = parsed.output_stem if preserve_suffix else f"{parsed.number}{parsed.part_suffix}"
            rename_str = f"{parsed.number}/{stem}{parsed.ext}"

        ed.updated = True
        ed.updated_str = rename_str
        ed.source = "JavOrganizer"
        logger.info(f"[JavOrganizer] 整理重命名分流: {source_path} -> {rename_str}")

    @eventmanager.register(EventType.TransferComplete)
    def handle_transfer_complete(self, event: Event):
        if not self._enabled or not event or not event.event_data:
            return
        data = event.event_data
        fileitem = data.get("fileitem")
        transferinfo = data.get("transferinfo")
        mediainfo = data.get("mediainfo")
        if not transferinfo or not getattr(transferinfo, "target_item", None):
            return

        target_item: FileItem = transferinfo.target_item
        if target_item.storage != "u115":
            return

        src_path = fileitem.path if fileitem else ""
        media_source = getattr(mediainfo, "media_source", None) if mediainfo else None
        parsed = parse_file(target_item.path, extra_context=Path(src_path).name if src_path else "")
        if not parsed:
            return
        if media_source != "jav" and not self._is_in_local_watch(src_path):
            return

        # Run post-processing asynchronously so TransferChain isn't blocked
        t = threading.Thread(
            target=self._safe_post_process,
            args=(
                "qB整理",
                parsed,
                Path(src_path) if src_path else None,
                target_item,
                getattr(transferinfo, "target_diritem", None),
                data,
            ),
            daemon=True,
        )
        t.start()

    @eventmanager.register(EventType.TransferFailed)
    def handle_transfer_failed(self, event: Event):
        if not self._enabled or not event or not event.event_data:
            return
        data = event.event_data
        fileitem = data.get("fileitem")
        src_path = str(fileitem.path or "") if fileitem else ""
        if not src_path or not self._is_in_local_watch(src_path):
            return
        local_file = Path(src_path)
        if not local_file.is_file() or not is_video_file(local_file):
            return
        parsed = parse_file(local_file)
        if not parsed:
            return
        if parsed.number.upper() in self._done_numbers_from_history():
            return
        with self._rescue_lock:
            if src_path in self._rescue_inflight:
                return
            self._rescue_inflight.add(src_path)
        logger.info(f"[JavOrganizer] 捕获到 MP 原生整理失败（疑被 TMDB 误判），启动插件自动接管: {parsed.number} ({src_path})")
        threading.Thread(target=self._direct_transfer_local_file, args=(local_file,), daemon=True).start()

    def _direct_transfer_local_file(self, local_file: Path) -> Dict[str, Any]:
        src_path = str(local_file)
        try:
            with self._rescue_exec_lock:
                if not local_file.is_file() or not self._is_in_local_watch(src_path):
                    return {"success": False, "reason": "invalid_local_file"}
                parsed = parse_file(local_file)
                if not parsed:
                    return {"success": False, "reason": "not_jav"}
                parsed = self._enrich_parsed_from_mteam(parsed)
                meta = self._scrape_and_translate(parsed)
                if not meta or meta.source == "local":
                    logger.warning(f"[JavOrganizer] 自动接管跳过 ({parsed.number}): 未匹配到在线元数据 (source={getattr(meta, 'source', None)})")
                    return {"success": False, "reason": "no_online_meta", "number": parsed.number}

                preserve_suffix = bool(self._config.get("preserve_suffix", True))
                folder_abs, file_abs, _ = build_target_paths(
                    parsed=parsed,
                    default_root=self._default_target_root(),
                    raw_rules=self._routing_rules_text(),
                    preserve_suffix=preserve_suffix,
                    meta=meta,
                )
                with _U115_LOCK:
                    sc = StorageChain()
                    dest_dir = Cloud115Watcher.ensure_u115_folder(sc, folder_abs)
                    if not dest_dir:
                        logger.warning(f"[JavOrganizer] 自动接管失败 ({parsed.number}): 无法创建 115 目录 {folder_abs}")
                        return {"success": False, "reason": "cannot_create_115_dir", "folder": folder_abs}

                    dest_name = PurePosixPath(file_abs).name
                    existing = sc.get_item(FileItem(storage="u115", path=file_abs))
                    if existing:
                        target_item = existing
                    else:
                        logger.info(f"[JavOrganizer] 接管上传本地影片到 115: {local_file.name} -> {file_abs}")
                        uploaded = sc.upload_file(dest_dir, local_file, dest_name)
                        target_item = uploaded or sc.get_item(FileItem(storage="u115", path=file_abs))
                    if not target_item:
                        logger.warning(f"[JavOrganizer] 自动接管失败 ({parsed.number}): 115 上传未返回目标文件 ({file_abs})")
                        return {"success": False, "reason": "upload_failed", "dest": file_abs}

                self._safe_post_process("qB整理", parsed, local_file, target_item, dest_dir)
                return {"success": True, "number": parsed.number, "dest": file_abs}
        except Exception as e:
            logger.error(f"[JavOrganizer] 自动接管整理异常 ({src_path}): {e}", exc_info=True)
            return {"success": False, "error": str(e)}
        finally:
            with self._rescue_lock:
                self._rescue_inflight.discard(src_path)

    # ------------------------------------------------------------------
    # Post-processing: Subtitles + Artwork/Watermark + NFO + 115 Upload + Local Mirror + Webhook + Emby
    # ------------------------------------------------------------------
    def _safe_post_process(
        self,
        entry_type: str,
        parsed: ParsedFile,
        source_video: Optional[Path],
        target_item: FileItem,
        target_diritem: Optional[FileItem],
        raw_event_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        with _POST_LOCK:
            try:
                self._post_process_item(
                    entry_type=entry_type,
                    parsed=parsed,
                    source_video=source_video,
                    target_item=target_item,
                    target_diritem=target_diritem,
                    raw_event_data=raw_event_data,
                )
            except Exception as e:
                logger.error(f"[JavOrganizer] 后处理异常 ({parsed.number}): {e}", exc_info=True)
                self._add_history(
                    entry_type=entry_type,
                    number=parsed.number,
                    title="",
                    src_path=str(source_video or ""),
                    dest_path=target_item.path,
                    badges=parsed.watermark_badges,
                    subtitle_source="",
                    status="失败",
                    message=str(e),
                )

    def _post_process_item(
        self,
        entry_type: str,
        parsed: ParsedFile,
        source_video: Optional[Path],
        target_item: FileItem,
        target_diritem: Optional[FileItem],
        raw_event_data: Optional[Dict[str, Any]] = None,
        cloud_sibling_subs: Optional[List[FileItem]] = None,
    ) -> None:
        storagechain = StorageChain()
        parsed = self._enrich_parsed_from_mteam(parsed)
        target_path = PurePosixPath(target_item.path)
        target_folder = str(target_path.parent)
        stem = target_path.stem

        meta = self._scrape_and_translate(parsed) or JavMetadata(number=parsed.number, title=parsed.number)

        with tempfile.TemporaryDirectory(prefix="javorg_") as tmpdir:
            tmp = Path(tmpdir)
            sub_res: Optional[SubtitleResult] = None

            # 1. Subtitles first (domestic skips online foreign/JAV sub search)
            if bool(self._config.get("sub_enabled", True)) and self._sub_finder:
                if parsed.category == "domestic":
                    if source_video:
                        sub_res = self._sub_finder._from_local_sibling(source_video, tmp, stem, parsed.number)
                else:
                    sub_res = self._sub_finder.find_and_prepare(
                        parsed=parsed,
                        out_dir=tmp,
                        stem=stem,
                        source_video=source_video,
                    )
                if sub_res and sub_res.language == "chs" and bool(self._config.get("sub_auto_badge", True)):
                    parsed.has_chinese_sub = True

            # 2. Re-evaluate routing after subtitle discovery; move on 115 if needed
            desired_base = resolve_target_dir(
                parsed,
                default_root=self._default_target_root(),
                raw_rules=self._routing_rules_text(),
                meta=meta,
            )
            desired_folder = f"{desired_base}/{parsed.number}"
            if target_folder != desired_folder and entry_type == "qB整理":
                with _U115_LOCK:
                    u115_oper = Cloud115Watcher.get_u115_oper(storagechain)
                    old_dir_item = target_diritem
                    new_dir_item = Cloud115Watcher.ensure_u115_folder(storagechain, desired_folder)
                    if u115_oper and new_dir_item:
                        if u115_oper.move(target_item, Path(desired_folder), target_path.name):
                            old_folder = target_folder
                            target_folder = desired_folder
                            target_item = storagechain.get_item(FileItem(storage="u115", path=f"{desired_folder}/{target_path.name}")) or target_item
                            target_diritem = new_dir_item
                            logger.info(f"[JavOrganizer] 已跨目录分流到 115: {desired_folder}/{target_path.name}")
                            if old_dir_item:
                                try:
                                    if not (storagechain.list_files(old_dir_item, recursion=False) or []):
                                        u115_oper.delete(old_dir_item)
                                except Exception:
                                    pass

            if not target_diritem:
                with _U115_LOCK:
                    target_diritem = Cloud115Watcher.ensure_u115_folder(storagechain, target_folder)

            # 3. Artwork + Watermark
            use_crack_model = bool(self._config.get("watermark_crack_model", True))
            badges = self._filter_enabled_badges(parsed.get_watermark_badges(use_crack_model_badge=use_crack_model))
            art_files = generate_artwork_files(
                out_dir=tmp,
                stem=stem,
                cover_url=meta.cover_url,
                poster_url=meta.poster_url,
                badges=badges,
                watermark_enabled=bool(self._config.get("watermark_enabled", True)),
                watermark_style=str(self._config.get("watermark_style", "pill_row") or "pill_row"),
                watermark_position=str(self._config.get("watermark_position", "top_left") or "top_left"),
                watermark_thumb=bool(self._config.get("watermark_thumb", True)),
                watermark_font=str(self._config.get("watermark_font", "pmzd") or "pmzd"),
                watermark_custom_font=str(self._config.get("watermark_custom_font", "") or "").strip(),
                proxy=str(self._config.get("proxy", "") or "").strip() or None,
                use_mp_proxy=bool(self._config.get("use_mp_proxy", True)),
            )

            # 3. NFO
            nfo_path = write_nfo(tmp, stem=stem, meta=meta, parsed=parsed)

            # Collect all files to upload & mirror
            generated_files: List[Path] = [nfo_path]
            generated_files.extend(art_files.values())
            if sub_res and Path(sub_res.local_path).exists():
                generated_files.append(Path(sub_res.local_path))

            # 4. Upload to 115 target folder
            if target_diritem:
                with _U115_LOCK:
                    for idx, gf in enumerate(generated_files):
                        if idx > 0:
                            time.sleep(0.8)
                        try:
                            storagechain.upload_file(target_diritem, gf, gf.name)
                        except Exception as ue:
                            logger.warn(f"[JavOrganizer] 上传 {gf.name} 到 115 失败: {ue}")

            # 5. Local /媒体库 mirror write (for OneSTRM where download_other_files=no)
            if bool(self._config.get("mirror_local_media", True)) and target_folder.startswith("/媒体库"):
                local_mirror_dir = Path(target_folder)
                try:
                    local_mirror_dir.mkdir(parents=True, exist_ok=True)
                    for gf in generated_files:
                        shutil.copy2(gf, local_mirror_dir / gf.name)
                    logger.info(f"[JavOrganizer] 已镜像写入本地元数据/字幕: {local_mirror_dir}")
                except Exception as me:
                    logger.warn(f"[JavOrganizer] 本地镜像写入失败: {me}")

        # 6. Re-trigger OneSTRM Webhook
        webhook_url = str(self._config.get("webhook_url", "") or "").strip()
        if webhook_url:
            self._send_webhook(
                webhook_url,
                target_item,
                target_folder,
                target_diritem=target_diritem,
                source_path=str(source_video or ""),
            )

        # 7. Delayed Emby Refresh + Actor Portrait Sync
        if bool(self._config.get("emby_refresh_enabled", True)):
            delay_sec = max(0, int(self._config.get("emby_refresh_delay", 10) or 10))
            threading.Timer(delay_sec, self._refresh_emby, args=(target_item, meta.actors, meta)).start()

        sub_src = sub_res.source if sub_res else ("cloud_sibling" if cloud_sibling_subs else "")
        self._add_history(
            entry_type=entry_type,
            number=parsed.number,
            title=meta.display_title,
            src_path=str(source_video or ""),
            dest_path=f"{target_folder}/{stem}{parsed.ext}",
            badges=badges,
            subtitle_source=sub_src,
            status="成功",
            message=f"源:{','.join(meta.sources_used or [meta.source])}",
        )
        logger.info(f"[JavOrganizer] 完成整理 [{entry_type}]: {parsed.number} -> {target_folder}/{stem}{parsed.ext}")

        if self._mteam_store:
            try:
                self._mteam_store.mark_number_done(parsed.number)
            except Exception:
                pass
            if (
                entry_type == "qB整理"
                and source_video
                and bool(self._config.get("qb_auto_delete_enabled", True))
                and self._is_in_local_watch(str(source_video))
            ):
                delay_mins = max(1, int(self._config.get("qb_auto_delete_delay", 5) or 5))
                self._mteam_store.enqueue_cleanup(
                    number=parsed.number,
                    source_path=str(source_video),
                    delay_minutes=delay_mins,
                )
                threading.Timer(delay_mins * 60 + 5, self.run_qb_cleanup).start()
                logger.info(f"[JavOrganizer] 已加入 qB 延迟删种队列 ({delay_mins} 分钟后清理): {source_video}")

    def _filter_enabled_badges(self, badges: List[str]) -> List[str]:
        allowed_raw = self._config.get("watermark_badges")
        if not allowed_raw:
            return badges
        if isinstance(allowed_raw, str):
            allowed = {x.strip() for x in allowed_raw.split(",") if x.strip()}
        else:
            allowed = set(allowed_raw)
        return [b for b in badges if b in allowed]

    @staticmethod
    def _send_webhook(
        url: str,
        target_item: FileItem,
        target_folder: str,
        target_diritem: Optional[FileItem] = None,
        source_path: str = "",
    ) -> int:
        def _dump_item(item: Optional[FileItem]) -> Dict[str, Any]:
            if item is None:
                return {}
            if hasattr(item, "model_dump"):
                return dict(item.model_dump())
            if hasattr(item, "dict"):
                return dict(item.dict())
            return dict(getattr(item, "__dict__", {}))

        folder_clean = "/" + target_folder.strip("/")
        folder_name = PurePosixPath(folder_clean).name or ""
        dir_id = getattr(target_diritem, "fileid", None) if target_diritem else None

        dir_dict = _dump_item(target_diritem)
        dir_dict.setdefault("storage", target_item.storage)
        dir_dict["storage"] = dir_dict.get("storage") or target_item.storage
        dir_dict["type"] = "dir"
        dir_dict["path"] = folder_clean.rstrip("/") + "/"
        dir_dict["name"] = dir_dict.get("name") or folder_name
        if dir_id is not None:
            dir_dict["fileid"] = dir_id

        item_path_obj = PurePosixPath(target_item.path)
        item_name = target_item.name or item_path_obj.name
        item_stem = item_path_obj.stem
        item_ext = item_path_obj.suffix.lstrip(".")
        item_dict = _dump_item(target_item)
        item_dict["storage"] = item_dict.get("storage") or target_item.storage
        item_dict["type"] = "file"
        item_dict["path"] = target_item.path
        item_dict["name"] = item_name
        item_dict["basename"] = item_dict.get("basename") or item_stem
        item_dict["extension"] = item_dict.get("extension") or item_ext
        item_dict["fileid"] = item_dict.get("fileid") if item_dict.get("fileid") is not None else getattr(target_item, "fileid", None)
        if not item_dict.get("parent_fileid") and dir_id is not None:
            item_dict["parent_fileid"] = dir_id
        item_dict["pickcode"] = item_dict.get("pickcode") if item_dict.get("pickcode") is not None else getattr(target_item, "pickcode", None)
        item_dict["size"] = item_dict.get("size") if item_dict.get("size") is not None else getattr(target_item, "size", None)

        src = source_path or target_item.path
        src_name = PurePosixPath(src).name
        file_size = int(getattr(target_item, "size", 0) or 0)
        fileitem_dict = {
            "storage": "local",
            "type": "file",
            "path": src,
            "name": src_name,
        }

        payload = {
            "type": "transfer.complete",
            "data": {
                "fileitem": fileitem_dict,
                "meta": {
                    "title": item_stem,
                    "org_string": item_name,
                },
                "mediainfo": {
                    "type": "电影",
                    "title": item_stem,
                },
                "transferinfo": {
                    "success": True,
                    "fileitem": fileitem_dict,
                    "target_item": item_dict,
                    "target_diritem": dir_dict,
                    "transfer_type": "copy",
                    "file_count": 1,
                    "file_list": [src],
                    "file_list_new": [target_item.path],
                    "total_size": file_size,
                    "fail_list": [],
                },
            },
        }
        try:
            import urllib.parse as _up
            host = (_up.urlparse(url).hostname or "").lower()
            is_local = host in ("localhost", "127.0.0.1") or host.startswith(("172.", "192.168.", "10."))
            kw = {"proxies": {"http": None, "https": None}} if is_local else {}
            r = requests.post(url, json=payload, timeout=10, **kw)
            resp_snippet = (r.text or "").strip().replace("\n", " ")[:200]
            logger.info(f"[JavOrganizer] 补发 Webhook ({url}) -> HTTP {r.status_code} {resp_snippet}")
            return r.status_code
        except Exception as e:
            logger.warn(f"[JavOrganizer] 补发 Webhook 失败: {e}")
            return 0

    @staticmethod
    def _get_emby_credentials() -> Tuple[str, str]:
        try:
            services = MediaServerHelper().get_services() or {}
            for svc in services.values():
                if not svc:
                    continue
                cfg = getattr(getattr(svc, "config", None), "config", None) or {}
                inst = getattr(svc, "instance", None)
                host = str(cfg.get("host") or getattr(inst, "_host", "") or "").strip().rstrip("/")
                apikey = str(cfg.get("apikey") or getattr(inst, "_apikey", "") or "").strip()
                stype = str(getattr(getattr(svc, "config", None), "type", "") or "").lower()
                if host and apikey and ("emby" in stype or not stype):
                    return host, apikey
        except Exception as e:
            logger.debug(f"[JavOrganizer] 读取 Emby 配置失败: {e}")
        return "", ""

    def _sync_emby_actor_images(self, actors: Optional[List[ActorInfo]]) -> Dict[str, Any]:
        if not actors:
            return {"synced": [], "failed": []}
        host, apikey = self._get_emby_credentials()
        if not host or not apikey:
            return {"synced": [], "failed": [], "reason": "no_emby"}

        import base64 as _b64
        import urllib.parse as _up
        from io import BytesIO

        proxy = str(self._config.get("proxy", "") or "").strip() or None
        use_mp_proxy = bool(self._config.get("use_mp_proxy", True))
        synced: List[str] = []
        failed: List[str] = []

        for actor in actors:
            name = (actor.name or "").strip()
            if not name:
                continue
            url = ""
            if self._scraper and getattr(self._scraper, "gfriends", None):
                url = self._scraper.gfriends.lookup(name)
            url = url or actor.thumb
            if not url:
                continue

            img = download_image(url, proxy=proxy, use_mp_proxy=use_mp_proxy)
            if not img:
                failed.append(name)
                continue
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=92)
            b64_bytes = _b64.b64encode(buf.getvalue())

            person_id = None
            for attempt in range(2):
                try:
                    r = requests.get(
                        f"{host}/emby/Persons/{_up.quote(name)}?api_key={apikey}",
                        timeout=10,
                    )
                    if r.status_code == 200:
                        person_id = r.json().get("Id")
                    if not person_id:
                        r2 = requests.get(
                            f"{host}/emby/Persons?SearchTerm={_up.quote(name)}&api_key={apikey}",
                            timeout=10,
                        )
                        if r2.status_code == 200:
                            for it in (r2.json() or {}).get("Items") or []:
                                if str(it.get("Name") or "").strip() == name:
                                    person_id = it.get("Id")
                                    break
                except Exception:
                    pass
                if person_id:
                    break
                if attempt == 0:
                    time.sleep(3)

            if not person_id:
                failed.append(name)
                continue

            try:
                up_res = requests.post(
                    f"{host}/emby/Items/{person_id}/Images/Primary?api_key={apikey}",
                    headers={"Content-Type": "image/jpeg"},
                    data=b64_bytes,
                    timeout=15,
                )
                if up_res.status_code in (200, 204):
                    synced.append(name)
                    logger.info(f"[JavOrganizer] 已推送高清女优头像到 Emby: {name} (id={person_id})")
                else:
                    failed.append(name)
            except Exception:
                failed.append(name)

        return {"synced": synced, "failed": failed}

    def _refresh_emby(
        self,
        target_item: FileItem,
        actors: Optional[List[ActorInfo]] = None,
        meta: Optional[JavMetadata] = None,
    ) -> None:
        try:
            selected_libs = self._config.get("emby_libraries") or []
            if isinstance(selected_libs, str):
                selected_libs = [x.strip() for x in selected_libs.split(",") if x.strip()]
            services = MediaServerHelper().get_services() or {}
            for name, service in services.items():
                if not service or not service.instance:
                    continue
                inst = service.instance
                if hasattr(inst, "refresh_library_by_items"):
                    items = [
                        RefreshMediaItem(
                            title=target_item.name,
                            year="",
                            type=MediaType.MOVIE,
                            category="",
                            target_path=Path(target_item.path),
                        )
                    ]
                    inst.refresh_library_by_items(items)
                    logger.info(f"[JavOrganizer] 已触发媒体服务器 {name} 局部刷新: {target_item.path}")
                elif hasattr(inst, "refresh_root_library"):
                    inst.refresh_root_library()
                    logger.info(f"[JavOrganizer] 已触发媒体服务器 {name} 根目录刷新")
            if meta:
                self._sync_emby_item_metadata(target_item, meta)
            if actors:
                time.sleep(4)
                self._sync_emby_actor_images(actors)
        except Exception as e:
            logger.warn(f"[JavOrganizer] 刷新 Emby 失败: {e}")

    def _sync_emby_item_metadata(self, target_item: FileItem, meta: JavMetadata) -> None:
        host, apikey = self._get_emby_credentials()
        if not host or not apikey:
            return
        try:
            users = requests.get(f"{host}/emby/Users?api_key={apikey}", timeout=10).json()
            if not users:
                return
            uid = users[0]["Id"]
            import urllib.parse as _up

            search = requests.get(
                f"{host}/emby/Users/{uid}/Items?Recursive=true&SearchTerm={_up.quote(meta.number)}&Fields=Path,Overview&api_key={apikey}",
                timeout=10,
            ).json()
            target_stem = Path(target_item.path).stem
            for it in search.get("Items") or []:
                p = str(it.get("Path") or "")
                if meta.number in p or (target_stem and target_stem in p):
                    item_id = it.get("Id")
                    full = requests.get(f"{host}/emby/Users/{uid}/Items/{item_id}?api_key={apikey}", timeout=10).json()
                    title = meta.display_title
                    full["Name"] = f"{meta.number} {title}" if not title.startswith(meta.number) else title
                    if meta.display_plot:
                        full["Overview"] = meta.display_plot
                    requests.post(f"{host}/emby/Items/{item_id}?api_key={apikey}", json=full, timeout=10)
                    logger.info(f"[JavOrganizer] 已同步 Emby 标题与简介: {meta.number} (id={item_id})")
                    break
        except Exception as e:
            logger.debug(f"[JavOrganizer] 同步 Emby 简介失败: {e}")

    # ------------------------------------------------------------------
    # 115 Transfer Watcher Service
    # ------------------------------------------------------------------
    def run_cloud115_watch(self) -> Dict[str, Any]:
        if not self._enabled or not self._watcher:
            return {"skipped": True, "reason": "disabled"}
        if not self._scan_lock.acquire(blocking=False):
            return {"skipped": True, "reason": "already_running"}

        summary = {"scanned": 0, "processed": 0, "errors": 0, "life_events": 0, "items": []}
        try:
            cookie = str(self._config.get("cloud115_cookie", "") or "").strip()
            if cookie:
                evs = self._watcher.poll_life_events(cookie)
                summary["life_events"] = len(evs)
                if (
                    len(evs) == 0
                    and self._watcher.has_life_baseline()
                    and (time.time() - self._last_115_full_scan) < 900
                ):
                    return {**summary, "skipped": True, "reason": "no_life_events"}

            if not _U115_LOCK.acquire(blocking=False):
                return {**summary, "skipped": True, "reason": "u115_busy"}
            try:
                storagechain = StorageChain()
                u115_oper = Cloud115Watcher.get_u115_oper(storagechain)
                if not u115_oper:
                    return {**summary, "error": "u115 未初始化或未登录"}

                candidates = self._watcher.scan_watch_dirs(
                    storagechain=storagechain,
                    watch_dirs=self._cloud115_watch_dirs(),
                    exclude_dirs=self._cloud115_exclude_dirs(),
                )
                self._last_115_full_scan = time.time()
            finally:
                _U115_LOCK.release()
            summary["scanned"] = len(candidates)
            mode = str(self._config.get("cloud115_mode", "move") or "move").lower()
            preserve_suffix = bool(self._config.get("preserve_suffix", True))
            clean_empty = bool(self._config.get("cloud115_clean_empty", True))

            for video_item, sibling_subs, parent_dir_item in candidates:
                fkey = f"u115:{video_item.fileid or video_item.path}"
                parsed = parse_file(video_item.path, extra_context=parent_dir_item.name if parent_dir_item else "")
                if not parsed:
                    continue

                meta = self._scrape_and_translate(parsed)
                if not meta or meta.source == "local":
                    logger.info(f"[JavOrganizer] 115 监控跳过未命中在线源的文件: {video_item.path}")
                    self._watcher.mark_processed(fkey, video_item.path, "", "skipped_no_meta")
                    continue
                folder_abs, file_abs, _ = build_target_paths(
                    parsed=parsed,
                    default_root=self._default_target_root(),
                    raw_rules=self._routing_rules_text(),
                    preserve_suffix=preserve_suffix,
                    meta=meta,
                )
                dest_name = PurePosixPath(file_abs).name
                dest_stem = PurePosixPath(file_abs).stem

                with _U115_LOCK:
                    dest_dir_item = Cloud115Watcher.ensure_u115_folder(storagechain, folder_abs)
                    if not dest_dir_item:
                        summary["errors"] += 1
                        continue

                    ok = (
                        u115_oper.copy(video_item, Path(folder_abs), dest_name)
                        if mode == "copy"
                        else u115_oper.move(video_item, Path(folder_abs), dest_name)
                    )
                    if not ok:
                        summary["errors"] += 1
                        continue

                    # Also move/copy sibling subtitles in 115 folder
                    moved_subs: List[FileItem] = []
                    for sub_item in sibling_subs:
                        sub_ext = Path(sub_item.name).suffix.lower()
                        sub_new_name = f"{dest_stem}.chs{sub_ext}"
                        sub_ok = (
                            u115_oper.copy(sub_item, Path(folder_abs), sub_new_name)
                            if mode == "copy"
                            else u115_oper.move(sub_item, Path(folder_abs), sub_new_name)
                        )
                        if sub_ok:
                            moved_subs.append(sub_item)

                    new_video_item = storagechain.get_item(FileItem(storage="u115", path=file_abs)) or FileItem(
                        storage="u115", path=file_abs, name=dest_name, type="file"
                    )

                self._post_process_item(
                    entry_type="115转存",
                    parsed=parsed,
                    source_video=None,
                    target_item=new_video_item,
                    target_diritem=dest_dir_item,
                    cloud_sibling_subs=moved_subs,
                )
                self._watcher.mark_processed(fkey, video_item.path, file_abs, "done")

                # Clean empty source subfolder after move
                if mode == "move" and clean_empty and parent_dir_item:
                    with _U115_LOCK:
                        try:
                            rem = storagechain.list_files(parent_dir_item, recursion=False) or []
                            if not rem:
                                u115_oper.delete(parent_dir_item)
                        except Exception:
                            pass

                summary["processed"] += 1
                summary["items"].append({"number": parsed.number, "dest": file_abs})
        finally:
            self._scan_lock.release()
        return summary

    # ------------------------------------------------------------------
    # M-Team LTX Batch Downloader & Safe qB Auto-Cleanup
    # ------------------------------------------------------------------
    def _enrich_parsed_from_mteam(self, parsed: ParsedFile) -> ParsedFile:
        if not self._mteam_store:
            return parsed
        try:
            hint = self._mteam_store.get_feature_hint_by_number(parsed.number)
        except Exception:
            return parsed
        if not hint:
            return parsed

        changed = False
        hint_model = str(hint.get("crack_model") or ("LTX" if hint.get("is_ltx") else "")).strip()
        if hint_model and not parsed.crack_model:
            parsed.crack_model = hint_model
            parsed.is_ltx = hint_model == "LTX"
            parsed.is_cracked = True
            parsed.is_uncensored = False
            changed = True
        elif hint.get("is_ltx") and not parsed.is_ltx:
            parsed.is_ltx = True
            parsed.crack_model = parsed.crack_model or "LTX"
            parsed.is_cracked = True
            parsed.is_uncensored = False
            changed = True
        elif hint.get("is_cracked") and not parsed.is_cracked:
            parsed.is_cracked = True
            parsed.is_uncensored = False
            changed = True
        if hint.get("has_chinese_sub") and not parsed.has_chinese_sub:
            parsed.has_chinese_sub = True
            changed = True

        if changed and not parsed.is_leak:
            tokens: List[str] = []
            if parsed.is_ltx:
                tokens.append("LTX")
            elif parsed.is_cracked and parsed.has_chinese_sub:
                tokens.append("UC")
            elif parsed.is_cracked:
                tokens.append("U")
            if parsed.has_chinese_sub and "UC" not in tokens:
                tokens.append("C")
            if parsed.is_8k:
                tokens.append("8K")
            elif parsed.is_4k:
                tokens.append("4K")
            parsed.suffix_tokens = tokens
        return parsed

    @staticmethod
    def _get_mteam_site_config() -> Tuple[str, str, bool]:
        try:
            sites = SiteOper().list() or []
            for s in sites:
                dom = str(getattr(s, "domain", "") or "").lower()
                key = str(getattr(s, "apikey", "") or "").strip()
                if "m-team" in dom and key and bool(getattr(s, "is_active", True)):
                    return key, dom, bool(getattr(s, "proxy", False))
        except Exception as e:
            logger.warn(f"[JavOrganizer] 读取站点配置失败: {e}")
        return "", "m-team.cc", False

    @staticmethod
    def _get_qb_instance():
        try:
            services = DownloaderHelper().get_services() or {}
            if "qb" in services and services["qb"] and services["qb"].instance:
                return services["qb"].instance
            for svc in services.values():
                if svc and svc.instance and hasattr(svc.instance, "add_torrent"):
                    return svc.instance
        except Exception as e:
            logger.warn(f"[JavOrganizer] 获取 qBittorrent 实例失败: {e}")
        return None

    def _done_numbers_from_history(self) -> set[str]:
        try:
            with sqlite3.connect(self._history_db) as conn:
                rows = conn.execute(
                    "SELECT DISTINCT number FROM organize_history WHERE status = '成功'"
                ).fetchall()
            return {str(r[0]).upper() for r in rows if r and r[0]}
        except Exception:
            return set()

    def run_mteam_batch(
        self,
        dry_run: bool = False,
        override_limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not self._enabled and not dry_run:
            return {"skipped": True, "reason": "disabled"}
        if not self._mteam_lock.acquire(blocking=False):
            return {"skipped": True, "reason": "already_running"}

        try:
            if not self._mteam_store:
                self._mteam_store = MTeamStore(self._data_dir / "mteam.db")

            apikey, domain, site_use_proxy = self._get_mteam_site_config()
            if not apikey:
                return {"success": False, "error": "未在 MoviePilot 站点中配置有效的馒头 (m-team) API Key"}

            qb = self._get_qb_instance()
            if not qb and not dry_run:
                return {"success": False, "error": "未找到可用的 qBittorrent 下载器"}

            cfg = self._config
            keyword = str(cfg.get("mteam_keyword", "LTX") or "LTX").strip()
            only_free = bool(cfg.get("mteam_only_free", True))
            only_chinese = bool(cfg.get("mteam_only_chinese", False))
            max_active = max(1, int(cfg.get("mteam_max_active", 5) or 5))
            batch_limit = (
                max(1, int(override_limit))
                if override_limit is not None
                else max(1, int(cfg.get("mteam_batch_limit", 5) or 5))
            )
            min_seeders = max(0, int(cfg.get("mteam_min_seeders", 2) or 0))
            max_size_gb = float(cfg.get("mteam_max_size_gb", 15) or 0)
            min_free_gb = float(cfg.get("mteam_min_free_gb", 100) or 0)
            max_pages = max(1, min(50, int(cfg.get("mteam_max_pages", 20) or 20)))
            watch_dirs = self._watch_local_dirs()
            download_dir = (watch_dirs[0] if watch_dirs else "/pt/小姐姐") + "/"

            disk_path = watch_dirs[0] if watch_dirs and Path(watch_dirs[0]).exists() else "/pt"
            du = shutil.disk_usage(disk_path)
            free_gb = round(du.free / (1024 ** 3), 1)

            if not dry_run and min_free_gb > 0 and free_gb < min_free_gb:
                return {
                    "success": True,
                    "skipped": True,
                    "reason": f"磁盘剩余空间 {free_gb}GB 低于保护阈值 {min_free_gb}GB，暂停推种",
                    "disk_free_gb": free_gb,
                }

            active_qb = 0
            qb_numbers: set[str] = set()
            if qb:
                try:
                    all_torrents, _ = qb.get_torrents()
                    for t in all_torrents or []:
                        t_name = str(getattr(t, "name", "") or "")
                        p_t = parse_file(t_name + ".mp4")
                        if p_t:
                            qb_numbers.add(p_t.number.upper())
                        t_tags = str(getattr(t, "tags", "") or "")
                        if "JavOrganizer" in t_tags:
                            active_qb += 1
                except Exception as qe:
                    logger.warn(f"[JavOrganizer] 读取 qB 队列失败: {qe}")

            allowed_slots = max(0, min(batch_limit, max_active - active_qb))
            if not dry_run and allowed_slots <= 0:
                return {
                    "success": True,
                    "skipped": True,
                    "reason": f"qB 中已有 {active_qb} 个 JavOrganizer 任务下载中（上限 {max_active}），等待完成后再拉取",
                    "disk_free_gb": free_gb,
                    "active_qb": active_qb,
                    "allowed_slots": 0,
                }

            proxies = _resolve_proxy(
                str(cfg.get("proxy", "") or "").strip() or None,
                bool(cfg.get("use_mp_proxy", True)),
            ) if site_use_proxy else None

            done_numbers = self._done_numbers_from_history()
            seen_batch: set[str] = set()
            items_out: List[Dict[str, Any]] = []
            skipped = {"not_free": 0, "no_number": 0, "seeders": 0, "size": 0, "no_sub": 0, "dup": 0}
            scanned_pages = 0
            target_count = batch_limit if dry_run else allowed_slots

            for page in range(1, max_pages + 1):
                rows, total_pages = MTeamClient.search_adult(
                    apikey=apikey,
                    domain=domain,
                    keyword=keyword,
                    page_number=page,
                    page_size=100,
                    proxies=proxies,
                )
                scanned_pages = page
                if not rows:
                    break

                for item in rows:
                    if len(items_out) >= target_count:
                        break
                    if only_free and not is_torrent_free(item):
                        skipped["not_free"] += 1
                        continue
                    tid = str(item.get("id") or "")
                    name = str(item.get("name") or "")
                    parsed = parse_file(name + ".mp4")
                    if not parsed:
                        skipped["no_number"] += 1
                        continue
                    num = parsed.number.upper()
                    status_obj = item.get("status") or {}
                    seeders = int(status_obj.get("seeders") or 0)
                    if seeders < min_seeders:
                        skipped["seeders"] += 1
                        continue
                    size_bytes = int(item.get("size") or 0)
                    size_gb = round(size_bytes / (1024 ** 3), 2)
                    if max_size_gb > 0 and size_gb > max_size_gb:
                        skipped["size"] += 1
                        continue

                    feat = detect_mteam_features(item)
                    if only_chinese and not feat["has_chinese_sub"]:
                        skipped["no_sub"] += 1
                        continue

                    if (
                        num in seen_batch
                        or num in done_numbers
                        or num in qb_numbers
                        or self._mteam_store.is_already_pushed(tid, num)
                    ):
                        skipped["dup"] += 1
                        continue
                    seen_batch.add(num)

                    entry = {
                        "id": tid,
                        "number": num,
                        "name": name[:80],
                        "size_gb": size_gb,
                        "seeders": seeders,
                        "is_ltx": feat["is_ltx"],
                        "has_chinese_sub": feat["has_chinese_sub"],
                        "labels": item.get("labelsNew") or [],
                    }
                    if dry_run:
                        items_out.append(entry)
                        continue

                    torrent_bytes = MTeamClient.fetch_torrent_bytes(
                        apikey=apikey,
                        domain=domain,
                        torrent_id=tid,
                        proxies=proxies,
                    )
                    if not torrent_bytes:
                        logger.warn(f"[JavOrganizer] 获取馒头种子文件失败: {num} (id={tid})")
                        continue

                    mp_tag = str(getattr(settings, "TORRENT_TAG", "") or "MOVIEPILOT").strip()
                    tags = list(dict.fromkeys([t for t in (mp_tag, "JavOrganizer", "LTX" if feat["is_ltx"] else "") if t]))
                    ok, _ = qb.add_torrent(
                        content=torrent_bytes,
                        is_paused=False,
                        download_dir=download_dir,
                        tag=tags,
                    )
                    if ok:
                        self._mteam_store.record_pushed(
                            torrent_id=tid,
                            number=num,
                            name=name,
                            small_descr=str(item.get("smallDescr") or ""),
                            labels=[str(x) for x in (item.get("labelsNew") or [])],
                            size_bytes=size_bytes,
                            is_ltx=feat["is_ltx"],
                            crack_model=str(feat.get("crack_model") or ""),
                            is_cracked=feat["is_cracked"],
                            has_chinese_sub=feat["has_chinese_sub"],
                            status="pushed",
                        )
                        items_out.append(entry)
                        logger.info(
                            f"[JavOrganizer] 已推送馒头种子到 qB: {num} ({size_gb}GB, seeders={seeders}, LTX={feat['is_ltx']}, 中字={feat['has_chinese_sub']})"
                        )
                        time.sleep(1.5)

                if len(items_out) >= target_count or page >= total_pages:
                    break
                time.sleep(0.5)

            return {
                "success": True,
                "dry_run": dry_run,
                "disk_free_gb": free_gb,
                "active_qb": active_qb,
                "allowed_slots": allowed_slots,
                "scanned_pages": scanned_pages,
                "pushed": len(items_out) if not dry_run else 0,
                "candidates": len(items_out) if dry_run else len(items_out),
                "skipped": skipped,
                "items": items_out,
            }
        finally:
            self._mteam_lock.release()

    def run_qb_cleanup(self) -> Dict[str, Any]:
        if not self._enabled or not self._mteam_store:
            return {"skipped": True, "reason": "disabled"}
        if not self._cleanup_lock.acquire(blocking=False):
            return {"skipped": True, "reason": "already_running"}

        deleted = 0
        checked = 0
        try:
            due_rows = self._mteam_store.list_due_cleanups()
            if not due_rows:
                return {"success": True, "checked": 0, "deleted": 0}

            qb = self._get_qb_instance()
            if not qb:
                return {"success": False, "error": "qBittorrent 不可用", "checked": len(due_rows)}

            torrents, _ = qb.get_torrents()
            watch_roots = {w.rstrip("/") for w in self._watch_local_dirs()}

            for row in due_rows:
                checked += 1
                src_path = str(row["source_path"] or "")
                if not self._is_in_local_watch(src_path):
                    self._mteam_store.mark_cleanup(row["id"], "blocked_outside_watch")
                    continue

                matched_hash = None
                for t in torrents or []:
                    prog = float(getattr(t, "progress", 0) or 0)
                    if prog < 0.999:
                        continue
                    save_path = str(getattr(t, "save_path", "") or "").rstrip("/")
                    content_path = str(getattr(t, "content_path", "") or "").rstrip("/")
                    t_name = str(getattr(t, "name", "") or "")
                    if not self._is_in_local_watch(save_path or content_path):
                        continue
                    if content_path and (
                        src_path == content_path
                        or src_path.startswith(content_path + "/")
                    ):
                        matched_hash = getattr(t, "hash", None)
                        break
                    if save_path and t_name:
                        joined = f"{save_path}/{t_name}"
                        if src_path == joined or src_path.startswith(joined + "/"):
                            matched_hash = getattr(t, "hash", None)
                            break

                if matched_hash:
                    if qb.delete_torrents(delete_file=True, ids=[matched_hash]):
                        self._mteam_store.mark_cleanup(row["id"], "deleted")
                        deleted += 1
                        logger.info(f"[JavOrganizer] 已自动删除 qB 种子及本地文件: {row['number']} ({src_path})")
                        # Clean empty parent subfolder under watch root
                        parent = Path(src_path).parent
                        if str(parent).rstrip("/") not in watch_roots and parent.exists():
                            try:
                                if not any(parent.iterdir()):
                                    parent.rmdir()
                            except Exception:
                                pass
                else:
                    if not Path(src_path).exists():
                        self._mteam_store.mark_cleanup(row["id"], "gone")
                    elif time.time() - float(row["delete_after"]) > 3600:
                        self._mteam_store.mark_cleanup(row["id"], "unmatched")

            return {"success": True, "checked": checked, "deleted": deleted}
        finally:
            self._cleanup_lock.release()

    # ------------------------------------------------------------------
    # REST API endpoints
    # ------------------------------------------------------------------
    def api_test_scrape(self, number: str = "START-663", translate: bool = True):
        parsed = parse_file(f"{number}.mp4")
        if not parsed:
            return {"success": False, "message": f"未识别到合法番号: {number}"}
        if not self._scraper:
            self.init_plugin(self._config)
        meta = self._scrape_and_translate(parsed, force_refresh=False)
        folder_abs, file_abs, _ = build_target_paths(
            parsed=parsed,
            default_root=self._default_target_root(),
            raw_rules=self._routing_rules_text(),
            preserve_suffix=bool(self._config.get("preserve_suffix", True)),
            meta=meta,
        )
        return {
            "success": True,
            "parsed": parsed.to_dict(),
            "target_folder": folder_abs,
            "target_file": file_abs,
            "metadata": meta.to_dict() if meta else None,
        }

    def api_scan_115(self):
        return {"success": True, "data": self.run_cloud115_watch()}

    def api_list_115_dirs(self, path: str = "/"):
        sc = StorageChain()
        clean = "/" + path.strip().strip("/") if path.strip() != "/" else "/"
        item = FileItem(storage="u115", path=clean if clean == "/" else clean + "/", type="dir")
        dirs = [f.path.rstrip("/") for f in (sc.list_files(item, recursion=False) or []) if f.type == "dir"]
        return {"success": True, "data": dirs}

    def api_history(self, limit: int = 30):
        return {"success": True, "data": self._get_history(limit=limit)}

    def api_mteam_preview(self, limit: int = 10):
        return self.run_mteam_batch(dry_run=True, override_limit=limit)

    def api_mteam_run(self, limit: Optional[int] = None):
        return self.run_mteam_batch(dry_run=False, override_limit=limit)

    def api_qb_cleanup(self, run: bool = False):
        if not self._mteam_store:
            self._mteam_store = MTeamStore(self._data_dir / "mteam.db")
        res = self.run_qb_cleanup() if run else {}
        return {
            "success": True,
            "run_result": res,
            "stats": self._mteam_store.stats(),
            "pending": self._mteam_store.list_pending_cleanups(),
        }

    @staticmethod
    def api_watermark_preview(
        style: str = "pill_row",
        position: str = "top_left",
        font: str = "pmzd",
        custom_font: str = "",
        crack_model: bool = True,
    ):
        from io import BytesIO
        from fastapi.responses import StreamingResponse  # type: ignore

        valid_styles = {s["id"] for s in WATERMARK_STYLES}
        valid_positions = {"top_left", "top_right", "bottom_left", "bottom_right"}
        safe_style = style if style in valid_styles else "pill_row"
        safe_pos = position if position in valid_positions else "top_left"

        raw = render_style_preview_bytes(
            style=safe_style,
            position=safe_pos,
            font_id=font or "pmzd",
            custom_font=custom_font or "",
            use_crack_model=bool(crack_model),
        )
        return StreamingResponse(
            BytesIO(raw),
            media_type="image/jpeg",
            headers={"Cache-Control": "no-cache"},
        )

    def api_move_115(self, src_folder: str, dest_folder: str, only_ext: str = ""):
        sc = StorageChain()
        u115_oper = Cloud115Watcher.get_u115_oper(sc)
        if not u115_oper:
            return {"success": False, "message": "u115 未初始化"}
        src_clean = "/" + src_folder.strip().strip("/")
        dest_clean = "/" + dest_folder.strip().strip("/")
        src_dir = sc.get_item(FileItem(storage="u115", path=src_clean + "/")) or sc.get_item(FileItem(storage="u115", path=src_clean))
        if not src_dir:
            return {"success": False, "message": f"源目录不存在: {src_clean}"}
        dest_dir = Cloud115Watcher.ensure_u115_folder(sc, dest_clean)
        if not dest_dir:
            return {"success": False, "message": f"无法创建目标目录: {dest_clean}"}
        items = sc.list_files(src_dir, recursion=False) or []
        moved = []
        for it in items:
            if only_ext and not it.name.lower().endswith(only_ext.lower()):
                continue
            if u115_oper.move(it, Path(dest_clean), it.name):
                moved.append(it.name)
        rem = sc.list_files(src_dir, recursion=False) or []
        if not rem:
            try:
                u115_oper.delete(src_dir)
            except Exception:
                pass
        return {"success": True, "moved": moved, "remaining": [r.name for r in rem]}

    def api_sync_emby_actors(self, number: str):
        if not self._scraper:
            self.init_plugin(self._config)
        parsed = parse_file(f"{number}.mp4")
        if not parsed:
            return {"success": False, "message": f"无法解析番号: {number}"}
        meta = self._scraper.scrape(parsed, force_refresh=False)
        if not meta or not meta.actors:
            return {"success": False, "message": f"未找到演员信息: {number}"}
        res = self._sync_emby_actor_images(meta.actors)
        return {"success": True, "number": parsed.number, **res}

    def api_trigger_onestrm(self, root_dir: str = "/媒体库/小姐姐/岛国AV/无码破解"):
        webhook_url = str(self._config.get("webhook_url", "") or "").strip()
        if not webhook_url:
            return {"success": False, "message": "未配置 OneSTRM Webhook 地址"}
        base = Path("/" + root_dir.strip().strip("/"))
        if not base.exists():
            return {"success": False, "message": f"本地目录不存在: {base}"}

        sc = StorageChain()
        triggered: List[Dict[str, Any]] = []
        for sub in sorted(base.iterdir()):
            if not sub.is_dir():
                continue
            has_strm = any(f.suffix.lower() == ".strm" for f in sub.iterdir() if f.is_file())
            if has_strm:
                continue
            folder_115 = str(sub)
            dir_item = sc.get_item(FileItem(storage="u115", path=folder_115 + "/")) or sc.get_item(
                FileItem(storage="u115", path=folder_115)
            )
            if not dir_item:
                triggered.append({"folder": folder_115, "status": "not_found_on_115"})
                continue
            files = sc.list_files(dir_item, recursion=False) or []
            vid = next((f for f in files if f.type == "file" and is_video_file(f.name)), None)
            if not vid:
                triggered.append({"folder": folder_115, "status": "no_video_on_115"})
                continue
            code = self._send_webhook(webhook_url, vid, folder_115, target_diritem=dir_item)
            triggered.append({"folder": folder_115, "file": vid.name, "http": code})
        return {"success": True, "count": len(triggered), "items": triggered}

    def api_notify_strm(self, path: str = ""):
        webhook_url = str(self._config.get("webhook_url", "") or "").strip()
        if not webhook_url:
            return {"success": False, "message": "未配置 OneSTRM Webhook 地址"}
        clean = "/" + (path or "").strip().strip("/")
        if clean == "/":
            return {"success": False, "message": "请提供 115 视频文件或目录路径"}

        with _U115_LOCK:
            sc = StorageChain()
            item = sc.get_item(FileItem(storage="u115", path=clean))
            if not item:
                item = sc.get_item(FileItem(storage="u115", path=clean + "/"))
            if not item:
                return {"success": False, "message": f"115 上未找到路径: {clean}"}

            if item.type == "dir":
                target_diritem = item
                target_folder = "/" + item.path.strip("/")
                files = sc.list_files(target_diritem, recursion=False) or []
                vid = next((f for f in files if f.type == "file" and is_video_file(f.name)), None)
                if not vid:
                    return {"success": False, "message": f"115 目录中未找到视频文件: {target_folder}"}
                target_item = vid
            else:
                target_item = item
                target_folder = str(PurePosixPath(item.path).parent)
                target_diritem = (
                    sc.get_item(FileItem(storage="u115", path=target_folder.rstrip("/") + "/"))
                    or sc.get_item(FileItem(storage="u115", path=target_folder))
                )

        code = self._send_webhook(
            webhook_url,
            target_item,
            target_folder,
            target_diritem=target_diritem,
        )
        return {
            "success": code == 200,
            "status_code": code,
            "folder": target_folder,
            "folder_id": getattr(target_diritem, "fileid", None) if target_diritem else None,
            "file_path": target_item.path,
        }

    def api_rescue_local(self, number: str = ""):
        done = self._done_numbers_from_history()
        target_num = number.strip().upper()
        candidates: List[Path] = []
        for wdir in self._watch_local_dirs():
            root = Path(wdir)
            if not root.exists():
                continue
            for f in sorted(root.rglob("*")):
                if not f.is_file() or not is_video_file(f):
                    continue
                p = parse_file(f)
                if not p:
                    continue
                if target_num and p.number.upper() != target_num:
                    continue
                if p.number.upper() in done:
                    continue
                candidates.append(f)

        launched: List[Dict[str, str]] = []
        to_run: List[Path] = []
        for f in candidates:
            sp = str(f)
            with self._rescue_lock:
                if sp in self._rescue_inflight:
                    continue
                self._rescue_inflight.add(sp)
            p = parse_file(f)
            launched.append({"number": p.number if p else f.stem, "path": sp})
            to_run.append(f)

        def _worker(files: List[Path]):
            for fp in files:
                self._direct_transfer_local_file(fp)

        if to_run:
            threading.Thread(target=_worker, args=(to_run,), daemon=True).start()
        return {"success": True, "count": len(launched), "items": launched}

    def api_retranslate(
        self,
        number: str,
        folder_115: str,
        stem: str = "",
        force_scrape: bool = False,
        refresh_artwork: bool = False,
    ):
        if not self._scraper or not self._translator:
            self.init_plugin(self._config)
        parsed = parse_file(f"{stem or number}.mp4")
        if not parsed:
            return {"success": False, "message": f"无法解析番号: {number}"}
        meta = self._scraper.scrape(parsed, force_refresh=force_scrape)
        if not meta:
            return {"success": False, "message": f"未找到元数据: {number}"}

        old_title = meta.display_title
        src_title = meta.original_title or meta.title
        if parsed.category != "domestic":
            if src_title:
                meta.title_zh = self._translator.translate_text(src_title, kind="title") or meta.title_zh
            if getattr(self._translator, "plot_translate_mode", "follow_ai") == "off":
                meta.plot_zh = ""
            elif meta.plot:
                meta.plot_zh = self._translator.translate_plot(meta.plot) or meta.plot_zh
        self._scraper.save_cache(meta)

        use_stem = stem or parsed.output_stem
        folder_clean = "/" + folder_115.strip().strip("/")
        sc = StorageChain()
        u115_oper = Cloud115Watcher.get_u115_oper(sc)
        dir_item = Cloud115Watcher.ensure_u115_folder(sc, folder_clean)

        with tempfile.TemporaryDirectory(prefix="javorg_re_") as td:
            tmp = Path(td)
            nfo_path = write_nfo(tmp, stem=use_stem, meta=meta, parsed=parsed)
            files_to_upload = [nfo_path]

            if refresh_artwork:
                use_crack_model = bool(self._config.get("watermark_crack_model", True))
                badges = self._filter_enabled_badges(parsed.get_watermark_badges(use_crack_model_badge=use_crack_model))
                art_files = generate_artwork_files(
                    out_dir=tmp,
                    stem=use_stem,
                    cover_url=meta.cover_url,
                    poster_url=meta.poster_url,
                    badges=badges,
                    watermark_enabled=bool(self._config.get("watermark_enabled", True)),
                    watermark_style=str(self._config.get("watermark_style", "pill_row") or "pill_row"),
                    watermark_position=str(self._config.get("watermark_position", "top_left") or "top_left"),
                    watermark_thumb=bool(self._config.get("watermark_thumb", True)),
                    watermark_font=str(self._config.get("watermark_font", "pmzd") or "pmzd"),
                    watermark_custom_font=str(self._config.get("watermark_custom_font", "") or "").strip(),
                    proxy=str(self._config.get("proxy", "") or "").strip() or None,
                    use_mp_proxy=bool(self._config.get("use_mp_proxy", True)),
                )
                files_to_upload.extend(art_files.values())

            with _U115_LOCK:
                if dir_item:
                    existing = {it.name: it for it in (sc.list_files(dir_item, recursion=False) or [])}
                    for gf in files_to_upload:
                        if gf.name in existing and u115_oper:
                            try:
                                u115_oper.delete(existing[gf.name])
                            except Exception:
                                pass
                        sc.upload_file(dir_item, gf, gf.name)

            if bool(self._config.get("mirror_local_media", True)) and folder_clean.startswith("/媒体库"):
                local_dir = Path(folder_clean)
                local_dir.mkdir(parents=True, exist_ok=True)
                for gf in files_to_upload:
                    shutil.copy2(gf, local_dir / gf.name)

        # Update latest history row title
        try:
            with sqlite3.connect(self._history_db) as conn:
                conn.execute(
                    "UPDATE organize_history SET title = ? WHERE id = (SELECT id FROM organize_history WHERE number = ? ORDER BY id DESC LIMIT 1)",
                    (meta.display_title, parsed.number),
                )
                conn.commit()
        except Exception:
            pass

        # Refresh Emby & sync actress portraits
        actors_sync: Dict[str, Any] = {}
        if bool(self._config.get("emby_refresh_enabled", True)):
            self._refresh_emby(
                FileItem(storage="u115", path=f"{folder_clean}/{use_stem}.mp4", name=f"{use_stem}.mp4", type="file"),
                actors=meta.actors,
                meta=meta,
            )
            actors_sync = {"actors": [a.name for a in meta.actors]}

        return {
            "success": True,
            "number": parsed.number,
            "cover_url": meta.cover_url,
            "sources_used": meta.sources_used,
            "old_title_zh": old_title,
            "new_title_zh": meta.display_title,
            "plot_zh": meta.display_plot[:120],
            **actors_sync,
        }

    def run_manual_rescrape_dirs(
        self,
        dirs_text: str,
        override_number: str = "",
        refresh_artwork: bool = True,
        sync_emby: bool = True,
        force_scrape: bool = True,
    ) -> Dict[str, Any]:
        """Manually re-identify/re-scrape specified 115 video directories, upload NFO/artwork, and sync Emby."""
        if not self._scraper or not self._translator:
            self.init_plugin(self._config)

        raw_lines = [ln.strip() for ln in str(dirs_text or "").splitlines() if ln.strip()]
        if not raw_lines:
            return {"success": False, "message": "请输入至少一个 115 目录路径"}

        results: List[Dict[str, Any]] = []
        with self._manual_rescrape_lock:
            sc = StorageChain()
            targets: List[Tuple[str, FileItem, FileItem]] = []

            for raw_dir in raw_lines:
                clean_path = "/" + raw_dir.strip().strip("/")
                with _U115_LOCK:
                    item = sc.get_item(FileItem(storage="u115", path=clean_path + "/")) or sc.get_item(
                        FileItem(storage="u115", path=clean_path)
                    )
                    if not item:
                        msg = f"115 路径不存在: {clean_path}"
                        logger.warning(f"[JavOrganizer] 手动重刮失败: {msg}")
                        self._add_history("手动重刮", override_number.strip().upper() or PurePosixPath(clean_path).name, "", clean_path, clean_path, [], "", "失败", msg)
                        results.append({"dir": clean_path, "success": False, "reason": "not_found"})
                        continue

                    if item.type != "dir":
                        if is_video_file(item.name):
                            parent_path = str(PurePosixPath(item.path).parent)
                            parent_item = sc.get_item(FileItem(storage="u115", path=parent_path.rstrip("/") + "/")) or sc.get_item(
                                FileItem(storage="u115", path=parent_path)
                            )
                            if parent_item:
                                targets.append((parent_path, parent_item, item))
                        continue

                    entries = sc.list_files(item, recursion=False) or []
                    direct_videos = [f for f in entries if f.type == "file" and is_video_file(f.name)]
                    if direct_videos:
                        for v in direct_videos:
                            targets.append((clean_path, item, v))
                    else:
                        child_dirs = [f for f in entries if f.type == "dir"]
                        for cdir in child_dirs:
                            cpath = "/" + cdir.path.strip("/")
                            cfiles = sc.list_files(cdir, recursion=False) or []
                            for v in cfiles:
                                if v.type == "file" and is_video_file(v.name):
                                    targets.append((cpath, cdir, v))
                            time.sleep(0.2)

            override_clean = override_number.strip().upper()
            apply_override = bool(override_clean and len(targets) == 1)

            for idx, (folder_clean, folder_diritem, video_item) in enumerate(targets):
                if idx > 0:
                    time.sleep(0.5)
                parsed = parse_file(video_item.name) or parse_file(f"{PurePosixPath(folder_clean).name}.mp4")
                if apply_override:
                    ov = parse_file(f"{override_clean}.mp4")
                    if parsed:
                        parsed.number = ov.number if ov else override_clean
                        if ov:
                            parsed.category = ov.category
                    else:
                        parsed = ov or ParsedFile(raw_name=video_item.name, number=override_clean, category="censored", ext=PurePosixPath(video_item.name).suffix or ".mp4")

                if not parsed:
                    msg = f"无法识别番号，请在“强制指定番号”中填写后重试: {video_item.name}"
                    logger.warning(f"[JavOrganizer] 手动重刮失败 ({folder_clean}): {msg}")
                    self._add_history("手动重刮", PurePosixPath(folder_clean).name, "", video_item.path, video_item.path, [], "", "失败", msg)
                    results.append({"dir": folder_clean, "file": video_item.name, "success": False, "reason": "unrecognized"})
                    continue

                meta = self._scraper.scrape(parsed, force_refresh=force_scrape)
                if not meta or meta.source == "local":
                    msg = f"未匹配到在线元数据 ({parsed.number})"
                    logger.warning(f"[JavOrganizer] 手动重刮失败 ({folder_clean}): {msg}")
                    self._add_history("手动重刮", parsed.number, "", video_item.path, video_item.path, [], "", "失败", msg)
                    results.append({"dir": folder_clean, "number": parsed.number, "success": False, "reason": "no_online_meta"})
                    continue

                src_title = meta.original_title or meta.title
                if parsed.category == "domestic":
                    from .translator import to_simplified
                    meta.title_zh = to_simplified(meta.title_zh or meta.title)
                    if meta.plot and not meta.plot_zh:
                        meta.plot_zh = to_simplified(meta.plot)
                else:
                    if src_title:
                        meta.title_zh = self._translator.translate_text(src_title, kind="title") or meta.title_zh
                    if getattr(self._translator, "plot_translate_mode", "follow_ai") == "off":
                        meta.plot_zh = ""
                    elif meta.plot:
                        meta.plot_zh = self._translator.translate_plot(meta.plot) or meta.plot_zh
                self._scraper.save_cache(meta)

                use_stem = PurePosixPath(video_item.name).stem
                use_crack_model = bool(self._config.get("watermark_crack_model", True))
                badges = self._filter_enabled_badges(parsed.get_watermark_badges(use_crack_model_badge=use_crack_model))

                with tempfile.TemporaryDirectory(prefix="javorg_man_") as td:
                    tmp = Path(td)
                    nfo_path = write_nfo(tmp, stem=use_stem, meta=meta, parsed=parsed)
                    files_to_upload = [nfo_path]

                    if refresh_artwork:
                        art_files = generate_artwork_files(
                            out_dir=tmp,
                            stem=use_stem,
                            cover_url=meta.cover_url,
                            poster_url=meta.poster_url,
                            badges=badges,
                            watermark_enabled=bool(self._config.get("watermark_enabled", True)),
                            watermark_style=str(self._config.get("watermark_style", "pill_row") or "pill_row"),
                            watermark_position=str(self._config.get("watermark_position", "top_left") or "top_left"),
                            watermark_thumb=bool(self._config.get("watermark_thumb", True)),
                            watermark_font=str(self._config.get("watermark_font", "pmzd") or "pmzd"),
                            watermark_custom_font=str(self._config.get("watermark_custom_font", "") or "").strip(),
                            proxy=str(self._config.get("proxy", "") or "").strip() or None,
                            use_mp_proxy=bool(self._config.get("use_mp_proxy", True)),
                        )
                        files_to_upload.extend(art_files.values())

                    with _U115_LOCK:
                        u115_oper = Cloud115Watcher.get_u115_oper(sc)
                        existing = {it.name: it for it in (sc.list_files(folder_diritem, recursion=False) or [])}
                        for gf in files_to_upload:
                            if gf.name in existing and u115_oper:
                                try:
                                    u115_oper.delete(existing[gf.name])
                                except Exception:
                                    pass
                            sc.upload_file(folder_diritem, gf, gf.name)

                    if bool(self._config.get("mirror_local_media", True)) and folder_clean.startswith("/媒体库"):
                        local_dir = Path(folder_clean)
                        local_dir.mkdir(parents=True, exist_ok=True)
                        for gf in files_to_upload:
                            shutil.copy2(gf, local_dir / gf.name)

                webhook_url = str(self._config.get("webhook_url", "") or "").strip()
                if webhook_url:
                    local_dir = Path(folder_clean)
                    has_strm = local_dir.is_dir() and any(f.suffix.lower() == ".strm" for f in local_dir.iterdir() if f.is_file())
                    if not has_strm:
                        self._send_webhook(webhook_url, video_item, folder_clean, target_diritem=folder_diritem)

                if sync_emby and bool(self._config.get("emby_refresh_enabled", True)):
                    self._refresh_emby(video_item, actors=meta.actors, meta=meta)

                self._add_history(
                    "手动重刮",
                    parsed.number,
                    meta.display_title,
                    video_item.path,
                    video_item.path,
                    badges,
                    "",
                    "成功",
                    f"源:{','.join(meta.sources_used)}",
                )
                logger.info(f"[JavOrganizer] 完成手动重刮 [{parsed.number}]: {folder_clean} (源={','.join(meta.sources_used)}, 有简介={bool(meta.display_plot)})")
                results.append(
                    {
                        "dir": folder_clean,
                        "number": parsed.number,
                        "success": True,
                        "title_zh": meta.display_title,
                        "plot_zh": meta.display_plot[:120],
                        "cover_url": meta.cover_url,
                        "sources_used": meta.sources_used,
                    }
                )

        ok_count = sum(1 for r in results if r.get("success"))
        return {"success": ok_count > 0 or len(results) == 0, "total": len(results), "ok": ok_count, "items": results}

    def api_manual_rescrape(
        self,
        dir_path: str = "",
        number: str = "",
        refresh_artwork: bool = True,
        sync_emby: bool = True,
        force_scrape: bool = True,
        sync: bool = False,
    ):
        target_dirs = (dir_path or "").strip() or str(self._config.get("manual_rescrape_dir", "") or "").strip()
        if not target_dirs:
            return {"success": False, "message": "请提供 115 目录路径 (dir_path)"}
        lines = [ln.strip() for ln in target_dirs.splitlines() if ln.strip()]
        if sync or len(lines) == 1:
            return self.run_manual_rescrape_dirs(
                target_dirs,
                override_number=number,
                refresh_artwork=refresh_artwork,
                sync_emby=sync_emby,
                force_scrape=force_scrape,
            )
        threading.Thread(
            target=self.run_manual_rescrape_dirs,
            args=(target_dirs,),
            kwargs={
                "override_number": number,
                "refresh_artwork": refresh_artwork,
                "sync_emby": sync_emby,
                "force_scrape": force_scrape,
            },
            daemon=True,
        ).start()
        return {"success": True, "async": True, "message": f"已启动后台手动重刮任务（共 {len(lines)} 个目录）"}

    def run_batch_retranslate(
        self,
        since: str = "2026-12-01 19:30:00",
        rescrape_missing_plot: bool = True,
        upload_115: bool = True,
        sync_emby: bool = True,
        reset_checkpoint: bool = False,
    ) -> Dict[str, Any]:
        """Batch re-translate organized movies using the current AI provider/key with checkpointing and 115 lock."""
        if not self._scraper or not self._translator:
            self.init_plugin(self._config)
        if self._translator.provider in ("off", "google") or not self._translator.api_key:
            return {"success": False, "message": "当前未配置有效的 AI 翻译引擎或 API Key"}

        if not self._batch_retranslate_lock.acquire(blocking=False):
            return {"success": False, "message": "已有批量重译任务正在运行中", "status": dict(self._batch_retranslate_status)}

        ckpt_file = self._data_dir / "retranslate_done.json"
        try:
            done_set: set[str] = set()
            if not reset_checkpoint and ckpt_file.exists():
                try:
                    raw_ckpt = json.loads(ckpt_file.read_text(encoding="utf-8"))
                    done_set = {str(x).upper() for x in (raw_ckpt.get("done") or [])}
                except Exception:
                    done_set = set()

            with sqlite3.connect(self._history_db) as conn:
                rows = conn.execute(
                    "SELECT number, dest_path, title, created_at FROM organize_history WHERE status='成功' AND created_at >= ? ORDER BY id DESC",
                    (since,),
                ).fetchall()

            seen_nums: set[str] = set()
            queue: List[Tuple[str, str, str, str]] = []
            for num, dest_path, old_title, created_at in rows:
                u_num = str(num or "").upper().strip()
                if not u_num or u_num in seen_nums:
                    continue
                seen_nums.add(u_num)
                if u_num not in done_set:
                    queue.append((u_num, str(dest_path or ""), str(old_title or ""), str(created_at or "")))

            status: Dict[str, Any] = {
                "running": True,
                "since": since,
                "total": len(queue),
                "done": 0,
                "skipped": 0,
                "failed": 0,
                "plots_recovered": 0,
                "already_checkpointed": len(done_set),
                "current": "",
                "recent_samples": [],
                "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._batch_retranslate_status = status
            logger.info(f"[JavOrganizer] 启动批量 AI 重译任务: 待处理={len(queue)} 部 (已完成断点={len(done_set)}, since={since})")

            sc = StorageChain()
            for idx, (u_num, dest_path, old_title, _) in enumerate(queue, 1):
                if not self._enabled:
                    break
                status["current"] = u_num
                dest_p = PurePosixPath(dest_path)
                use_stem = dest_p.stem or u_num
                folder_clean = "/" + str(dest_p.parent).strip("/")
                parsed = parse_file(dest_p.name) or ParsedFile(raw_name=u_num, number=u_num, category="censored")

                meta = self._scraper.get_cached(u_num)
                had_plot = bool(meta and meta.plot)
                if not meta or (rescrape_missing_plot and not meta.plot and (meta.category or parsed.category) in ("censored", "amateur")):
                    fresh = self._scraper.scrape(parsed, force_refresh=True)
                    if fresh:
                        meta = fresh
                        if not had_plot and meta.plot:
                            status["plots_recovered"] += 1

                if not meta or meta.source == "local":
                    status["skipped"] += 1
                    continue
                if (meta.category or parsed.category) == "domestic":
                    done_set.add(u_num)
                    status["skipped"] += 1
                    continue

                src_title = meta.original_title or meta.title or u_num
                title_zh, plot_zh, used_ai = self._translator.translate_title_and_plot(src_title, meta.plot)
                if not used_ai:
                    time.sleep(5)
                    title_zh, plot_zh, used_ai = self._translator.translate_title_and_plot(src_title, meta.plot)
                if not used_ai or not title_zh:
                    status["failed"] += 1
                    logger.warning(f"[JavOrganizer] 批量重译跳过 ({u_num}): AI 未返回有效译文")
                    continue

                meta.title_zh = title_zh
                if getattr(self._translator, "plot_translate_mode", "follow_ai") == "off":
                    meta.plot_zh = ""
                elif plot_zh:
                    meta.plot_zh = plot_zh
                self._scraper.save_cache(meta)

                with tempfile.TemporaryDirectory(prefix="javorg_bt_") as td:
                    nfo_path = write_nfo(Path(td), stem=use_stem, meta=meta, parsed=parsed)
                    if bool(self._config.get("mirror_local_media", True)) and folder_clean.startswith("/媒体库"):
                        local_dir = Path(folder_clean)
                        local_dir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(nfo_path, local_dir / nfo_path.name)

                    if upload_115:
                        with _U115_LOCK:
                            u115_oper = Cloud115Watcher.get_u115_oper(sc)
                            dir_item = sc.get_item(FileItem(storage="u115", path=folder_clean + "/")) or sc.get_item(
                                FileItem(storage="u115", path=folder_clean)
                            )
                            if dir_item:
                                existing = {it.name: it for it in (sc.list_files(dir_item, recursion=False) or [])}
                                if nfo_path.name in existing and u115_oper:
                                    try:
                                        u115_oper.delete(existing[nfo_path.name])
                                    except Exception:
                                        pass
                                sc.upload_file(dir_item, nfo_path, nfo_path.name)

                try:
                    with sqlite3.connect(self._history_db) as conn:
                        conn.execute(
                            "UPDATE organize_history SET title = ? WHERE number = ? AND status = '成功'",
                            (meta.display_title, u_num),
                        )
                        conn.commit()
                except Exception:
                    pass

                if sync_emby and bool(self._config.get("emby_refresh_enabled", True)):
                    self._sync_emby_item_metadata(
                        FileItem(storage="u115", path=dest_path, name=dest_p.name, type="file"),
                        meta,
                    )

                done_set.add(u_num)
                status["done"] += 1
                samples = status["recent_samples"]
                samples.append({"number": u_num, "old": old_title[:40], "new": meta.display_title[:45], "has_plot": bool(meta.display_plot)})
                if len(samples) > 10:
                    del samples[:-10]

                try:
                    ckpt_file.write_text(json.dumps({"done": sorted(done_set)}, ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass

                if status["done"] % 10 == 0 or status["done"] <= 3:
                    logger.info(
                        f"[JavOrganizer] 批量重译进度: {status['done']}/{status['total']} "
                        f"(失败={status['failed']}, 补全简介={status['plots_recovered']}) | 最新: {u_num} -> {meta.display_title[:36]}"
                    )
                time.sleep(1.2)

            status["running"] = False
            status["current"] = ""
            status["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            logger.info(
                f"[JavOrganizer] 批量 AI 重译完成: 成功={status['done']}, 跳过={status['skipped']}, "
                f"失败={status['failed']}, 补全简介={status['plots_recovered']}"
            )
            return {"success": True, **status}
        except Exception as e:
            logger.error(f"[JavOrganizer] 批量 AI 重译异常: {e}", exc_info=True)
            self._batch_retranslate_status["running"] = False
            self._batch_retranslate_status["error"] = str(e)
            return {"success": False, "message": str(e)}
        finally:
            self._batch_retranslate_status["running"] = False
            self._batch_retranslate_lock.release()

    def api_batch_retranslate(
        self,
        since: str = "2026-12-01 19:30:00",
        rescrape_missing_plot: bool = True,
        upload_115: bool = True,
        sync_emby: bool = True,
        status_only: bool = False,
        reset_checkpoint: bool = False,
    ):
        if status_only or self._batch_retranslate_status.get("running"):
            return {"success": True, "status": dict(self._batch_retranslate_status)}
        threading.Thread(
            target=self.run_batch_retranslate,
            kwargs={
                "since": since,
                "rescrape_missing_plot": rescrape_missing_plot,
                "upload_115": upload_115,
                "sync_emby": sync_emby,
                "reset_checkpoint": reset_checkpoint,
            },
            daemon=True,
        ).start()
        return {"success": True, "started": True, "message": f"已启动后台批量 AI 重译任务 (since={since})"}

    # ------------------------------------------------------------------
    # Dynamic 115 directory options for UI form
    # ------------------------------------------------------------------
    @staticmethod
    def _fetch_u115_dir_options() -> List[str]:
        global _U115_DIR_CACHE
        now = time.time()
        cached_ts, cached_opts = _U115_DIR_CACHE
        if cached_opts and (now - cached_ts) < 600:
            return list(cached_opts)

        opts = [
            "/媒体库/小姐姐/岛国AV/有码",
            "/媒体库/小姐姐/岛国AV/有码中字",
            "/媒体库/小姐姐/岛国AV/无码",
            "/媒体库/小姐姐/岛国AV/无码破解",
            "/媒体库/小姐姐/岛国AV/无码流出",
            "/媒体库/小姐姐/国产传媒",
            "/媒体库/小姐姐",
            "/云下载",
        ]
        if not _U115_LOCK.acquire(blocking=False):
            return list(cached_opts) if cached_opts else opts
        try:
            sc = StorageChain()
            for base in ("/媒体库", "/媒体库/小姐姐", "/媒体库/小姐姐/岛国AV"):
                it = sc.get_item(FileItem(storage="u115", path=base))
                if not it:
                    continue
                for sub in sc.list_files(it, recursion=False) or []:
                    if sub.type == "dir":
                        p = "/" + sub.path.strip("/")
                        if p not in opts:
                            opts.append(p)
            _U115_DIR_CACHE = (time.time(), list(opts))
        except Exception:
            pass
        finally:
            _U115_LOCK.release()
        return opts

    # ------------------------------------------------------------------
    # Vuetify UI Form & Detail Page
    # ------------------------------------------------------------------
    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        dir_options = self._fetch_u115_dir_options()
        return [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "enabled", "label": "启用插件"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "preserve_suffix", "label": "保留特征后缀 (-UC/-C)"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "mirror_local_media", "label": "镜像写入本地 /媒体库"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "use_mp_proxy", "label": "复用 MP 系统代理"}}],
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
                                        "component": "VTextField",
                                        "props": {
                                            "model": "proxy",
                                            "label": "自定义代理地址（关闭“复用 MP 系统代理”时生效）",
                                            "placeholder": "http://127.0.0.1:7890",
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
                                            "model": "watch_local_dirs",
                                            "label": "qB 成人下载目录（需与 MP 目录设置一致）",
                                            "placeholder": "/pt/小姐姐/",
                                            "hint": "由 MP 原生下载器监控触发：qB 下载完成后自动运行，非定时轮询",
                                            "persistentHint": True,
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
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VCombobox",
                                        "props": {
                                            "model": "target_115_root",
                                            "label": "115 默认上传目录（兜底目录，可下拉选择或手填）",
                                            "items": dir_options,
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
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "routing_rules",
                                            "label": "115 特征自动分流规则（每行：条件 => 115目标目录，支持 leak/uncensored/cracked/chinese/fc2/amateur/4k）",
                                            "rows": 3,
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
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "ai_provider",
                                            "label": "AI 翻译引擎",
                                            "items": [
                                                {"title": "Google Gemini (默认)", "value": "gemini"},
                                                {"title": "OpenAI / DeepSeek 兼容", "value": "openai"},
                                                {"title": "仅免费 Google 翻译", "value": "google"},
                                                {"title": "关闭翻译", "value": "off"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VCombobox",
                                        "props": {
                                            "model": "ai_model",
                                            "label": "AI 模型",
                                            "autocomplete": "off",
                                            "items": ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-4-argon", "deepseek-chat"],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "ai_api_key",
                                            "label": "Gemini / AI API Key（留空用免费翻译）",
                                            "type": "password",
                                            "autocomplete": "new-password",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "ai_base_url",
                                            "label": "AI 自定义 Base URL（可选）",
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
                                            "model": "plot_translate_mode",
                                            "label": "影片简介翻译选项",
                                            "items": [
                                                {"title": "跟随 AI 引擎翻译简介（默认）", "value": "follow_ai"},
                                                {"title": "仅用免费 Google 翻译简介（省 AI 额度）", "value": "google"},
                                                {"title": "保留原版简介（不翻译）", "value": "off"},
                                            ],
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
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "watermark_enabled", "label": "封面角标水印"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "watermark_style",
                                            "label": "水印风格",
                                            "items": [
                                                {"title": s["title"], "value": s["id"]}
                                                for s in WATERMARK_STYLES
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "watermark_position",
                                            "label": "水印位置",
                                            "items": [
                                                {"title": "左上角", "value": "top_left"},
                                                {"title": "右上角", "value": "top_right"},
                                                {"title": "左下角", "value": "bottom_left"},
                                                {"title": "右下角", "value": "bottom_right"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "watermark_thumb", "label": "缩略图同步打水印"}}],
                            },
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
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "watermark_crack_model",
                                            "label": "启用破解模型角标（开: LTX等，关: 统一「破解」）",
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
                                            "model": "watermark_font",
                                            "label": "角标字体",
                                            "items": [
                                                {"title": f["title"], "value": f["id"]}
                                                for f in WATERMARK_FONTS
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
                                        "component": "VCombobox",
                                        "props": {
                                            "model": "watermark_custom_font",
                                            "label": "自定义字体路径（选择「自定义字体」时生效）",
                                            "items": list_custom_font_files(),
                                            "placeholder": "/config/plugins/JavOrganizer/fonts/myfont.ttf",
                                            "hint": "支持容器内 .ttf/.otf/.ttc 路径；也可将字体放入 NAS 的 /docker/mpv2/config/plugins/JavOrganizer/fonts/ 后下拉选择",
                                            "persistentHint": True,
                                            "clearable": True,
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
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "text": "角标实时预览：切换上方水印风格、位置、角标字体或填写自定义字体路径后，下方预览图会实时刷新；点击卡片可直接选中风格。",
                                        },
                                    }
                                ],
                            },
                            *[
                                {
                                    "component": "VCol",
                                    "props": {"cols": 6, "sm": 4, "md": 2},
                                    "content": [
                                        {
                                            "component": "VCard",
                                            "props": {
                                                "variant": "outlined",
                                                "color": "{{ (model.watermark_style || 'pill_row') === '" + s["id"] + "' ? 'primary' : '' }}",
                                                "class": "pa-2 text-center",
                                                "style": "cursor: pointer;",
                                                "onClick": "() => { model.watermark_style = '" + s["id"] + "' }",
                                            },
                                            "content": [
                                                {
                                                    "component": "VImg",
                                                    "props": {
                                                        "src": "{{ '/api/v1/plugin/JavOrganizer/watermark_preview?style="
                                                        + s["id"]
                                                        + "&position=' + encodeURIComponent(model.watermark_position || 'top_left') + '&font=' + encodeURIComponent(model.watermark_font || 'pmzd') + '&custom_font=' + encodeURIComponent(model.watermark_custom_font || '') + '&crack_model=' + (model.watermark_crack_model === false ? '0' : '1') }}",
                                                        "aspectRatio": "2/3",
                                                        "cover": True,
                                                        "class": "rounded mb-1",
                                                    },
                                                },
                                                {
                                                    "component": "div",
                                                    "props": {"class": "text-caption font-weight-medium"},
                                                    "text": s["title"],
                                                },
                                            ],
                                        }
                                    ],
                                }
                                for s in WATERMARK_STYLES
                            ],
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "sub_enabled", "label": "同步下载中文字幕"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "sub_thunder", "label": "迅雷 CID/番号字幕"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "sub_subtitlecat", "label": "SubtitleCat 字幕"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "sub_translate_foreign", "label": "Gemini 翻译日/英字幕"}}],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "cloud115_enabled", "label": "启用 115 转存监控"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "cloud115_mode",
                                            "label": "115 转存整理方式",
                                            "items": [
                                                {"title": "云端秒移 (move)", "value": "move"},
                                                {"title": "云端复制 (copy)", "value": "copy"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {"model": "cloud115_interval", "label": "115 监控间隔(分钟)", "type": "number"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "cloud115_clean_empty", "label": "移动后清理空目录"}}],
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
                                        "component": "VCombobox",
                                        "props": {
                                            "model": "cloud115_watch_dirs",
                                            "label": "115 转存监控目录（自定义，支持逗号分隔多个）",
                                            "items": dir_options,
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
                                            "model": "cloud115_exclude_dirs",
                                            "label": "115 监控排除子目录（逗号分隔）",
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
                                        "component": "VTextField",
                                        "props": {
                                            "model": "cloud115_cookie",
                                            "label": "115 Cookie（可选，填则优先监听 115 生活事件）",
                                            "type": "password",
                                            "autocomplete": "new-password",
                                            "placeholder": "CID=xxx; KID=xxx; SEID=xxx; UID=xxx",
                                            "hint": "格式示例：CID=xxx; KID=xxx; SEID=xxx; UID=xxx（多余空格会自动清理）",
                                            "persistentHint": True,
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
                                            "model": "javdb_cookie",
                                            "label": "JavDB Cookie（可选）",
                                            "type": "password",
                                            "autocomplete": "new-password",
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
                                        "component": "VTextField",
                                        "props": {
                                            "model": "webhook_url",
                                            "label": "OneSTRM Webhook 补发地址",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "emby_refresh_enabled", "label": "自动刷新 Emby"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {"model": "emby_refresh_delay", "label": "Emby 刷新延迟(秒)", "type": "number"},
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
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "text": "手动识别与重新刮削（115 目录补救）：填写 115 影片目录（支持单个目录或父目录批量，一行一个），开启“保存后立即执行手动重刮”并保存，即可重新刮削元数据、生成封面与 NFO 上传到 115 并同步更新 Emby（无需重新下载）。",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 8},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "manual_rescrape_dir",
                                            "label": "待重新刮削的 115 目录（单部目录或父目录批量，一行一个）",
                                            "placeholder": "/媒体库/小姐姐/岛国AV/无码破解/ABF-399",
                                            "rows": 2,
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
                                            "model": "manual_rescrape_number",
                                            "label": "强制指定番号（可选，单目录识别失败时填写）",
                                            "placeholder": "留空自动识别，如 ABF-399",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [{"component": "VSwitch", "props": {"model": "manual_rescrape_refresh_artwork", "label": "重下封面并重绘角标"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [{"component": "VSwitch", "props": {"model": "manual_rescrape_sync_emby", "label": "同步刷新 Emby 与女优头像"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [{"component": "VSwitch", "props": {"model": "manual_rescrape_run_once", "label": "保存后立即执行手动重刮"}}],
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
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "text": "馒头 LTX 滚动批量下载与防爆盘自动删种：复用 MP 已配置的馒头 API Key 与 qB，按同时下载上限滚动推种；整理入库 115 后延迟自动删种释放空间（不影响 115 已有旧片重下）。",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "mteam_enabled", "label": "启用馒头自动滚动拉取"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "mteam_run_once", "label": "保存后立即拉取一批"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "mteam_only_free", "label": "仅限 Free / 站免种子"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "mteam_only_chinese", "label": "仅限中字标签/标题"}}],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "mteam_keyword", "label": "馒头搜索关键词"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "mteam_max_active", "label": "qB 最大同时下载数", "type": "number"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "mteam_batch_limit", "label": "单轮最多推送部数", "type": "number"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "mteam_min_seeders", "label": "最少做种数", "type": "number"}}],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "mteam_max_size_gb", "label": "单部体积上限(GB,0不限)", "type": "number"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "mteam_min_free_gb", "label": "/pt 最低剩余空间(GB)", "type": "number"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VSwitch", "props": {"model": "qb_auto_delete_enabled", "label": "整理完成后自动删种"}}],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [{"component": "VTextField", "props": {"model": "qb_auto_delete_delay", "label": "整理后延迟删种(分钟)", "type": "number"}}],
                            },
                        ],
                    },
                ],
            }
        ], {
            "enabled": False,
            "preserve_suffix": True,
            "mirror_local_media": True,
            "use_mp_proxy": True,
            "proxy": "",
            "watch_local_dirs": "/pt/小姐姐/",
            "target_115_root": DEFAULT_TARGET_ROOT,
            "routing_rules": DEFAULT_ROUTING_RULES,
            "ai_provider": "gemini",
            "ai_model": DEFAULT_GEMINI_MODEL,
            "ai_api_key": "",
            "ai_base_url": "",
            "plot_translate_mode": "follow_ai",
            "watermark_enabled": True,
            "watermark_style": "pill_row",
            "watermark_position": "top_left",
            "watermark_thumb": True,
            "watermark_crack_model": True,
            "watermark_font": "pmzd",
            "watermark_custom_font": "",
            "sub_enabled": True,
            "sub_thunder": True,
            "sub_subtitlecat": True,
            "sub_translate_foreign": False,
            "sub_auto_badge": True,
            "local_sub_dir": "",
            "cloud115_enabled": True,
            "cloud115_mode": "move",
            "cloud115_interval": 3,
            "cloud115_clean_empty": True,
            "cloud115_watch_dirs": "/云下载",
            "cloud115_exclude_dirs": "remux,4k特效remux,纪录片,种子文件",
            "cloud115_cookie": "",
            "javdb_cookie": "",
            "webhook_url": "",
            "emby_refresh_enabled": True,
            "emby_refresh_delay": 10,
            "manual_rescrape_dir": "",
            "manual_rescrape_number": "",
            "manual_rescrape_refresh_artwork": True,
            "manual_rescrape_sync_emby": True,
            "manual_rescrape_run_once": False,
            "mteam_enabled": False,
            "mteam_run_once": False,
            "mteam_keyword": "LTX",
            "mteam_only_free": True,
            "mteam_only_chinese": False,
            "mteam_max_active": 5,
            "mteam_batch_limit": 5,
            "mteam_min_seeders": 2,
            "mteam_max_size_gb": 15,
            "mteam_min_free_gb": 100,
            "mteam_interval": 5,
            "mteam_max_pages": 20,
            "qb_auto_delete_enabled": True,
            "qb_auto_delete_delay": 5,
        }

    def get_page(self) -> List[dict]:
        rows = self._get_history(limit=30)
        trs = []
        for r in rows:
            trs.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": r.get("created_at", "")},
                        {"component": "td", "text": r.get("entry_type", "")},
                        {"component": "td", "text": r.get("number", "")},
                        {"component": "td", "text": (r.get("title") or "")[:36]},
                        {"component": "td", "text": r.get("badges", "")},
                        {"component": "td", "text": r.get("subtitle_source", "") or "-"},
                        {"component": "td", "text": r.get("dest_path", "")},
                        {"component": "td", "text": r.get("status", "")},
                    ],
                }
            )
        if not trs:
            trs.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 8, "class": "text-center"},
                            "text": "暂无整理记录，等待 qB 下载完成或 115 转存触发...",
                        }
                    ],
                }
            )
        return [
            {
                "component": "VRow",
                "content": [
                    {
                        "component": "VCol",
                        "props": {"cols": 12},
                        "content": [
                            {
                                "component": "VTable",
                                "props": {"hover": True},
                                "content": [
                                    {
                                        "component": "thead",
                                        "content": [
                                            {
                                                "component": "tr",
                                                "content": [
                                                    {"component": "th", "text": "时间"},
                                                    {"component": "th", "text": "入口"},
                                                    {"component": "th", "text": "番号"},
                                                    {"component": "th", "text": "中文标题"},
                                                    {"component": "th", "text": "角标"},
                                                    {"component": "th", "text": "字幕"},
                                                    {"component": "th", "text": "115 目标路径"},
                                                    {"component": "th", "text": "状态"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": trs},
                                ],
                            }
                        ],
                    }
                ],
            }
        ]

    def stop_service(self):
        pass
