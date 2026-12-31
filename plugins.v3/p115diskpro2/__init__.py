import base64
import threading
import time
from pathlib import Path, PurePosixPath
from typing import Any, List, Dict, Tuple, Optional

# Compat shim: newer concurrenttools renamed run_as_thread -> run_in_thread, breaking p115client
try:
    import concurrenttools as _ct
    if not hasattr(_ct, "run_as_thread") and hasattr(_ct, "run_in_thread"):
        _ct.run_as_thread = _ct.run_in_thread
except Exception:
    pass

from p115client.const import ID_TO_DIRNODE_CACHE

from app.sdk.plugin import _PluginBase
from app.schemas import FileItem, Response, StorageOperSelectionEventData, StorageUsage
from app.schemas.exception import StorageQueryError
from app.schemas.types import ChainEventType, MessageType as NotificationType
from app.sdk.events import Event, eventmanager
from app.sdk.logging import logger
from app.sdk.services import StorageHelper

from .p115_api import P115Api
from .p115_client import create_client, build_timeout_config


try:
    from app.schemas.file import FileItemQueryResult
except ImportError:
    FileItemQueryResult = None


class P115DiskPro2(_PluginBase):
    """
    115 网盘 Pro 插件：独立分离版 115 网盘存储模块，支持文件列表、上传下载、快照等功能
    """

    # 插件名称
    plugin_name = "115网盘Pro2"
    # 插件描述
    plugin_desc = "更快更强的独立 115 网盘存储模块。"
    # 插件图标
    plugin_icon = (
        "https://raw.githubusercontent.com/jxxghp/MoviePilot-Frontend/"
        "refs/heads/v2/src/assets/images/misc/u115.png"
    )
    # 插件版本
    plugin_version = "3.2.4"
    # 插件作者
    plugin_author = "marvin"
    # 作者主页
    author_url = "https://github.com/marvin-ke"
    # 插件配置项ID前缀
    plugin_config_prefix = "p115diskpro2_"
    # 加载顺序
    plugin_order = 99
    # 可使用的用户级别
    auth_level = 1

    # 是否启用
    _enabled = False
    _client = None
    _disk_name = None
    _p115_api = None
    _cookie = None

    def __init__(self):
        """
        初始化
        """
        super().__init__()

        self._disk_name = "115网盘Pro2"
        self._qr_lock = threading.Lock()
        self._qr_state: Dict[str, Any] = {}
        self._qr_stop_event: Optional[threading.Event] = None
        self._rl_lock = threading.Lock()
        self._rl_stop_event: Optional[threading.Event] = None
        self._rl_state: str = "unknown"  # unknown | ok | limited
        self._rl_since: float = 0.0
        self._rl_last_check: str = ""
        self._rl_last_error: str = ""
        self._rl_interval_sec: int = 300

    def init_plugin(self, config: dict = None):
        """
        初始化插件
        """
        self.stop_service()
        self._enabled = False
        self._cookie = None
        if not config:
            return

        _, form_defaults = self.get_form()
        merged = {**form_defaults, **config}
        if merged != config:
            self.update_config(merged)
        config = merged

        if config:
            storage_helper = StorageHelper()
            storages = storage_helper.get_storagies()
            if not any(
                s.type == self._disk_name and s.name == self._disk_name
                for s in storages
            ):
                storage_helper.add_storage(
                    storage=self._disk_name, name=self._disk_name, conf={}
                )

            self._enabled = config.get("enabled")
            self._cookie = config.get("cookie")
            self._config_cache = dict(config)

            if config.get("qr_login_start"):
                qr_app = str(config.get("qr_app") or "web").strip() or "web"
                config["qr_login_start"] = False
                self.update_config(config)
                threading.Thread(target=self.qr_start, kwargs={"app": qr_app}, daemon=True).start()

            if not self._enabled:
                return
            if not self._cookie or not self._cookie.strip():
                logger.warning("115 网盘插件已启用，但未配置 Cookie")
                return

            try:
                timeout_kwargs = {}
                if config.get("timeout_enabled", True):
                    timeout_kwargs["default_timeout"] = build_timeout_config(
                        timeout_enabled=True,
                        connect=config.get("timeout_default_connect", 30),
                        pool=config.get("timeout_default_pool", 15),
                        read=config.get("timeout_default_read", 60),
                        write=config.get("timeout_default_write", 60),
                    )
                    timeout_kwargs["slow_timeout"] = build_timeout_config(
                        timeout_enabled=True,
                        connect=config.get("timeout_slow_connect", 30),
                        pool=config.get("timeout_slow_pool", 15),
                        read=config.get("timeout_slow_read", 300),
                        write=config.get("timeout_slow_write", 300),
                    )
                self._client = create_client(
                    self._cookie,
                    **timeout_kwargs,
                )
                self._p115_api = P115Api(client=self._client, disk_name=self._disk_name)
                self._start_rate_limit_watcher()
            except Exception as e:
                logger.error(f"115 网盘客户端创建失败: {e}")

    def get_state(self) -> bool:
        """
        返回插件启用状态

        :return bool: True 表示插件已启用
        """
        return bool(self._enabled and self._p115_api)

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        """
        返回插件远程命令列表，本插件无远程命令

        :return List: 远程命令列表（本插件为空）
        """
        pass

    @staticmethod
    def get_render_mode() -> Tuple[str, str]:
        return "vue", "dist/assets"

    def get_api(self) -> List[Dict[str, Any]]:
        """
        获取插件 API 端点

        :return List: 插件 API 端点列表
        """
        return [
            {
                "path": "/status",
                "endpoint": self.api_status,
                "auth": "bear",
                "methods": ["GET"],
                "summary": "获取 115 账户、空间、缓存与离线任务状态",
            },
            {
                "path": "/rate_limit_status",
                "endpoint": self.api_rate_limit_status,
                "auth": "bear",
                "methods": ["GET"],
                "summary": "获取 115 风控(405)监控状态",
            },
            {
                "path": "/check_rate_limit",
                "endpoint": self.api_check_rate_limit,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即执行一次 115 风控(405)探测",
            },
            {
                "path": "/clear_cache",
                "endpoint": self.clear_cache,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "清理缓存",
                "description": "清理115网盘文件路径ID缓存、文件详情ID缓存和 P115Client 目录节点缓存",
            },
            {
                "path": "/qr_start",
                "endpoint": self.qr_start,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "生成 115 扫码登录二维码",
                "description": "获取 115 官方扫码二维码并在后台轮询登录状态，确认后自动保存 Cookie 并启用插件",
            },
            {
                "path": "/qr_status",
                "endpoint": self.qr_status,
                "auth": "bear",
                "methods": ["GET"],
                "summary": "查询 115 扫码登录状态",
                "description": "返回当前二维码状态与 base64 图片",
            },
        ]

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        """
        拼装插件配置页面

        :return Tuple: 页面配置和数据结构的元组
        """
        return [
            {
                "component": "VForm",
                "content": [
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
                                            "model": "enabled",
                                            "label": "启用插件",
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
                                            "model": "qr_app",
                                            "label": "扫码登录终端",
                                            "items": [
                                                {"title": "网页端 (web)", "value": "web"},
                                                {"title": "115生活_苹果端 (ios)", "value": "ios"},
                                                {"title": "115生活_安卓端 (android)", "value": "android"},
                                                {"title": "115生活_安卓电视端 (tv)", "value": "tv"},
                                                {"title": "115生活_微信小程序端 (wechatmini)", "value": "wechatmini"},
                                                {"title": "115生活_支付宝小程序 (alipaymini)", "value": "alipaymini"},
                                                {"title": "115_苹果端 (115ios)", "value": "115ios"},
                                                {"title": "115_安卓端 (115android)", "value": "115android"},
                                                {"title": "115_苹果平板端 (115ipad)", "value": "115ipad"},
                                                {"title": "安卓端 (qandroid)", "value": "qandroid"},
                                                {"title": "鸿蒙端 (harmony)", "value": "harmony"},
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
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "qr_login_start",
                                            "label": "保存后生成扫码二维码",
                                            "color": "success",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 12},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "cookie",
                                            "label": "115 Cookie",
                                            "hint": "可直接粘贴 Cookie，或打开上方「保存后生成扫码二维码」点保存，再到「查看数据」面板扫码自动填入",
                                            "persistent-hint": True,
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
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "timeout_enabled",
                                            "label": "启用超时控制",
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "props": {"v-if": "timeout_enabled"},
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_default_connect",
                                            "label": "普通-连接超时(秒)",
                                            "hint": "默认30",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_default_pool",
                                            "label": "普通-连接池超时(秒)",
                                            "hint": "默认15",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_default_read",
                                            "label": "普通-读取超时(秒)",
                                            "hint": "默认60",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_default_write",
                                            "label": "普通-写入超时(秒)",
                                            "hint": "默认60",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "props": {"v-if": "timeout_enabled"},
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_slow_connect",
                                            "label": "慢操作-连接超时(秒)",
                                            "hint": "默认30",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_slow_pool",
                                            "label": "慢操作-连接池超时(秒)",
                                            "hint": "默认15",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_slow_read",
                                            "label": "慢操作-读取超时(秒)",
                                            "hint": "默认300",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "timeout_slow_write",
                                            "label": "慢操作-写入超时(秒)",
                                            "hint": "默认300",
                                            "persistent-hint": True,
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
                                            "type": "warning",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "class": "mt-2",
                                        },
                                        "content": [
                                            {
                                                "component": "div",
                                                "text": "重要提示：",
                                            },
                                            {
                                                "component": "div",
                                                "text": "• 所有操作均为 Cookie 接口调用，请确保 Cookie 有效",
                                            },
                                            {
                                                "component": "div",
                                                "text": "• Cookie 可以复用 115 网盘 STRM 助手的配置，无需重复填写",
                                            },
                                        ],
                                    },
                                ],
                            },
                        ],
                    },
                ],
            }
        ], {
            "enabled": False,
            "cookie": "",
            "qr_app": "web",
            "qr_login_start": False,
            "timeout_enabled": True,
            "timeout_default_connect": 30,
            "timeout_default_pool": 15,
            "timeout_default_read": 60,
            "timeout_default_write": 60,
            "timeout_slow_connect": 30,
            "timeout_slow_pool": 15,
            "timeout_slow_read": 300,
            "timeout_slow_write": 300,
        }

    @staticmethod
    def _fmt_bytes(size: Optional[float]) -> str:
        if size is None:
            return "-"
        val = float(max(0.0, float(size)))
        for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
            if val < 1024.0 or unit == "PB":
                return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
            val /= 1024.0
        return f"{val:.2f} PB"

    def _extract_uid_from_cookie(self) -> str:
        raw = str(self._cookie or "")
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k.strip().upper() == "UID" and v.strip():
                return v.strip().split("_")[0]
        if self._client is not None:
            try:
                uid = getattr(self._client, "user_id", None)
                if uid:
                    return str(uid)
            except Exception:
                pass
        return "-"

    def _build_status_payload(self) -> Dict[str, Any]:
        uid = self._extract_uid_from_cookie()
        user_name = "-"
        vip_text = "未知"
        total_bytes: Optional[int] = None
        avail_bytes: Optional[int] = None
        used_bytes: Optional[int] = None
        used_pct = 0.0
        account_err = ""

        offline_tasks: List[Dict[str, Any]] = []
        offline_total = 0
        offline_running = 0
        offline_done = 0
        offline_failed = 0
        offline_err = ""

        if self._enabled and self._client is not None and self._p115_api is not None:
            try:
                uinfo = self._client.user_info()
                if isinstance(uinfo, dict):
                    data = uinfo.get("data") if isinstance(uinfo.get("data"), dict) else uinfo
                    user_name = str(data.get("user_name") or data.get("uname") or "-")
                    vip_flag = data.get("is_vip") or data.get("vip")
                    if vip_flag:
                        vip_text = "VIP 会员"
                    elif vip_flag is not None:
                        vip_text = "普通用户"
            except Exception:
                pass

            try:
                usage = self._p115_api.usage()
                if usage is not None:
                    total_bytes = int(usage.total or 0)
                    avail_bytes = int(usage.available or 0)
                    used_bytes = max(0, total_bytes - avail_bytes)
                    used_pct = round((used_bytes * 100.0) / total_bytes, 1) if total_bytes > 0 else 0.0
                else:
                    account_err = "未能获取空间容量，请检查 Cookie 是否有效"
            except Exception as e:
                account_err = f"获取空间容量异常: {e}"

            try:
                ol = None
                for mname in ("offline_list", "offline_task_list"):
                    fn = getattr(self._client, mname, None)
                    if callable(fn):
                        ol = fn({"page": 1})
                        break
                if ol is None:
                    import httpx
                    for ol_url in (
                        "https://115.com/web/lixian/?ct=lixian&ac=task_lists",
                        "https://lixian.115.com/lixian/?ct=lixian&ac=task_lists",
                    ):
                        r_ol = httpx.get(
                            ol_url,
                            params={"page": 1},
                            headers={
                                "Cookie": str(self._cookie or ""),
                                "User-Agent": "Mozilla/5.0",
                                "Referer": "https://115.com/",
                            },
                            timeout=10,
                        )
                        if r_ol.text and r_ol.text.strip().startswith("{"):
                            ol = r_ol.json()
                            break
                if isinstance(ol, dict):
                    tasks = ol.get("tasks") or []
                    offline_total = int(ol.get("count") or len(tasks) or 0)
                    for t in tasks:
                        st_code = int(t.get("status", 0) or 0)
                        if st_code == 2:
                            offline_done += 1
                        elif st_code < 0:
                            offline_failed += 1
                        else:
                            offline_running += 1
                    for t in tasks[:8]:
                        st_code = int(t.get("status", 0) or 0)
                        pct = round(float(t.get("percentDone", 0) or 0), 1)
                        if st_code == 2:
                            st_label, st_color = "已完成", "success"
                        elif st_code < 0:
                            st_label, st_color = "失败", "error"
                        elif st_code == 1:
                            st_label, st_color = f"下载中 {pct}%", "info"
                        else:
                            st_label, st_color = f"等待中 {pct}%", "warning"
                        offline_tasks.append({
                            "name": str(t.get("name") or "-"),
                            "size": self._fmt_bytes(t.get("size")),
                            "label": st_label,
                            "color": st_color,
                        })
            except Exception as e:
                offline_err = f"获取 115 离线任务失败: {e}"
        else:
            account_err = "插件未启用或尚未配置有效的 115 Cookie"

        dir_cache_cnt = 0
        try:
            dir_cache_cnt = len(ID_TO_DIRNODE_CACHE)
        except Exception:
            pass

        return {
            "success": True,
            "online": bool(self._enabled and self._p115_api and total_bytes is not None),
            "disk_name": self._disk_name,
            "uid": uid,
            "user_name": user_name,
            "vip_text": vip_text,
            "total_bytes": total_bytes,
            "avail_bytes": avail_bytes,
            "used_bytes": used_bytes,
            "total_text": self._fmt_bytes(total_bytes),
            "avail_text": self._fmt_bytes(avail_bytes),
            "used_text": self._fmt_bytes(used_bytes),
            "used_pct": used_pct,
            "account_err": account_err,
            "dir_cache_cnt": dir_cache_cnt,
            "offline_total": offline_total,
            "offline_running": offline_running,
            "offline_done": offline_done,
            "offline_failed": offline_failed,
            "offline_tasks": offline_tasks,
            "offline_err": offline_err,
        }

    def api_status(self) -> Dict[str, Any]:
        return self._build_status_payload()

    def get_page(self) -> List[dict]:
        """
        获取插件数据页面（115 账户信息、空间容量、离线任务状态与缓存管理）

        :return List: 插件数据页面配置列表
        """
        uid = self._extract_uid_from_cookie()
        user_name = "-"
        vip_text = "未知"
        total_bytes: Optional[int] = None
        avail_bytes: Optional[int] = None
        used_bytes: Optional[int] = None
        used_pct = 0.0
        account_err = ""

        offline_tasks: List[Dict[str, Any]] = []
        offline_total = 0
        offline_running = 0
        offline_done = 0
        offline_failed = 0
        offline_err = ""

        if self._enabled and self._client is not None and self._p115_api is not None:
            # 1) 账户信息
            try:
                uinfo = self._client.user_info()
                if isinstance(uinfo, dict):
                    data = uinfo.get("data") if isinstance(uinfo.get("data"), dict) else uinfo
                    user_name = str(data.get("user_name") or data.get("uname") or "-")
                    vip_flag = data.get("is_vip") or data.get("vip")
                    if vip_flag:
                        vip_text = "VIP 会员"
                    elif vip_flag is not None:
                        vip_text = "普通用户"
            except Exception:
                pass

            # 2) 存储空间
            try:
                usage = self._p115_api.usage()
                if usage is not None:
                    total_bytes = int(usage.total or 0)
                    avail_bytes = int(usage.available or 0)
                    used_bytes = max(0, total_bytes - avail_bytes)
                    used_pct = round((used_bytes * 100.0) / total_bytes, 1) if total_bytes > 0 else 0.0
                else:
                    account_err = "未能获取空间容量，请检查 Cookie 是否有效"
            except Exception as e:
                account_err = f"获取空间容量异常: {e}"

            # 3) 115 离线任务状态
            try:
                ol = None
                for mname in ("offline_list", "offline_task_list"):
                    fn = getattr(self._client, mname, None)
                    if callable(fn):
                        ol = fn({"page": 1})
                        break
                if ol is None:
                    import httpx
                    for ol_url in (
                        "https://115.com/web/lixian/?ct=lixian&ac=task_lists",
                        "https://lixian.115.com/lixian/?ct=lixian&ac=task_lists",
                    ):
                        r_ol = httpx.get(
                            ol_url,
                            params={"page": 1},
                            headers={
                                "Cookie": str(self._cookie or ""),
                                "User-Agent": "Mozilla/5.0",
                                "Referer": "https://115.com/",
                            },
                            timeout=10,
                        )
                        if r_ol.text and r_ol.text.strip().startswith("{"):
                            ol = r_ol.json()
                            break
                if isinstance(ol, dict):
                    tasks = ol.get("tasks") or []
                    offline_total = int(ol.get("count") or len(tasks) or 0)
                    for t in tasks:
                        st_code = int(t.get("status", 0) or 0)
                        if st_code == 2:
                            offline_done += 1
                        elif st_code < 0:
                            offline_failed += 1
                        else:
                            offline_running += 1
                    for t in tasks[:8]:
                        st_code = int(t.get("status", 0) or 0)
                        pct = round(float(t.get("percentDone", 0) or 0), 1)
                        if st_code == 2:
                            st_label, st_color = "已完成", "success"
                        elif st_code < 0:
                            st_label, st_color = "失败", "error"
                        elif st_code == 1:
                            st_label, st_color = f"下载中 {pct}%", "info"
                        else:
                            st_label, st_color = f"等待中 {pct}%", "warning"
                        offline_tasks.append(
                            {
                                "name": str(t.get("name") or "-"),
                                "size": self._fmt_bytes(t.get("size")),
                                "label": st_label,
                                "color": st_color,
                            }
                        )
            except Exception as e:
                offline_err = f"获取 115 离线任务失败: {e}"
        else:
            account_err = "插件未启用或尚未配置有效的 115 Cookie"

        dir_cache_cnt = 0
        try:
            dir_cache_cnt = len(ID_TO_DIRNODE_CACHE)
        except Exception:
            pass

        task_rows = []
        for item in offline_tasks:
            task_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"class": "text-body-2", "style": "max-width:340px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"},
                            "text": item["name"],
                        },
                        {
                            "component": "td",
                            "props": {"class": "text-body-2"},
                            "text": item["size"],
                        },
                        {
                            "component": "td",
                            "content": [
                                {
                                    "component": "VChip",
                                    "props": {"size": "x-small", "color": item["color"], "variant": "tonal"},
                                    "text": item["label"],
                                }
                            ],
                        },
                    ],
                }
            )
        if not task_rows:
            task_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 3, "class": "text-center text-caption text-medium-emphasis py-4"},
                            "text": offline_err or "暂无 115 离线任务",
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
                        "props": {"cols": 12, "md": 6},
                        "content": [
                            {
                                "component": "VCard",
                                "props": {"variant": "outlined", "class": "h-100"},
                                "content": [
                                    {
                                        "component": "VCardTitle",
                                        "props": {"class": "d-flex align-center justify-space-between text-subtitle-1"},
                                        "content": [
                                            {"component": "span", "text": "115 账户信息"},
                                            {
                                                "component": "VChip",
                                                "props": {
                                                    "size": "small",
                                                    "color": "success" if (self._enabled and not account_err) else "warning",
                                                    "variant": "tonal",
                                                },
                                                "text": "在线" if (self._enabled and not account_err) else "未就绪",
                                            },
                                        ],
                                    },
                                    {
                                        "component": "VCardText",
                                        "content": [
                                            {
                                                "component": "div",
                                                "props": {"class": "text-body-2 mb-1"},
                                                "text": f"存储模块：{self._disk_name} | 用户：{user_name}（UID: {uid}）",
                                            },
                                            {
                                                "component": "div",
                                                "props": {"class": "text-body-2 mb-3"},
                                                "text": f"会员状态：{vip_text} | 目录节点缓存：{dir_cache_cnt} 条",
                                            },
                                            {
                                                "component": "div",
                                                "props": {"class": "text-caption text-medium-emphasis mb-1"},
                                                "text": (
                                                    f"空间使用：{self._fmt_bytes(used_bytes)} / {self._fmt_bytes(total_bytes)}（剩余 {self._fmt_bytes(avail_bytes)}，{used_pct}%）"
                                                    if total_bytes is not None
                                                    else (account_err or "暂无空间数据")
                                                ),
                                            },
                                            {
                                                "component": "VProgressLinear",
                                                "props": {
                                                    "model-value": used_pct,
                                                    "color": "primary",
                                                    "height": 8,
                                                    "rounded": True,
                                                },
                                            },
                                        ],
                                    },
                                ],
                            }
                        ],
                    },
                    {
                        "component": "VCol",
                        "props": {"cols": 12, "md": 6},
                        "content": [
                            {
                                "component": "VCard",
                                "props": {"variant": "outlined", "class": "h-100"},
                                "content": [
                                    {
                                        "component": "VCardTitle",
                                        "props": {"class": "d-flex align-center justify-space-between text-subtitle-1"},
                                        "content": [
                                            {"component": "span", "text": "任务与缓存状态"},
                                            {
                                                "component": "VChip",
                                                "props": {
                                                    "size": "small",
                                                    "color": "info" if offline_running > 0 else "default",
                                                    "variant": "tonal",
                                                },
                                                "text": f"进行中 {offline_running} / 总计 {offline_total}",
                                            },
                                        ],
                                    },
                                    {
                                        "component": "VCardText",
                                        "content": [
                                            {
                                                "component": "div",
                                                "props": {"class": "text-body-2 mb-3"},
                                                "text": f"离线任务统计：总计 {offline_total} | 进行中 {offline_running} | 已完成 {offline_done} | 失败 {offline_failed}",
                                            },
                                            {
                                                "component": "VBtn",
                                                "props": {
                                                    "color": "primary",
                                                    "variant": "elevated",
                                                    "size": "small",
                                                    "prepend-icon": "mdi-delete-sweep",
                                                    "class": "mb-2",
                                                },
                                                "text": "清理缓存",
                                                "events": {
                                                    "click": {
                                                        "api": "plugin/P115DiskPro2/clear_cache",
                                                        "method": "post",
                                                    },
                                                },
                                            },
                                            {
                                                "component": "VExpansionPanels",
                                                "props": {"variant": "accordion", "class": "mb-2"},
                                                "content": [
                                                    {
                                                        "component": "VExpansionPanel",
                                                        "props": {"title": "📱 扫码登录 115（点击展开选择终端）"},
                                                        "content": [
                                                            {
                                                                "component": "VExpansionPanelText",
                                                                "content": [
                                                                    {
                                                                        "component": "div",
                                                                        "props": {"class": "d-flex flex-wrap ga-2"},
                                                                        "content": [
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "teal"}, "text": "115生活_苹果端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "ios"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "teal"}, "text": "115生活_安卓端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "android"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "teal"}, "text": "115生活_安卓电视端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "tv"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "teal"}, "text": "115生活_微信小程序端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "wechatmini"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "teal"}, "text": "115生活_支付宝小程序", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "alipaymini"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "primary"}, "text": "115_苹果端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "115ios"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "primary"}, "text": "115_安卓端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "115android"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "primary"}, "text": "115_苹果平板端", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "115ipad"}}}},
                                                                            {"component": "VBtn", "props": {"size": "small", "variant": "tonal", "color": "success"}, "text": "网页端 (web)", "events": {"click": {"api": "plugin/P115DiskPro2/qr_start", "method": "post", "params": {"app": "web"}}}},
                                                                        ],
                                                                    }
                                                                ],
                                                            }
                                                        ],
                                                    }
                                                ],
                                            },
                                            {
                                                "component": "div",
                                                "props": {"class": "text-caption text-medium-emphasis"},
                                                "text": "清理115网盘文件路径ID缓存、文件详情ID缓存和 P115Client 目录节点缓存",
                                            },
                                        ],
                                    },
                                ],
                            }
                        ],
                    },
                ],
            },
            {
                "component": "VRow",
                "props": {"class": "mt-2"},
                "content": [
                    {
                        "component": "VCol",
                        "props": {"cols": 12},
                        "content": [
                            {
                                "component": "VCard",
                                "props": {"variant": "outlined", "class": "pa-3"},
                                "content": (
                                    [
                                        {
                                            "component": "VAlert",
                                            "props": {
                                                "type": "success" if self._qr_state.get("status") == "success" else ("error" if self._qr_state.get("status") == "error" else "info"),
                                                "variant": "tonal",
                                                "density": "compact",
                                                "text": str(self._qr_state.get("message") or "请使用手机 115 App 扫码"),
                                            },
                                        },
                                    ]
                                    + (
                                        [
                                            {
                                                "component": "div",
                                                "props": {"class": "d-flex justify-center my-3"},
                                                "content": [
                                                    {
                                                        "component": "VImg",
                                                        "props": {
                                                            "src": self._qr_state.get("img_b64"),
                                                            "max-width": 200,
                                                            "max-height": 200,
                                                        },
                                                    }
                                                ],
                                            }
                                        ]
                                        if self._qr_state.get("img_b64") and self._qr_state.get("status") in ("waiting", "scanned")
                                        else []
                                    )
                                ),
                            }
                        ],
                    }
                ],
            }
            if self._qr_state
            else {"component": "div"},
            {
                "component": "VRow",
                "props": {"class": "mt-2"},
                "content": [
                    {
                        "component": "VCol",
                        "props": {"cols": 12},
                        "content": [
                            {
                                "component": "VCard",
                                "props": {"variant": "outlined"},
                                "content": [
                                    {
                                        "component": "VCardTitle",
                                        "props": {"class": "text-subtitle-1"},
                                        "text": "115 离线任务列表（最近 8 条）",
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
                                                            {"component": "th", "text": "任务名称"},
                                                            {"component": "th", "text": "大小"},
                                                            {"component": "th", "text": "状态"},
                                                        ],
                                                    }
                                                ],
                                            },
                                            {
                                                "component": "tbody",
                                                "content": task_rows,
                                            },
                                        ],
                                    },
                                ],
                            }
                        ],
                    }
                ],
            },
        ]

    def get_module(self) -> Dict[str, Any]:
        """
        获取插件模块声明，用于胁持系统模块实现

        :return Dict: 模块方法映射字典
        """
        return {
            "storage_manage": self.storage_manage,
            "list_files": self.list_files,
            "any_files": self.any_files,
            "download_file": self.download_file,
            "upload_file": self.upload_file,
            "delete_file": self.delete_file,
            "rename_file": self.rename_file,
            "get_file_item": self.get_file_item,
            "get_file_item_strict": self.get_file_item_strict,
            "get_parent_item": self.get_parent_item,
            "snapshot_storage": self.snapshot_storage,
            "storage_usage": self.storage_usage,
            "support_transtype": self.support_transtype,
            "create_folder": self.create_folder,
            "get_folder": self.get_folder,
            "exists": self.exists,
            "get_item": self.get_item,
        }

    def storage_manage(
        self, storage: str, action: str, **params: Any
    ) -> Optional[Dict[str, Any]]:
        """
        处理 MoviePilot V3 统一存储管理动作

        :param storage (str): 存储类型
        :param action (str): 存储管理动作
        :param params (Any): 动作参数

        :return Dict: 统一存储管理响应，存储不匹配返回 None
        """
        if storage != self._disk_name:
            return None

        if action in {"save_config", "reset_config"}:
            return {"success": True, "message": "", "data": None}
        if action == "support_transtype":
            return {
                "success": True,
                "message": "",
                "data": {"transtype": {"move": "移动", "copy": "复制"}},
            }
        if action == "usage":
            if not self._p115_api:
                return {
                    "success": False,
                    "message": "插件未启用或未初始化",
                    "data": None,
                }
            usage = self._p115_api.usage()
            if usage is None:
                return {
                    "success": False,
                    "message": "无法获取 115 存储容量，请检查 Cookie 是否有效并重新登录",
                    "data": None,
                }
            return {
                "success": True,
                "message": "",
                "data": usage.model_dump(),
            }
        return {
            "success": False,
            "message": f"115网盘Pro2 不支持 {action}",
            "data": None,
        }

    @eventmanager.register(ChainEventType.StorageOperSelection)
    def storage_oper_selection(self, event: Event):
        """
        监听存储选择事件，返回当前类为操作对象

        :param event (Event): 存储选择事件
        """
        if not self._enabled or not self._p115_api:
            return
        event_data: StorageOperSelectionEventData = event.event_data
        if event_data.storage == self._disk_name:
            event_data.storage_oper = self._p115_api  # noqa

    def list_files(
        self, fileitem: FileItem, recursion: bool = False
    ) -> Optional[List[FileItem]]:
        """
        查询当前目录下所有目录和文件

        :param fileitem (FileItem): 目录文件项
        :param recursion (bool): 是否递归查询

        :return List: 文件项列表，如果存储不匹配则返回 None
        """

        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        if recursion:
            return self._p115_api.iter_files(fileitem)
        return self._p115_api.list(fileitem)

    def any_files(self, fileitem: FileItem, extensions: list = None) -> Optional[bool]:
        """
        查询当前目录下是否存在指定扩展名任意文件

        :param fileitem (FileItem): 目录文件项
        :param extensions (List): 扩展名列表，如 [\".mkv\", \".mp4\"]，为 None 表示查询任意文件

        :return bool: 存在返回 True，不存在返回 False，存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        def __any_file(_item: FileItem) -> Optional[bool]:
            """
            递归处理
            """
            _items = self._p115_api.list(_item)
            if _items is None:
                return None
            if not extensions and _items:
                return True
            for item in _items:
                if (
                    item.type == "file"
                    and item.extension
                    and f".{item.extension.lower()}" in extensions
                ):
                    return True
                if item.type == "dir":
                    child_result = __any_file(item)
                    if child_result is None:
                        return None
                    if child_result:
                        return True
            return False

        return __any_file(fileitem)

    def create_folder(self, fileitem: FileItem, name: str) -> Optional[FileItem]:
        """
        创建目录

        :param fileitem (FileItem): 父目录文件项
        :param name (str): 要创建的目录名称

        :return FileItem: 创建成功返回目录文件项，失败或存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.create_folder(fileitem=fileitem, name=name)

    def get_folder(self, storage: str, path: Path) -> Optional[FileItem]:
        """
        获取目录，不存在时递归创建

        :param storage (str): 存储类型
        :param path (Path): 目录路径

        :return FileItem: 目录文件项，存储不匹配或插件未就绪时返回 None
        """
        if storage != self._disk_name or not self._p115_api:
            return None
        return self._p115_api.get_folder(path)

    def download_file(self, fileitem: FileItem, path: Path = None) -> Optional[Path]:
        """
        下载文件

        :param fileitem (FileItem): 文件项
        :param path (Path): 本地保存路径

        :return Path: 下载成功返回本地文件路径，失败或存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.download(fileitem, path)

    def upload_file(
        self, fileitem: FileItem, path: Path, new_name: Optional[str] = None
    ) -> Optional[FileItem]:
        """
        上传文件

        :param fileitem (FileItem): 保存目录项
        :param path (Path): 本地文件路径
        :param new_name (str): 新文件名，为 None 则使用本地文件名

        :return FileItem: 上传成功返回文件项，失败或存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.upload(fileitem, path, new_name)

    def delete_file(self, fileitem: FileItem) -> Optional[bool]:
        """
        删除文件或目录

        :param fileitem (FileItem): 要删除的文件项

        :return bool: 删除成功返回 True，失败或存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.delete(fileitem)

    def rename_file(self, fileitem: FileItem, name: str) -> Optional[bool]:
        """
        重命名文件或目录

        :param fileitem (FileItem): 要重命名的文件项
        :param name (str): 新名称

        :return bool: 重命名成功返回 True，失败或存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.rename(fileitem, name)

    def exists(self, fileitem: FileItem) -> Optional[bool]:
        """
        判断文件或目录是否存在

        :param fileitem (FileItem): 文件项

        :return bool: 存在返回 True，不存在返回 False，存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return True if self.get_item(fileitem) else False

    def get_item(self, fileitem: FileItem) -> Optional[FileItem]:
        """
        查询目录或文件

        :param fileitem (FileItem): 文件项

        :return FileItem: 查询到的文件项，不存在或存储不匹配返回 None
        """
        if fileitem.storage != self._disk_name:
            return None

        return self.get_file_item(storage=fileitem.storage, path=Path(fileitem.path))

    def get_file_item(self, storage: str, path: Path) -> Optional[FileItem]:
        """
        根据路径获取文件项

        :param storage (str): 存储类型
        :param path (Path): 文件路径

        :return FileItem: 文件项，存储不匹配或不存在返回 None
        """
        if storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.get_item(path)

    def get_file_item_strict(self, storage: str, path: Path) -> Optional[Any]:
        """
        向宿主返回已完成的严格查询回执

        :param storage (str): 存储类型
        :param path (Path): 待查询路径

        :return FileItemQueryResult: 确认存在或不存在的回执，非本存储返回 None

        :raises RuntimeError: 存储未初始化或无法确认状态时传播错误
        """
        if storage != self._disk_name:
            return None
        if FileItemQueryResult is None:
            raise RuntimeError("当前宿主不支持严格查询回执")
        if not self._p115_api:
            raise RuntimeError("存储尚未初始化，无法确认文件是否存在")
        return FileItemQueryResult(item=self._p115_api.get_item_strict(path))

    def get_parent_item(self, fileitem: FileItem) -> Optional[FileItem]:
        """
        获取上级目录项

        :param fileitem (FileItem): 文件项

        :return FileItem: 上级目录文件项，存储不匹配或不存在返回 None
        """
        if fileitem.storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.get_parent(fileitem)

    def snapshot_storage(
        self,
        storage: str,
        path: Path,
        last_snapshot_time: float = None,
        max_depth: int = 5,
        previous_snapshot: Optional[Dict[str, Dict]] = None,
    ) -> Optional[Dict[str, Dict]]:
        """
        快照存储

        :param storage (str): 存储类型
        :param path (Path): 路径
        :param last_snapshot_time (float): 上次快照时间，用于增量快照
        :param max_depth (int): 最大递归深度，避免过深遍历
        :param previous_snapshot (Dict): 上次完整快照，用于增量对账

        :return Dict: 文件信息字典，key 为文件路径，value 为文件信息
        """
        if storage != self._disk_name or not self._p115_api:
            return None

        root_path = PurePosixPath(path.as_posix())
        files_info = {
            file_path: file_info
            for file_path, file_info in (previous_snapshot or {}).items()
            if PurePosixPath(file_path).is_relative_to(root_path)
        }

        def __remove_deleted_children(
            _fileitem: FileItem, sub_files: List[FileItem]
        ) -> None:
            directory_path = PurePosixPath(_fileitem.path)
            child_paths = {PurePosixPath(sub_file.path) for sub_file in sub_files}
            for old_file_path in list(files_info):
                try:
                    relative_path = PurePosixPath(old_file_path).relative_to(
                        directory_path
                    )
                except ValueError:
                    continue
                if not relative_path.parts:
                    continue
                direct_child_path = directory_path / relative_path.parts[0]
                if direct_child_path not in child_paths:
                    files_info.pop(old_file_path, None)

        def __snapshot_file(_fileitm: FileItem, current_depth: int = 0) -> bool:
            """
            递归获取文件信息
            """
            try:
                if _fileitm.type == "dir":
                    if current_depth >= max_depth:
                        return True

                    if (
                        current_depth > 0
                        and getattr(self, "snapshot_check_folder_modtime", True)
                        and last_snapshot_time
                        and _fileitm.modify_time
                        and _fileitm.modify_time <= last_snapshot_time
                    ):
                        return True

                    sub_files = self._p115_api.list(_fileitm)
                    if sub_files is None:
                        return False
                    sub_files = list(sub_files)
                    __remove_deleted_children(_fileitm, sub_files)
                    for sub_file in sub_files:
                        if not __snapshot_file(sub_file, current_depth + 1):
                            return False
                else:
                    files_info[_fileitm.path] = {
                        "size": _fileitm.size or 0,
                        "modify_time": getattr(_fileitm, "modify_time", 0),
                        "fileid": getattr(_fileitm, "fileid", None),
                        "type": _fileitm.type,
                    }
                return True

            except Exception as e:
                logger.debug(f"Snapshot error for {_fileitm.path}: {e}")
                return False

        try:
            fileitem = self._p115_api.get_item_strict(path)
        except StorageQueryError as e:
            logger.warning(f"【P115DiskPro2】快照根目录查询失败: {path} - {e}")
            return None
        if not fileitem:
            return {}

        if not __snapshot_file(fileitem):
            return None

        return files_info

    def storage_usage(self, storage: str) -> Optional[StorageUsage]:
        """
        存储使用情况

        :param storage (str): 存储类型

        :return StorageUsage: 存储使用情况对象，存储不匹配返回 None
        """
        if storage != self._disk_name or not self._p115_api:
            return None

        return self._p115_api.usage()

    def support_transtype(self, storage: str) -> Optional[dict]:
        """
        获取支持的整理方式

        :param storage (str): 存储类型

        :return Dict: 支持的整理方式字典，存储不匹配返回 None
        """
        if storage != self._disk_name or not self._p115_api:
            return None

        return {"move": "移动", "copy": "复制"}

    def clear_cache(self) -> Response:
        """
        清理缓存

        :return Response: 缓存清理结果
        """
        try:
            if not self._p115_api:
                return Response(success=False, message="插件未启用或未初始化")

            self._p115_api._id_cache.clear()
            self._p115_api._id_item_cache.clear()
            # 原地清空，确保运行中任务持有的目录缓存引用同步失效
            for cache in tuple(ID_TO_DIRNODE_CACHE.values()):
                cache.clear()

            logger.info("【P115DiskPro2】缓存清理成功")
            return Response(success=True, message="缓存清理成功")
        except Exception as e:
            logger.error(f"【P115DiskPro2】缓存清理失败: {e}", exc_info=True)
            return Response(success=False, message=f"缓存清理失败: {str(e)}")

    def qr_status(self) -> Dict[str, Any]:
        """查询当前 115 扫码登录状态。"""
        with self._qr_lock:
            return {"success": True, **dict(self._qr_state or {"status": "idle", "message": "未发起扫码"})}

    def qr_start(self, app: str = "") -> Dict[str, Any]:
        """获取 115 官方扫码二维码并启动后台轮询。"""
        import httpx

        chosen_app = str(app or (getattr(self, "_config_cache", None) or {}).get("qr_app") or "115ipad").strip() or "115ipad"
        try:
            if self._qr_stop_event is not None:
                self._qr_stop_event.set()
            r_tok = httpx.get(
                "https://qrcodeapi.115.com/api/1.0/web/1.0/token/",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            j_tok = r_tok.json()
            data = j_tok.get("data") or {}
            uid = str(data.get("uid") or "").strip()
            qtime = data.get("time")
            sign = str(data.get("sign") or "").strip()
            if not uid or not sign:
                return {"success": False, "message": f"获取 115 二维码 token 失败: {j_tok}"}

            r_img = httpx.get(
                f"https://qrcodeapi.115.com/api/1.0/web/1.0/qrcode?uid={uid}",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            if r_img.status_code != 200 or not r_img.content:
                return {"success": False, "message": f"获取 115 二维码图片失败 (HTTP {r_img.status_code})"}

            img_b64 = "data:image/png;base64," + base64.b64encode(r_img.content).decode("ascii")
            stop_ev = threading.Event()
            with self._qr_lock:
                self._qr_stop_event = stop_ev
                self._qr_state = {
                    "uid": uid,
                    "app": chosen_app,
                    "img_b64": img_b64,
                    "status": "waiting",
                    "message": "请扫码...",
                    "created_at": time.time(),
                }

            threading.Thread(
                target=self._qr_poll_loop,
                args=(stop_ev, uid, qtime, sign, chosen_app),
                daemon=True,
                name="P115DiskPro2-QRPoll",
            ).start()
            logger.info(f"【P115DiskPro2】已生成 115 扫码二维码（app={chosen_app}），等待手机扫码确认")
            return {"success": True, "img_b64": img_b64, "status": "waiting", "app": chosen_app, "message": "请扫码..."}
        except Exception as err:
            logger.error(f"【P115DiskPro2】生成 115 二维码失败: {err}", exc_info=True)
            with self._qr_lock:
                self._qr_state = {"status": "error", "message": f"生成二维码失败: {err}"}
            return {"success": False, "message": f"生成二维码失败: {err}"}

    def _qr_poll_loop(self, stop_ev: threading.Event, uid: str, qtime: Any, sign: str, chosen_app: str) -> None:
        import httpx

        deadline = time.time() + 180
        while not stop_ev.is_set() and time.time() < deadline:
            try:
                r_st = httpx.get(
                    "https://qrcodeapi.115.com/get/status/",
                    params={"uid": uid, "time": qtime, "sign": sign},
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=15,
                )
                j_st = r_st.json()
                d_st = j_st.get("data") or {}
                code = int(d_st.get("status", 0) or 0)
                if code == 1:
                    with self._qr_lock:
                        self._qr_state["status"] = "scanned"
                        self._qr_state["message"] = "已扫码！请在手机 115 App 点击「确认登录」"
                elif code == 2:
                    r_login = httpx.post(
                        f"https://passportapi.115.com/app/1.0/{chosen_app}/1.0/login/qrcode",
                        data={"account": uid, "app": chosen_app},
                        headers={"User-Agent": "Mozilla/5.0"},
                        timeout=15,
                    )
                    j_login = r_login.json()
                    cookie_dict = ((j_login.get("data") or {}).get("cookie") or {})
                    if not isinstance(cookie_dict, dict) or not cookie_dict.get("UID"):
                        with self._qr_lock:
                            self._qr_state = {"status": "error", "message": f"扫码换取 Cookie 失败: {j_login}"}
                        return
                    cookie_str = "; ".join(f"{k}={v}" for k, v in cookie_dict.items() if v)
                    cfg = dict(getattr(self, "_config_cache", None) or self.get_config() or {})
                    cfg["cookie"] = cookie_str
                    cfg["enabled"] = True
                    cfg["qr_login_start"] = False
                    self.update_config(cfg)
                    with self._qr_lock:
                        self._qr_state = {
                            "status": "success",
                            "cookie": cookie_str,
                            "message": "✅ 115 扫码登录成功！已自动保存 Cookie 并启用「115网盘Pro2」",
                        }
                    logger.info("【P115DiskPro2】115 扫码登录成功，已自动保存 Cookie 并重载插件")
                    self.init_plugin(cfg)
                    return
                elif code < 0:
                    with self._qr_lock:
                        self._qr_state = {"status": "error", "message": "二维码已过期或被取消，请重新点击「扫码登录 115」"}
                    return
            except Exception as err:
                logger.debug(f"【P115DiskPro2】扫码状态轮询异常: {err}")
            stop_ev.wait(2.0)

        if not stop_ev.is_set():
            with self._qr_lock:
                if self._qr_state.get("status") in ("waiting", "scanned"):
                    self._qr_state = {"status": "error", "message": "扫码超时（3分钟），请重新生成二维码"}

    def _is_rate_limit_error(self, err_text: str) -> bool:
        import re as _re
        return bool(
            _re.search(
                r"(?i)(?:http(?:\s+error)?\s*(?:403|405|429)\b|status\s*[:=]?\s*(?:403|405|429)\b|method\s+not\s+allowed|too\s+many\s+requests|频繁|captcha|verify)",
                str(err_text or ""),
            )
        )

    def report_rate_limit(self, err_text: str = "HTTP 405"):
        """供本插件或其他插件（如 P115Dedup/UnrecognizedMover）主动上报 115 风控状态。"""
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        notify = False
        with self._rl_lock:
            prev = self._rl_state
            self._rl_last_check = now_str
            self._rl_last_error = str(err_text or "")[:240]
            if prev != "limited":
                self._rl_state = "limited"
                self._rl_since = time.time()
                notify = True
        if notify:
            logger.warning(f"【{self._disk_name}】检测到 115 风控: {self._rl_last_error}，将每 5 分钟自动探测恢复并通知")
            self._notify_rate_limit(
                title=f"⚠️ {self.plugin_name} 检测到风控 (405)",
                text=(
                    f"时间：{now_str}\n"
                    f"异常：{self._rl_last_error}\n"
                    f"状态：已进入低频探测模式（每 5 分钟自动探测 1 次），恢复后会自动通知你。"
                ),
            )

    def _notify_rate_limit(self, title: str, text: str):
        try:
            self.post_message(mtype=NotificationType.Manual, title=title, text=text)
        except Exception as err:
            logger.debug(f"【{self._disk_name}】发送风控通知失败: {err}")

    def _probe_rate_limit_once(self) -> Dict[str, Any]:
        """执行 1 次极轻量根目录探测（cid=0, limit=1），更新风控状态并在状态切换时通知。"""
        client = self._client
        if client is None:
            return self.api_rate_limit_status()
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        try:
            resp = client.fs_files({"cid": 0, "limit": 1})
            if isinstance(resp, dict) and not resp.get("state", True):
                err_msg = str(resp.get("error") or resp.get("message") or resp)
                if self._is_rate_limit_error(err_msg):
                    self.report_rate_limit(err_msg)
                    return self.api_rate_limit_status()
                raise RuntimeError(err_msg)
            recovered_mins = None
            with self._rl_lock:
                prev = self._rl_state
                since = self._rl_since
                self._rl_state = "ok"
                self._rl_last_check = now_str
                self._rl_last_error = ""
                if prev == "limited" and since > 0:
                    recovered_mins = round((time.time() - since) / 60, 1)
                    self._rl_since = 0.0
            if recovered_mins is not None:
                logger.info(f"【{self._disk_name}】115 风控已恢复！持续约 {recovered_mins} 分钟")
                self._notify_rate_limit(
                    title=f"✅ {self.plugin_name} 风控已恢复",
                    text=(
                        f"时间：{now_str}\n"
                        f"持续时长：约 {recovered_mins} 分钟\n"
                        f"探测结果：根目录访问已恢复正常，可以继续跑扫描/整理任务了。"
                    ),
                )
        except Exception as err:
            err_msg = str(err)
            if self._is_rate_limit_error(err_msg):
                self.report_rate_limit(err_msg)
            else:
                with self._rl_lock:
                    self._rl_last_check = now_str
                    self._rl_last_error = err_msg[:240]
                logger.debug(f"【{self._disk_name}】风控探测非风控异常: {err_msg}")
        return self.api_rate_limit_status()

    def _start_rate_limit_watcher(self):
        stop_ev = threading.Event()
        self._rl_stop_event = stop_ev

        def _loop():
            if stop_ev.wait(15.0):
                return
            while not stop_ev.is_set():
                self._probe_rate_limit_once()
                if stop_ev.wait(self._rl_interval_sec):
                    break

        t = threading.Thread(target=_loop, daemon=True, name=f"{self._disk_name}RateLimitWatch")
        t.start()

    def api_rate_limit_status(self) -> Dict[str, Any]:
        with self._rl_lock:
            since_str = (
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self._rl_since))
                if self._rl_since > 0
                else ""
            )
            return {
                "success": True,
                "state": self._rl_state,
                "since": since_str,
                "last_check_at": self._rl_last_check,
                "last_error": self._rl_last_error,
                "check_interval_sec": self._rl_interval_sec,
            }

    def api_check_rate_limit(self) -> Dict[str, Any]:
        return self._probe_rate_limit_once()

    def stop_service(self):
        """
        退出插件
        """
        if self._qr_stop_event is not None:
            self._qr_stop_event.set()
        if self._rl_stop_event is not None:
            self._rl_stop_event.set()
        if self._p115_api:
            self._p115_api._id_cache.clear()
            self._p115_api._id_item_cache.clear()
        self._p115_api = None
        self._client = None
