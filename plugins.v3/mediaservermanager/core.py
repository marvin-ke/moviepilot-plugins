"""媒体库元数据刷新核心状态与表单配置。"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional, Tuple


def build_library_records(
    server_name: str,
    libraries: List[Any],
    virtual_libraries: Optional[List[Any]] = None,
) -> List[Dict[str, Any]]:
    """整理媒体服务器返回的媒体库名称与 ID。"""
    records: List[Dict[str, Any]] = []
    seen_names: set[str] = set()
    for lib in list(libraries or []) + list(virtual_libraries or []):
        lib_id = getattr(lib, "id", None) or (lib.get("id") if isinstance(lib, dict) else None)
        if not lib_id and isinstance(lib, dict):
            lib_id = lib.get("ItemId")
        lib_name = getattr(lib, "name", None) or (lib.get("name") if isinstance(lib, dict) else None)
        if not lib_name and isinstance(lib, dict):
            lib_name = lib.get("Name")
        name_text = str(lib_name or "").strip()
        if not name_text or name_text in seen_names:
            continue
        seen_names.add(name_text)
        records.append({
            "server": server_name,
            "id": str(lib_id or ""),
            "name": name_text,
        })
    return records


class MediaServerMetaCore:
    """媒体库元数据刷新插件状态与配置管理核心。"""

    def _initialize_core(self) -> None:
        self._lock = threading.RLock()
        self._enabled = False
        self._mediaservers: List[str] = []
        self._meta_refresh_enabled = False
        self._meta_refresh_scope = "recent"
        self._meta_refresh_days = 3
        self._meta_refresh_mode = "missing"
        self._meta_refresh_interval = 24
        self._meta_refresh_cron = ""
        self._meta_refresh_libraries: Any = ""
        self._meta_refresh_notify = True
        self._tg_bot_token = ""
        self._tg_chat_id = ""
        self._proxy = ""
        self._use_system_proxy = False
        self._library_records: List[Dict[str, Any]] = []

    def init_plugin(self, config: Optional[dict] = None) -> None:
        """读取配置并更新运行时状态。"""
        config = config or {}
        with self._lock:
            self._enabled = bool(config.get("enabled"))
            self._mediaservers = list(
                config.get("mediaservers")
                or config.get("meta_refresh_mediaservers")
                or []
            )
            self._meta_refresh_enabled = bool(config.get("meta_refresh_enabled", False))
            self._meta_refresh_scope = str(config.get("meta_refresh_scope") or "recent")
            self._meta_refresh_days = max(1, int(config.get("meta_refresh_days") or 3))
            self._meta_refresh_mode = str(config.get("meta_refresh_mode") or "missing")
            self._meta_refresh_interval = max(0, int(config.get("meta_refresh_interval") or 0))
            self._meta_refresh_cron = str(config.get("meta_refresh_cron") or "").strip()
            self._meta_refresh_libraries = config.get("meta_refresh_libraries") or ""
            self._meta_refresh_notify = bool(config.get("meta_refresh_notify", True))
            self._tg_bot_token = str(config.get("tg_bot_token") or "").strip()
            self._tg_chat_id = str(config.get("tg_chat_id") or "").strip()
            self._proxy = str(config.get("proxy") or "").strip()
            self._use_system_proxy = bool(config.get("use_system_proxy", False))
        self._refresh_library_records()
        if self._enabled and config.get("meta_refresh_run_once"):
            saved_config = dict(config)
            saved_config["meta_refresh_run_once"] = False
            self.update_config(saved_config)
            threading.Thread(target=self.run_meta_refresh, daemon=True).start()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        return []

    def get_page(self) -> List[dict]:
        return [{"component": "div", "text": "元数据刷新"}]

    @staticmethod
    def get_render_mode() -> Tuple[str, str]:
        return "vue", "dist/assets"

    def get_form(self) -> Tuple[Optional[List[dict]], Dict[str, Any]]:
        defaults: Dict[str, Any] = {
            "enabled": False,
            "mediaservers": [],
            "meta_refresh_enabled": False,
            "meta_refresh_scope": "recent",
            "meta_refresh_days": 3,
            "meta_refresh_mode": "missing",
            "meta_refresh_interval": 24,
            "meta_refresh_cron": "",
            "meta_refresh_libraries": "",
            "meta_refresh_notify": True,
            "meta_refresh_run_once": False,
            "tg_bot_token": "",
            "tg_chat_id": "",
            "proxy": "",
            "use_system_proxy": False,
            "_server_options": self._server_options(),
            "_library_options": sorted({
                str(r.get("name") or "").strip()
                for r in (self._library_records or self._discover_libraries())
                if isinstance(r, dict) and str(r.get("name") or "").strip()
            }),
        }
        return None, defaults

    def _refresh_library_records(self) -> None:
        try:
            records = self._discover_libraries()
            if isinstance(records, list):
                self._library_records = records
        except Exception as error:
            self._log_debug(f"读取具体媒体库失败：{error}")

    def stop_service(self) -> None:
        pass
