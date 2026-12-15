import random
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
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

from . import chiphell


TZ = ZoneInfo("Asia/Shanghai")


def _now_tz() -> datetime:
    return datetime.now(TZ)


class CHHSign(_PluginBase):
    """
    Chiphell（CHH）每日自动登录签到插件
    """

    plugin_name = "CHH签到"
    plugin_desc = "CHH每日自动签到，支持多账号与邪恶指数核验。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/CHHSign.png"
    plugin_version = "3.0.8"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "chhsign_"
    plugin_order = 0
    auth_level = 2

    CONFIG_KEYS = (
        "enabled",
        "notify",
        "tg_bot_token",
        "tg_chat_id",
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
        "chh_use_proxy",
    )

    RETRY_DATA_KEY = "chh_attempts_today"
    DATA_CACHE_KEY = "chh_accounts_cache"
    DATA_RECORDS_KEY = "chh_records"

    def init_plugin(self, config: dict = None):
        self._sign_lock = getattr(self, "_sign_lock", None) or threading.Lock()
        self._retry_lock = getattr(self, "_retry_lock", None) or threading.Lock()
        self._retry_timer: Optional[threading.Timer] = getattr(self, "_retry_timer", None)
        self._retry_next_at: float = getattr(self, "_retry_next_at", 0.0)
        self._attempts_today: Optional[Dict[str, Any]] = getattr(self, "_attempts_today", None)
        self._stop_event = threading.Event()
        self._stopped = False

        self._enabled = False
        self._notify = True
        self._tg_bot_token = ""
        self._tg_chat_id = ""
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
        self._use_system_proxy = False
        self._chh_use_proxy = False
        self._run_once = False

        if config:
            self._enabled = bool(config.get("enabled", False))
            self._notify = bool(config.get("notify", True))
            self._tg_bot_token = str(config.get("tg_bot_token") or "").strip()
            self._tg_chat_id = str(config.get("tg_chat_id") or "").strip()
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
            self._use_system_proxy = bool(config.get("use_system_proxy", False))
            self._chh_use_proxy = bool(config.get("chh_use_proxy", False))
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
                logger.warning("CHH签到：未配置账号 Cookie，无法立即签到")

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return [
            {
                "cmd": "/chh_sign",
                "event": EventType.PluginAction,
                "desc": "CHH立即签到",
                "category": "",
                "data": {"action": "chh_sign"},
            }
        ]

    @eventmanager.register(EventType.PluginAction)
    def handle_command(self, event: Event):
        if not self._enabled or not event or not event.event_data:
            return
        if event.event_data.get("action") != "chh_sign":
            return
        logger.info("收到命令 /chh_sign，立即触发 CHH签到...")
        threading.Thread(
            target=self._sign_job,
            kwargs={"manual": True},
            name="CHHSign-Cmd",
            daemon=True,
        ).start()

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/workbench",
                "endpoint": self._api_workbench,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取 CHH签到只读工作台快照",
            },
            {
                "path": "/config",
                "endpoint": self._api_config,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取 CHH签到当前配置",
            },
            {
                "path": "/config",
                "endpoint": self._api_save_config,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "保存 CHH签到配置并热重载",
            },
            {
                "path": "/signin",
                "endpoint": self._api_signin,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "立即触发一次 CHH签到",
            },
        ]

    @staticmethod
    def get_render_mode() -> Tuple[str, str]:
        return "vue", "dist/assets"

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        return [], self._current_config()

    def get_page(self) -> List[dict]:
        return []

    def get_service(self) -> List[Dict[str, Any]]:
        if self._enabled and self._cron:
            try:
                from apscheduler.triggers.cron import CronTrigger
                return [
                    {
                        "id": "CHHSign",
                        "name": "CHH每日自动签到",
                        "trigger": CronTrigger.from_crontab(self._cron),
                        "func": self._sign_job,
                        "kwargs": {},
                    }
                ]
            except Exception as e:
                logger.error(f"CHH签到 Cron 表达式无效 ({self._cron})：{e}")
        return []

    def stop_service(self):
        self._stopped = True
        if hasattr(self, "_stop_event"):
            self._stop_event.set()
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
            "use_system_proxy": bool(getattr(self, "_use_system_proxy", False)),
            "chh_use_proxy": bool(getattr(self, "_chh_use_proxy", False)),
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
            logger.error(f"CHH签到保存配置失败：{e}")
            return {"success": False, "message": f"保存失败：{e}"}

    def _api_signin(self) -> Dict[str, Any]:
        if not self._accounts:
            return {"success": False, "message": "请先配置至少一个账号的 Cookie"}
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
        records = [r for r in raw_recs if isinstance(r, dict)] if isinstance(raw_recs, list) else []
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
                "uid": acct["uid"] or ac_cache.get("uid") or "",
                "configured": bool(acct["cookie"]),
                "account": {
                    "uid": acct["uid"] or ac_cache.get("uid") or "",
                    "total": ac_cache.get("total"),
                    "evil": ac_cache.get("evil"),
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
            "configured": any(bool(a["cookie"]) for a in getattr(self, "_accounts", [])),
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
                "domain": ".chiphell.com",
                "path": "/",
                "secure": True,
                "httpOnly": False,
            })
        if not chiphell.has_auth_cookie(cookies):
            raise ValueError("Cookie 缺少完整登录凭证（需包含 *_auth）")
        return cookies

    def _resolve_proxy(self) -> Optional[str]:
        if self._use_system_proxy:
            return str(get_runtime_setting("PROXY_HOST") or "").strip() or None
        return self._proxy or None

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
        logger.warning(f"CHH签到失败（{msg}），将在 {self._retry_interval} 分钟后第 {attempt + 1}/{self._retry + 1} 次重试")
        return True

    def _sign_job(self, manual: bool = False, retrying: bool = False):
        if self._stopped:
            return
        if not self._accounts:
            logger.warning("CHH签到：未配置任何账号，跳过执行")
            return
        if not manual and not self._enabled:
            return
        if not manual and not retrying and self._random_delay > 0:
            delay_sec = random.randint(0, self._random_delay * 60)
            if delay_sec > 0:
                logger.info(
                    f"CHH定时签到进入随机延迟：将在 {delay_sec // 60} 分 {delay_sec % 60} 秒后执行"
                    f"（随机区间 0~{self._random_delay} 分钟）"
                )
                if self._stop_event.wait(delay_sec) or self._stopped:
                    return
        if not self._sign_lock.acquire(blocking=False):
            logger.info("CHH签到：已有签到任务在运行，跳过本次触发")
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
            logger.info(f"CHH今日尝试已达 {attempts} 次上限，不再重试")
            return
        attempt = self._bump_attempts()
        trigger = "手动" if manual else ("重试" if retrying else "定时")
        logger.info(f"CHH自动签到开始（{trigger}，当日第 {attempt}/{budget} 次，共 {len(self._accounts)} 个账号）")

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
                logger.info("CHH已关闭通知开关，跳过发送汇总通知")

    def _run_single_account(self, acct: Dict[str, str], proxy: Optional[str]) -> Dict[str, Any]:
        now = _now_tz()
        today = now.strftime("%Y-%m-%d")
        now_time = now.strftime("%H:%M:%S")
        key = acct["key"]
        label = acct["label"]
        expected_uid = acct["uid"]
        cookie_str = acct["cookie"]

        if expected_uid and not expected_uid.isdigit():
            res = {
                "account_key": key,
                "label": label,
                "uid": expected_uid,
                "ok": False,
                "fatal": True,
                "already": False,
                "date": today,
                "time": now_time,
                "msg": "数字 UID 格式无效",
            }
            self._append_record(res)
            return res

        try:
            cookies = self._parse_cookie(cookie_str)
        except Exception as exc:
            res = {
                "account_key": key,
                "label": label,
                "uid": expected_uid,
                "ok": False,
                "fatal": True,
                "already": False,
                "date": today,
                "time": now_time,
                "msg": str(exc),
            }
            self._append_record(res)
            return res

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": chiphell.ORIGIN,
        }
        chh_proxy = proxy if self._chh_use_proxy else None
        cookie_jar = {c["name"]: c["value"] for c in cookies}

        cache_map = self.get_data(self.DATA_CACHE_KEY)
        prev_cache = (cache_map.get(key) or {}) if isinstance(cache_map, dict) else {}
        prev_evil = prev_cache.get("evil")

        def _fetch_via_curl() -> List[Dict[str, Any]]:
            curl_bin = shutil.which("curl")
            if not curl_bin:
                raise RuntimeError("站点请求返回 HTTP 567")
            cookie_hdr = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
            out_pages: List[Dict[str, Any]] = []
            for path in chiphell.PATHS:
                url = urljoin(chiphell.ORIGIN, path)
                cmd = [
                    curl_bin,
                    "-sS",
                    "-L",
                    "--max-time",
                    "25",
                    "-A",
                    headers["User-Agent"],
                    "-e",
                    headers["Referer"],
                    "-H",
                    f"Accept: {headers['Accept']}",
                    "-H",
                    f"Accept-Language: {headers['Accept-Language']}",
                    "-H",
                    f"Cookie: {cookie_hdr}",
                    "-w",
                    "\n%{http_code}",
                ]
                if chh_proxy:
                    cmd.extend(["--proxy", chh_proxy])
                else:
                    cmd.extend(["--noproxy", "*"])
                cmd.append(url)
                proc = subprocess.run(cmd, capture_output=True, timeout=30)
                if proc.returncode != 0:
                    err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()
                    raise RuntimeError(f"curl 请求失败: {err_txt or proc.returncode}")
                raw = proc.stdout or b""
                body, _, code_bytes = raw.rpartition(b"\n")
                try:
                    code = int(code_bytes.decode("ascii", errors="ignore").strip() or "0")
                except ValueError:
                    code = 0
                if code != 200:
                    raise RuntimeError(f"站点请求返回 HTTP {code}")
                out_pages.append({"content": body})
            return out_pages

        def _fetch_chh_pages() -> List[Dict[str, Any]]:
            out_pages: List[Dict[str, Any]] = []
            try:
                import httpx  # type: ignore
                try:
                    import h2  # noqa: F401
                    use_h2 = True
                except Exception:
                    use_h2 = False
                client_kw: Dict[str, Any] = {
                    "http2": use_h2,
                    "headers": headers,
                    "cookies": cookie_jar,
                    "follow_redirects": True,
                    "timeout": 25.0,
                    "trust_env": bool(self._chh_use_proxy),
                }
                if chh_proxy:
                    client_kw["proxy"] = chh_proxy
                with httpx.Client(**client_kw) as hclient:
                    for path in chiphell.PATHS:
                        resp = hclient.get(urljoin(chiphell.ORIGIN, path))
                        if resp.status_code == 567:
                            return _fetch_via_curl()
                        if resp.status_code != 200:
                            raise RuntimeError(f"站点请求返回 HTTP {resp.status_code}")
                        out_pages.append({"content": resp.content})
                return out_pages
            except ImportError:
                pass
            sess = requests.Session()
            for c in cookies:
                sess.cookies.set(c["name"], c["value"], domain=c["domain"], path=c.get("path") or "/")
            if not self._chh_use_proxy:
                sess.trust_env = False
            proxies = {"http": chh_proxy, "https": chh_proxy} if chh_proxy else None
            for path in chiphell.PATHS:
                resp = sess.get(urljoin(chiphell.ORIGIN, path), headers=headers, proxies=proxies, timeout=25)
                if resp.status_code == 567:
                    return _fetch_via_curl()
                if resp.status_code != 200:
                    raise RuntimeError(f"站点请求返回 HTTP {resp.status_code}")
                out_pages.append({"content": resp.content})
            return out_pages

        try:
            pages = []
            detected_uid = expected_uid
            for raw_page in _fetch_chh_pages():
                parsed = chiphell.parse_page(raw_page["content"])
                if not parsed.get("logged_in"):
                    raise RuntimeError("Cookie 已失效或未登录，请重新获取")
                uid = str(parsed.get("uid") or "")
                if expected_uid and uid and uid != str(expected_uid):
                    raise RuntimeError(f"Cookie 对应 UID ({uid}) 与配置 ({expected_uid}) 不一致")
                if not detected_uid and uid:
                    detected_uid = uid
                pages.append(parsed)

            ev = chiphell.evaluate(pages, _now_tz())
            total = ev.get("total")
            evil = ev.get("evil")
            confirmed = bool(ev.get("reward_confirmed"))
            reason = str(ev.get("reward_reason") or "")
            award = None
            already = False

            if confirmed:
                if isinstance(prev_evil, int) and isinstance(evil, int):
                    delta = evil - prev_evil
                    if delta > 0:
                        award = delta
                        msg = f"每日登录奖励 +{delta} 邪恶指数"
                    else:
                        already = True
                        msg = "今日已领取 +1 邪恶指数"
                else:
                    award = 1
                    msg = "每日登录奖励 +1 邪恶指数"
            else:
                reason_text = chiphell.REWARD_REASONS.get(reason) or reason or "未确认到今日登录奖励"
                msg = f"已登录（{reason_text}）"

            res = {
                "account_key": key,
                "label": label,
                "uid": detected_uid,
                "ok": True,
                "already": already,
                "award": award,
                "balance": evil,
                "total": total,
                "date": today,
                "time": now_time,
                "msg": msg,
            }
            self._save_account_cache(key, {
                "uid": detected_uid,
                "total": total,
                "evil": evil,
                "last_signin_date": today,
            })
            self._append_record(res)
            logger.info(f"CHH账号 [{label}]：{msg}")
            return res
        except Exception as exc:
            err = str(exc) or type(exc).__name__
            logger.error(f"CHH账号 [{label}] 签到失败：{err}")
            res = {
                "account_key": key,
                "label": label,
                "uid": expected_uid,
                "ok": False,
                "already": False,
                "date": today,
                "time": now_time,
                "msg": err,
            }
            self._append_record(res)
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

    def _append_record(self, res: Dict[str, Any]):
        recs = self.get_data(self.DATA_RECORDS_KEY)
        recs = [r for r in recs if isinstance(r, dict)] if isinstance(recs, list) else []
        key = str(res.get("account_key") or "")
        day = str(res.get("date") or "")
        recs = [
            r for r in recs
            if not (str(r.get("account_key") or "") == key and str(r.get("date") or "") == day)
        ]
        recs.insert(0, {
            "account_key": key,
            "label": res.get("label") or "",
            "uid": res.get("uid") or "",
            "date": day,
            "time": res.get("time") or "",
            "success": bool(res.get("ok")),
            "already": bool(res.get("already")),
            "award": res.get("award"),
            "balance": res.get("balance"),
            "total": res.get("total"),
            "message": res.get("msg") or "",
        })
        self.save_data(self.DATA_RECORDS_KEY, recs[:300])

    def _send_combined_notify(self, results: List[Dict[str, Any]], retry_hint: str = ""):
        today = next((r.get("date") for r in results if r.get("date")), None) or _now_tz().strftime("%Y-%m-%d")
        now_str = _now_tz().strftime("%Y-%m-%d %H:%M:%S")
        title = f"🔥 CHH签到汇总（{today}）"
        blocks: List[str] = []
        for r in results:
            label = str(r.get("label") or "").strip() or "账号"
            head = f"👤 {label}"
            if r.get("ok") and r.get("already"):
                line2 = "  · 状态：今日已签到"
            elif r.get("ok"):
                award = r.get("award")
                line2 = f"  · 状态：签到成功（+{award} 邪恶）" if award is not None else f"  · 状态：{r.get('msg') or '已登录'}"
            else:
                line2 = f"  · 状态：失败（{r.get('msg') or '未知'}）"
            evil = r.get("balance")
            total = r.get("total")
            evil_str = str(evil) if evil is not None else "—"
            total_str = str(total) if total is not None else "—"
            line3 = f"  · 邪恶：{evil_str} · 积分：{total_str}"
            blocks.append("\n".join([head, line2, line3]))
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
                    logger.info("CHH TG 机器人汇总通知发送成功")
                    return
                logger.warning(f"CHH TG 机器人通知返回异常（{resp.status_code}），回退到 MP 通知")
            except Exception as e:
                logger.warning(f"CHH TG 机器人通知发送失败（{e}），回退到 MP 通知")
        try:
            self.post_message(mtype=NotificationType.Plugin, title=title, text=text)
            logger.info("CHH MP 默认汇总通知已投递")
        except Exception as e:
            logger.error(f"CHH汇总通知发送失败：{e}")
