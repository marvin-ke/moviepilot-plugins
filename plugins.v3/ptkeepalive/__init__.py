from datetime import date, datetime
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import uuid

from apscheduler.triggers.cron import CronTrigger
import requests

from app.core.config import settings
from app.db.site_oper import SiteOper
from app.schemas.types import MessageType as NotificationType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase


class PTKeepAlive(_PluginBase):
    """
    PT 站保活提醒插件：追踪各 PT 站上次登录时间与保活周期，临期/逾期自动推送提醒
    """

    plugin_name = "PT站保活提醒"
    plugin_desc = "追踪各 PT 站上次登录时间与保活周期，临期/逾期自动推送提醒，支持一键打卡与 TG Bot 通知。"
    plugin_icon = (
        "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/"
        "main/icons/PTKeepAlive.png"
    )
    plugin_version = "3.0.2"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "ptkeepalive_"
    plugin_order = 30
    auth_level = 2

    def __init__(self):
        super().__init__()
        self._enabled: bool = False
        self._cron: str = "0 9 * * *"
        self._default_keepalive_days: int = 30
        self._remind_before_days: int = 5
        self._only_notify_when_due: bool = True
        self._auto_sync_sites: bool = True
        self._notify: bool = True
        self._tg_bot_token: str = ""
        self._tg_chat_id: str = ""
        self._tg_api_base: str = "https://api.telegram.org"

    def init_plugin(self, config: dict = None):
        self.stop_service()
        if config:
            self._enabled = bool(config.get("enabled", False))
            self._cron = str(config.get("cron") or "0 9 * * *").strip() or "0 9 * * *"
            self._default_keepalive_days = self._clamp_int(
                config.get("default_keepalive_days"), default=30, min_val=1, max_val=3650
            )
            self._remind_before_days = self._clamp_int(
                config.get("remind_before_days"), default=5, min_val=0, max_val=365
            )
            self._only_notify_when_due = bool(config.get("only_notify_when_due", True))
            self._auto_sync_sites = bool(config.get("auto_sync_sites", True))
            self._notify = bool(config.get("notify", True))
            self._tg_bot_token = str(config.get("tg_bot_token") or "").strip()
            self._tg_chat_id = str(config.get("tg_chat_id") or "").strip()
            self._tg_api_base = (
                str(config.get("tg_api_base") or "https://api.telegram.org")
                .strip()
                .rstrip("/")
                or "https://api.telegram.org"
            )

        if self._enabled and self._auto_sync_sites:
            try:
                self._sync_mp_sites()
            except Exception as err:
                logger.warning(f"【PTKeepAlive】初始化同步站点失败: {err}")

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_render_mode() -> Tuple[str, str]:
        return "vue", "dist/assets"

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
                "summary": "获取 PT 站保活状态与汇总",
            },
            {
                "path": "/sync_sites",
                "endpoint": self.api_sync_sites,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "同步 MoviePilot 站点到保活列表",
            },
            {
                "path": "/checkin",
                "endpoint": self.api_checkin,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "记录站点已登录（今日或指定日期）",
            },
            {
                "path": "/update_site",
                "endpoint": self.api_update_site,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "更新单个站点保活配置",
            },
            {
                "path": "/add_site",
                "endpoint": self.api_add_site,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "添加自定义保活站点",
            },
            {
                "path": "/delete_site",
                "endpoint": self.api_delete_site,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "删除保活站点",
            },
            {
                "path": "/check_now",
                "endpoint": self.api_check_now,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即执行一次保活检查并推送提醒",
            },
            {
                "path": "/test_notify",
                "endpoint": self.api_test_notify,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "发送测试提醒消息",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.warning(f"【PTKeepAlive】Cron 表达式无效 ({self._cron})，使用默认 0 9 * * *: {err}")
            trigger = CronTrigger.from_crontab("0 9 * * *")
        return [
            {
                "id": "ptkeepalive_check",
                "name": "PT站保活定时检查",
                "trigger": trigger,
                "func": self.check_keepalive,
                "kwargs": {"manual": False},
            }
        ]

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        return [], self._current_config_dict()

    def get_page(self) -> List[dict]:
        return []

    def stop_service(self):
        pass

    # ------------------------------------------------------------------
    # 核心业务逻辑
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp_int(val: Any, default: int, min_val: int, max_val: int) -> int:
        try:
            num = int(val)
        except (TypeError, ValueError):
            return default
        return max(min_val, min(max_val, num))

    @staticmethod
    def _today() -> date:
        return date.today()

    @staticmethod
    def _parse_date(date_str: Optional[str], fallback: date) -> date:
        if not date_str:
            return fallback
        try:
            return datetime.strptime(str(date_str).strip()[:10], "%Y-%m-%d").date()
        except ValueError:
            return fallback

    @staticmethod
    def _extract_domain(url: str, fallback: str = "") -> str:
        raw = str(url or "").strip()
        if not raw:
            return fallback
        if "://" not in raw:
            raw = f"https://{raw}"
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower()
        return host or fallback

    def _current_config_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "cron": self._cron,
            "default_keepalive_days": self._default_keepalive_days,
            "remind_before_days": self._remind_before_days,
            "only_notify_when_due": self._only_notify_when_due,
            "auto_sync_sites": self._auto_sync_sites,
            "notify": self._notify,
            "tg_bot_token": self._tg_bot_token,
            "tg_chat_id": self._tg_chat_id,
            "tg_api_base": self._tg_api_base,
        }

    def _load_sites_map(self) -> Dict[str, Dict[str, Any]]:
        data = self.get_data("sites")
        if isinstance(data, dict):
            return data
        return {}

    def _save_sites_map(self, sites_map: Dict[str, Dict[str, Any]]) -> None:
        self.save_data("sites", sites_map)

    def _sync_mp_sites(self) -> Dict[str, int]:
        """从 MoviePilot SiteOper 同步已配置站点（保留已有的打卡日期与周期）"""
        sites_map = self._load_sites_map()
        today_str = self._today().isoformat()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        added = 0
        updated = 0

        try:
            mp_sites = SiteOper().list() or []
        except Exception as err:
            logger.warning(f"【PTKeepAlive】读取 MoviePilot 站点列表失败: {err}")
            return {"added": 0, "updated": 0, "total": len(sites_map)}

        for site in mp_sites:
            is_active = getattr(site, "is_active", True)
            domain = str(getattr(site, "domain", "") or "").strip().lower()
            name = str(getattr(site, "name", "") or domain or "未命名站点").strip()
            url = str(getattr(site, "url", "") or "").strip()
            if not domain and url:
                domain = self._extract_domain(url)
            if not domain:
                continue

            key = f"mp:{domain}"
            if key not in sites_map:
                if not is_active:
                    continue
                sites_map[key] = {
                    "key": key,
                    "name": name,
                    "domain": domain,
                    "url": url or f"https://{domain}",
                    "source": "mp",
                    "enabled": True,
                    "keepalive_days": self._default_keepalive_days,
                    "last_login_date": today_str,
                    "note": "",
                    "updated_at": now_str,
                }
                added += 1
            else:
                rec = sites_map[key]
                changed = False
                if name and rec.get("name") != name:
                    rec["name"] = name
                    changed = True
                if url and rec.get("url") != url:
                    rec["url"] = url
                    changed = True
                if changed:
                    rec["updated_at"] = now_str
                    updated += 1

        if added or updated:
            self._save_sites_map(sites_map)
        return {"added": added, "updated": updated, "total": len(sites_map)}

    def _compute_site_view(self, rec: Dict[str, Any], today: Optional[date] = None) -> Dict[str, Any]:
        today = today or self._today()
        keepalive_days = self._clamp_int(
            rec.get("keepalive_days"),
            default=self._default_keepalive_days,
            min_val=1,
            max_val=3650,
        )
        last_login = self._parse_date(rec.get("last_login_date"), today)
        days_elapsed = max(0, (today - last_login).days)
        days_remaining = keepalive_days - days_elapsed
        progress = min(100, max(0, round(days_elapsed / max(1, keepalive_days) * 100)))
        enabled = bool(rec.get("enabled", True))

        if not enabled:
            status = "disabled"
        elif days_remaining <= 0:
            status = "overdue"
        elif days_remaining <= self._remind_before_days:
            status = "warning"
        else:
            status = "safe"

        return {
            **rec,
            "enabled": enabled,
            "keepalive_days": keepalive_days,
            "last_login_date": last_login.isoformat(),
            "days_elapsed": days_elapsed,
            "days_remaining": days_remaining,
            "progress": progress,
            "status": status,
        }

    def _build_status_payload(self, auto_sync: bool = False) -> Dict[str, Any]:
        if auto_sync and self._auto_sync_sites:
            self._sync_mp_sites()

        sites_map = self._load_sites_map()
        today = self._today()
        items = [self._compute_site_view(rec, today) for rec in sites_map.values()]

        status_priority = {"overdue": 0, "warning": 1, "safe": 2, "disabled": 3}
        items.sort(key=lambda x: (status_priority.get(x["status"], 9), x["days_remaining"], x["name"]))

        stats = {
            "total": len(items),
            "overdue": sum(1 for x in items if x["status"] == "overdue"),
            "warning": sum(1 for x in items if x["status"] == "warning"),
            "safe": sum(1 for x in items if x["status"] == "safe"),
            "disabled": sum(1 for x in items if x["status"] == "disabled"),
        }
        last_check = self.get_data("last_check") or ""

        return {
            "config": self._current_config_dict(),
            "stats": stats,
            "sites": items,
            "last_check": last_check,
        }

    def check_keepalive(self, manual: bool = False) -> Dict[str, Any]:
        """执行一次保活检查，按配置发送提醒通知"""
        if self._auto_sync_sites:
            self._sync_mp_sites()

        payload = self._build_status_payload(auto_sync=False)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.save_data("last_check", now_str)
        payload["last_check"] = now_str

        overdue_list = [s for s in payload["sites"] if s["status"] == "overdue"]
        warning_list = [s for s in payload["sites"] if s["status"] == "warning"]
        safe_count = payload["stats"]["safe"]

        should_notify = self._notify and (
            manual or not self._only_notify_when_due or bool(overdue_list or warning_list)
        )
        if should_notify:
            title, text = self._format_reminder_message(
                overdue_list=overdue_list,
                warning_list=warning_list,
                safe_count=safe_count,
                now_str=now_str,
            )
            self._send_notification(title=title, text=text)

        logger.info(
            f"【PTKeepAlive】保活检查完成：逾期 {len(overdue_list)}，临期 {len(warning_list)}，安全 {safe_count}"
        )
        return payload

    @staticmethod
    def _format_reminder_message(
        overdue_list: List[Dict[str, Any]],
        warning_list: List[Dict[str, Any]],
        safe_count: int,
        now_str: str,
    ) -> Tuple[str, str]:
        if overdue_list:
            title = f"🚨 PT站保活提醒：{len(overdue_list)} 个站点已逾期"
        elif warning_list:
            title = f"⏰ PT站保活提醒：{len(warning_list)} 个站点即将到期"
        else:
            title = "✅ PT站保活巡检：全部站点状态安全"

        lines: List[str] = [title, "━━━━━━━━━━━━━━"]

        if overdue_list:
            lines.append(f"🔴 已逾期 / 今日到期（{len(overdue_list)} 个）")
            for s in overdue_list:
                over = abs(s["days_remaining"])
                due_desc = "今日到期" if over == 0 else f"已逾期 {over} 天"
                lines.append(
                    f"• {s['name']}：已过 {s['days_elapsed']}/{s['keepalive_days']} 天（{due_desc}）"
                )
            lines.append("")

        if warning_list:
            lines.append(f"🟠 即将到期（{len(warning_list)} 个）")
            for s in warning_list:
                lines.append(
                    f"• {s['name']}：已过 {s['days_elapsed']}/{s['keepalive_days']} 天（还剩 {s['days_remaining']} 天）"
                )
            lines.append("")

        lines.append(f"🟢 安全站点：{safe_count} 个")
        lines.append(f"⏱ 检查时间：{now_str}")
        return title, "\n".join(lines)

    def _send_notification(self, title: str, text: str) -> Tuple[bool, str]:
        """优先使用插件独立的 TG Bot 推送，未配置时回退 MoviePilot 原生通知"""
        if self._tg_bot_token and self._tg_chat_id:
            try:
                api_url = f"{self._tg_api_base}/bot{self._tg_bot_token}/sendMessage"
                resp = requests.post(
                    api_url,
                    json={
                        "chat_id": self._tg_chat_id,
                        "text": text,
                        "disable_web_page_preview": True,
                    },
                    proxies=settings.PROXY if hasattr(settings, "PROXY") else None,
                    timeout=15,
                )
                data = resp.json() if resp.content else {}
                if resp.ok and data.get("ok"):
                    return True, "Telegram Bot 推送成功"
                err_msg = data.get("description") or f"HTTP {resp.status_code}"
                logger.warning(f"【PTKeepAlive】TG Bot 推送失败: {err_msg}")
                return False, f"TG Bot 推送失败: {err_msg}"
            except Exception as err:
                logger.warning(f"【PTKeepAlive】TG Bot 推送异常: {err}")
                return False, f"TG Bot 推送异常: {err}"

        try:
            self.post_message(mtype=NotificationType.Plugin, title=title, text=text)
            return True, "已通过 MoviePilot 系统通知发送"
        except Exception as err:
            logger.warning(f"【PTKeepAlive】系统通知发送失败: {err}")
            return False, f"系统通知发送失败: {err}"

    # ------------------------------------------------------------------
    # API 端点
    # ------------------------------------------------------------------

    def api_status(self) -> Dict[str, Any]:
        sites_map = self._load_sites_map()
        should_sync = not sites_map and self._auto_sync_sites
        return {"success": True, "data": self._build_status_payload(auto_sync=should_sync)}

    def api_sync_sites(self) -> Dict[str, Any]:
        res = self._sync_mp_sites()
        return {
            "success": True,
            "message": f"同步完成：新增 {res['added']} 个，更新 {res['updated']} 个",
            "data": self._build_status_payload(auto_sync=False),
        }

    def api_checkin(self, payload: dict = None) -> Dict[str, Any]:
        body = payload or {}
        key = str(body.get("key") or "").strip()
        checkin_all = bool(body.get("all", False))
        target_date = self._parse_date(body.get("date"), self._today()).isoformat()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        sites_map = self._load_sites_map()
        count = 0
        if checkin_all:
            for rec in sites_map.values():
                if rec.get("enabled", True):
                    rec["last_login_date"] = target_date
                    rec["updated_at"] = now_str
                    count += 1
        elif key and key in sites_map:
            sites_map[key]["last_login_date"] = target_date
            sites_map[key]["updated_at"] = now_str
            count = 1
        else:
            return {"success": False, "message": "未找到指定站点"}

        self._save_sites_map(sites_map)
        return {
            "success": True,
            "message": f"已打卡 {count} 个站点（登录日期：{target_date}）",
            "data": self._build_status_payload(auto_sync=False),
        }

    def api_update_site(self, payload: dict = None) -> Dict[str, Any]:
        body = payload or {}
        key = str(body.get("key") or "").strip()
        sites_map = self._load_sites_map()
        if not key or key not in sites_map:
            return {"success": False, "message": "站点不存在"}

        rec = sites_map[key]
        if "name" in body and str(body["name"]).strip():
            rec["name"] = str(body["name"]).strip()
        if "url" in body:
            url = str(body["url"] or "").strip()
            rec["url"] = url
            if url:
                rec["domain"] = self._extract_domain(url, rec.get("domain", ""))
        if "keepalive_days" in body:
            rec["keepalive_days"] = self._clamp_int(
                body["keepalive_days"],
                default=self._default_keepalive_days,
                min_val=1,
                max_val=3650,
            )
        if "last_login_date" in body:
            rec["last_login_date"] = self._parse_date(
                body["last_login_date"], self._today()
            ).isoformat()
        if "enabled" in body:
            rec["enabled"] = bool(body["enabled"])
        if "note" in body:
            rec["note"] = str(body["note"] or "").strip()
        rec["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        self._save_sites_map(sites_map)
        return {
            "success": True,
            "message": f"已更新「{rec['name']}」",
            "data": self._build_status_payload(auto_sync=False),
        }

    def api_add_site(self, payload: dict = None) -> Dict[str, Any]:
        body = payload or {}
        name = str(body.get("name") or "").strip()
        url = str(body.get("url") or "").strip()
        if not name:
            return {"success": False, "message": "站点名称不能为空"}

        domain = self._extract_domain(url, "")
        slug = re.sub(r"[^a-z0-9]+", "-", (domain or name).lower()).strip("-") or "site"
        key = f"custom:{slug}:{uuid.uuid4().hex[:6]}"
        keepalive_days = self._clamp_int(
            body.get("keepalive_days"),
            default=self._default_keepalive_days,
            min_val=1,
            max_val=3650,
        )
        last_login_date = self._parse_date(
            body.get("last_login_date"), self._today()
        ).isoformat()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        sites_map = self._load_sites_map()
        sites_map[key] = {
            "key": key,
            "name": name,
            "domain": domain,
            "url": url,
            "source": "custom",
            "enabled": True,
            "keepalive_days": keepalive_days,
            "last_login_date": last_login_date,
            "note": str(body.get("note") or "").strip(),
            "updated_at": now_str,
        }
        self._save_sites_map(sites_map)
        return {
            "success": True,
            "message": f"已添加自定义站点「{name}」",
            "data": self._build_status_payload(auto_sync=False),
        }

    def api_delete_site(self, payload: dict = None) -> Dict[str, Any]:
        body = payload or {}
        key = str(body.get("key") or "").strip()
        sites_map = self._load_sites_map()
        if not key or key not in sites_map:
            return {"success": False, "message": "站点不存在"}

        removed = sites_map.pop(key)
        self._save_sites_map(sites_map)
        return {
            "success": True,
            "message": f"已删除「{removed.get('name', key)}」",
            "data": self._build_status_payload(auto_sync=False),
        }

    def api_check_now(self) -> Dict[str, Any]:
        payload = self.check_keepalive(manual=True)
        return {
            "success": True,
            "message": "检查完成" + ("，已发送提醒" if self._notify else ""),
            "data": payload,
        }

    def api_test_notify(self) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        title = "🛡️ PT站保活提醒 · 测试通知"
        text = (
            f"{title}\n━━━━━━━━━━━━━━\n"
            "如果你看到这条消息，说明 PT站保活提醒 通知通道配置正常。\n"
            f"⏱ 时间：{now_str}"
        )
        ok, msg = self._send_notification(title=title, text=text)
        return {"success": ok, "message": msg}
