"""MoviePilot V3 适配入口。"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.interval import IntervalTrigger
from app.schemas import MediaInfo, RefreshMediaItem, TransferInfo
from app.schemas.types import EventType, MediaImageType, MediaSource, MediaType, MessageType
from app.sdk.events import Event, eventmanager
from app.sdk.logging import logger
from app.sdk.media import MetaInfoPath, resolve_media_identity
from app.sdk.network import WebUtils
from app.sdk.plugin import _PluginBase
from app.sdk.services import MediaServerHelper

from .core import MediaServerNotifyCore, build_library_records, merge_ip_location


class MediaServerManager(MediaServerNotifyCore, _PluginBase):
    """支持按事件类型自定义字段的媒体服务器通知。"""

    plugin_name = "媒体库管理"
    plugin_desc = "媒体库通知（自定义模板预览）、入库自动刷新海报墙与定时元数据刷新。"
    plugin_icon = "mediaplay.png"
    plugin_version = "3.0.6"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "mediaservermanager_"
    plugin_order = 14
    auth_level = 1

    _notification_type = MessageType.MediaServer

    def __init__(self) -> None:
        _PluginBase.__init__(self)
        self._initialize_core()

    @eventmanager.register(EventType.WebhookMessage)
    def send(self, event: Event) -> None:
        self.handle_webhook(event)

    def get_service(self) -> List[Dict[str, Any]]:
        services: List[Dict[str, Any]] = []
        if self._enabled and getattr(self, "_meta_refresh_enabled", False) and int(getattr(self, "_meta_refresh_interval", 0) or 0) > 0:
            services.append({
                "id": "MediaServerManagerMetaRefresh",
                "name": "媒体库元数据定时刷新",
                "trigger": IntervalTrigger(hours=max(1, int(self._meta_refresh_interval))),
                "func": self.run_meta_refresh,
                "kwargs": {},
            })
        return services

    @eventmanager.register(EventType.TransferComplete)
    def refresh(self, event: Event) -> None:
        """入库完成后自动防抖刷新媒体库海报墙。"""
        if not self._enabled or not getattr(self, "_refresh_enabled", True):
            return
        event_info: dict = getattr(event, "event_data", None) or {}
        if not event_info:
            return
        services = self._services(
            name_filters=getattr(self, "_refresh_mediaservers", None) or self._mediaservers or None
        )
        if not services:
            return
        transferinfo: TransferInfo = event_info.get("transferinfo")
        if not transferinfo or not transferinfo.target_diritem or not transferinfo.target_diritem.path:
            return
        mediainfo: MediaInfo = event_info.get("mediainfo")
        if not mediainfo:
            return

        def debounce_delay(duration: float) -> bool:
            with self._refresh_lock:
                self._end_time = time.time() + float(duration)
                if self._in_delay:
                    return False
                self._in_delay = True

            def end_time() -> float:
                with self._refresh_lock:
                    return self._end_time

            while time.time() < end_time():
                time.sleep(1)
            with self._refresh_lock:
                self._in_delay = False
            return True

        item = RefreshMediaItem(
            title=mediainfo.title,
            year=mediainfo.year,
            type=mediainfo.type,
            category=mediainfo.category,
            target_path=Path(transferinfo.target_diritem.path),
        )
        delay = int(getattr(self, "_refresh_delay", 0) or 0)
        if delay > 0:
            logger.info(f"[MediaServerManager] 延迟 {delay} 秒后刷新媒体库...")
            with self._refresh_lock:
                self._pending_items.append(item)
            if not debounce_delay(delay):
                return
            with self._refresh_lock:
                items = list(self._pending_items)
                self._pending_items = []
        else:
            items = [item]

        target_libs = self._parse_target_libs(getattr(self, "_refresh_libraries", ""))
        for name, service in services.items():
            inst = service.instance
            service_items = items
            if target_libs and hasattr(inst, "get_librarys"):
                try:
                    libs = inst.get_librarys() or []
                    matched_libs = [
                        lib for lib in libs
                        if str(getattr(lib, "name", None) or (lib.get("name") if isinstance(lib, dict) else "")).strip().casefold() in target_libs
                    ]
                    if not matched_libs:
                        continue
                    lib_paths: List[str] = []
                    for lib in matched_libs:
                        raw_path = getattr(lib, "path", None) or (lib.get("path") if isinstance(lib, dict) else None)
                        raw_paths = getattr(lib, "paths", None) or (lib.get("paths") if isinstance(lib, dict) else None)
                        if isinstance(raw_path, str) and raw_path.strip():
                            lib_paths.append(raw_path.rstrip("/"))
                        elif isinstance(raw_path, list):
                            lib_paths.extend(str(p).rstrip("/") for p in raw_path if str(p).strip())
                        if isinstance(raw_paths, list):
                            lib_paths.extend(str(p).rstrip("/") for p in raw_paths if str(p).strip())
                    if lib_paths:
                        service_items = [
                            it for it in items
                            if any(str(it.target_path).startswith(lp) for lp in lib_paths)
                        ]
                        if not service_items:
                            continue
                except Exception as err:
                    logger.debug(f"[MediaServerManager] 过滤 {name} 媒体库失败，回退为直接刷新：{err}")
            if hasattr(inst, "refresh_library_by_items"):
                inst.refresh_library_by_items(service_items)
            elif hasattr(inst, "refresh_root_library"):
                inst.refresh_root_library()
            else:
                logger.warning(f"[MediaServerManager] {name} 不支持刷新")

    def run_meta_refresh(self) -> None:
        """执行媒体库元数据刷新（支持 missing/full 模式与指定媒体库名称）。"""
        if not self._enabled:
            return
        services = self._services(
            name_filters=getattr(self, "_meta_refresh_mediaservers", None) or self._mediaservers or None
        )
        if not services:
            return
        target_libs = self._parse_target_libs(getattr(self, "_meta_refresh_libraries", ""))
        full_mode = str(getattr(self, "_meta_refresh_mode", "missing") or "missing").lower() == "full"
        for name, service in services.items():
            inst = service.instance
            try:
                if service.type in ("emby", "jellyfin") and hasattr(inst, "post_data"):
                    libs = inst.get_librarys() or []
                    matched = []
                    for lib in libs:
                        lib_id = getattr(lib, "id", None) or (lib.get("id") if isinstance(lib, dict) else None)
                        lib_name = getattr(lib, "name", None) or (lib.get("name") if isinstance(lib, dict) else "")
                        if not lib_id:
                            continue
                        if target_libs and str(lib_name).strip().casefold() not in target_libs:
                            continue
                        matched.append((lib_id, lib_name))
                    if matched:
                        mode_str = "FullRefresh" if full_mode else "Default"
                        rep_str = "true" if full_mode else "false"
                        for lib_id, lib_name in matched:
                            url = (
                                f"[HOST]Items/{lib_id}/Refresh?Recursive=true"
                                f"&MetadataRefreshMode={mode_str}&ImageRefreshMode={mode_str}"
                                f"&ReplaceAllMetadata={rep_str}&ReplaceAllImages={rep_str}&api_key=[APIKEY]"
                            )
                            inst.post_data(url=url)
                            logger.info(f"[MediaServerManager] 已触发 {name}「{lib_name}」元数据刷新 (mode={self._meta_refresh_mode})")
                        continue
                if hasattr(inst, "refresh_root_library"):
                    inst.refresh_root_library()
                    logger.info(f"[MediaServerManager] 已触发 {name} 根媒体库刷新")
            except Exception as err:
                logger.warning(f"[MediaServerManager] 触发 {name} 元数据刷新失败：{err}")

    @staticmethod
    def _parse_target_libs(raw_libs: Any) -> set[str]:
        if isinstance(raw_libs, list):
            return {str(x).strip().casefold() for x in raw_libs if str(x).strip()}
        return {
            x.strip().casefold()
            for x in str(raw_libs or "").split(",")
            if x.strip()
        }

    def _server_options(self) -> List[Dict[str, str]]:
        try:
            return [
                {"title": config.name, "value": config.name}
                for config in MediaServerHelper().get_configs().values()
            ]
        except Exception as error:
            logger.debug(f"读取媒体服务器配置失败：{error}")
            return []

    def _services(self, channel: Optional[str] = None, name_filters: Optional[List[str]] = None) -> dict:
        try:
            resolved_filters = (
                name_filters
                if name_filters is not None
                else (getattr(self, "_notify_mediaservers", None) or self._mediaservers or None)
            )
            return MediaServerHelper().get_services(
                type_filter=channel,
                name_filters=resolved_filters,
            ) or {}
        except Exception as error:
            logger.debug(f"读取媒体服务器实例失败：{error}")
            return {}

    def _service_allowed(self, info: Any) -> bool:
        services = self._services(getattr(info, "channel", None))
        server_name = getattr(info, "server_name", None)
        return bool(services and (not server_name or server_name in services))

    def _service(self, server_name: Optional[str], channel: Optional[str] = None) -> Any:
        services = self._services(channel)
        if server_name and server_name in services:
            return services[server_name]
        return next(iter(services.values()), None)

    def _discover_libraries(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for server_name, service_info in self._services().items():
            try:
                instance = service_info.instance
                libraries = instance.get_librarys() or []
                virtual_libraries = []
                for method_name in ("get_emby_virtual_folders", "get_jellyfin_virtual_folders"):
                    method = getattr(instance, method_name, None)
                    if callable(method):
                        virtual_libraries = method() or []
                        break
            except Exception as error:
                logger.debug(f"读取 {server_name} 媒体库失败：{error}")
                continue
            records.extend(build_library_records(server_name, libraries, virtual_libraries))
        return records

    @staticmethod
    def _names(values: Any, limit: int = 5) -> str:
        if not isinstance(values, list):
            return str(values or "")
        names = []
        for value in values[:limit]:
            if isinstance(value, dict):
                name = value.get("name") or value.get("iso_3166_1")
            else:
                name = value
            if name:
                names.append(str(name))
        return "、".join(names)

    def _resolve_identity(self, info: Any) -> Tuple[Optional[MediaSource], Optional[str]]:
        source, media_id = resolve_media_identity(media=info)
        if source and media_id:
            return source, str(media_id)
        # 删除后已无法回查条目，直接使用 Webhook 保留的 ProviderIds。
        provider_ids = self._raw_item(info).get("ProviderIds") or {}
        if isinstance(provider_ids, dict) and provider_ids.get("Tmdb"):
            return MediaSource.TMDB, str(provider_ids["Tmdb"])
        item_path = getattr(info, "item_path", None)
        if item_path:
            source, media_id = resolve_media_identity(media=MetaInfoPath(Path(str(item_path))))
            if source and media_id:
                return source, str(media_id)
        service_info = self._service(
            getattr(info, "server_name", None), getattr(info, "channel", None)
        )
        item_id = getattr(info, "item_id", None)
        if service_info and item_id:
            try:
                media_item = service_info.instance.get_iteminfo(item_id)
                source, media_id = resolve_media_identity(media=media_item)
                if source and media_id:
                    return source, str(media_id)
            except Exception as error:
                logger.debug(f"从媒体服务器解析媒体身份失败：{error}")
        return None, None

    def _enrich_context(self, info: Any, context: Dict[str, Any]) -> None:
        action = str(context.get("_action") or "")
        if context.get("ip") and self._field_enabled(action, "ip"):
            try:
                location = WebUtils.get_location(str(context["ip"]))
                if location:
                    context["ip"] = merge_ip_location(context["ip"], location)
            except Exception as error:
                logger.debug(f"查询 IP 归属地失败：{error}")

        if action in {"auth_success", "auth_failed", "test"}:
            return

        source, media_id = self._resolve_identity(info)
        if not source or not media_id:
            return
        context["media_source"] = source.value if hasattr(source, "value") else str(source)
        context["media_id"] = media_id
        if source != MediaSource.TMDB:
            return
        kind = MediaType.MOVIE if str(getattr(info, "item_type", "")) == "MOV" else MediaType.TV
        context["tmdb_url"] = (
            f"https://www.themoviedb.org/movie/{media_id}"
            if kind == MediaType.MOVIE else f"https://www.themoviedb.org/tv/{media_id}"
        )
        pref_img = str(getattr(self, "_image_type", "auto") or "auto").lower()
        if pref_img == "poster":
            tmdb_img_types = (MediaImageType.Poster, MediaImageType.Backdrop)
        elif pref_img == "backdrop":
            tmdb_img_types = (MediaImageType.Backdrop, MediaImageType.Poster)
        else:
            tmdb_img_types = (MediaImageType.Poster,) if kind == MediaType.MOVIE else (
                MediaImageType.Backdrop, MediaImageType.Poster,
            )
        self._enrich_tmdb_image(
            info, context, media_id, kind,
            image_types=tmdb_img_types,
        )
        if not any(self._field_enabled(action, field) for field in (
            "rating", "region", "actors", "overview",
        )):
            return

        # TMDB ID 指向剧集本身，通知标题也应始终使用剧名。
        # 不再用季详情覆盖剧集标题，否则会显示成“第 1 季”。
        tmdb = self.chain.tmdb_info(tmdbid=media_id, mtype=kind) or {}
        title = tmdb.get("title") or tmdb.get("name")
        year = str(tmdb.get("release_date") or tmdb.get("first_air_date") or "")[:4]
        context["title"] = title or context["title"]
        context["year"] = year or context["year"]
        context["display_name"] = (
            f"{context['title']} ({context['year']})" if context.get("year") else context["title"]
        )
        context["overview"] = context.get("overview") or tmdb.get("overview") or ""
        vote = tmdb.get("vote_average")
        if vote not in (None, "", 0):
            context["rating"] = f"{float(vote):.1f}/10"
        credits = tmdb.get("credits") or {}
        context["actors"] = self._names(credits.get("cast") if isinstance(credits, dict) else [], 5)
        context["region"] = self._names(
            tmdb.get("production_countries") or tmdb.get("origin_country") or [], 3
        )

    @staticmethod
    def _log_debug(message: str) -> None:
        logger.debug(message)

    @staticmethod
    def _log_error(message: str) -> None:
        logger.error(message, exc_info=True)
