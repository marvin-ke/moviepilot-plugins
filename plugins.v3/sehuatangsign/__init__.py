import os
import random
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests

from app.core.event import Event, eventmanager
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase
from app.schemas.types import EventType, MessageType as NotificationType

try:
    from app.runtime.settings import get_runtime_setting
except Exception:
    from app.sdk.config import settings as _sdk_settings

    def get_runtime_setting(key: str, default: Any = None) -> Any:
        return getattr(_sdk_settings, key, default)

from . import checkin, sehuatang


TZ = ZoneInfo("Asia/Shanghai")


def _now_tz() -> datetime:
    return datetime.now(TZ)


class SehuatangSign(_PluginBase):
    """
    98堂（色花堂）每日自动签到插件
    """

    plugin_name = "98堂签到"
    plugin_desc = "98堂每日自动签到，支持多账号与点选验证码识别。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/SehuatangSignV4.png"
    plugin_version = "3.0.40"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "sehuatangsign_"
    plugin_order = 0
    auth_level = 2

    CONFIG_KEYS = (
        "enabled",
        "notify",
        "tg_bot_token",
        "tg_chat_id",
        "tg_bot_cmd_enabled",
        "cron",
        "random_delay",
        "retry",
        "retry_interval",
        "remark",
        "uid",
        "cookie",
        "remark2",
        "uid2",
        "cookie2",
        "proxy",
        "use_system_proxy",
        "auto_reply_enabled",
        "auto_reply_fid",
        "auto_reply_messages",
    )

    RETRY_DATA_KEY = "sht_attempts_today"
    DATA_CACHE_KEY = "sht_accounts_cache"
    DATA_RECORDS_KEY = "sht_records"

    def init_plugin(self, config: dict = None):
        self._sign_lock = getattr(self, "_sign_lock", None) or threading.Lock()
        self._retry_lock = getattr(self, "_retry_lock", None) or threading.Lock()
        self._retry_timer: Optional[threading.Timer] = getattr(self, "_retry_timer", None)
        self._retry_next_at: float = getattr(self, "_retry_next_at", 0.0)
        self._attempts_today: Optional[Dict[str, Any]] = getattr(self, "_attempts_today", None)
        self._stop_tg_cmd_loop()
        self._stop_event = threading.Event()
        self._stopped = False

        self._enabled = False
        self._notify = True
        self._tg_bot_token = ""
        self._tg_chat_id = ""
        self._tg_bot_cmd_enabled = True
        self._cron = "0 12 * * *"
        self._random_delay = 300
        self._retry = 3
        self._retry_interval = 10
        self._remark = ""
        self._uid = ""
        self._cookie = ""
        self._remark2 = ""
        self._uid2 = ""
        self._cookie2 = ""
        self._proxy = ""
        self._use_system_proxy = True
        self._auto_reply_enabled = False
        self._auto_reply_fid = "141"
        self._auto_reply_messages = ""
        self._run_once = False

        if config:
            self._enabled = bool(config.get("enabled", False))
            self._notify = bool(config.get("notify", True))
            self._tg_bot_token = str(config.get("tg_bot_token") or "").strip()
            self._tg_chat_id = str(config.get("tg_chat_id") or "").strip()
            self._tg_bot_cmd_enabled = bool(config.get("tg_bot_cmd_enabled", True))
            self._cron = str(config.get("cron") or "0 12 * * *").strip() or "0 12 * * *"
            self._random_delay = self._clamp_int(config.get("random_delay"), 300, 0, 360)
            self._retry = self._clamp_int(config.get("retry"), 3, 0, 5)
            self._retry_interval = self._clamp_int(config.get("retry_interval"), 10, 1, 240)
            self._remark = str(config.get("remark") or "").strip()
            self._uid = str(config.get("uid") or "").strip()
            self._cookie = str(config.get("cookie") or "").strip()
            self._remark2 = str(config.get("remark2") or "").strip()
            self._uid2 = str(config.get("uid2") or "").strip()
            self._cookie2 = str(config.get("cookie2") or "").strip()
            self._proxy = str(config.get("proxy") or "").strip()
            self._use_system_proxy = bool(config.get("use_system_proxy", True))
            self._auto_reply_enabled = bool(config.get("auto_reply_enabled", False))
            raw_fid = str(config.get("auto_reply_fid") or "141").strip()
            self._auto_reply_fid = raw_fid if raw_fid.isdigit() else "141"
            self._auto_reply_messages = str(config.get("auto_reply_messages") or "").strip()
            self._run_once = bool(config.get("run_once", False))

        self._accounts = self._build_accounts()

        if self._run_once:
            self._run_once = False
            self.__update_config()
            if self._accounts:
                threading.Thread(
                    target=self._sign_job,
                    kwargs={"manual": True},
                    daemon=True,
                ).start()
            else:
                logger.warning("98堂签到：未配置账号 UID 与 Cookie，无法立即签到")

        if self._enabled and self._tg_bot_cmd_enabled and self._tg_bot_token:
            self._start_tg_cmd_loop()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return [
            {
                "cmd": "/98_sign",
                "event": EventType.PluginAction,
                "desc": "98堂立即签到",
                "category": "",
                "data": {"action": "sehuatang_sign"},
            }
        ]

    @eventmanager.register(EventType.PluginAction)
    def handle_command(self, event: Event):
        if not self._enabled or not event or not event.event_data:
            return
        if event.event_data.get("action") != "sehuatang_sign":
            return
        logger.info("收到命令 /98_sign，立即触发 98堂签到...")
        threading.Thread(
            target=self._sign_job,
            kwargs={"manual": True},
            name="SehuatangSign-Cmd",
            daemon=True,
        ).start()

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/workbench",
                "endpoint": self._api_workbench,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取 98堂签到只读工作台快照",
            },
            {
                "path": "/config",
                "endpoint": self._api_config,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取 98堂签到当前配置",
            },
            {
                "path": "/config",
                "endpoint": self._api_save_config,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "保存 98堂签到配置并热重载",
            },
            {
                "path": "/signin",
                "endpoint": self._api_signin,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "立即触发一次 98堂签到",
            },
        ]

    @staticmethod
    def get_render_mode() -> Tuple[str, str]:
        return "vue", "dist/assets"

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        return [], self._current_config()

    def get_page(self) -> List[dict]:
        return []

    def _kick_sign_job(self):
        """非阻塞触发定时签到：立即投递后台守护线程，不长期占用 MP 插件生命周期准入锁。"""
        if self._stopped or not self._enabled:
            return
        threading.Thread(
            target=self._sign_job,
            kwargs={"manual": False},
            name="SehuatangSign-Cron",
            daemon=True,
        ).start()

    def get_service(self) -> List[Dict[str, Any]]:
        if self._enabled and self._cron:
            try:
                from apscheduler.triggers.cron import CronTrigger
                return [
                    {
                        "id": "SehuatangSign",
                        "name": "98堂每日自动签到",
                        "trigger": CronTrigger.from_crontab(self._cron),
                        "func": self._kick_sign_job,
                        "kwargs": {},
                    }
                ]
            except Exception as e:
                logger.error(f"98堂签到 Cron 表达式无效 ({self._cron})：{e}")
        return []

    def stop_service(self):
        self._stopped = True
        if hasattr(self, "_stop_event"):
            self._stop_event.set()
        self._stop_tg_cmd_loop()
        self._cancel_retry()

    # ======================== 配置与账号 ========================

    @staticmethod
    def _clamp_int(value: Any, default: int, lo: int, hi: int) -> int:
        if isinstance(value, bool):
            return default
        try:
            n = int(str(value).strip())
        except Exception:
            return default
        return max(lo, min(hi, n))

    def _current_config(self) -> Dict[str, Any]:
        return {
            "enabled": bool(getattr(self, "_enabled", False)),
            "notify": bool(getattr(self, "_notify", True)),
            "tg_bot_token": str(getattr(self, "_tg_bot_token", "") or ""),
            "tg_chat_id": str(getattr(self, "_tg_chat_id", "") or ""),
            "tg_bot_cmd_enabled": bool(getattr(self, "_tg_bot_cmd_enabled", True)),
            "cron": str(getattr(self, "_cron", "0 12 * * *") or "0 12 * * *"),
            "random_delay": int(getattr(self, "_random_delay", 300)),
            "retry": int(getattr(self, "_retry", 3)),
            "retry_interval": int(getattr(self, "_retry_interval", 10)),
            "remark": str(getattr(self, "_remark", "") or ""),
            "uid": str(getattr(self, "_uid", "") or ""),
            "cookie": str(getattr(self, "_cookie", "") or ""),
            "remark2": str(getattr(self, "_remark2", "") or ""),
            "uid2": str(getattr(self, "_uid2", "") or ""),
            "cookie2": str(getattr(self, "_cookie2", "") or ""),
            "proxy": str(getattr(self, "_proxy", "") or ""),
            "use_system_proxy": bool(getattr(self, "_use_system_proxy", True)),
            "auto_reply_enabled": bool(getattr(self, "_auto_reply_enabled", False)),
            "auto_reply_fid": str(getattr(self, "_auto_reply_fid", "141") or "141"),
            "auto_reply_messages": str(getattr(self, "_auto_reply_messages", "") or ""),
            "run_once": False,
        }

    def __update_config(self):
        self.update_config(self._current_config())

    def _build_accounts(self) -> List[Dict[str, str]]:
        rows: List[Dict[str, str]] = []
        if self._uid or self._cookie:
            rows.append({
                "key": "account_1",
                "label": self._remark or "账号 1",
                "uid": self._uid,
                "cookie": self._cookie,
            })
        if self._uid2 or self._cookie2:
            rows.append({
                "key": "account_2",
                "label": self._remark2 or "账号 2",
                "uid": self._uid2,
                "cookie": self._cookie2,
            })
        return rows

    # ======================== 工作台 & 配置 API ========================

    def _api_config(self) -> Dict[str, Any]:
        return {"success": True, "data": self._current_config()}

    def _api_save_config(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not isinstance(payload, dict):
            return {"success": False, "message": "配置格式无效"}
        cfg = self._current_config()
        for key in self.CONFIG_KEYS:
            if key in payload:
                cfg[key] = payload[key]
        cfg["run_once"] = bool(payload.get("run_once", False))
        try:
            self.update_config(cfg)
            self.init_plugin(cfg)
            return {
                "success": True,
                "message": "配置已保存",
                "data": self._current_config(),
            }
        except Exception as e:
            logger.error(f"98堂签到保存配置失败：{e}")
            return {"success": False, "message": f"保存失败：{e}"}

    def _api_signin(self) -> Dict[str, Any]:
        if not self._accounts:
            return {"success": False, "message": "请先配置至少一个账号的 UID 和 Cookie"}
        if self._sign_lock.locked():
            return {"success": False, "message": "已有签到任务正在运行，请稍后刷新状态"}
        threading.Thread(target=self._sign_job, kwargs={"manual": True}, daemon=True).start()
        return {"success": True, "message": "已触发立即签到，请稍后刷新状态"}

    def _api_workbench(self) -> Dict[str, Any]:
        now = _now_tz()
        today_str = now.strftime("%Y-%m-%d")
        cache_map = self.get_data(self.DATA_CACHE_KEY)
        if not isinstance(cache_map, dict):
            cache_map = {}
        raw_recs = self.get_data(self.DATA_RECORDS_KEY)
        records = [dict(r) for r in raw_recs if isinstance(r, dict)] if isinstance(raw_recs, list) else []
        records = self._with_inferred_awards(records)
        records.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("time") or "")), reverse=True)

        accounts_snap: List[Dict[str, Any]] = []
        for acct in getattr(self, "_accounts", []):
            akey = acct["key"]
            ac_cache = cache_map.get(akey)
            if not isinstance(ac_cache, dict):
                ac_cache = {}
            ac_recs = [r for r in records if str(r.get("account_key") or "") == akey]
            accounts_snap.append({
                "key": akey,
                "label": acct["label"],
                "uid": acct["uid"],
                "configured": bool(acct["uid"] and acct["cookie"]),
                "account": {
                    "uid": acct["uid"] or ac_cache.get("uid") or "",
                    "total": ac_cache.get("total"),
                    "money": ac_cache.get("money"),
                    "days": ac_cache.get("days"),
                    "reward_total": ac_cache.get("reward_total"),
                    "last_signin_date": ac_cache.get("last_signin_date"),
                },
                "records": ac_recs,
            })

        return {
            "records": records,
            "accounts": accounts_snap,
            "enabled": bool(self._enabled),
            "cron": self._cron,
            "today": today_str,
            "configured": any(bool(a["uid"] and a["cookie"]) for a in getattr(self, "_accounts", [])),
            "running": self._sign_lock.locked(),
            "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "retry": self._retry_snapshot(),
        }

    def _retry_snapshot(self) -> Dict[str, Any]:
        next_at = None
        if self._retry_next_at > time.time():
            next_at = datetime.fromtimestamp(self._retry_next_at, TZ).strftime("%Y-%m-%d %H:%M")
        return {
            "count": self._retry,
            "interval": self._retry_interval,
            "budget": self._retry + 1,
            "attempts": self._attempts(),
            "next_at": next_at,
        }

    # ======================== Cookie & 网络 ========================

    @staticmethod
    def _parse_cookie(value: str) -> List[Dict[str, Any]]:
        if not isinstance(value, str) or not value.strip() or len(value) > 16384:
            raise ValueError("Cookie 格式无效或为空")
        cookies: List[Dict[str, Any]] = []
        for part in value.split(";"):
            part = part.strip()
            if not part:
                continue
            name, sep, cookie_val = part.partition("=")
            name, cookie_val = name.strip(), cookie_val.strip()
            if (
                not sep
                or not re.fullmatch(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+", name)
                or not cookie_val
                or any(ch in cookie_val for ch in "\r\n;")
            ):
                raise ValueError("Cookie 包含非法字符或格式不正确")
            cookies.append({
                "name": name,
                "value": cookie_val,
                "domain": ".sehuatang.org",
                "path": "/",
                "secure": True,
                "httpOnly": False,
            })
        names = {c["name"] for c in cookies}
        if not any(n.endswith("_auth") and n[:-5] + "_saltkey" in names for n in names):
            raise ValueError("Cookie 缺少完整登录凭证（需包含 *_auth 与 *_saltkey）")
        return cookies

    def _resolve_proxy(self) -> Optional[str]:
        if self._use_system_proxy:
            return str(get_runtime_setting("PROXY_HOST") or "").strip() or None
        return self._proxy or None

    @staticmethod
    def _http_precheck(candidate: dict, expected_uid: str, proxy: Optional[str]) -> Dict[str, Any]:
        """用 requests 访问论坛首页与积分页，触发每日登录奖励(+1 金钱)并读取积分/金钱；若遇 CF 挑战则返回空，由浏览器接管。"""
        info: Dict[str, Any] = {}
        try:
            sess = requests.Session()
            for c in candidate.get("cookies") or []:
                sess.cookies.set(c["name"], c["value"], domain=c["domain"], path=c.get("path") or "/")
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
            }
            proxies = {"http": proxy, "https": proxy} if proxy else None
            origin = sehuatang.origin_for_cookies(candidate.get("cookies") or [])
            pages = []
            for path in sehuatang.PATHS:
                resp = sess.get(urljoin(origin, path), headers=headers, proxies=proxies, timeout=20)
                if resp.status_code != 200:
                    return info
                parsed = sehuatang.parse_page(resp.content)
                if not parsed.get("logged_in") or (expected_uid and parsed.get("uid") != str(expected_uid)):
                    return info
                pages.append(parsed)
            if len(pages) == 4:
                ev = sehuatang.evaluate(pages, _now_tz())
                info["total"] = ev.get("total")
                info["money"] = ev.get("money")
                info["login_reward_confirmed"] = bool(ev.get("reward_confirmed"))
                info["login_reward_amount"] = ev.get("reward_amount")
                info["login_reward_time"] = ev.get("reward_time")
        except Exception:
            pass
        return info

    # ======================== 定时任务 & 重试 ========================

    def _attempts(self) -> int:
        today = _now_tz().strftime("%Y-%m-%d")
        state = self._attempts_today
        if not isinstance(state, dict) or state.get("date") != today:
            stored = self.get_data(self.RETRY_DATA_KEY)
            count = 0
            if isinstance(stored, dict) and stored.get("date") == today:
                count = self._clamp_int(stored.get("count"), 0, 0, 99)
            state = {"date": today, "count": count}
            self._attempts_today = state
        return int(state["count"])

    def _bump_attempts(self) -> int:
        today = _now_tz().strftime("%Y-%m-%d")
        count = self._attempts() + 1
        state = {"date": today, "count": count}
        self._attempts_today = state
        self.save_data(self.RETRY_DATA_KEY, state)
        return count

    def _reset_attempts(self):
        today = _now_tz().strftime("%Y-%m-%d")
        state = {"date": today, "count": 0}
        self._attempts_today = state
        self.save_data(self.RETRY_DATA_KEY, state)

    def _cancel_retry(self):
        with self._retry_lock:
            if self._retry_timer is not None:
                self._retry_timer.cancel()
                self._retry_timer = None
            self._retry_next_at = 0.0

    def _schedule_retry(self, attempt: int, msg: str) -> bool:
        if self._stopped or self._retry <= 0 or attempt >= self._retry + 1:
            return False
        delay = self._retry_interval * 60
        with self._retry_lock:
            if self._retry_timer is not None:
                self._retry_timer.cancel()
            self._retry_next_at = time.time() + delay
            timer = threading.Timer(delay, self._sign_job, kwargs={"retrying": True})
            timer.daemon = True
            self._retry_timer = timer
            timer.start()
        logger.warning(f"98堂签到失败（{msg}），将在 {self._retry_interval} 分钟后第 {attempt + 1}/{self._retry + 1} 次重试")
        return True

    def _sign_job(self, manual: bool = False, retrying: bool = False):
        if self._stopped:
            return
        if not self._accounts:
            logger.warning("98堂签到：未配置任何账号，跳过执行")
            return
        if not manual and not self._enabled:
            return
        if not manual and not retrying and self._random_delay > 0:
            delay_sec = random.randint(0, self._random_delay * 60)
            if delay_sec > 0:
                logger.info(
                    f"98堂定时签到进入随机延迟：将在 {delay_sec // 60} 分 {delay_sec % 60} 秒后执行"
                    f"（随机区间 0~{self._random_delay} 分钟）"
                )
                if self._stop_event.wait(delay_sec) or self._stopped:
                    return
        if not self._sign_lock.acquire(blocking=False):
            logger.info("98堂签到：已有签到任务在运行，跳过本次触发")
            return
        try:
            self._sign_attempt(manual=manual, retrying=retrying)
        finally:
            self._sign_lock.release()

    def _sign_attempt(self, manual: bool, retrying: bool) -> None:
        budget = self._retry + 1
        if not retrying:
            self._cancel_retry()
            if manual:
                self._reset_attempts()
        attempts = self._attempts()
        if attempts >= budget:
            logger.info(f"98堂今日尝试已达 {attempts} 次上限，不再重试")
            return
        attempt = self._bump_attempts()
        trigger = "手动" if manual else ("重试" if retrying else "定时")
        logger.info(f"98堂自动签到开始（{trigger}，当日第 {attempt}/{budget} 次，共 {len(self._accounts)} 个账号）")

        proxy = self._resolve_proxy()
        results: List[Dict[str, Any]] = []
        any_failed = False

        for acct in self._accounts:
            if self._stopped:
                break
            res = self._run_single_account(acct, proxy)
            results.append(res)
            if not res.get("ok"):
                any_failed = True

        retry_hint = ""
        if any_failed and not all(r.get("fatal") for r in results if not r.get("ok")):
            fail_msg = next((r.get("msg") for r in results if not r.get("ok")), "未知错误")
            if self._schedule_retry(attempt, str(fail_msg)):
                retry_hint = f"将在 {self._retry_interval} 分钟后第 {attempt + 1}/{budget} 次重试"

        if not any_failed:
            self._reset_attempts()

        if results:
            if self._notify:
                self._send_combined_notify(results, retry_hint=retry_hint)
            else:
                logger.info("98堂已关闭通知开关，跳过发送汇总通知")

    def _run_single_account(self, acct: Dict[str, str], proxy: Optional[str]) -> Dict[str, Any]:
        now = _now_tz()
        today = now.strftime("%Y-%m-%d")
        now_time = now.strftime("%H:%M:%S")
        key = acct["key"]
        label = acct["label"]
        uid = acct["uid"]
        cookie_str = acct["cookie"]

        if not uid or not uid.isdigit():
            res = {
                "account_key": key,
                "label": label,
                "uid": uid,
                "ok": False,
                "fatal": True,
                "already": False,
                "date": today,
                "time": now_time,
                "msg": "数字 UID 未填写或格式无效",
            }
            self._append_record(res)
            return res

        try:
            cookies = self._parse_cookie(cookie_str)
        except Exception as exc:
            res = {
                "account_key": key,
                "label": label,
                "uid": uid,
                "ok": False,
                "fatal": True,
                "already": False,
                "date": today,
                "time": now_time,
                "msg": str(exc),
            }
            self._append_record(res)
            return res

        candidate = {
            "label": label,
            "updated_at": now.isoformat(),
            "cookies": cookies,
        }

        pre = self._http_precheck(candidate, uid, proxy)
        beijing_day = datetime.now(TZ).date().isoformat()
        attempt_no = max(1, min(5, int(self._attempts() or 0) + 1))
        retry_permit = {
            "day": beijing_day,
            "uid": str(uid),
            "id": f"sht-{uid}-{beijing_day}-{attempt_no}",
            "number": attempt_no,
        }
        try:
            reply_cfg = (
                {
                    "enabled": True,
                    "fid": str(getattr(self, "_auto_reply_fid", "141") or "141"),
                    "messages_text": str(getattr(self, "_auto_reply_messages", "") or ""),
                }
                if getattr(self, "_auto_reply_enabled", False)
                else None
            )
            addition = checkin.run_worker(
                candidate,
                uid,
                proxy,
                should_stop=lambda: self._stopped,
                timeout=240 if reply_cfg else 180,
                read_only=False,
                retry_permit=retry_permit,
                reply_config=reply_cfg,
            )
        except Exception as exc:
            err = str(exc) or type(exc).__name__
            logger.error(f"98堂账号 [{label}] 签到执行异常：{err}")
            res = {
                "account_key": key,
                "label": label,
                "uid": uid,
                "ok": False,
                "already": False,
                "date": today,
                "time": now_time,
                "msg": err,
            }
            self._append_record(res)
            return res

        status = str(addition.get("checkin_status") or "failed")
        confirmed = bool(addition.get("checkin_confirmed"))
        already = status == "already_signed"
        award = addition.get("checkin_reward_amount")
        if award is None and isinstance(addition.get("checkin_money_change"), int) and addition["checkin_money_change"] > 0:
            award = addition["checkin_money_change"]
        money_after = addition.get("checkin_money_after")
        if money_after is None:
            money_after = pre.get("money")
        days = addition.get("checkin_days")
        reward_total = addition.get("checkin_reward_total")
        total_points = addition.get("checkin_total_after")
        if total_points is None:
            total_points = pre.get("total")

        cache_map = self.get_data(self.DATA_CACHE_KEY)
        prev_cache = dict(cache_map.get(key) or {}) if isinstance(cache_map, dict) and isinstance(cache_map.get(key), dict) else {}
        if prev_cache.get("day_base_date") == today and isinstance(prev_cache.get("day_base_money"), int):
            day_base_money = prev_cache.get("day_base_money")
        elif prev_cache.get("day_base_date") != today and isinstance(prev_cache.get("money"), int):
            day_base_money = prev_cache.get("money")
        else:
            day_base_money = None
            recs = self.get_data(self.DATA_RECORDS_KEY)
            if isinstance(recs, list):
                for rec in recs:
                    if (
                        isinstance(rec, dict)
                        and str(rec.get("account_key") or "") == key
                        and str(rec.get("date") or "") < today
                        and isinstance(rec.get("balance"), int)
                    ):
                        day_base_money = int(rec["balance"])
                        break
            if day_base_money is None:
                if isinstance(addition.get("checkin_money_init"), int):
                    day_base_money = addition.get("checkin_money_init")
                elif isinstance(addition.get("checkin_money_before"), int):
                    day_base_money = addition.get("checkin_money_before")

        login_confirmed = bool(addition.get("checkin_login_reward_confirmed") or pre.get("login_reward_confirmed"))
        login_coin_delta = int(addition.get("checkin_login_coin_delta") or 0)
        login_time = str(addition.get("checkin_login_reward_time") or pre.get("login_reward_time") or "").strip()
        raw_login_amt = addition.get("checkin_login_reward_amount") or pre.get("login_reward_amount")
        login_award = login_coin_delta if login_coin_delta > 0 else (int(raw_login_amt or 1) if login_confirmed else 0)
        today_net = (
            int(money_after) - int(day_base_money)
            if isinstance(money_after, int) and isinstance(day_base_money, int)
            else None
        )
        reply_reward = addition.get("reply_reward_amount")
        credit_reward = addition.get("checkin_today_credit_reward")
        if confirmed:
            if isinstance(today_net, int) and today_net > 0 and (award is None or today_net > award):
                award = today_net
            elif award is None:
                fallback_amt = (login_award if login_confirmed and login_award > 0 else 0) + (
                    int(reply_reward) if isinstance(reply_reward, int) and reply_reward > 0 else 0
                )
                if isinstance(credit_reward, int) and credit_reward > fallback_amt:
                    fallback_amt = credit_reward
                if fallback_amt > 0:
                    award = fallback_amt

        if confirmed:
            if already:
                msg = f"今日已签到（今日 +{award} 金钱）" if isinstance(award, int) and award > 0 else "今日已签到"
            elif award is not None:
                msg = f"签到成功（+{award} 金钱）"
            else:
                msg = "站点已确认签到"
        else:
            reason = str(addition.get("checkin_failure_reason") or "").strip()
            evidence = str(addition.get("checkin_evidence") or "").strip()
            stage = str(addition.get("checkin_error_stage") or "").strip()
            err_type = str(addition.get("checkin_error_type") or "").strip()
            err_detail = str(addition.get("checkin_error_detail") or "").strip()
            detail_parts = [p for p in (stage, err_type, err_detail) if p]
            if reason:
                msg = f"{reason}（{', '.join(detail_parts)}）" if detail_parts else reason
            else:
                msg = evidence or err_type or "签到失败"

        if login_confirmed:
            time_hint = login_time[5:] if len(login_time) >= 16 else login_time
            login_summary = f"每日登录 +{login_award}" + (f"（{time_hint} 到账）" if time_hint else "（今日已领）")
        else:
            time_hint = login_time[5:] if len(login_time) >= 16 else login_time
            login_summary = "每日登录未加金币" + (f"（上次 {time_hint}）" if time_hint else "")

        reply_summary = ""
        reply_confirmed = bool(addition.get("reply_confirmed"))
        reply_status = str(addition.get("reply_status") or "")
        reply_fid = str(addition.get("reply_fid") or getattr(self, "_auto_reply_fid", "141") or "141")
        reply_tid = str(addition.get("reply_tid") or "").strip()
        reply_reward = addition.get("reply_reward_amount")
        reply_err = str(addition.get("reply_error") or "").strip()
        if addition.get("reply_enabled"):
            if reply_status == "already_replied":
                reply_summary = f"fid={reply_fid} 今日已回帖" + (f"（#{reply_tid}）" if reply_tid else "")
            elif reply_confirmed:
                reply_summary = f"fid={reply_fid} 已回帖" + (f" #{reply_tid}" if reply_tid else "")
                if isinstance(reply_reward, int) and reply_reward > 0:
                    reply_summary += f"（+{reply_reward} 金钱）"
            else:
                reply_summary = f"回帖未完成（{reply_err or '详见日志'}）"

        log_extra = login_summary
        if reply_summary:
            log_extra += f" · {reply_summary}"
        if today_net is not None:
            log_extra += f" · 今日总变动 {'+' if today_net >= 0 else ''}{today_net}"
        if isinstance(money_after, int):
            log_extra += f" · 当前金钱 {money_after}"

        res = {
            "account_key": key,
            "label": label,
            "uid": uid,
            "ok": confirmed,
            "already": already,
            "award": award,
            "login_confirmed": login_confirmed,
            "login_award": login_award,
            "login_time": login_time,
            "login_summary": login_summary,
            "reply_summary": reply_summary,
            "reply_confirmed": reply_confirmed,
            "reply_tid": reply_tid or None,
            "today_net": today_net,
            "balance": money_after,
            "total": total_points,
            "days": days,
            "reward_total": reward_total,
            "date": today,
            "time": now_time,
            "msg": f"{msg} · {reply_summary}" if reply_summary else msg,
        }

        self._save_account_cache(key, {
            "uid": uid,
            "total": total_points,
            "money": money_after,
            "day_base_date": today,
            "day_base_money": day_base_money,
            "days": days,
            "reward_total": reward_total,
            "last_signin_date": today if confirmed else None,
            "last_reply_date": today if reply_confirmed else None,
            "last_reply_tid": reply_tid or None,
        })
        self._append_record(res)
        logger.info(f"98堂账号 [{label}]：{msg}；{log_extra}")
        return res

    # ======================== 存储与通知 ========================

    def _save_account_cache(self, key: str, patch: Dict[str, Any]):
        cache_map = self.get_data(self.DATA_CACHE_KEY)
        cache_map = dict(cache_map) if isinstance(cache_map, dict) else {}
        prev = dict(cache_map.get(key) or {}) if isinstance(cache_map.get(key), dict) else {}
        for k, v in patch.items():
            if v is not None:
                prev[k] = v
        cache_map[key] = prev
        self.save_data(self.DATA_CACHE_KEY, cache_map)

    @staticmethod
    def _with_inferred_awards(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        by_acct: Dict[str, List[Dict[str, Any]]] = {}
        for rec in records:
            by_acct.setdefault(str(rec.get("account_key") or ""), []).append(rec)
        for acct_recs in by_acct.values():
            acct_recs.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("time") or "")))
            prev_with_bal: Optional[Dict[str, Any]] = None
            for rec in acct_recs:
                cur_bal = rec.get("balance")
                cur_award = rec.get("award")
                if rec.get("success") and (cur_award is None or cur_award == 0) and prev_with_bal is not None:
                    prev_bal = prev_with_bal.get("balance")
                    if isinstance(cur_bal, int) and isinstance(prev_bal, int):
                        delta = cur_bal - prev_bal
                        prev_days = prev_with_bal.get("days")
                        cur_days = rec.get("days")
                        progressed = (
                            (isinstance(prev_days, int) and isinstance(cur_days, int) and cur_days > prev_days)
                            or (str(rec.get("date") or "") > str(prev_with_bal.get("date") or ""))
                        )
                        if progressed and 0 < delta <= 50:
                            rec["award"] = delta
                if isinstance(cur_bal, int):
                    prev_with_bal = rec
        return records

    def _append_record(self, res: Dict[str, Any]):
        recs = self.get_data(self.DATA_RECORDS_KEY)
        recs = [r for r in recs if isinstance(r, dict)] if isinstance(recs, list) else []
        key = str(res.get("account_key") or "")
        day = str(res.get("date") or "")
        prev_today = next(
            (r for r in recs if str(r.get("account_key") or "") == key and str(r.get("date") or "") == day),
            None,
        )
        recs = [
            r for r in recs
            if not (str(r.get("account_key") or "") == key and str(r.get("date") or "") == day)
        ]

        new_award = res.get("award")
        new_already = bool(res.get("already"))
        new_msg = str(res.get("msg") or "")
        if isinstance(prev_today, dict):
            prev_award = prev_today.get("award")
            if isinstance(prev_award, int) and prev_award > 0:
                if not isinstance(new_award, int) or new_award < prev_award:
                    new_award = prev_award
            if prev_today.get("success") and not prev_today.get("already") and new_already:
                new_already = False
                prev_msg = str(prev_today.get("message") or prev_today.get("msg") or "").strip()
                reply_sum = str(res.get("reply_summary") or "").strip()
                if prev_msg:
                    if reply_sum and reply_sum not in prev_msg:
                        new_msg = f"{prev_msg.split(' · fid=')[0].split(' · 回帖未完成')[0]} · {reply_sum}"
                    else:
                        new_msg = prev_msg

        recs.insert(0, {
            "account_key": key,
            "label": res.get("label") or "",
            "uid": res.get("uid") or "",
            "date": day,
            "time": res.get("time") or "",
            "success": bool(res.get("ok")),
            "already": new_already,
            "award": new_award,
            "balance": res.get("balance"),
            "days": res.get("days"),
            "message": new_msg,
        })
        self.save_data(self.DATA_RECORDS_KEY, recs[:300])

    def _send_combined_notify(self, results: List[Dict[str, Any]], retry_hint: str = ""):
        today = next((r.get("date") for r in results if r.get("date")), None) or _now_tz().strftime("%Y-%m-%d")
        now_str = _now_tz().strftime("%Y-%m-%d %H:%M:%S")
        title = f"🌺 98堂签到汇总（{today}）"
        blocks: List[str] = []
        for r in results:
            label = str(r.get("label") or "").strip() or "账号"
            head = f"👤 {label}"
            if r.get("ok") and r.get("already"):
                line2 = "  · 状态：今日已签到"
            elif r.get("ok"):
                award = r.get("award")
                line2 = f"  · 状态：签到成功（+{award} 金钱）" if award is not None else "  · 状态：签到成功"
            else:
                line2 = f"  · 状态：失败（{r.get('msg') or '未知'}）"
            login_summary = str(r.get("login_summary") or "").strip()
            today_net = r.get("today_net")
            bal = r.get("balance")
            days = r.get("days")
            bal_str = str(bal) if bal is not None else "—"
            if today_net is not None:
                bal_str += f"（今日 {'+' if today_net >= 0 else ''}{today_net}）"
            days_str = f"{days} 天" if days is not None else "—"
            line3 = f"  · 金钱：{bal_str} · 累计 {days_str}"
            lines = [head, line2]
            if login_summary:
                lines.append(f"  · 登录：{login_summary}")
            reply_summary = str(r.get("reply_summary") or "").strip()
            if reply_summary:
                lines.append(f"  · 回帖：{reply_summary}")
            lines.append(line3)
            blocks.append("\n".join(lines))
        sep = "────────────────"
        text = f"{sep}\n" + f"\n{sep}\n".join(blocks) + f"\n\n⏱ {now_str}"
        if retry_hint:
            text += f"\n⏳ {retry_hint}"
        if self._tg_bot_token and self._tg_chat_id:
            try:
                proxy = self._resolve_proxy()
                proxies = {"http": proxy, "https": proxy} if proxy else None
                resp = requests.post(
                    f"https://api.telegram.org/bot{self._tg_bot_token}/sendMessage",
                    json={"chat_id": self._tg_chat_id, "text": f"{title}\n{text}"},
                    proxies=proxies,
                    timeout=20,
                )
                if resp.status_code == 200 and resp.json().get("ok"):
                    logger.info("98堂 TG 机器人汇总通知发送成功")
                    return
                logger.warning(f"98堂 TG 机器人通知返回异常（{resp.status_code}），回退到 MP 通知")
            except Exception as e:
                logger.warning(f"98堂 TG 机器人通知发送失败（{e}），回退到 MP 通知")
        try:
            self.post_message(mtype=NotificationType.Plugin, title=title, text=text)
            logger.info("98堂 MP 默认汇总通知已投递")
        except Exception as e:
            logger.error(f"98堂汇总通知发送失败：{e}")

    # ======================== 单 Bot TG 命令中控轮询 ========================

    def _stop_tg_cmd_loop(self):
        ev = getattr(self, "_tg_cmd_stop", None)
        if ev is not None:
            ev.set()
        self._tg_cmd_stop = None

    def _start_tg_cmd_loop(self):
        token = str(getattr(self, "_tg_bot_token", "") or "").strip()
        if not token:
            return
        allowed_chat = str(getattr(self, "_tg_chat_id", "") or "").strip()
        stop_ev = threading.Event()
        self._tg_cmd_stop = stop_ev
        threading.Thread(
            target=self._tg_cmd_loop,
            args=(stop_ev, token, allowed_chat),
            name="SehuatangSign-TGBot",
            daemon=True,
        ).start()

    @staticmethod
    def _mask_tg_token(err: Any, token: str = "") -> str:
        """脱敏异常信息中的 Telegram Bot Token。"""
        text = str(err)
        if token:
            text = text.replace(token, "***")
        return re.sub(r"/bot[^/\s'\"]+", "/bot***", text)

    def _tg_api(
        self,
        token: str,
        method: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: int = 15,
    ) -> Optional[Dict[str, Any]]:
        proxy = self._resolve_proxy()
        proxies = {"http": proxy, "https": proxy} if proxy else None
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/{method}",
            json=payload or {},
            proxies=proxies,
            timeout=timeout,
        )
        if resp.status_code == 409:
            raise RuntimeError("409 Conflict：同一 Bot Token 正在被其他实例/插件轮询")
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, dict) and data.get("ok") else None

    def _tg_send_reply(
        self,
        token: str,
        chat_id: str,
        text: str,
        reply_markup: Optional[Dict[str, Any]] = None,
    ):
        payload: Dict[str, Any] = {"chat_id": chat_id, "text": text}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            self._tg_api(token, "sendMessage", payload, timeout=15)
        except Exception as e:
            logger.warning(f"98堂 TG 命令回复失败：{self._mask_tg_token(e, token)}")

    def _dispatch_tg_command(self, token: str, chat_id: str, raw_cmd: str):
        cmd = str(raw_cmd or "").strip().split()[0].split("@")[0].lower()
        if cmd in ("/98_sign", "98_sign"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到指令，正在执行【98堂签到】...")
            threading.Thread(
                target=self._sign_job,
                kwargs={"manual": True},
                name="SehuatangSign-TGCmd",
                daemon=True,
            ).start()
            return
        if cmd in ("/yd_sign", "yd_sign", "/dian115_sign", "dian115_sign"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到指令，正在触发【影颠签到】...")
            eventmanager.send_event(EventType.PluginAction, {"action": "dian115_sign"})
            return
        if cmd in ("/chh_sign", "chh_sign"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到指令，正在触发【CHH签到】...")
            eventmanager.send_event(EventType.PluginAction, {"action": "chh_sign"})
            return
        if cmd in ("/meta_refresh", "meta_refresh"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到指令，正在触发【媒体库元数据刷新】...")
            eventmanager.send_event(EventType.PluginAction, {"action": "meta_refresh", "reply_via_tg": True})
            return
        if cmd in ("/meta_status", "meta_status"):
            eventmanager.send_event(EventType.PluginAction, {"action": "meta_status", "reply_via_tg": True})
            return
        if cmd in ("/docker_check", "docker_check"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到指令，正在触发【Docker 更新检测/升级】...")
            eventmanager.send_event(EventType.PluginAction, {"action": "docker_check", "reply_via_tg": True})
            return
        if cmd in ("/docker_prune", "docker_prune"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到指令，正在触发【Docker 无用镜像清理】...")
            eventmanager.send_event(EventType.PluginAction, {"action": "docker_prune", "reply_via_tg": True})
            return
        if cmd in ("/sign_all", "sign_all"):
            self._tg_send_reply(token, chat_id, "⏳ 已收到【一键全签】指令，正在同时触发 98堂、影颠、CHH 签到...")
            threading.Thread(
                target=self._sign_job,
                kwargs={"manual": True},
                name="SehuatangSign-TGCmdAll",
                daemon=True,
            ).start()
            eventmanager.send_event(EventType.PluginAction, {"action": "dian115_sign"})
            eventmanager.send_event(EventType.PluginAction, {"action": "chh_sign"})
            return
        if cmd in ("/sign_help", "sign_help", "/help", "help", "/start", "start"):
            keyboard = {
                "inline_keyboard": [
                    [{"text": "🚀 一键全签（全部 3 个）", "callback_data": "/sign_all"}],
                    [
                        {"text": "🌺 98堂签到", "callback_data": "/98_sign"},
                        {"text": "🎬 影颠签到", "callback_data": "/yd_sign"},
                        {"text": "🔥 CHH签到", "callback_data": "/chh_sign"},
                    ],
                    [
                        {"text": "🔄 元数据刷新", "callback_data": "/meta_refresh"},
                        {"text": "📊 刷新统计", "callback_data": "/meta_status"},
                    ],
                    [
                        {"text": "🐳 Docker检查", "callback_data": "/docker_check"},
                        {"text": "🧹 清理镜像", "callback_data": "/docker_prune"},
                    ],
                ]
            }
            self._tg_send_reply(
                token,
                chat_id,
                "🤖 机器人总控菜单\n"
                "────────────────\n"
                "/sign_all      一键全签（98堂 + 影颠 + CHH）\n"
                "/98_sign       立即执行 98堂签到\n"
                "/yd_sign       立即执行 影颠签到\n"
                "/chh_sign      立即执行 CHH签到\n"
                "/meta_refresh  立即刷新媒体库元数据\n"
                "/meta_status   查看元数据刷新统计\n"
                "/docker_check  Docker 检测更新与按需升级\n"
                "/docker_prune  Docker 清理无用镜像\n"
                "/sign_help     显示本菜单与快捷按钮",
                reply_markup=keyboard,
            )

    def _tg_cmd_loop(self, stop_ev: threading.Event, token: str, allowed_chat: str):
        commands = [
            {"command": "sign_all", "description": "一键全签（98堂 + 影颠 + CHH）"},
            {"command": "98_sign", "description": "立即执行 98堂签到"},
            {"command": "yd_sign", "description": "立即执行 影颠签到"},
            {"command": "chh_sign", "description": "立即执行 CHH签到"},
            {"command": "meta_refresh", "description": "立即刷新媒体库元数据"},
            {"command": "meta_status", "description": "查看元数据刷新统计"},
            {"command": "docker_check", "description": "Docker 检测更新与按需升级"},
            {"command": "docker_prune", "description": "Docker 清理无用镜像"},
            {"command": "sign_help", "description": "查看命令菜单与快捷按钮"},
        ]
        try:
            self._tg_api(token, "deleteWebhook", {"drop_pending_updates": False}, timeout=10)
        except Exception:
            pass
        try:
            self._tg_api(token, "setMyCommands", {"commands": commands}, timeout=15)
            logger.info("98堂 TG 机器人命令总控已启动（/sign_all, /98_sign, /yd_sign, /chh_sign）")
        except Exception as e:
            logger.warning(
                f"98堂 TG 机器人注册菜单失败（将继续尝试监听命令）：{self._mask_tg_token(e, token)}"
            )

        offset = 0
        backoff = 3
        while not stop_ev.is_set() and not self._stopped:
            try:
                data = self._tg_api(
                    token,
                    "getUpdates",
                    {
                        "offset": offset,
                        "timeout": 25,
                        "allowed_updates": ["message", "callback_query"],
                    },
                    timeout=35,
                )
                backoff = 3
                updates = (data or {}).get("result") or []
                for upd in updates:
                    if not isinstance(upd, dict):
                        continue
                    uid_num = upd.get("update_id")
                    if isinstance(uid_num, int):
                        offset = max(offset, uid_num + 1)

                    cb = upd.get("callback_query")
                    if isinstance(cb, dict):
                        cb_id = cb.get("id")
                        msg = cb.get("message") or {}
                        cid = str((msg.get("chat") or {}).get("id") or "")
                        text = str(cb.get("data") or "").strip()
                        if allowed_chat and cid != allowed_chat:
                            continue
                        if cb_id:
                            try:
                                self._tg_api(token, "answerCallbackQuery", {"callback_query_id": cb_id}, timeout=10)
                            except Exception:
                                pass
                        if cid and text:
                            self._dispatch_tg_command(token, cid, text)
                        continue

                    msg = upd.get("message")
                    if isinstance(msg, dict):
                        cid = str((msg.get("chat") or {}).get("id") or "")
                        text = str(msg.get("text") or "").strip()
                        if not text.startswith("/"):
                            continue
                        if allowed_chat and cid != allowed_chat:
                            continue
                        if cid:
                            self._dispatch_tg_command(token, cid, text)
            except Exception as e:
                if stop_ev.is_set() or self._stopped:
                    break
                msg = self._mask_tg_token(e, token)
                is_transient = isinstance(
                    e,
                    (
                        requests.exceptions.ConnectionError,
                        requests.exceptions.Timeout,
                    ),
                )
                if is_transient and backoff == 3:
                    logger.debug(f"98堂 TG 命令轮询连接波动（{backoff}s 后重试）：{msg}")
                else:
                    logger.warning(f"98堂 TG 命令轮询异常（{backoff}s 后重试）：{msg}")
                stop_ev.wait(backoff)
                backoff = min(60, backoff * 2)
