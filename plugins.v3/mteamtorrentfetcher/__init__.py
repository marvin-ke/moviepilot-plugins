import os
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytz
import requests
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.db.site_oper import SiteOper
from app.helper.downloader import DownloaderHelper
from app.log import logger
from app.plugins import _PluginBase
from app.schemas.types import NotificationType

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
        PluginAction = "plugin.action"


class MTeamRateLimitError(Exception):
    """M-Team API rate limit (HTTP 429 or code=4)."""


class MTeamTorrentFetcher(_PluginBase):
    plugin_name = "PT下载"
    plugin_desc = "按关键词、分类与发布时间范围搜索 M-Team 种子，支持直接推送下载器或保存 .torrent 到本地目录。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/PTDownload.png"
    plugin_version = "3.0.15"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "mteamtorrentfetcher_"
    plugin_order = 16
    auth_level = 1

    _DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )

    def __init__(self):
        super().__init__()
        self._enabled = False
        self._config: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._running = False

    def init_plugin(self, config: dict = None):
        self._config = dict(config or {})
        self._enabled = bool(self._config.get("enabled", False))

        if bool(self._config.get("clear_history", False)):
            self._config["clear_history"] = False
            self.save_data("pushed_history", {})
            self.save_data("fav_history", {})
            self.save_data("fav_checkpoints", {})
            self.save_data("last_records", [])
            self.update_config(self._config)
            logger.info("[MTeamFetcher] 已清空历史推送、收藏记录与时间断点")

        if bool(self._config.get("run_once", False)):
            self._config["run_once"] = False
            self.update_config(self._config)
            threading.Thread(
                target=self.run_fetch_job,
                kwargs={"trigger": "manual"},
                name="MTeamFetcher-Manual",
                daemon=True,
            ).start()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return [
            {
                "cmd": "/pt_run",
                "event": EventType.PluginAction,
                "desc": "立即运行一次 PT 下载",
                "category": "下载",
                "data": {"action": "mteam_fetch_run"},
            }
        ]

    @eventmanager.register(EventType.PluginAction)
    def on_plugin_action(self, event: Event) -> None:
        """处理 MoviePilot 机器人 /pt_run 命令，触发立即运行一次 PT 下载。"""
        if not event:
            return
        event_data = getattr(event, "event_data", None) or {}
        if str(event_data.get("action") or "").strip() != "mteam_fetch_run":
            return

        channel = event_data.get("channel")
        source = event_data.get("source")
        user = event_data.get("user")

        def _reply(title: str, text: str) -> None:
            self.post_message(
                mtype=NotificationType.Plugin,
                channel=channel,
                source=source,
                title=title,
                text=text,
                userid=user,
            )

        if not self._enabled:
            _reply("🧲 PT下载", "插件未启用，请先在插件配置中开启「启用插件」。")
            return

        if self._running or self._lock.locked():
            _reply("🧲 PT下载", "已有抓种任务正在运行中，请等待本次任务完成后再试。")
            return

        logger.info("[MTeamFetcher] 收到 Bot 命令 /pt_run，触发立即运行一次")
        _reply("🧲 PT下载", "已启动 PT 下载任务（立即运行一次），完成后将推送结果。")
        threading.Thread(
            target=self.run_fetch_job,
            kwargs={"trigger": "manual"},
            name="MTeamFetcher-Bot",
            daemon=True,
        ).start()

    def get_api(self) -> List[Dict[str, Any]]:
        return []

    def _run_hourly_async(self) -> None:
        if not self._enabled:
            return
        logger.info("[MTeamFetcher] 每小时定时任务触发（按立即执行模式运行）")
        threading.Thread(
            target=self.run_fetch_job,
            kwargs={"trigger": "manual"},
            name="MTeamFetcher-Hourly",
            daemon=True,
        ).start()

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        services: List[Dict[str, Any]] = []
        if bool(self._config.get("hourly_run_enabled", False)):
            services.append(
                {
                    "id": "MTeamTorrentFetcher-HourlyRun",
                    "name": "馒头每小时自动执行（同立即运行）",
                    "func": self._run_hourly_async,
                    "trigger": IntervalTrigger(hours=1),
                    "kwargs": {},
                }
            )
        cron_expr = str(self._config.get("cron") or "").strip()
        if cron_expr:
            try:
                trigger = CronTrigger.from_crontab(cron_expr)
                services.append(
                    {
                        "id": "MTeamTorrentFetcher",
                        "name": "馒头按时间抓种定时任务",
                        "func": self.run_fetch_job,
                        "trigger": trigger,
                        "kwargs": {"trigger": "cron"},
                    }
                )
            except Exception as e:
                logger.error(f"[MTeamFetcher] Cron 表达式无效 ({cron_expr}): {e}")
        else:
            try:
                qb_cap = max(0, int(self._config.get("qb_max_downloading") or 0))
            except Exception:
                qb_cap = 0
            try:
                topup_min = max(0, int(self._config.get("auto_topup_minutes") if self._config.get("auto_topup_minutes") not in (None, "") else 5))
            except Exception:
                topup_min = 5
            if qb_cap > 0 and topup_min > 0:
                services.append(
                    {
                        "id": "MTeamTorrentFetcher-TopUp",
                        "name": "馒头抓种队列自动补位",
                        "func": self.run_fetch_job,
                        "trigger": IntervalTrigger(minutes=topup_min),
                        "kwargs": {"trigger": "topup"},
                    }
                )
        if bool(self._config.get("auto_fav_enabled", False)):
            fav_cron = str(self._config.get("auto_fav_cron") or "0 */2 * * *").strip()
            try:
                services.append(
                    {
                        "id": "MTeamTorrentFetcher-AutoFav",
                        "name": "馒头定时增量收藏（跳过已跑时段）",
                        "func": self.run_fetch_job,
                        "trigger": CronTrigger.from_crontab(fav_cron),
                        "kwargs": {
                            "trigger": "auto_fav",
                            "override_push_mode": "favorite",
                            "override_only_fav": False,
                        },
                    }
                )
            except Exception as e:
                logger.error(f"[MTeamFetcher] 定时收藏 Cron 表达式无效 ({fav_cron}): {e}")
        return services

    # ------------------------------------------------------------------
    # Config & Downloader Helpers
    # ------------------------------------------------------------------
    def _get_mteam_site_config(self) -> Tuple[str, str, bool]:
        manual_key = str(self._config.get("manual_apikey") or "").strip()
        manual_domain = str(self._config.get("manual_domain") or "").strip()
        try:
            sites = SiteOper().list() or []
            for s in sites:
                dom = str(getattr(s, "domain", "") or "").lower()
                key = str(getattr(s, "apikey", "") or "").strip()
                if "m-team" in dom and (manual_key or key) and bool(getattr(s, "is_active", True)):
                    return (
                        manual_key or key,
                        manual_domain or dom or "m-team.cc",
                        bool(getattr(s, "proxy", False)),
                    )
        except Exception as e:
            logger.warn(f"[MTeamFetcher] 读取站点配置失败: {e}")
        return manual_key, manual_domain or "m-team.cc", False

    @staticmethod
    def _fetch_downloader_options() -> List[Dict[str, str]]:
        try:
            cfgs = DownloaderHelper().get_configs() or {}
            items = list(cfgs.items())
            items.sort(key=lambda pair: (not bool(getattr(pair[1], "default", False)), pair[0]))
            return [
                {
                    "title": f"{name}（默认 / {getattr(cfg, 'type', '')}）"
                    if bool(getattr(cfg, "default", False))
                    else f"{name}（{getattr(cfg, 'type', '')}）",
                    "value": name,
                }
                for name, cfg in items
            ]
        except Exception as e:
            logger.debug(f"[MTeamFetcher] 读取下载器列表失败: {e}")
            return []

    @staticmethod
    def _count_active_downloading(dl_inst: Any) -> Optional[int]:
        try:
            res = dl_inst.get_torrents()
            torrents = res[0] if isinstance(res, tuple) else res
            if torrents is None:
                return None
            count = 0
            for t in torrents:
                if isinstance(t, dict):
                    prog = float(t.get("progress") or 0.0)
                    state = str(t.get("state") or "").lower()
                else:
                    prog = float(getattr(t, "progress", 1.0) or 0.0)
                    state = str(getattr(t, "state", "") or "").lower()
                if prog >= 0.999:
                    continue
                if state in ("uploading", "stalledup", "queuedup", "checkingup", "forcedup", "pausedup", "stoppedup", "seeding"):
                    continue
                if state in ("pauseddl", "stoppeddl", "error", "missingfiles"):
                    continue
                count += 1
            return count
        except Exception as e:
            logger.warn(f"[MTeamFetcher] 读取下载器当前下载数失败: {e}")
            return None

    @staticmethod
    def _resolve_downloader(name: str) -> Tuple[str, Any]:
        services = DownloaderHelper().get_services() or {}
        valid = {
            k: v
            for k, v in services.items()
            if v and getattr(v, "instance", None) is not None
        }
        if not valid:
            return "", None
        target = str(name or "").strip()
        if target and target in valid:
            return target, valid[target].instance
        # 回退到 MoviePilot 默认下载器
        try:
            cfgs = DownloaderHelper().get_configs() or {}
            for k, cfg in cfgs.items():
                if bool(getattr(cfg, "default", False)) and k in valid:
                    return k, valid[k].instance
        except Exception:
            pass
        first_name = next(iter(valid.keys()))
        return first_name, valid[first_name].instance

    # ------------------------------------------------------------------
    # M-Team API Client
    # ------------------------------------------------------------------
    @staticmethod
    def _api_hosts(domain: str) -> List[str]:
        clean = (domain or "m-team.cc").strip().lower().replace("https://", "").replace("http://", "").strip("/")
        if clean.startswith("api."):
            hosts = [f"https://{clean}"]
        else:
            hosts = [f"https://api.{clean}"]
        if "https://api.m-team.cc" not in hosts:
            hosts.append("https://api.m-team.cc")
        return hosts

    def _search_mteam(
        self,
        apikey: str,
        domain: str,
        mode: str,
        keyword: str,
        page_number: int = 1,
        page_size: int = 100,
        only_fav: bool = False,
        proxies: Optional[Dict[str, str]] = None,
    ) -> Tuple[List[Dict[str, Any]], int]:
        headers = {
            "x-api-key": apikey,
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
            "User-Agent": self._DEFAULT_USER_AGENT,
        }
        payload: Dict[str, Any] = {
            "pageNumber": int(page_number),
            "pageSize": int(page_size),
            "sortField": "CREATED_DATE",
            "sortDirection": "DESC",
        }
        if mode and mode != "all":
            payload["mode"] = mode
        if keyword:
            payload["keyword"] = keyword
        if only_fav:
            payload["onlyFav"] = 1

        last_err: Optional[Exception] = None
        for host in self._api_hosts(domain):
            try:
                r = requests.post(
                    f"{host}/api/torrent/search",
                    json=payload,
                    headers=headers,
                    proxies=proxies,
                    timeout=20,
                )
                if r.status_code == 429:
                    raise MTeamRateLimitError("HTTP 429 Too Many Requests")
                if r.status_code != 200:
                    continue
                body = r.json()
                code_str = str(body.get("code"))
                if code_str != "0":
                    msg = str(body.get("message") or "")
                    low_msg = msg.lower()
                    if code_str == "4" or any(k in low_msg for k in ("頻繁", "频繁", "too many", "rate", "limit")):
                        raise MTeamRateLimitError(f"code={code_str} {msg}".strip())
                    logger.warn(f"[MTeamFetcher] 搜索接口返回异常 ({host}): code={code_str} msg={msg}")
                    continue
                data = body.get("data") or {}
                return list(data.get("data") or []), int(data.get("totalPages") or 1)
            except MTeamRateLimitError:
                raise
            except Exception as e:
                last_err = e
                continue
        if last_err:
            raise last_err
        return [], 0

    def _fetch_torrent_bytes(
        self,
        apikey: str,
        domain: str,
        torrent_id: str,
        proxies: Optional[Dict[str, str]] = None,
    ) -> Optional[bytes]:
        headers = {
            "x-api-key": apikey,
            "Accept": "application/json, text/plain, */*",
            "User-Agent": self._DEFAULT_USER_AGENT,
        }
        for host in self._api_hosts(domain):
            try:
                r = requests.post(
                    f"{host}/api/torrent/genDlToken",
                    params={"id": str(torrent_id)},
                    headers=headers,
                    proxies=proxies,
                    timeout=20,
                )
                if r.status_code == 429:
                    raise MTeamRateLimitError("genDlToken HTTP 429 Too Many Requests")
                if r.status_code != 200:
                    continue
                body = r.json() or {}
                code_str = str(body.get("code"))
                if code_str != "0":
                    msg = str(body.get("message") or "")
                    low_msg = msg.lower()
                    if code_str == "4" or any(k in low_msg for k in ("頻繁", "频繁", "too many", "rate", "limit")):
                        raise MTeamRateLimitError(f"genDlToken code={code_str} {msg}".strip())
                    continue
                dl_url = body.get("data")
                if not dl_url or not isinstance(dl_url, str):
                    continue
                tr = requests.get(
                    dl_url,
                    headers={"User-Agent": self._DEFAULT_USER_AGENT},
                    proxies=proxies,
                    timeout=30,
                )
                if tr.status_code == 429:
                    raise MTeamRateLimitError("torrent download HTTP 429 Too Many Requests")
                if tr.status_code == 200 and tr.content.startswith(b"d"):
                    return tr.content
            except MTeamRateLimitError:
                raise
            except Exception:
                continue
        return None

    def _set_torrent_collection(
        self,
        apikey: str,
        domain: str,
        torrent_id: str,
        make: bool = True,
        proxies: Optional[Dict[str, str]] = None,
    ) -> bool:
        headers = {
            "x-api-key": apikey,
            "Accept": "application/json, text/plain, */*",
            "User-Agent": self._DEFAULT_USER_AGENT,
        }
        data = {"id": str(torrent_id), "make": "true" if make else "false"}
        for host in self._api_hosts(domain):
            try:
                r = requests.post(
                    f"{host}/api/torrent/collection",
                    data=data,
                    headers=headers,
                    proxies=proxies,
                    timeout=20,
                )
                if r.status_code == 429:
                    raise MTeamRateLimitError("collection HTTP 429 Too Many Requests")
                if r.status_code != 200:
                    continue
                body = r.json() or {}
                code_str = str(body.get("code"))
                if code_str == "0":
                    return True
                msg = str(body.get("message") or "")
                low_msg = msg.lower()
                if code_str == "4" or any(k in low_msg for k in ("頻繁", "频繁", "too many", "rate", "limit")):
                    raise MTeamRateLimitError(f"collection code={code_str} {msg}".strip())
            except MTeamRateLimitError:
                raise
            except Exception:
                continue
        return False

    # ------------------------------------------------------------------
    # Date / Filter Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_bound_dt(raw: str, is_end: bool = False) -> Optional[datetime]:
        text = str(raw or "").strip()
        if not text:
            return None

        # 支持 YYYY-MM 简写（如 2026-12）
        m_ym = re.fullmatch(r"(\d{4})[-/](\d{1,2})", text)
        if m_ym:
            y, m = int(m_ym.group(1)), int(m_ym.group(2))
            if not is_end:
                return datetime(y, m, 1, 0, 0, 0)
            if m == 12:
                return datetime(y, 12, 31, 23, 59, 59)
            return datetime(y, m + 1, 1, 0, 0, 0) - timedelta(seconds=1)

        # 支持 YYYY-MM-DD
        m_ymd = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
        if m_ymd:
            y, m, d = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
            if not is_end:
                return datetime(y, m, d, 0, 0, 0)
            return datetime(y, m, d, 23, 59, 59)

        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                pass
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                dt = dt.astimezone(pytz.timezone(settings.TZ)).replace(tzinfo=None)
            return dt
        except Exception:
            return None

    @staticmethod
    def _parse_item_created_dt(item: Dict[str, Any]) -> Optional[datetime]:
        raw = item.get("createdDate")
        if raw is None or raw == "":
            return None
        tz = pytz.timezone(settings.TZ)
        if isinstance(raw, (int, float)):
            ts = float(raw)
            if ts > 1e12:
                ts /= 1000.0
            return datetime.fromtimestamp(ts, tz).replace(tzinfo=None)
        s = str(raw).strip()
        if s.isdigit():
            ts = float(s)
            if ts > 1e12:
                ts /= 1000.0
            return datetime.fromtimestamp(ts, tz).replace(tzinfo=None)
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(s[:19], fmt)
            except ValueError:
                pass
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                dt = dt.astimezone(tz).replace(tzinfo=None)
            return dt
        except Exception:
            return None

    @staticmethod
    def _is_free_torrent(item: Dict[str, Any]) -> bool:
        status = item.get("status") or {}
        discount = str(status.get("discount") or item.get("discount") or "").upper()
        return discount in ("FREE", "_2X_FREE", "2X_FREE")

    @staticmethod
    def _is_pinned_torrent(item: Dict[str, Any]) -> bool:
        status = item.get("status") or {}
        try:
            return int(status.get("toppingLevel") or 0) > 0
        except Exception:
            return False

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

    @staticmethod
    def _save_torrent_local(local_dir: str, torrent_id: str, title: str, torrent_bytes: bytes) -> Optional[str]:
        try:
            target_dir = Path(local_dir)
            target_dir.mkdir(parents=True, exist_ok=True)
            safe_title = re.sub(r'[\\/:*?"<>|\r\n]+', "_", str(title or "")).strip(" ._")[:120]
            fname = f"{safe_title} [{torrent_id}].torrent" if safe_title else f"{torrent_id}.torrent"
            fpath = target_dir / fname
            fpath.write_bytes(torrent_bytes)
            return str(fpath)
        except Exception as e:
            logger.error(f"[MTeamFetcher] 保存种子到本地目录失败 ({local_dir}): {e}")
            return None

    # ------------------------------------------------------------------
    # Core Job
    # ------------------------------------------------------------------
    def run_fetch_job(
        self,
        trigger: str = "manual",
        override_push_mode: Optional[str] = None,
        override_only_fav: Optional[bool] = None,
    ) -> None:
        if not self._lock.acquire(blocking=False):
            logger.info("[MTeamFetcher] 已有抓种任务正在运行，跳过本次触发")
            return
        self._running = True
        try:
            self._run_fetch_job_inner(
                trigger=trigger,
                override_push_mode=override_push_mode,
                override_only_fav=override_only_fav,
            )
        except Exception as e:
            logger.error(f"[MTeamFetcher] 任务执行异常: {e}")
        finally:
            self._running = False
            self._lock.release()

    def _run_fetch_job_inner(
        self,
        trigger: str = "manual",
        override_push_mode: Optional[str] = None,
        override_only_fav: Optional[bool] = None,
    ) -> None:
        apikey, domain, use_proxy = self._get_mteam_site_config()
        if not apikey:
            logger.error("[MTeamFetcher] 未找到有效的 M-Team API Key，请在 MoviePilot 站点配置或插件设置中填写")
            return

        proxies = settings.PROXY if use_proxy else None
        mode = str(self._config.get("mode") or "adult").strip()
        raw_keywords = str(self._config.get("keywords") or "").strip()
        keywords = [k.strip() for k in re.split(r"[,，\n]+", raw_keywords) if k.strip()]
        if not keywords:
            keywords = [""]

        start_raw = str(self._config.get("start_time") or "").strip()
        end_raw = str(self._config.get("end_time") or "").strip()
        start_dt = self._parse_bound_dt(start_raw, is_end=False)
        end_dt = self._parse_bound_dt(end_raw, is_end=True)
        if start_raw and not start_dt:
            logger.error(f"[MTeamFetcher] 起始时间格式无法解析: {start_raw}")
            return
        if end_raw and not end_dt:
            logger.error(f"[MTeamFetcher] 截止时间格式无法解析: {end_raw}")
            return

        only_free = bool(self._config.get("only_free", False))
        only_fav = bool(self._config.get("only_fav", False)) if override_only_fav is None else bool(override_only_fav)
        unfav_after_push = bool(self._config.get("unfav_after_push", False))
        skip_pushed = bool(self._config.get("skip_pushed", True))
        dry_run = bool(self._config.get("dry_run", False))
        is_paused = bool(self._config.get("is_paused", False))
        notify = bool(self._config.get("notify", True))

        exclude_kws = [
            x.strip().lower()
            for x in re.split(r"[,，\n]+", str(self._config.get("exclude_keywords") or ""))
            if x.strip()
        ]
        if only_fav:
            # 仅抓取馒头已收藏种子时，忽略关键词、时间范围、体积与免费限制（排除关键词仍生效）
            keywords = [""]
            start_dt = None
            end_dt = None
            only_free = False
            min_gb = 0.0
            max_gb = 0.0
        else:
            try:
                min_gb = float(self._config.get("min_size_gb") or 0)
            except Exception:
                min_gb = 0.0
            try:
                max_gb = float(self._config.get("max_size_gb") or 0)
            except Exception:
                max_gb = 0.0
        try:
            max_pages = max(1, min(100, int(self._config.get("max_pages") or 20)))
        except Exception:
            max_pages = 20
        try:
            max_push = max(0, int(self._config.get("max_push_per_run") or 50))
        except Exception:
            max_push = 50
        try:
            download_delay = max(0.5, float(self._config.get("download_delay") if self._config.get("download_delay") not in (None, "") else 3.0))
        except Exception:
            download_delay = 3.0
        try:
            batch_size = max(0, int(self._config.get("batch_size") if self._config.get("batch_size") not in (None, "") else 25))
        except Exception:
            batch_size = 25
        try:
            batch_cooldown = max(0, int(self._config.get("batch_cooldown") if self._config.get("batch_cooldown") not in (None, "") else 90))
        except Exception:
            batch_cooldown = 90
        try:
            qb_max_downloading = max(0, int(self._config.get("qb_max_downloading") or 0))
        except Exception:
            qb_max_downloading = 0

        push_mode = str(override_push_mode or self._config.get("push_mode") or "downloader").strip().lower()
        if push_mode not in ("downloader", "local", "both", "favorite", "downloader_and_fav"):
            push_mode = "downloader"
        local_torrent_dir = str(self._config.get("local_torrent_dir") or "").strip()

        dl_name, dl_inst = self._resolve_downloader(str(self._config.get("downloader") or ""))
        if not dry_run and push_mode in ("downloader", "both", "downloader_and_fav") and not dl_inst:
            logger.error("[MTeamFetcher] 未找到可用的下载器，请先在 MoviePilot 中配置下载器")
            return
        if not dry_run and push_mode in ("local", "both") and not local_torrent_dir:
            logger.error("[MTeamFetcher] 已选择保存种子到本地目录，但未填写「本地种子保存目录」")
            return

        # qB 并发下载队列控制：达到上限则暂停推送，有空位按缺额自动补位
        if not dry_run and push_mode in ("downloader", "both", "downloader_and_fav") and qb_max_downloading > 0:
            active_dl = self._count_active_downloading(dl_inst)
            if active_dl is not None:
                allowed_slots = max(0, qb_max_downloading - active_dl)
                if allowed_slots <= 0:
                    logger.info(
                        f"[MTeamFetcher] 下载器 [{dl_name}] 当前已有 {active_dl} 个任务下载中"
                        f"（上限 {qb_max_downloading}），本次暂停推送，等待完成后自动补位"
                    )
                    if trigger == "manual" and notify:
                        self.post_message(
                            mtype=NotificationType.Plugin,
                            title="🧲 PT下载",
                            text=(
                                f"目标：{dl_name}\n"
                                f"──────────────────\n"
                                f"• 当前下载中：{active_dl} / {qb_max_downloading} 个\n"
                                f"• 状态：已达并发上限，本次暂停推送，完成后自动补位"
                            ),
                        )
                    return
                max_push = min(max_push, allowed_slots) if max_push > 0 else allowed_slots
                logger.info(
                    f"[MTeamFetcher] 下载器 [{dl_name}] 当前下载中 {active_dl}/{qb_max_downloading}，本次最多补位 {allowed_slots} 个"
                )

        download_dir = str(self._config.get("download_dir") or "").strip() or None
        raw_tags = str(self._config.get("tags") or "").strip()
        tags = [t.strip() for t in re.split(r"[,，]+", raw_tags) if t.strip()]

        history: Dict[str, Any] = dict(self.get_data("pushed_history") or {})
        fav_history: Dict[str, Any] = dict(self.get_data("fav_history") or {})
        fav_checkpoints: Dict[str, str] = dict(self.get_data("fav_checkpoints") or {})
        fav_cp_scope = f"{mode}|{','.join(keywords)}|{start_raw}|{end_raw}"
        if push_mode == "favorite" and not only_fav and skip_pushed:
            cp_raw = fav_checkpoints.get(fav_cp_scope)
            cp_dt = self._parse_bound_dt(cp_raw, is_end=False) if cp_raw else None
            if cp_dt and (not start_dt or cp_dt > start_dt) and (not end_dt or cp_dt <= end_dt):
                start_dt = cp_dt
                logger.info(
                    f"[MTeamFetcher] 收藏任务直接跳过上次已跑时间段，从断点 {cp_dt.strftime('%Y-%m-%d %H:%M:%S')} 之后继续"
                )
        matched_items: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        total_scanned = 0

        logger.info(
            f"[MTeamFetcher] 开始抓种 ({trigger}) | 分类={mode} | 仅收藏={only_fav} | 方式={push_mode} | "
            f"关键词={keywords} | 时间={start_dt or '不限'} ~ {end_dt or '不限'} | 下载器={dl_name or '试运行'}"
        )

        for kw in keywords:
            for page in range(1, max_pages + 1):
                if page > 1:
                    time.sleep(1.5)
                rows, total_pages = [], 0
                for attempt in range(3):
                    try:
                        rows, total_pages = self._search_mteam(
                            apikey=apikey,
                            domain=domain,
                            mode=mode,
                            keyword=kw,
                            page_number=page,
                            page_size=100,
                            only_fav=only_fav,
                            proxies=proxies,
                        )
                        break
                    except MTeamRateLimitError as rl:
                        wait_s = 12 * (attempt + 1)
                        logger.warn(f"[MTeamFetcher] 触发 M-Team 限流 ({rl})，等待 {wait_s}s 后重试...")
                        time.sleep(wait_s)
                    except Exception as e:
                        logger.error(f"[MTeamFetcher] 第 {page} 页搜索失败 (kw={kw}): {e}")
                        rows = []
                        break

                if not rows:
                    break

                total_scanned += len(rows)
                non_pinned_older_count = 0
                non_pinned_total = 0

                for item in rows:
                    tid = str(item.get("id") or "").strip()
                    if not tid or tid in seen_ids:
                        continue
                    created_dt = self._parse_item_created_dt(item)
                    if not created_dt:
                        continue

                    pinned = self._is_pinned_torrent(item)
                    if not pinned:
                        non_pinned_total += 1
                        if start_dt and created_dt < start_dt:
                            non_pinned_older_count += 1

                    if start_dt and created_dt < start_dt:
                        continue
                    if end_dt and created_dt > end_dt:
                        continue

                    seen_ids.add(tid)
                    title = str(item.get("name") or "")
                    small_descr = str(item.get("smallDescr") or "")
                    labels_text = " ".join(str(x) for x in (item.get("labelsNew") or []))
                    full_text = f"{title} {small_descr} {labels_text}".lower()

                    if exclude_kws and any(ex in full_text for ex in exclude_kws):
                        continue
                    if only_free and not self._is_free_torrent(item):
                        continue

                    try:
                        size_bytes = int(item.get("size") or 0)
                    except Exception:
                        size_bytes = 0
                    size_gb = size_bytes / (1024 ** 3)
                    if min_gb > 0 and size_gb < min_gb:
                        continue
                    if max_gb > 0 and size_gb > max_gb:
                        continue

                    matched_items.append(
                        {
                            "id": tid,
                            "name": title,
                            "small_descr": small_descr,
                            "created_at": created_dt.strftime("%Y-%m-%d %H:%M:%S"),
                            "size_bytes": size_bytes,
                            "size_str": self._format_size(size_bytes),
                            "free": self._is_free_torrent(item),
                        }
                    )

                # 本页全部普通种子都早于起始时间，且按发布时间倒序排列，可以提前结束翻页
                if start_dt and non_pinned_total > 0 and non_pinned_older_count == non_pinned_total:
                    logger.info(f"[MTeamFetcher] 关键词「{kw or '全部'}」第 {page} 页已早于起始时间 {start_dt}，提前结束翻页")
                    break
                if page >= total_pages:
                    break

        # 按发布时间从早到晚正序处理（例如从 12 月 1 号开始往后），已收藏/已推送过的自动跳过
        matched_items.sort(key=lambda x: str(x.get("created_at") or ""))

        pushed_count = 0
        skipped_count = 0
        failed_count = 0
        rate_limited_aborted = False
        records: List[Dict[str, Any]] = []

        for entry in matched_items:
            tid = entry["id"]
            active_hist = fav_history if push_mode == "favorite" else history
            if skip_pushed and tid in active_hist:
                skipped_count += 1
                continue
            if push_mode != "favorite" and max_push > 0 and pushed_count >= max_push:
                logger.info(f"[MTeamFetcher] 已达单次最大推送上限 ({max_push})，剩余符合条件的种子将在下次运行处理")
                break

            if dry_run:
                pushed_count += 1
                records.append({**entry, "downloader": dl_name or "-", "status": "试运行命中"})
                logger.info(f"[MTeamFetcher][试运行] 命中: [{entry['created_at']}] {entry['name']} ({entry['size_str']})")
                continue

            if push_mode == "favorite":
                if pushed_count > 0 or failed_count > 0:
                    time.sleep(min(download_delay, 1.5))
                fav_ok = False
                hit_rl = False
                for rl_attempt in range(3):
                    try:
                        fav_ok = self._set_torrent_collection(
                            apikey=apikey,
                            domain=domain,
                            torrent_id=tid,
                            make=True,
                            proxies=proxies,
                        )
                        hit_rl = False
                        break
                    except MTeamRateLimitError as rl:
                        hit_rl = True
                        wait_s = 30 * (rl_attempt + 1)
                        logger.warn(f"[MTeamFetcher] 收藏触发限流 ({rl})，等待 {wait_s}s 后重试...")
                        time.sleep(wait_s)
                if hit_rl and not fav_ok:
                    rate_limited_aborted = True
                    failed_count += 1
                    records.append({**entry, "downloader": "M-Team收藏", "status": "触发流控中止"})
                    break
                if fav_ok:
                    pushed_count += 1
                    fav_history[tid] = {
                        "name": entry["name"],
                        "created_at": entry["created_at"],
                        "size_str": entry["size_str"],
                        "pushed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    records.append({**entry, "downloader": "M-Team收藏", "status": "已收藏"})
                    logger.info(f"[MTeamFetcher] 已收藏到 M-Team: [{entry['created_at']}] {entry['name']}")
                    if pushed_count % 20 == 0:
                        self.save_data("fav_history", fav_history)
                else:
                    failed_count += 1
                    records.append({**entry, "downloader": "M-Team收藏", "status": "收藏失败"})
                continue

            if batch_size > 0 and pushed_count > 0 and (pushed_count % batch_size == 0) and batch_cooldown > 0:
                logger.info(
                    f"[MTeamFetcher] 本批已连续推送 {pushed_count} 个种子，暂停冷却 {batch_cooldown}s 防流控..."
                )
                time.sleep(batch_cooldown)
            elif pushed_count > 0 or failed_count > 0:
                time.sleep(download_delay)

            torrent_bytes = None
            hit_rate_limit = False
            for rl_attempt in range(3):
                try:
                    torrent_bytes = self._fetch_torrent_bytes(
                        apikey=apikey,
                        domain=domain,
                        torrent_id=tid,
                        proxies=proxies,
                    )
                    hit_rate_limit = False
                    break
                except MTeamRateLimitError as rl:
                    hit_rate_limit = True
                    wait_s = 60 * (rl_attempt + 1)
                    logger.warn(
                        f"[MTeamFetcher] 取种触发 M-Team 流控 ({rl})，暂停 {wait_s}s 后第 {rl_attempt + 1}/3 次重试..."
                    )
                    time.sleep(wait_s)

            if hit_rate_limit and not torrent_bytes:
                rate_limited_aborted = True
                failed_count += 1
                records.append({**entry, "downloader": dl_name, "status": "触发流控中止"})
                logger.error(
                    f"[MTeamFetcher] 连续 3 次重试仍触发 M-Team 流控，已安全中止本轮（已推送 {pushed_count} 个已保存记录，下次运行将自动跳过）"
                )
                break

            if not torrent_bytes:
                failed_count += 1
                records.append({**entry, "downloader": dl_name, "status": "获取种子失败"})
                logger.warn(f"[MTeamFetcher] 下载 .torrent 失败: {entry['name']} (id={tid})")
                continue

            local_ok = False
            local_path: Optional[str] = None
            if push_mode in ("local", "both"):
                local_path = self._save_torrent_local(local_torrent_dir, tid, entry["name"], torrent_bytes)
                local_ok = bool(local_path)

            dl_ok = False
            if push_mode in ("downloader", "both", "downloader_and_fav"):
                try:
                    res = dl_inst.add_torrent(
                        content=torrent_bytes,
                        is_paused=is_paused,
                        download_dir=download_dir,
                        tag=tags or None,
                    )
                    dl_ok = bool(res[0]) if isinstance(res, tuple) else bool(res)
                except Exception as e:
                    dl_ok = False
                    logger.error(f"[MTeamFetcher] 推送下载器异常 ({entry['name']}): {e}")

            fav_extra_ok = True
            if push_mode == "downloader_and_fav" and dl_ok:
                try:
                    fav_extra_ok = self._set_torrent_collection(
                        apikey=apikey, domain=domain, torrent_id=tid, make=True, proxies=proxies
                    )
                except Exception:
                    fav_extra_ok = False

            ok = (
                (dl_ok and local_ok)
                if push_mode == "both"
                else (local_ok if push_mode == "local" else dl_ok)
            )
            dest_label = (
                f"{dl_name} + 本地"
                if push_mode == "both"
                else (local_torrent_dir if push_mode == "local" else dl_name)
            )

            if ok:
                if unfav_after_push and push_mode != "downloader_and_fav":
                    try:
                        self._set_torrent_collection(
                            apikey=apikey, domain=domain, torrent_id=tid, make=False, proxies=proxies
                        )
                    except Exception:
                        pass
                pushed_count += 1
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                history[tid] = {
                    "name": entry["name"],
                    "created_at": entry["created_at"],
                    "size_str": entry["size_str"],
                    "downloader": dest_label,
                    "pushed_at": now_str,
                }
                status_text = (
                    "已推送+收藏"
                    if (push_mode == "downloader_and_fav" and fav_extra_ok)
                    else (
                        "已推送+保存本地"
                        if push_mode == "both"
                        else ("已保存本地" if push_mode == "local" else "已推送")
                    )
                )
                records.append({**entry, "downloader": dest_label, "status": status_text})
                logger.info(
                    f"[MTeamFetcher] {status_text} -> {dest_label}: [{entry['created_at']}] {entry['name']} ({entry['size_str']})"
                    + (f" ({local_path})" if local_path else "")
                )
                if pushed_count % 10 == 0:
                    self.save_data("pushed_history", history)
            else:
                failed_count += 1
                records.append({**entry, "downloader": dest_label, "status": "处理失败"})
                logger.warn(f"[MTeamFetcher] 处理失败 ({push_mode}): {entry['name']} (id={tid})")

        if not dry_run and pushed_count > 0:
            if push_mode == "favorite":
                self.save_data("fav_history", fav_history)
            else:
                self.save_data("pushed_history", history)

        if not dry_run and push_mode == "favorite" and not only_fav and not rate_limited_aborted and matched_items:
            newest_created = max(str(m.get("created_at") or "") for m in matched_items)
            if newest_created and newest_created > str(fav_checkpoints.get(fav_cp_scope) or ""):
                fav_checkpoints[fav_cp_scope] = newest_created
                self.save_data("fav_checkpoints", fav_checkpoints)
                logger.info(f"[MTeamFetcher] 已更新收藏时间断点 -> {newest_created}")

        summary = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trigger": trigger,
            "dry_run": dry_run,
            "push_mode": push_mode,
            "mode": mode,
            "keywords": ", ".join(keywords) if keywords != [""] else "全部",
            "time_range": f"{start_dt or '不限'} ~ {end_dt or '不限'}",
            "scanned": total_scanned,
            "matched": len(matched_items),
            "pushed": pushed_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "downloader": "M-Team收藏" if push_mode == "favorite" else (dl_name or "-"),
        }
        self.save_data("last_summary", summary)
        if records:
            self.save_data("last_records", records[:200])

        action_word = "试运行命中" if dry_run else ("新收藏" if push_mode == "favorite" else "新推送")
        logger.info(
            f"[MTeamFetcher] 任务完成 | 扫描={total_scanned} | 符合={len(matched_items)} | "
            f"{action_word}={pushed_count} | 跳过={skipped_count} | 失败={failed_count}"
        )

        should_notify = notify and (trigger == "manual" or pushed_count > 0 or failed_count > 0)
        if should_notify:
            def _in_run_range(created_str: Any) -> bool:
                if not start_dt and not end_dt:
                    return True
                dt = self._parse_bound_dt(str(created_str or ""), is_end=False)
                if not dt:
                    return False
                if start_dt and dt < start_dt:
                    return False
                if end_dt and dt > end_dt:
                    return False
                return True

            period_fav_count = sum(
                1 for v in fav_history.values() if _in_run_range((v or {}).get("created_at"))
            )
            period_pushed_count = sum(
                1 for v in history.values() if _in_run_range((v or {}).get("created_at"))
            )

            mode_labels = {
                "adult": "成人分类",
                "normal": "综合普通",
                "movie": "电影",
                "tvshow": "剧集",
                "music": "音乐",
                "all": "全部分类",
            }
            mode_cn = mode_labels.get(mode, mode)
            s_label = start_dt.strftime("%Y-%m-%d") if (start_dt and start_dt.strftime("%H:%M:%S") == "00:00:00") else (start_dt.strftime("%Y-%m-%d %H:%M") if start_dt else "不限")
            e_label = end_dt.strftime("%Y-%m-%d") if (end_dt and end_dt.strftime("%H:%M:%S") == "23:59:59") else (end_dt.strftime("%Y-%m-%d %H:%M") if end_dt else "不限")
            range_pretty = "全部时间" if (not start_dt and not end_dt) else f"{s_label} ~ {e_label}"
            kw_pretty = "全部（仅收藏）" if only_fav else summary["keywords"]
            target_pretty = "M-Team 收藏夹" if push_mode == "favorite" else summary["downloader"]

            title = f"🧲 PT下载{'（试运行）' if dry_run else ''}"
            lines = [
                f"分类：{mode_cn} · 关键词：{kw_pretty}",
                f"时段：{range_pretty}",
                f"目标：{target_pretty}",
                "──────────────────",
                f"• 符合条件：{len(matched_items)} 部",
                f"• 本次{action_word}：{pushed_count} 部",
                f"• 跳过已有：{skipped_count} 部",
            ]
            if failed_count > 0:
                lines.append(f"• 处理失败：{failed_count} 部")
            if push_mode in ("favorite", "downloader_and_fav") or only_fav:
                lines.append(f"• 该时段已收藏：{period_fav_count} 部（总计 {len(fav_history)} 部）")
            else:
                lines.append(f"• 该时段已推送：{period_pushed_count} 部（总计 {len(history)} 部）")
            if rate_limited_aborted:
                lines.append("──────────────────")
                lines.append("⚠️ 触发 M-Team 流控已自动暂停，进度已保存，下次运行续传。")

            text = "\n".join(lines)
            self.post_message(mtype=NotificationType.Plugin, title=title, text=text)

    # ------------------------------------------------------------------
    # UI Schema & Detail Page
    # ------------------------------------------------------------------
    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        dl_options = self._fetch_downloader_options()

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
                            "text": "自动读取 MoviePilot 站点配置中的 M-Team API Key。支持按分类、关键词和发布时间范围抓种（例如：分类选「成人」，关键词填「LTX」，起始/截止时间填「2026-12」或「2026-12-01 00:00:00」~「2026-12-31 23:59:59」），直接推送到指定下载器。",
                        },
                    },
                    _row(
                        _col("VSwitch", {"model": "enabled", "label": "启用插件"}, md=2),
                        _col("VSwitch", {"model": "run_once", "label": "立即执行一次"}, md=2),
                        _col("VSwitch", {"model": "hourly_run_enabled", "label": "每小时定时运行一次"}, md=3),
                        _col("VSwitch", {"model": "dry_run", "label": "试运行（仅预览）"}, md=3),
                        _col("VSwitch", {"model": "notify", "label": "推送结果通知"}, md=2),
                    ),
                    _row(
                        _col(
                            "VSelect",
                            {
                                "model": "mode",
                                "label": "搜索分类",
                                "items": [
                                    {"title": "成人分类 (adult)", "value": "adult"},
                                    {"title": "综合普通 (normal)", "value": "normal"},
                                    {"title": "电影 (movie)", "value": "movie"},
                                    {"title": "剧集 (tvshow)", "value": "tvshow"},
                                    {"title": "音乐 (music)", "value": "music"},
                                    {"title": "全部 (all)", "value": "all"},
                                ],
                            },
                            md=3,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "keywords",
                                "label": "搜索关键词（多个用逗号分隔）",
                                "placeholder": "例如：LTX",
                                "hint": "留空则按时间抓取该分类全部新种",
                                "persistentHint": True,
                            },
                            md=5,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "exclude_keywords",
                                "label": "排除关键词（标题/副标题/标签）",
                                "placeholder": "例如：合集,预告,4K",
                                "hint": "命中任一排除词则跳过不抓（收藏/下载均生效）",
                                "persistentHint": True,
                            },
                            md=4,
                        ),
                    ),
                    _row(
                        _col(
                            "VTextField",
                            {
                                "model": "start_time",
                                "label": "发布起始时间",
                                "placeholder": "2026-12 或 2026-12-01 00:00:00",
                                "hint": "支持 YYYY-MM、YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS，留空不限",
                                "persistentHint": True,
                            },
                            md=6,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "end_time",
                                "label": "发布截止时间",
                                "placeholder": "2026-12 或 2026-12-31 23:59:59",
                                "hint": "填 2026-12 会自动匹配到 12-31 23:59:59，留空表示直到现在",
                                "persistentHint": True,
                            },
                            md=6,
                        ),
                    ),
                    _row(
                        _col(
                            "VSelect",
                            {
                                "model": "push_mode",
                                "label": "抓种处理方式",
                                "items": [
                                    {"title": "推送到指定下载器", "value": "downloader"},
                                    {"title": "仅收藏到 M-Team（不下载，不占流控额度）", "value": "favorite"},
                                    {"title": "推送到下载器 + 同时收藏到 M-Team", "value": "downloader_and_fav"},
                                    {"title": "仅保存 .torrent 到本地目录", "value": "local"},
                                    {"title": "同时推送下载器 + 保存到本地目录", "value": "both"},
                                ],
                            },
                            md=6,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "local_torrent_dir",
                                "label": "本地种子保存目录（仅保存本地/同时时必填）",
                                "placeholder": "例如：/config/torrents 或 /downloads/torrents",
                                "hint": "将 .torrent 种子文件直接下载到该本地目录",
                                "persistentHint": True,
                            },
                            md=6,
                        ),
                    ),
                    _row(
                        _col(
                            "VSelect",
                            {
                                "model": "downloader",
                                "label": "指定下载器",
                                "items": dl_options,
                                "clearable": True,
                                "hint": "留空自动使用 MoviePilot 默认下载器",
                                "persistentHint": True,
                            },
                            md=6,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "download_dir",
                                "label": "下载器保存目录（可选）",
                                "placeholder": "留空则使用下载器默认保存路径",
                            },
                            md=6,
                        ),
                    ),
                    _row(
                        _col(
                            "VTextField",
                            {
                                "model": "tags",
                                "label": "种子标签（可选，逗号分隔）",
                                "placeholder": "例如：MTeam,LTX",
                            },
                            md=6,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "cron",
                                "label": "定时 Cron（可选）",
                                "placeholder": "例如：0 */2 * * *（留空仅手动运行）",
                            },
                            md=6,
                        ),
                    ),
                    _row(
                        _col("VTextField", {"model": "min_size_gb", "label": "最小体积 (GB)", "type": "number", "placeholder": "0"}, md=3),
                        _col("VTextField", {"model": "max_size_gb", "label": "最大体积 (GB，0不限)", "type": "number", "placeholder": "0"}, md=3),
                        _col("VTextField", {"model": "max_pages", "label": "最多翻页数", "type": "number", "placeholder": "20"}, md=3),
                        _col("VTextField", {"model": "max_push_per_run", "label": "单次最多推送（0不限，纯收藏不限）", "type": "number", "placeholder": "50"}, md=3),
                    ),
                    _row(
                        _col("VTextField", {"model": "download_delay", "label": "单种下载间隔（秒）", "type": "number", "placeholder": "3", "hint": "每次取种等待秒数，建议 3~5 秒防流控", "persistentHint": True}, md=4),
                        _col("VTextField", {"model": "batch_size", "label": "分批冷却阈值（个）", "type": "number", "placeholder": "25", "hint": "每连续推送多少个暂停冷却（0 不分批）", "persistentHint": True}, md=4),
                        _col("VTextField", {"model": "batch_cooldown", "label": "分批冷却时长（秒）", "type": "number", "placeholder": "90", "hint": "每批结束后暂停冷却秒数", "persistentHint": True}, md=4),
                    ),
                    _row(
                        _col("VTextField", {"model": "qb_max_downloading", "label": "下载器同时下载上限（个，0不限）", "type": "number", "placeholder": "0", "hint": "例如填 20：保持 qB 同时下载 20 个，完成几个自动补几个", "persistentHint": True}, md=6),
                        _col("VTextField", {"model": "auto_topup_minutes", "label": "自动补位检查间隔（分钟，0关闭）", "type": "number", "placeholder": "5", "hint": "开启插件且未填 Cron 时，每 N 分钟自动检查缺额补位", "persistentHint": True}, md=6),
                    ),
                    _row(
                        _col("VSwitch", {"model": "auto_fav_enabled", "label": "开启定时增量收藏（跳过已跑时段）"}, md=4),
                        _col("VTextField", {"model": "auto_fav_cron", "label": "定时收藏 Cron", "placeholder": "0 */2 * * *", "hint": "按上方分类/关键词/时段自动收藏新种，跳过上次已跑时间段", "persistentHint": True}, md=8),
                    ),
                    _row(
                        _col("VSwitch", {"model": "only_fav", "label": "仅抓取馒头已收藏种子（忽略关键词/时间等限制）"}, md=4),
                        _col("VSwitch", {"model": "unfav_after_push", "label": "推送下载后取消馒头收藏"}, md=4),
                        _col("VSwitch", {"model": "only_free", "label": "仅限免费/2x免费种子"}, md=4),
                    ),
                    _row(
                        _col("VSwitch", {"model": "skip_pushed", "label": "跳过已推送记录"}, md=4),
                        _col("VSwitch", {"model": "is_paused", "label": "添加后暂停下载"}, md=4),
                        _col("VSwitch", {"model": "clear_history", "label": "清空已推送历史"}, md=4),
                    ),
                    _row(
                        _col(
                            "VTextField",
                            {
                                "model": "manual_apikey",
                                "label": "手动 M-Team API Key（可选）",
                                "placeholder": "留空自动读取站点管理中的 M-Team 配置",
                            },
                            md=8,
                        ),
                        _col(
                            "VTextField",
                            {
                                "model": "manual_domain",
                                "label": "站点域名（可选）",
                                "placeholder": "m-team.cc",
                            },
                            md=4,
                        ),
                    ),
                ],
            }
        ]

        defaults = {
            "enabled": False,
            "run_once": False,
            "hourly_run_enabled": False,
            "dry_run": False,
            "notify": True,
            "mode": "adult",
            "keywords": "LTX",
            "start_time": datetime.now().strftime("%Y-%m"),
            "end_time": datetime.now().strftime("%Y-%m"),
            "push_mode": "downloader",
            "local_torrent_dir": "",
            "downloader": "",
            "download_dir": "",
            "tags": "MTeam",
            "exclude_keywords": "",
            "cron": "",
            "min_size_gb": 0,
            "max_size_gb": 0,
            "max_pages": 20,
            "max_push_per_run": 50,
            "download_delay": 3,
            "batch_size": 25,
            "batch_cooldown": 90,
            "qb_max_downloading": 0,
            "auto_topup_minutes": 5,
            "auto_fav_enabled": False,
            "auto_fav_cron": "0 */2 * * *",
            "only_fav": False,
            "unfav_after_push": False,
            "only_free": False,
            "skip_pushed": True,
            "is_paused": False,
            "clear_history": False,
            "manual_apikey": "",
            "manual_domain": "",
        }
        return form, defaults

    def get_page(self) -> List[dict]:
        summary = self.get_data("last_summary") or {}
        records = list(self.get_data("last_records") or [])
        history = self.get_data("pushed_history") or {}
        fav_history = self.get_data("fav_history") or {}

        # 按当前设置选定的发布时间范围过滤统计与明细
        cfg_start_raw = str((self._config or {}).get("start_time") or "").strip()
        cfg_end_raw = str((self._config or {}).get("end_time") or "").strip()
        cfg_start_dt = self._parse_bound_dt(cfg_start_raw, is_end=False)
        cfg_end_dt = self._parse_bound_dt(cfg_end_raw, is_end=True)

        if cfg_start_raw or cfg_end_raw:
            if cfg_start_raw and cfg_start_raw == cfg_end_raw:
                period_label = cfg_start_raw
            else:
                period_label = f"{cfg_start_raw or '不限'} ~ {cfg_end_raw or '不限'}"
        else:
            period_label = "全部时间"

        def _in_cfg_range(created_str: Any) -> bool:
            if not cfg_start_dt and not cfg_end_dt:
                return True
            dt = self._parse_bound_dt(str(created_str or ""), is_end=False)
            if not dt:
                return False
            if cfg_start_dt and dt < cfg_start_dt:
                return False
            if cfg_end_dt and dt > cfg_end_dt:
                return False
            return True

        filtered_fav = {
            k: v for k, v in fav_history.items() if _in_cfg_range((v or {}).get("created_at"))
        }
        filtered_pushed = {
            k: v for k, v in history.items() if _in_cfg_range((v or {}).get("created_at"))
        }

        is_fav_mode = summary.get("push_mode") == "favorite"
        action_word = "试运行命中" if summary.get("dry_run") else ("新收藏" if is_fav_mode else "新推送")
        status_badge = "正在运行中..." if self._running else "空闲"

        if summary:
            alert_text = (
                f"状态：{status_badge} | 当前查看时段：{period_label} | "
                f"最近运行：{summary.get('time', '-')}（{summary.get('trigger', '-')}） | "
                f"分类：{summary.get('mode', '-')} | 关键词：{summary.get('keywords', '-')} | "
                f"目标：{summary.get('downloader', '-')}"
            )
        else:
            alert_text = f"状态：{status_badge} | 当前查看时段：{period_label} | 暂未执行过抓种任务。"

        def _stat_card(title: str, value: str, sub: str, color: str):
            return {
                "component": "VCol",
                "props": {"cols": 6, "md": 3},
                "content": [
                    {
                        "component": "VCard",
                        "props": {"variant": "tonal", "color": color, "class": "pa-3"},
                        "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": title},
                            {"component": "div", "props": {"class": "text-h6 font-weight-bold mt-1"}, "text": value},
                            {"component": "div", "props": {"class": "text-caption mt-1"}, "text": sub},
                        ],
                    }
                ],
            }

        stats_row = {
            "component": "VRow",
            "props": {"class": "mb-3"},
            "content": [
                _stat_card(
                    f"已收藏（{period_label}）",
                    f"{len(filtered_fav)} 个",
                    f"全时段总收藏 {len(fav_history)} 个",
                    "amber",
                ),
                _stat_card(
                    f"已推送/下载（{period_label}）",
                    f"{len(filtered_pushed)} 个",
                    f"全时段总推送 {len(history)} 个",
                    "primary",
                ),
                _stat_card(
                    f"最近{action_word}",
                    f"{summary.get('pushed', 0)} 个" if summary else "0 个",
                    f"跳过 {summary.get('skipped', 0)} · 失败 {summary.get('failed', 0)}",
                    "success",
                ),
                _stat_card(
                    "最近扫描 / 符合",
                    f"{summary.get('scanned', 0)} / {summary.get('matched', 0)}",
                    f"目标：{summary.get('downloader', '-')}",
                    "info",
                ),
            ],
        }

        # 明细表同步按当前选定时间范围展示（优先历史记录按时间过滤，无过滤结果时回退本轮明细）
        filtered_records = [r for r in records if _in_cfg_range(r.get("created_at"))]
        if not filtered_records and (filtered_fav or filtered_pushed):
            merged_hist = [
                {
                    "created_at": v.get("created_at") or "-",
                    "name": v.get("name") or "-",
                    "size_str": v.get("size_str") or "-",
                    "downloader": v.get("downloader") or "M-Team收藏",
                    "status": "已收藏" if k in filtered_fav and k not in filtered_pushed else "已推送",
                }
                for k, v in list({**filtered_fav, **filtered_pushed}.items())
            ]
            merged_hist.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
            filtered_records = merged_hist[:200]

        rows = []
        for rec in filtered_records[:200]:
            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(rec.get("created_at") or "-")},
                        {"component": "td", "text": str(rec.get("name") or "-")},
                        {"component": "td", "text": str(rec.get("size_str") or "-")},
                        {"component": "td", "text": str(rec.get("downloader") or "-")},
                        {"component": "td", "text": str(rec.get("status") or "-")},
                    ],
                }
            )

        return [
            stats_row,
            {
                "component": "VAlert",
                "props": {"type": "info", "variant": "tonal", "class": "mb-4", "text": alert_text},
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
                                    {"component": "th", "text": "发布时间"},
                                    {"component": "th", "text": "种子名称"},
                                    {"component": "th", "text": "体积"},
                                    {"component": "th", "text": "下载器"},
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
        pass
