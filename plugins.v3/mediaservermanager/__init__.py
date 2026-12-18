"""MoviePilot V3 适配入口。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.combining import OrTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from app.schemas.types import MessageType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase
from app.sdk.services import MediaServerHelper

from .core import MediaServerMetaCore, build_library_records


class MediaServerManager(MediaServerMetaCore, _PluginBase):
    """媒体库元数据定时/按需刷新插件。"""

    plugin_name = "元数据刷新"
    plugin_desc = "定时或立即执行 Emby / Jellyfin / Plex 媒体库元数据刷新，支持按最新入库天数仅补全缺失，不扫全库。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/MediaServerManager.png"
    plugin_version = "3.0.13"
    NOTIFY_BANNER_IMAGE = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/MediaServerManagerBanner.jpg?v=3.0.11"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "mediaservermanager_"
    plugin_order = 14
    auth_level = 1

    def __init__(self) -> None:
        _PluginBase.__init__(self)
        self._initialize_core()

    def _build_meta_refresh_trigger(self) -> Optional[Any]:
        """构建定时元数据刷新触发器：优先解析指定时间（HH:MM 列表）或 5 位 Cron，留空则回退间隔小时。"""
        raw_cron = str(getattr(self, "_meta_refresh_cron", "") or "").strip()
        if raw_cron:
            normalized = raw_cron.replace("：", ":").replace("，", ",")
            parts = [p.strip() for p in normalized.split(",") if p.strip()]
            if parts and all(re.fullmatch(r"\d{1,2}:\d{2}", p) for p in parts):
                times: List[Tuple[int, int]] = []
                valid = True
                for p in parts:
                    h_s, m_s = p.split(":", 1)
                    h, m = int(h_s), int(m_s)
                    if not (0 <= h <= 23 and 0 <= m <= 59):
                        valid = False
                        break
                    if (h, m) not in times:
                        times.append((h, m))
                if valid and times:
                    if len(times) == 1:
                        return CronTrigger(hour=times[0][0], minute=times[0][1])
                    if len({m for _, m in times}) == 1:
                        return CronTrigger(hour=",".join(str(h) for h, _ in times), minute=times[0][1])
                    return OrTrigger([CronTrigger(hour=h, minute=m) for h, m in times])
            else:
                try:
                    return CronTrigger.from_crontab(raw_cron)
                except Exception as err:
                    logger.warning(f"【元数据刷新】定时执行时间/Cron 格式无效（{raw_cron}）：{err}，尝试回退到间隔小时")

        interval_hours = int(getattr(self, "_meta_refresh_interval", 0) or 0)
        if interval_hours > 0:
            return IntervalTrigger(hours=max(1, interval_hours))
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
                    "kwargs": {},
                })
        return services

    @staticmethod
    def _parse_iso_datetime(value: Any) -> Optional[datetime]:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            try:
                return datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            except Exception:
                return None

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
    def _parse_target_libs(raw_libs: Any) -> set[str]:
        if isinstance(raw_libs, list):
            return {str(x).strip().casefold() for x in raw_libs if str(x).strip()}
        return {
            x.strip().casefold()
            for x in str(raw_libs or "").split(",")
            if x.strip()
        }

    @staticmethod
    def _group_item_summary(items: List[Tuple[str, str]], limit: int = 10) -> List[str]:
        """将同部剧集的多集聚合展示，避免刷屏重复。"""
        from collections import OrderedDict
        grouped: "OrderedDict[str, List[str]]" = OrderedDict()
        for _, label in items:
            lbl = str(label or "").strip()
            if not lbl:
                continue
            parts = lbl.rsplit(" ", 1)
            if len(parts) == 2 and parts[1].startswith("S") and "E" in parts[1]:
                title, ep = parts[0], parts[1]
                grouped.setdefault(title, []).append(ep)
            else:
                grouped.setdefault(lbl, [])

        lines: List[str] = []
        for idx, (title, eps) in enumerate(grouped.items()):
            if idx >= limit:
                remain = len(grouped) - limit
                lines.append(f"  └ 等其余 {remain} 部作品")
                break
            if not eps:
                lines.append(f"  • {title}")
            elif len(eps) == 1:
                lines.append(f"  • {title}（{eps[0]}）")
            else:
                lines.append(f"  • {title}（{eps[0]} 等 {len(eps)} 集）")
        return lines

    @staticmethod
    def _format_item_label(item: Dict[str, Any]) -> str:
        name = str(item.get("Name") or "").strip()
        series = str(item.get("SeriesName") or "").strip()
        s_num = item.get("ParentIndexNumber")
        e_num = item.get("IndexNumber")
        if series:
            if s_num is not None and e_num is not None:
                return f"{series} S{int(s_num):02d}E{int(e_num):02d}"
            return f"{series} {name}".strip()
        return name or str(item.get("Id") or "")

    def _collect_recent_items(
        self,
        inst: Any,
        cutoff: datetime,
        parent_id: Optional[str] = None,
    ) -> List[Tuple[str, str]]:
        url = (
            "[HOST]Items?SortBy=DateCreated&SortOrder=Descending&Recursive=true"
            "&IncludeItemTypes=Movie,Series,Episode"
            "&Fields=DateCreated,SeriesName,ParentIndexNumber,IndexNumber&Limit=200&api_key=[APIKEY]"
        )
        if parent_id:
            url += f"&ParentId={parent_id}"
        data = self._extract_json(inst.get_data(url=url))
        if not data:
            return []
        items = data.get("Items") or []
        results: List[Tuple[str, str]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            item_id = item.get("Id")
            if not item_id:
                continue
            created = self._parse_iso_datetime(item.get("DateCreated"))
            if created is not None and created < cutoff:
                break
            results.append((str(item_id), self._format_item_label(item)))
        return results

    def run_meta_refresh(self) -> None:
        """执行媒体库元数据刷新（支持最近 N 天入库或全库、missing/full 模式与指定媒体库）。"""
        if not self._enabled:
            return
        services = self._services()
        if not services:
            return
        target_libs = self._parse_target_libs(getattr(self, "_meta_refresh_libraries", ""))
        scope = str(getattr(self, "_meta_refresh_scope", "recent") or "recent").lower()
        days = max(1, int(getattr(self, "_meta_refresh_days", 3) or 3))
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        full_mode = str(getattr(self, "_meta_refresh_mode", "missing") or "missing").lower() == "full"
        mode_str = "FullRefresh" if full_mode else "Default"
        rep_str = "true" if full_mode else "false"
        mode_label = "强制全量覆盖" if full_mode else "仅补全缺失"
        notify_sections: List[str] = []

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
                        matched.append((str(lib_id), str(lib_name)))

                    if target_libs and not matched:
                        continue

                    if scope == "recent" and hasattr(inst, "get_data"):
                        recent_items: List[Tuple[str, str]] = []
                        seen: set[str] = set()
                        parent_ids = [lib_id for lib_id, _ in matched] if target_libs else [None]
                        for pid in parent_ids:
                            for item_id, item_label in self._collect_recent_items(inst, cutoff, parent_id=pid):
                                if item_id not in seen:
                                    seen.add(item_id)
                                    recent_items.append((item_id, item_label))
                        for item_id, _ in recent_items:
                            url = (
                                f"[HOST]Items/{item_id}/Refresh?Recursive=true"
                                f"&MetadataRefreshMode={mode_str}&ImageRefreshMode={mode_str}"
                                f"&ReplaceAllMetadata={rep_str}&ReplaceAllImages={rep_str}&api_key=[APIKEY]"
                            )
                            inst.post_data(url=url)
                        logger.info(
                            f"[MediaServerManager] 已触发 {name} 最近 {days} 天入库条目元数据刷新: "
                            f"共 {len(recent_items)} 项 (mode={self._meta_refresh_mode})"
                        )
                        if recent_items:
                            lib_text = "、".join(ln for _, ln in matched) if target_libs and matched else "全部媒体库"
                            detail_lines = self._group_item_summary(recent_items, limit=10)
                            section = "\n".join([
                                f"🖥 服务器：{name}",
                                f"📚 媒体库：{lib_text}",
                                f"⚙️ 模式：最近 {days} 天 · {mode_label}",
                                f"📊 共刷新：{len(recent_items)} 项",
                                "🎬 刷新明细：",
                                *detail_lines,
                            ])
                            notify_sections.append(section)
                        continue

                    if matched:
                        lib_names: List[str] = []
                        for lib_id, lib_name in matched:
                            url = (
                                f"[HOST]Items/{lib_id}/Refresh?Recursive=true"
                                f"&MetadataRefreshMode={mode_str}&ImageRefreshMode={mode_str}"
                                f"&ReplaceAllMetadata={rep_str}&ReplaceAllImages={rep_str}&api_key=[APIKEY]"
                            )
                            inst.post_data(url=url)
                            lib_names.append(lib_name)
                            logger.info(
                                f"[MediaServerManager] 已触发 {name}「{lib_name}」元数据刷新 "
                                f"(mode={self._meta_refresh_mode})"
                            )
                        notify_sections.append("\n".join([
                            f"🖥 服务器：{name}",
                            f"📚 媒体库：{'、'.join(lib_names)}",
                            f"⚙️ 模式：全部媒体库 · {mode_label}",
                        ]))
                        continue

                if hasattr(inst, "refresh_root_library"):
                    inst.refresh_root_library()
                    logger.info(f"[MediaServerManager] 已触发 {name} 根媒体库刷新")
                    notify_sections.append(f"🖥 服务器：{name}\n⚙️ 模式：根媒体库刷新")
            except Exception as err:
                logger.warning(f"[MediaServerManager] 触发 {name} 元数据刷新失败：{err}")

        if notify_sections and getattr(self, "_meta_refresh_notify", True):
            try:
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                divider = "━━━━━━━━━━━━━━"
                body = f"{divider}\n" + f"\n{divider}\n".join(notify_sections) + f"\n{divider}\n⏱ {now_str}"
                tg_tok = str(getattr(self, "_tg_bot_token", "") or "").strip()
                tg_cid = str(getattr(self, "_tg_chat_id", "") or "").strip()
                sent_tg = False
                if tg_tok and tg_cid:
                    try:
                        import requests as _req
                        proxy = ""
                        if getattr(self, "_use_system_proxy", False):
                            try:
                                from app.runtime.settings import get_runtime_setting
                                proxy = str(get_runtime_setting("PROXY_HOST") or "").strip()
                            except Exception:
                                proxy = ""
                        else:
                            proxy = str(getattr(self, "_proxy", "") or "").strip()
                        proxies = {"http": proxy, "https": proxy} if proxy else None
                        resp = _req.post(
                            f"https://api.telegram.org/bot{tg_tok}/sendMessage",
                            json={"chat_id": tg_cid, "text": f"🔄 元数据刷新完成\n{body}"},
                            proxies=proxies,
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
