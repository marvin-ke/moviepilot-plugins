import asyncio
from datetime import datetime
from threading import RLock
from typing import Any, Dict, List, Optional, OrderedDict, Tuple, Type

from apscheduler.triggers.cron import CronTrigger

from app.foundation.reflection import ModuleHelper
from app.schemas.system import MediaServerConf
from app.schemas.types import MediaServerType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase
from app.sdk.services import MediaServerHelper

from .model import Radio
from .navidrome_client import NavidromeClient
from .source import BaseSource


class NavidromeRadioPro(_PluginBase):
    """
    Navidrome电台源Pro：自动同步公开电台（央广网、云听、喜马拉雅）到 Navidrome
    """

    plugin_name = "Navidrome电台源Pro"
    plugin_desc = "自动同步公开电台（央广网、云听、喜马拉雅）到 Navidrome 网络电台。"
    plugin_icon = (
        "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/"
        "main/icons/NavidromeRadioPro.png"
    )
    plugin_version = "3.0.2"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "navidromeradiopro_"
    plugin_order = 66
    auth_level = 1

    __media_server_helper = MediaServerHelper()

    def __init__(self):
        super().__init__()
        self._enabled: bool = False
        self._navidrome_server: str = ""
        self._navidrome_username: str = ""
        self._navidrome_password: str = ""
        self._cron: str = "0 3 * * *"
        self._enable_sources: List[str] = []
        self._comp_objs: OrderedDict[str, BaseSource] = OrderedDict()
        self._task_lock = RLock()

    def init_plugin(self, config: dict = None):
        self.stop_service()
        self._register_comp()
        if config:
            self._enabled = bool(config.get("enabled", False))
            self._navidrome_server = str(config.get("navidrome_server") or "").strip()
            self._navidrome_username = str(config.get("navidrome_username") or "").strip()
            self._navidrome_password = str(config.get("navidrome_password") or "")
            self._cron = str(config.get("cron") or "0 3 * * *").strip() or "0 3 * * *"
            raw_sources = config.get("enable_sources") or []
            self._enable_sources = [str(s) for s in raw_sources if s]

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
                "summary": "获取 Navidrome 电台同步状态、可用服务器与电台源列表",
            },
            {
                "path": "/sync_now",
                "endpoint": self.api_sync_now,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即同步一次公开电台到 Navidrome",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.warning(f"【NavidromeRadioPro】Cron 表达式无效 ({self._cron})，使用默认 0 3 * * *: {err}")
            trigger = CronTrigger.from_crontab("0 3 * * *")
        return [
            {
                "id": "navidromeradiopro_sync",
                "name": "Navidrome电台源Pro定时同步",
                "trigger": trigger,
                "func": self.run_sync,
                "kwargs": {},
            }
        ]

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        return [], self._current_config_dict()

    def get_page(self) -> List[dict]:
        return []

    def stop_service(self):
        pass

    # ------------------------------------------------------------------
    # 组件注册与配置辅助
    # ------------------------------------------------------------------

    @classmethod
    def _check_comp_type(cls, comp_type: type) -> bool:
        if not comp_type:
            return False
        return issubclass(comp_type, BaseSource) and comp_type is not BaseSource

    @classmethod
    def _extract_comp_key(cls, comp_type: type) -> Optional[str]:
        if not comp_type:
            return None
        return comp_type.__name__.removesuffix(BaseSource.__name__).lower()

    def _register_comp(self):
        pkg = __package__ or "app.plugins.navidromeradiopro"
        try:
            comp_types: List[Type[BaseSource]] = ModuleHelper.load(
                package_path=f"{pkg}.source",
                filter_func=lambda _, obj: self._check_comp_type(comp_type=obj),
            )
        except Exception as err:
            logger.warning(f"【NavidromeRadioPro】加载电台源组件失败: {err}")
            comp_types = []

        if not comp_types:
            return
        for comp_type in comp_types:
            if comp_type and not comp_type.comp_key:
                comp_type.comp_key = self._extract_comp_key(comp_type=comp_type)
        comp_types = sorted(
            comp_types, key=lambda ct: (ct.comp_order, ct.comp_key or "")
        )
        for comp_type in comp_types:
            key = comp_type.comp_key
            if key and key not in self._comp_objs:
                try:
                    self._comp_objs[key] = comp_type()
                except Exception as err:
                    logger.error(f"【NavidromeRadioPro】注册电台源 {comp_type.comp_name} 失败: {err}")

    def _current_config_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "navidrome_server": self._navidrome_server,
            "navidrome_username": self._navidrome_username,
            "navidrome_password": self._navidrome_password,
            "cron": self._cron,
            "enable_sources": list(self._enable_sources),
        }

    def _get_navidrome_configs(self) -> List[MediaServerConf]:
        config_map = self.__media_server_helper.get_configs(include_disabled=True) or {}
        type_str = MediaServerType.Navidrome.name.lower()
        return [
            cfg
            for cfg in config_map.values()
            if cfg and getattr(cfg, "type", "").lower() == type_str
        ]

    def _get_navidrome_server_info(self) -> Optional[Dict[str, str]]:
        if not self._navidrome_server:
            return None
        navidrome_config = self.__media_server_helper.get_config(name=self._navidrome_server)
        if not navidrome_config or not navidrome_config.config:
            logger.warning("【NavidromeRadioPro】选择的 Navidrome 服务器配置无效")
            return None

        host = navidrome_config.config.get("host")
        username = navidrome_config.config.get("username")
        password = navidrome_config.config.get("password")
        if not host or not username or not password:
            logger.warning("【NavidromeRadioPro】Navidrome 服务器缺少 host/username/password")
            return None

        return {
            "host": host,
            "username": self._navidrome_username if self._navidrome_username else username,
            "password": self._navidrome_password if self._navidrome_username else password,
        }

    # ------------------------------------------------------------------
    # 电台同步
    # ------------------------------------------------------------------

    async def _get_radios(self) -> List[Radio]:
        if not self._enable_sources:
            logger.warning("【NavidromeRadioPro】请至少选择一个电台源")
            return []
        result: List[Radio] = []
        for key in self._enable_sources:
            comp_obj = self._comp_objs.get(key)
            if not comp_obj:
                continue
            try:
                radios = await comp_obj.get_radios()
                if radios:
                    result.extend(radios)
            except Exception as err:
                logger.error(f"【NavidromeRadioPro】获取电台源 {comp_obj.comp_name} 失败: {err}")
        return result

    async def _refresh_radios(self, navidrome_client: NavidromeClient) -> Dict[str, Any]:
        if not navidrome_client.is_admin():
            raise ValueError("请配置 Navidrome 管理员用户")

        exist_list = navidrome_client.radio().list() or []
        exist_name_map = {r.get("name"): r for r in exist_list if r}

        radio_infos = await self._get_radios()
        radio_names = {r.name for r in radio_infos if r and r.name}

        add_count = 0
        update_count = 0
        delete_count = 0

        for radio_info in radio_infos:
            exist_info = exist_name_map.get(radio_info.name)
            if not exist_info:
                navidrome_client.radio().add(
                    name=radio_info.name,
                    stream_url=radio_info.stream_url,
                    home_page_url=radio_info.home_page_url,
                )
                add_count += 1
            elif (
                radio_info.stream_url != exist_info.get("streamUrl")
                or radio_info.home_page_url != exist_info.get("homePageUrl")
            ):
                navidrome_client.radio().update(
                    id=exist_info.get("id"),
                    name=radio_info.name,
                    stream_url=radio_info.stream_url,
                    home_page_url=radio_info.home_page_url,
                )
                update_count += 1

        for radio in exist_list:
            if not radio:
                continue
            rid = radio.get("id")
            if not rid:
                continue
            name = radio.get("name")
            if not name or name not in radio_names:
                navidrome_client.radio().delete(id=rid)
                delete_count += 1

        summary = {
            "total": len(radio_infos),
            "added": add_count,
            "updated": update_count,
            "deleted": delete_count,
            "synced_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "radios": [
                {
                    "name": r.name,
                    "stream_url": r.stream_url,
                    "home_page_url": r.home_page_url,
                }
                for r in radio_infos
            ],
        }
        self.save_data("last_sync", summary)
        logger.info(
            f"【NavidromeRadioPro】刷新电台完成：总计 {summary['total']}，"
            f"新增 {add_count}，更新 {update_count}，删除 {delete_count}"
        )
        return summary

    def run_sync(self) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        if not self._task_lock.acquire(blocking=False):
            return False, "已有同步任务正在执行中", None
        try:
            server_info = self._get_navidrome_server_info()
            if not server_info:
                return False, "Navidrome 服务器未配置或无效，请先在设置中选择服务器", None
            if not self._enable_sources:
                return False, "请至少选择一个启用的电台源", None

            client = NavidromeClient(
                base_url=server_info["host"],
                username=server_info["username"],
                password=server_info["password"],
            )
            summary = asyncio.run(self._refresh_radios(client))
            msg = (
                f"同步完成：共 {summary['total']} 个电台"
                f"（新增 {summary['added']} / 更新 {summary['updated']} / 删除 {summary['deleted']}）"
            )
            return True, msg, summary
        except Exception as err:
            logger.error(f"【NavidromeRadioPro】同步电台异常: {err}", exc_info=True)
            return False, f"同步失败: {err}", None
        finally:
            self._task_lock.release()

    # ------------------------------------------------------------------
    # API 端点
    # ------------------------------------------------------------------

    def api_status(self) -> Dict[str, Any]:
        if not self._comp_objs:
            self._register_comp()
        servers = [
            {"title": c.name, "value": c.name}
            for c in self._get_navidrome_configs()
            if c and getattr(c, "name", None)
        ]
        sources = [
            {"title": obj.comp_name, "value": key}
            for key, obj in self._comp_objs.items()
            if key and obj
        ]
        last_sync = self.get_data("last_sync") or {}
        return {
            "success": True,
            "data": {
                "config": self._current_config_dict(),
                "servers": servers,
                "sources": sources,
                "last_sync": last_sync,
            },
        }

    def api_sync_now(self) -> Dict[str, Any]:
        ok, msg, summary = self.run_sync()
        return {
            "success": ok,
            "message": msg,
            "data": summary or (self.get_data("last_sync") or {}),
        }
