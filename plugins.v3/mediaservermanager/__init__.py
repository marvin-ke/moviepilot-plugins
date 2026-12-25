"""MoviePilot V3 适配入口。"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

from apscheduler.triggers.combining import OrTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from app.schemas.types import MessageType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase
from app.sdk.services import MediaServerHelper

try:
    from app.core.event import Event, eventmanager
except ImportError:
    Event = Any  # type: ignore

    class _NoopEventManager:
        @staticmethod
        def register(*_a: Any, **_kw: Any):
            return lambda fn: fn

    eventmanager = _NoopEventManager()

try:
    from app.schemas.types import EventType
except ImportError:
    class EventType:  # type: ignore
        TransferComplete = "transfer.complete"
        PluginAction = "plugin.action"

from . import core
from .core import MediaServerMetaCore, build_library_records  # noqa: F401

_RUN_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()


class MediaServerManager(MediaServerMetaCore, _PluginBase):
    """媒体库元数据定时/按需/事件增量刷新插件。"""

    plugin_name = "元数据刷新"
    plugin_desc = "定时或按入库事件增量刷新 Emby / Jellyfin / Plex 缺失元数据，支持大库游标巡检与冷却防重。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/MediaServerManager.png"
    plugin_version = "3.1.10"
    NOTIFY_BANNER_IMAGE = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/MediaServerManagerBanner.jpg?v=3.0.11"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "mediaservermanager_"
    plugin_order = 14
    auth_level = 1

    _ITEM_FIELDS = (
        "DateCreated,SeriesName,SeriesId,ParentIndexNumber,IndexNumber,"
        "Overview,ImageTags,BackdropImageTags,ProviderIds"
    )

    def __init__(self) -> None:
        _PluginBase.__init__(self)
        self._initialize_core()

    @staticmethod
    def _clear_stop_event() -> None:
        _STOP_EVENT.clear()

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return [
            {
                "cmd": "/meta_refresh",
                "event": EventType.PluginAction,
                "desc": "立即刷新媒体库元数据",
                "category": "媒体库",
                "data": {"action": "meta_refresh"},
            },
            {
                "cmd": "/meta_status",
                "event": EventType.PluginAction,
                "desc": "查看元数据刷新统计",
                "category": "媒体库",
                "data": {"action": "meta_status"},
            },
        ]

    @eventmanager.register(EventType.PluginAction)
    def on_plugin_action(self, event: Event) -> None:
        """处理 MoviePilot 机器人 /meta_refresh 与 /meta_status 命令（复用系统 TG Bot，不产生 getUpdates 冲突）。"""
        if not event:
            return
        event_data = getattr(event, "event_data", None) or {}
        action = str(event_data.get("action") or "").strip()
        if action not in ("meta_refresh", "meta_status"):
            return
        channel = event_data.get("channel")
        source = event_data.get("source")
        user = event_data.get("user")

        def _reply(title: str, text: str) -> None:
            tg_tok = str(getattr(self, "_tg_bot_token", "") or "").strip()
            tg_cid = str(getattr(self, "_tg_chat_id", "") or "").strip()
            if (event_data.get("reply_via_tg") or not channel) and tg_tok and tg_cid:
                try:
                    import requests as _req
                    tg_text = core.truncate_telegram_text(f"{title}\n{text}")
                    resp = _req.post(
                        f"https://api.telegram.org/bot{tg_tok}/sendMessage",
                        json={"chat_id": tg_cid, "text": tg_text},
                        proxies=self._resolve_proxies(),
                        timeout=20,
                    )
                    if resp.status_code == 200 and resp.json().get("ok"):
                        return
                    logger.warning(f"[MediaServerManager] TG 命令回复返回异常（{resp.status_code}），回退到 MP 通知")
                except Exception as tg_err:
                    logger.warning(f"[MediaServerManager] TG 命令回复失败（{tg_err}），回退到 MP 通知")
            try:
                self.post_message(
                    channel=channel,
                    source=source,
                    userid=user,
                    mtype=MessageType.MediaServer,
                    title=title,
                    text=text,
                )
            except Exception as err:
                logger.warning(f"[MediaServerManager] 回复命令消息失败：{err}")

        if action == "meta_status":
            payload = self._build_status_payload()
            st = payload.get("stats") or {}
            running_str = "运行中" if _RUN_LOCK.locked() else "空闲"
            lines = [
                f"状态：{running_str}",
                f"累计运行：{st.get('total_runs', 0)} 次",
                f"累计刷新：{st.get('total_refreshed', 0)} 项",
                f"跳过完整/冷却：{st.get('total_skipped', 0)} 项",
                f"冷却缓存/游标：{payload.get('cooldown_count', 0)} / {payload.get('cursor_count', 0)}",
                f"上次运行：{st.get('last_run_at') or '暂无记录'}",
            ]
            history = payload.get("history") or []
            if history:
                latest = history[0]
                lines.append(f"最近一次：{latest.get('trigger', '')} · {latest.get('mode', '')} · {latest.get('summary', '')}")
            _reply("📊 元数据刷新状态", "\n".join(lines))
            return

        if not self._enabled:
            _reply("⚠️ 元数据刷新未启用", "插件当前处于停用状态，请先在 MoviePilot 插件设置中启用。")
            return
        if _RUN_LOCK.locked():
            _reply("⏳ 刷新任务运行中", "上一轮元数据刷新仍在执行中，请稍后再试。")
            return
        threading.Thread(
            target=self.run_meta_refresh,
            kwargs={"trigger_source": "TG 命令"},
            daemon=True,
        ).start()
        _reply("🚀 已触发元数据刷新", "后台正在执行一轮元数据刷新，完成后会按配置发送汇总通知。")

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/status",
                "endpoint": self.api_status,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取刷新运行统计与历史",
                "description": "返回累计统计、最近运行记录及冷却/游标数量",
            },
            {
                "path": "/run_now",
                "endpoint": self.api_run_now,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "立即执行一次元数据刷新",
                "description": "在后台触发一轮媒体库元数据刷新",
            },
            {
                "path": "/clear_history",
                "endpoint": self.api_clear_history,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "清空元数据刷新历史",
                "description": "清空运行历史与累计统计数据",
            },
            {
                "path": "/clear_cooldown",
                "endpoint": self.api_clear_cooldown,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "清空冷却缓存与巡检游标",
                "description": "清空缺项刷新冷却缓存与轻量巡检游标",
            },
        ]

    def api_status(self) -> Dict[str, Any]:
        payload = self._build_status_payload()
        payload["running"] = _RUN_LOCK.locked()
        return {"success": True, **payload}

    def api_run_now(self) -> Dict[str, Any]:
        if not self._enabled:
            return {"success": False, "message": "插件未启用，请先在设置中启用插件"}
        if _RUN_LOCK.locked():
            return {"success": False, "message": "已有刷新任务正在执行中，请稍候"}
        threading.Thread(
            target=self.run_meta_refresh,
            kwargs={"trigger_source": "面板手动触发"},
            daemon=True,
        ).start()
        return {"success": True, "message": "已提交后台元数据刷新任务"}

    def api_clear_history(self) -> Dict[str, Any]:
        self.save_data("history", [])
        self.save_data("stats", {})
        return {"success": True, "message": "已清空运行历史与统计"}

    def api_clear_cooldown(self) -> Dict[str, Any]:
        self.save_data("cooldown", {})
        self.save_data("scan_cursors", {})
        return {"success": True, "message": "已清空冷却缓存与巡检游标"}

    def _build_meta_refresh_trigger(self) -> Optional[Any]:
        """构建定时元数据刷新触发器：优先解析指定时间（HH:MM 列表）或 5 位 Cron，留空则回退间隔小时。"""
        spec = core.parse_schedule_spec(self._meta_refresh_cron, self._meta_refresh_interval)
        if not spec:
            if self._meta_refresh_cron:
                logger.warning(f"【元数据刷新】定时执行时间/Cron 格式无效（{self._meta_refresh_cron}），且未设置有效间隔小时")
            return None
        kind, val = spec
        if kind == "times":
            if len(val) == 1:
                return CronTrigger(hour=val[0][0], minute=val[0][1])
            if len({m for _, m in val}) == 1:
                return CronTrigger(hour=",".join(str(h) for h, _ in val), minute=val[0][1])
            return OrTrigger([CronTrigger(hour=h, minute=m) for h, m in val])
        if kind == "cron":
            try:
                return CronTrigger.from_crontab(val)
            except Exception as err:
                logger.warning(f"【元数据刷新】CronTrigger 解析失败（{val}）：{err}")
                if self._meta_refresh_interval > 0:
                    return IntervalTrigger(hours=max(1, self._meta_refresh_interval))
                return None
        if kind == "interval":
            return IntervalTrigger(hours=val)
        return None

    def get_service(self) -> List[Dict[str, Any]]:
        services: List[Dict[str, Any]] = []
        if self._enabled and getattr(self, "_meta_refresh_enabled", False):
            trigger = self._build_meta_refresh_trigger()
            if trigger is not None:
                services.append({
                    "id": "MediaServerManagerMetaRefresh",
                    "name": "媒体库元数据定时刷新",
                    "trigger": trigger,
                    "func": self.run_meta_refresh,
                    "kwargs": {"trigger_source": "定时任务"},
                })
        return services

    @staticmethod
    def _extract_json(resp: Any) -> Optional[Dict[str, Any]]:
        if resp is None:
            return None
        if isinstance(resp, dict):
            return resp
        json_fn = getattr(resp, "json", None)
        if callable(json_fn):
            try:
                data = json_fn()
                return data if isinstance(data, dict) else None
            except Exception:
                return None
        return None

    @staticmethod
    def _is_post_ok(resp: Any) -> bool:
        if resp is None:
            return False
        status = getattr(resp, "status_code", None)
        if status is not None:
            try:
                return 200 <= int(status) < 300
            except (TypeError, ValueError):
                return False
        return bool(resp)

    @staticmethod
    def _build_refresh_url(
        item_id: str,
        recursive: bool,
        full_mode: bool,
        *,
        replace_metadata: Optional[bool] = None,
        replace_images: Optional[bool] = None,
    ) -> str:
        """构建 Emby/Jellyfin 刷新 URL（missing 模式使用 FullRefresh + ReplaceAll=false 真正联网补缺）。"""
        rec_str = "true" if recursive else "false"
        rep_meta = "true" if (full_mode if replace_metadata is None else replace_metadata) else "false"
        rep_img = "true" if (full_mode if replace_images is None else replace_images) else "false"
        return (
            f"[HOST]Items/{item_id}/Refresh?Recursive={rec_str}"
            f"&MetadataRefreshMode=FullRefresh&ImageRefreshMode=FullRefresh"
            f"&ReplaceAllMetadata={rep_meta}&ReplaceAllImages={rep_img}&api_key=[APIKEY]"
        )

    def _collect_recent_items(
        self,
        inst: Any,
        cutoff: datetime,
        parent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """自动分页拉取最近 N 天入库条目，直到超出 cutoff 或达到上限。"""
        page_size = 200
        start_index = 0
        max_items = max(1, int(self._max_items_per_lib or 500))
        include_types = ",".join(self._item_types or list(core.VALID_ITEM_TYPES))
        collected: List[Dict[str, Any]] = []

        while len(collected) < max_items and not _STOP_EVENT.is_set():
            limit = min(page_size, max_items - len(collected))
            url = (
                f"[HOST]Items?SortBy=DateCreated&SortOrder=Descending&Recursive=true"
                f"&IncludeItemTypes={include_types}"
                f"&Fields={self._ITEM_FIELDS}"
                f"&StartIndex={start_index}&Limit={limit}&api_key=[APIKEY]"
            )
            if parent_id:
                url += f"&ParentId={parent_id}"
            data = self._extract_json(inst.get_data(url=url))
            if not data:
                break
            items = data.get("Items") or []
            if not items:
                break

            reached_cutoff = False
            for item in items:
                if not isinstance(item, dict) or not item.get("Id"):
                    continue
                created = core.parse_iso_datetime(item.get("DateCreated"))
                if created is not None and created < cutoff:
                    reached_cutoff = True
                    break
                collected.append(item)

            if reached_cutoff or len(items) < limit:
                break
            start_index += len(items)

        return collected

    def _collect_cursor_items(
        self,
        inst: Any,
        cursor_key: str,
        cursors: Dict[str, int],
        parent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """按游标分页拉取全库条目用于轻量缺项巡检，每轮最多拉取 max_items_per_lib 条。"""
        page_size = 200
        start_index = max(0, int(cursors.get(cursor_key, 0) or 0))
        max_items = max(1, int(self._max_items_per_lib or 500))
        include_types = ",".join(self._item_types or list(core.VALID_ITEM_TYPES))
        collected: List[Dict[str, Any]] = []
        reached_end = False

        while len(collected) < max_items and not _STOP_EVENT.is_set():
            limit = min(page_size, max_items - len(collected))
            url = (
                f"[HOST]Items?SortBy=SortName&SortOrder=Ascending&Recursive=true"
                f"&IncludeItemTypes={include_types}"
                f"&Fields={self._ITEM_FIELDS}"
                f"&StartIndex={start_index}&Limit={limit}&api_key=[APIKEY]"
            )
            if parent_id:
                url += f"&ParentId={parent_id}"
            data = self._extract_json(inst.get_data(url=url))
            if not data:
                break
            items = data.get("Items") or []
            if not items:
                reached_end = True
                break

            for item in items:
                if isinstance(item, dict) and item.get("Id"):
                    collected.append(item)

            start_index += len(items)
            total_count = data.get("TotalRecordCount")
            if len(items) < limit or (isinstance(total_count, int) and start_index >= total_count):
                reached_end = True
                break

        cursors[cursor_key] = 0 if reached_end else start_index
        return collected

    def _prepare_and_refresh_items(
        self,
        name: str,
        inst: Any,
        raw_items: List[Dict[str, Any]],
        *,
        full_mode: bool,
        use_smart_check: bool,
        interval_s: float,
        cooldown_map: Dict[str, float],
        now_ts: float,
    ) -> Tuple[int, int, int, int, List[str]]:
        """先按 ID 去重 -> 缺失预检 -> 冷却过滤 -> 父子去重 -> 节流单条刷新。"""
        unique_items: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("Id") or "").strip()
            if not item_id or item_id in seen_ids:
                continue
            seen_ids.add(item_id)
            unique_items.append(item)

        candidates: List[Dict[str, Any]] = []
        srv_skipped = 0
        srv_cooldown_skipped = 0
        check_placeholder = (not full_mode) and bool(getattr(self, "_refresh_placeholder_title", True))
        for item in unique_items:
            item_id = str(item.get("Id") or "").strip()
            is_ph = check_placeholder and core.is_placeholder_episode_title(item)
            if use_smart_check and not is_ph and not core.check_item_missing_metadata(item, self._missing_check_fields):
                srv_skipped += 1
                continue
            if (not full_mode) and core.is_in_cooldown(cooldown_map, f"{name}:{item_id}", now_ts, self._cooldown_days):
                srv_skipped += 1
                srv_cooldown_skipped += 1
                continue
            if is_ph:
                item_copy = dict(item)
                item_copy["_replace_metadata_only"] = True
                candidates.append(item_copy)
            else:
                candidates.append(item)

        to_refresh = core.deduplicate_recent_items(candidates)
        srv_refreshed = 0
        srv_failed = 0
        refreshed_labels: List[str] = []
        for idx, item in enumerate(to_refresh):
            if _STOP_EVENT.is_set():
                break
            item_id = str(item["Id"])
            if item.get("_replace_metadata_only"):
                url = self._build_refresh_url(
                    item_id, bool(item.get("recursive")), full_mode,
                    replace_metadata=True, replace_images=False,
                )
            else:
                url = self._build_refresh_url(item_id, bool(item.get("recursive")), full_mode)
            resp = inst.post_data(url=url)
            if self._is_post_ok(resp):
                srv_refreshed += 1
                refreshed_labels.append(item.get("_label") or item_id)
                if not full_mode and self._cooldown_days > 0:
                    cooldown_map[f"{name}:{item_id}"] = now_ts
            else:
                srv_failed += 1
                logger.warning(f"[MediaServerManager] 刷新 {name} 条目失败：{item.get('_label') or item_id}")
            if interval_s > 0 and idx < len(to_refresh) - 1:
                _STOP_EVENT.wait(interval_s)

        return srv_refreshed, srv_skipped, srv_cooldown_skipped, srv_failed, refreshed_labels

    def run_meta_refresh(self, trigger_source: str = "定时任务") -> None:
        """执行媒体库元数据刷新（支持 recent / missing_scan / library、冷却防重、预检优先与节流）。"""
        if not self._enabled:
            return
        if not _RUN_LOCK.acquire(blocking=False):
            logger.info(f"[MediaServerManager] 上一次刷新任务仍在运行中，跳过本次触发（{trigger_source}）")
            return

        _STOP_EVENT.clear()
        start_ts = time.monotonic()
        now_ts = time.time()
        total_refreshed = 0
        total_skipped = 0
        total_failed = 0
        all_refreshed_labels: List[str] = []
        notify_sections: List[str] = []

        raw_cooldown = self.get_data("cooldown")
        cooldown_map = core.prune_cooldown_map(raw_cooldown, now_ts, self._cooldown_days)
        raw_cursors = self.get_data("scan_cursors")
        cursors: Dict[str, int] = dict(raw_cursors) if isinstance(raw_cursors, dict) else {}

        try:
            services = self._services()
            if not services:
                return

            scope = str(self._meta_refresh_scope or "recent").lower()
            days = max(1, int(self._meta_refresh_days or 3))
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            full_mode = str(self._meta_refresh_mode or "missing").lower() == "full"
            mode_label = "强制全量覆盖" if full_mode else "仅补全缺失"
            use_smart_check = (not full_mode) and self._smart_missing_check
            interval_s = max(0.0, float(self._request_interval_ms or 0) / 1000.0)
            has_lib_filter = bool(
                core.parse_name_set(self._meta_refresh_libraries)
                or core.parse_name_set(self._exclude_libraries)
            )

            for name, service in services.items():
                if _STOP_EVENT.is_set():
                    break
                inst = service.instance
                try:
                    if service.type in ("emby", "jellyfin") and hasattr(inst, "post_data"):
                        libs = inst.get_librarys() or []
                        matched = core.filter_libraries(
                            libs,
                            include_libs=self._meta_refresh_libraries,
                            exclude_libs=self._exclude_libraries,
                        )
                        if has_lib_filter and not matched:
                            continue

                        if scope in ("recent", "missing_scan") and hasattr(inst, "get_data"):
                            raw_items: List[Dict[str, Any]] = []
                            parent_ids = [lib_id for lib_id, _ in matched] if has_lib_filter else [None]
                            for pid in parent_ids:
                                if _STOP_EVENT.is_set():
                                    break
                                if scope == "missing_scan":
                                    ckey = f"{name}:{pid or 'ALL'}"
                                    raw_items.extend(self._collect_cursor_items(inst, ckey, cursors, parent_id=pid))
                                else:
                                    raw_items.extend(self._collect_recent_items(inst, cutoff, parent_id=pid))

                            (
                                srv_refreshed,
                                srv_skipped,
                                srv_cooldown_skipped,
                                srv_failed,
                                refreshed_labels,
                            ) = self._prepare_and_refresh_items(
                                name,
                                inst,
                                raw_items,
                                full_mode=full_mode,
                                use_smart_check=use_smart_check,
                                interval_s=interval_s,
                                cooldown_map=cooldown_map,
                                now_ts=now_ts,
                            )

                            total_refreshed += srv_refreshed
                            total_skipped += srv_skipped
                            total_failed += srv_failed
                            all_refreshed_labels.extend(refreshed_labels)
                            scope_desc = "轻量游标巡检" if scope == "missing_scan" else f"最近 {days} 天"
                            cd_note = f"（含冷却 {srv_cooldown_skipped} 项）" if srv_cooldown_skipped else ""
                            logger.info(
                                f"[MediaServerManager] {name} {scope_desc}完成：扫描 {len(raw_items)} 项，"
                                f"触发 {srv_refreshed} 项，跳过 {srv_skipped} 项{cd_note}，失败 {srv_failed} 项 "
                                f"(mode={self._meta_refresh_mode})"
                            )
                            if refreshed_labels or srv_failed > 0 or self._notify_on_empty:
                                lib_text = "、".join(ln for _, ln in matched) if has_lib_filter and matched else "全部媒体库"
                                detail_lines = core.group_item_summary(refreshed_labels, limit=10)
                                lines = [
                                    f"🖥 服务器：{name}",
                                    f"📚 媒体库：{lib_text}",
                                    f"⚙️ 模式：{scope_desc} · {mode_label}",
                                    f"📊 结果：刷新 {srv_refreshed} 项 · 跳过完整 {srv_skipped} 项{cd_note}"
                                    + (f" · 失败 {srv_failed} 项" if srv_failed else ""),
                                ]
                                if detail_lines:
                                    lines.append("🎬 刷新明细：")
                                    lines.extend(detail_lines)
                                notify_sections.append("\n".join(lines))
                            continue

                        if matched:
                            lib_names: List[str] = []
                            srv_refreshed = 0
                            srv_failed = 0
                            for idx, (lib_id, lib_name) in enumerate(matched):
                                if _STOP_EVENT.is_set():
                                    break
                                url = self._build_refresh_url(lib_id, True, full_mode)
                                if self._is_post_ok(inst.post_data(url=url)):
                                    srv_refreshed += 1
                                    lib_names.append(lib_name)
                                    logger.info(
                                        f"[MediaServerManager] 已触发 {name}「{lib_name}」元数据刷新 "
                                        f"(mode={self._meta_refresh_mode})"
                                    )
                                else:
                                    srv_failed += 1
                                    logger.warning(f"[MediaServerManager] 触发 {name}「{lib_name}」全库刷新失败")
                                if interval_s > 0 and idx < len(matched) - 1:
                                    _STOP_EVENT.wait(interval_s)
                            total_refreshed += srv_refreshed
                            total_failed += srv_failed
                            if lib_names or srv_failed > 0:
                                notify_sections.append("\n".join([
                                    f"🖥 服务器：{name}",
                                    f"📚 媒体库：{'、'.join(lib_names) or '无'}",
                                    f"⚙️ 模式：全部媒体库 · {mode_label}",
                                    f"📊 结果：已触发 {srv_refreshed} 个库" + (f" · 失败 {srv_failed} 个" if srv_failed else ""),
                                ]))
                            continue

                    # Plex 或兜底根库刷新
                    if hasattr(inst, "refresh_root_library"):
                        inst.refresh_root_library()
                        total_refreshed += 1
                        logger.info(f"[MediaServerManager] 已触发 {name} 根媒体库刷新")
                        notify_sections.append(f"🖥 服务器：{name}\n⚙️ 模式：根媒体库刷新")
                except Exception as err:
                    total_failed += 1
                    logger.warning(f"[MediaServerManager] 触发 {name} 元数据刷新异常：{err}")
        finally:
            self.save_data("cooldown", core.prune_cooldown_map(cooldown_map, time.time(), self._cooldown_days))
            if str(self._meta_refresh_scope or "recent").lower() == "missing_scan":
                self.save_data("scan_cursors", cursors)
            duration_s = round(time.monotonic() - start_ts, 1)
            self._record_run_history(
                trigger_source=trigger_source,
                refreshed=total_refreshed,
                skipped=total_skipped,
                failed=total_failed,
                duration_s=duration_s,
                items=all_refreshed_labels,
            )
            _RUN_LOCK.release()

        if self._meta_refresh_notify and (notify_sections or self._notify_on_empty):
            if not notify_sections:
                notify_sections.append("ℹ️ 本次巡检未发现需要补全元数据的条目。")
            self._send_notification(notify_sections)

    @eventmanager.register(EventType.TransferComplete)
    def on_transfer_complete(self, event: Event) -> None:
        """监听 MoviePilot 入库完成事件，延迟精准刷新新入库条目。"""
        if not self._enabled or not self._event_refresh_enabled or not event:
            return
        query = core.extract_transfer_query(getattr(event, "event_data", None))
        if not query:
            return
        delay_s = max(0, int(self._event_refresh_delay or 0))
        if delay_s > 0:
            timer = threading.Timer(delay_s, self._run_event_refresh, args=(query,))
            timer.daemon = True
            with self._lock:
                self._pending_timers = [t for t in self._pending_timers if t.is_alive()]
                self._pending_timers.append(timer)
            timer.start()
        else:
            threading.Thread(target=self._run_event_refresh, args=(query,), daemon=True).start()

    def _query_event_items(
        self,
        inst: Any,
        query: Dict[str, Any],
        parent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """按外部 ID 优先、标题/年份兜底精准查询入库条目。"""
        include_types = ",".join(self._item_types or list(core.VALID_ITEM_TYPES))
        parent_qs = f"&ParentId={parent_id}" if parent_id else ""

        provider_filters: List[str] = []
        if query.get("tmdb_id"):
            provider_filters.append(f"tmdb.{query['tmdb_id']}")
        if query.get("imdb_id"):
            provider_filters.append(f"imdb.{query['imdb_id']}")

        for pf in provider_filters:
            url = (
                f"[HOST]Items?Recursive=true&IncludeItemTypes={include_types}"
                f"&AnyProviderIdEquals={quote(pf)}"
                f"&Fields={self._ITEM_FIELDS}&Limit=20&api_key=[APIKEY]{parent_qs}"
            )
            data = self._extract_json(inst.get_data(url=url))
            items = (data or {}).get("Items") or []
            if items:
                return [x for x in items if isinstance(x, dict) and x.get("Id")]

        title = str(query.get("title") or "").strip()
        if not title:
            return []
        url = (
            f"[HOST]Items?Recursive=true&IncludeItemTypes={include_types}"
            f"&SearchTerm={quote(title)}"
            f"&Fields={self._ITEM_FIELDS}&Limit=20&api_key=[APIKEY]{parent_qs}"
        )
        data = self._extract_json(inst.get_data(url=url))
        items = (data or {}).get("Items") or []
        year = str(query.get("year") or "").strip()
        title_cf = title.casefold()
        matched_items: List[Dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict) or not item.get("Id"):
                continue
            item_name = str(item.get("Name") or item.get("SeriesName") or "").strip().casefold()
            if item_name and item_name != title_cf:
                continue
            if year and item.get("ProductionYear") and str(item.get("ProductionYear")) != year:
                continue
            matched_items.append(item)
        return matched_items

    def _run_event_refresh(self, query: Dict[str, Any]) -> None:
        """执行单次入库事件增量刷新（不扫全库）。"""
        if not self._enabled or _STOP_EVENT.is_set():
            return
        start_ts = time.monotonic()
        total_refreshed = 0
        total_skipped = 0
        total_failed = 0
        all_refreshed_labels: List[str] = []
        notify_sections: List[str] = []
        full_mode = str(self._meta_refresh_mode or "missing").lower() == "full"
        use_smart_check = (not full_mode) and self._smart_missing_check
        has_lib_filter = bool(
            core.parse_name_set(self._meta_refresh_libraries)
            or core.parse_name_set(self._exclude_libraries)
        )

        try:
            services = self._services()
            if not services:
                return
            for name, service in services.items():
                if _STOP_EVENT.is_set():
                    break
                inst = service.instance
                if service.type not in ("emby", "jellyfin") or not hasattr(inst, "get_data") or not hasattr(inst, "post_data"):
                    continue
                try:
                    libs = inst.get_librarys() or []
                    matched = core.filter_libraries(
                        libs,
                        include_libs=self._meta_refresh_libraries,
                        exclude_libs=self._exclude_libraries,
                    )
                    if has_lib_filter and not matched:
                        continue
                    parent_ids = [lib_id for lib_id, _ in matched] if has_lib_filter else [None]
                    raw_items: List[Dict[str, Any]] = []
                    for pid in parent_ids:
                        raw_items.extend(self._query_event_items(inst, query, parent_id=pid))
                    if not raw_items:
                        continue

                    unique_items: List[Dict[str, Any]] = []
                    seen_ids: set[str] = set()
                    for item in raw_items:
                        iid = str(item.get("Id") or "").strip()
                        if iid and iid not in seen_ids:
                            seen_ids.add(iid)
                            unique_items.append(item)

                    candidates: List[Dict[str, Any]] = []
                    srv_skipped = 0
                    check_placeholder = (not full_mode) and bool(getattr(self, "_refresh_placeholder_title", True))
                    for item in unique_items:
                        is_ph = check_placeholder and core.is_placeholder_episode_title(item)
                        if use_smart_check and not is_ph and not core.check_item_missing_metadata(item, self._missing_check_fields):
                            srv_skipped += 1
                            continue
                        if is_ph:
                            item_copy = dict(item)
                            item_copy["_replace_metadata_only"] = True
                            candidates.append(item_copy)
                        else:
                            candidates.append(item)

                    to_refresh = core.deduplicate_recent_items(candidates)
                    srv_refreshed = 0
                    srv_failed = 0
                    labels: List[str] = []
                    for item in to_refresh:
                        if _STOP_EVENT.is_set():
                            break
                        if item.get("_replace_metadata_only"):
                            url = self._build_refresh_url(
                                str(item["Id"]), bool(item.get("recursive")), full_mode,
                                replace_metadata=True, replace_images=False,
                            )
                        else:
                            url = self._build_refresh_url(str(item["Id"]), bool(item.get("recursive")), full_mode)
                        if self._is_post_ok(inst.post_data(url=url)):
                            srv_refreshed += 1
                            labels.append(item.get("_label") or str(item["Id"]))
                        else:
                            srv_failed += 1
                    total_refreshed += srv_refreshed
                    total_skipped += srv_skipped
                    total_failed += srv_failed
                    all_refreshed_labels.extend(labels)
                    if labels or srv_failed > 0:
                        notify_sections.append("\n".join([
                            f"🖥 服务器：{name}",
                            "⚙️ 模式：入库事件精准刷新",
                            f"📊 结果：刷新 {srv_refreshed} 项 · 跳过完整 {srv_skipped} 项"
                            + (f" · 失败 {srv_failed} 项" if srv_failed else ""),
                            *(["🎬 刷新明细："] + core.group_item_summary(labels, limit=5) if labels else []),
                        ]))
                except Exception as err:
                    total_failed += 1
                    logger.warning(f"[MediaServerManager] 入库事件刷新 {name} 异常：{err}")
        except Exception as err:
            logger.warning(f"[MediaServerManager] 入库事件处理异常：{err}")

        if total_refreshed > 0 or total_failed > 0:
            duration_s = round(time.monotonic() - start_ts, 1)
            self._record_run_history(
                trigger_source="入库事件",
                refreshed=total_refreshed,
                skipped=total_skipped,
                failed=total_failed,
                duration_s=duration_s,
                items=all_refreshed_labels,
            )
            if self._meta_refresh_notify and notify_sections:
                self._send_notification(notify_sections)

    def _record_run_history(
        self,
        trigger_source: str,
        refreshed: int,
        skipped: int,
        failed: int,
        duration_s: float,
        items: Optional[List[str]] = None,
    ) -> None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if failed > 0 and refreshed == 0:
            status = "failed"
        elif failed > 0:
            status = "partial"
        elif refreshed == 0:
            status = "skipped"
        else:
            status = "success"

        scope = str(self._meta_refresh_scope or "recent").lower()
        if scope == "missing_scan":
            scope_label = "轻量巡检"
        elif scope == "recent":
            scope_label = f"近{self._meta_refresh_days}天"
        else:
            scope_label = "全库"
        mode_label = "全量" if str(self._meta_refresh_mode or "missing").lower() == "full" else "补缺"
        summary = f"触发 {refreshed} 项，跳过 {skipped} 项" + (f"，失败 {failed} 项" if failed else "")

        history = self.get_data("history") or []
        if not isinstance(history, list):
            history = []
        unique_labels: List[str] = []
        for lbl in items or []:
            text = str(lbl or "").strip()
            if text and text not in unique_labels:
                unique_labels.append(text)
            if len(unique_labels) >= 30:
                break
        history.insert(0, {
            "time": now_str,
            "trigger": trigger_source,
            "mode": f"{scope_label} · {mode_label}",
            "refreshed": refreshed,
            "skipped": skipped,
            "failed": failed,
            "duration_s": duration_s,
            "status": status,
            "summary": summary,
            "items": unique_labels,
        })
        self.save_data("history", history[:30])

        stats = self.get_data("stats") or {}
        if not isinstance(stats, dict):
            stats = {}
        stats["total_runs"] = int(stats.get("total_runs") or 0) + 1
        stats["total_refreshed"] = int(stats.get("total_refreshed") or 0) + refreshed
        stats["total_skipped"] = int(stats.get("total_skipped") or 0) + skipped
        stats["total_failed"] = int(stats.get("total_failed") or 0) + failed
        stats["last_run_at"] = now_str
        self.save_data("stats", stats)

    def _resolve_proxies(self) -> Optional[Dict[str, str]]:
        if getattr(self, "_use_system_proxy", False):
            try:
                from app.runtime.settings import get_runtime_setting
                return core.normalize_proxy_url(get_runtime_setting("PROXY_HOST"))
            except Exception:
                return None
        return core.normalize_proxy_url(getattr(self, "_proxy", ""))

    def _send_notification(self, sections: List[str]) -> None:
        try:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            divider = "━━━━━━━━━━━━━━"
            body = f"{divider}\n" + f"\n{divider}\n".join(sections) + f"\n{divider}\n⏱ {now_str}"
            tg_tok = str(getattr(self, "_tg_bot_token", "") or "").strip()
            tg_cid = str(getattr(self, "_tg_chat_id", "") or "").strip()
            sent_tg = False
            if tg_tok and tg_cid:
                try:
                    import requests as _req
                    tg_text = core.truncate_telegram_text(f"🔄 元数据刷新完成\n{body}")
                    resp = _req.post(
                        f"https://api.telegram.org/bot{tg_tok}/sendMessage",
                        json={"chat_id": tg_cid, "text": tg_text},
                        proxies=self._resolve_proxies(),
                        timeout=20,
                    )
                    if resp.status_code == 200 and resp.json().get("ok"):
                        sent_tg = True
                    else:
                        logger.warning(f"[MediaServerManager] TG 机器人通知返回异常（{resp.status_code}），回退到 MP 通知")
                except Exception as tg_err:
                    logger.warning(f"[MediaServerManager] TG 机器人通知发送失败（{tg_err}），回退到 MP 通知")
            if not sent_tg:
                self.post_message(
                    mtype=MessageType.MediaServer,
                    title="🔄 元数据刷新完成",
                    text=body,
                    image=self.NOTIFY_BANNER_IMAGE,
                )
        except Exception as err:
            logger.warning(f"[MediaServerManager] 发送元数据刷新通知失败：{err}")

    def _server_options(self) -> List[Dict[str, str]]:
        try:
            return [
                {"title": config.name, "value": config.name}
                for config in MediaServerHelper().get_configs().values()
            ]
        except Exception as error:
            logger.debug(f"读取媒体服务器配置失败：{error}")
            return []

    def _services(self, channel: Optional[str] = None) -> dict:
        try:
            return MediaServerHelper().get_services(
                type_filter=channel,
                name_filters=self._mediaservers or None,
            ) or {}
        except Exception as error:
            logger.debug(f"读取媒体服务器实例失败：{error}")
            return {}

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
    def _log_debug(message: str) -> None:
        logger.debug(message)

    def stop_service(self) -> None:
        _STOP_EVENT.set()
        with self._lock:
            timers = list(self._pending_timers)
            self._pending_timers.clear()
        for t in timers:
            try:
                t.cancel()
            except Exception:
                pass
