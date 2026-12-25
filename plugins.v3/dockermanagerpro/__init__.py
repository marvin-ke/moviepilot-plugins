"""MoviePilot V3 plugin: DockerManagerPro (直连 docker.sock / 远程 TCP 自动升级容器与清理无用镜像)."""

from __future__ import annotations

import re
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.combining import OrTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from app.schemas.types import MessageType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase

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

from .docker_client import DockerSocketClient, format_bytes, parse_docker_hosts, split_image_ref

_RUN_LOCK = threading.Lock()
_PROTECTED_NAMES = {"moviepilot", "moviepilot-v2", "moviepilot-v3", "mp", "mp-v3"}
_TIME_TOKEN_RE = re.compile(r"^\d{1,2}:\d{2}$")


def _parse_name_set(raw: Any) -> set[str]:
    if isinstance(raw, (list, tuple, set)):
        items = [str(x).strip() for x in raw]
    else:
        items = [x.strip() for x in str(raw or "").replace("\n", ",").replace("，", ",").split(",")]
    return {x.casefold() for x in items if x}


def _parse_schedule_spec(raw: Any) -> Optional[Tuple[str, Any]]:
    text = str(raw or "").strip()
    if not text:
        return None
    if re.fullmatch(r"\d+", text):
        hours = int(text)
        return ("interval", hours) if hours > 0 else None
    normalized = text.replace("：", ":").replace("，", ",")
    parts = [p.strip() for p in normalized.split(",") if p.strip()]
    if parts and all(_TIME_TOKEN_RE.fullmatch(p) for p in parts):
        times: List[Tuple[int, int]] = []
        for p in parts:
            h_s, m_s = p.split(":", 1)
            h, m = int(h_s), int(m_s)
            if not (0 <= h <= 23 and 0 <= m <= 59):
                return None
            if (h, m) not in times:
                times.append((h, m))
        return ("times", times) if times else None
    cron_parts = text.split()
    if len(cron_parts) == 5 and all(re.fullmatch(r"[\d*,/-]+", p) for p in cron_parts):
        return ("cron", text)
    return None


def _normalize_proxies(raw_proxy: str) -> Optional[Dict[str, str]]:
    text = str(raw_proxy or "").strip()
    if not text:
        return None
    if "://" not in text:
        text = f"http://{text}"
    return {"http": text, "https": text}


class DockerManagerPro(_PluginBase):
    """直连 /var/run/docker.sock 与远程 Docker API 的容器自动升级与无用镜像清理插件。"""

    plugin_name = "Docker管理Pro"
    plugin_desc = "直连 docker.sock 与远程 Docker API 自动检测镜像更新、白名单安全升级容器（支持失败自动回滚）与清理无用镜像。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/DockerCopilotPro.png"
    plugin_version = "3.1.8"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "dockermanagerpro_"
    plugin_order = 16
    auth_level = 1

    def __init__(self) -> None:
        _PluginBase.__init__(self)
        self._lock = threading.RLock()
        self._enabled = False
        self._socket_path = "/var/run/docker.sock"
        self._schedule = "04:00"
        self._auto_update = False
        self._cleanup_after_update = True
        self._prune_unused_all = False
        self._include_containers: set[str] = set()
        self._exclude_containers: set[str] = set()
        self._notify_enabled = True
        self._notify_on_empty = False
        self._proxy = ""
        self._use_system_proxy = False
        self._tg_bot_token = ""
        self._tg_chat_id = ""
        self._tg_notify_only = False
        self._show_tg_token = False
        self._clients: List[Tuple[str, DockerSocketClient]] = [
            (lbl, DockerSocketClient(ep)) for lbl, ep in parse_docker_hosts(self._socket_path)
        ]
        self._client = self._clients[0][1]
        self._tg_stop_event: Optional[threading.Event] = None
        self._tg_thread: Optional[threading.Thread] = None

    def init_plugin(self, config: Optional[dict] = None) -> None:
        cfg = dict(config or {})
        with self._lock:
            self._enabled = bool(cfg.get("enabled", False))
            self._socket_path = str(cfg.get("socket_path") or "/var/run/docker.sock").strip()
            self._schedule = str(cfg.get("schedule") if cfg.get("schedule") is not None else "04:00").strip()
            self._auto_update = bool(cfg.get("auto_update", False))
            self._cleanup_after_update = bool(cfg.get("cleanup_after_update", True))
            self._prune_unused_all = bool(cfg.get("prune_unused_all", False))
            self._include_containers = _parse_name_set(cfg.get("include_containers"))
            self._exclude_containers = _parse_name_set(cfg.get("exclude_containers"))
            self._notify_enabled = bool(cfg.get("notify_enabled", True))
            self._notify_on_empty = bool(cfg.get("notify_on_empty", False))
            self._proxy = str(cfg.get("proxy") or "").strip()
            self._use_system_proxy = bool(cfg.get("use_system_proxy", False))
            self._tg_bot_token = str(cfg.get("tg_bot_token") or "").strip()
            self._tg_chat_id = str(cfg.get("tg_chat_id") or "").strip()
            self._tg_notify_only = bool(cfg.get("tg_notify_only", False))
            self._show_tg_token = bool(cfg.get("show_tg_token", False))
            self._clients = [
                (lbl, DockerSocketClient(ep)) for lbl, ep in parse_docker_hosts(self._socket_path)
            ]
            self._client = self._clients[0][1]

        cleaned = False
        for key in ("include_containers", "exclude_containers"):
            val = cfg.get(key)
            if isinstance(val, list):
                new_val = [str(x).strip() for x in val if str(x).strip()]
                if new_val != val:
                    cfg[key] = new_val
                    cleaned = True
        if cleaned:
            self.update_config(cfg)

        self._restart_tg_bot()

        if self._enabled and cfg.get("run_check_now"):
            cfg["run_check_now"] = False
            self.update_config(cfg)
            threading.Thread(target=self.run_scheduled_task, kwargs={"trigger_source": "保存立即检测"}, daemon=True).start()

        if self._enabled and cfg.get("run_prune_now"):
            cfg["run_prune_now"] = False
            self.update_config(cfg)
            threading.Thread(target=self.run_prune_images, kwargs={"trigger_source": "保存立即清理"}, daemon=True).start()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return [
            {
                "cmd": "/docker_check",
                "event": EventType.PluginAction,
                "desc": "Docker 检测更新与按需升级",
                "category": "Docker",
                "data": {"action": "docker_check"},
            },
            {
                "cmd": "/docker_prune",
                "event": EventType.PluginAction,
                "desc": "Docker 清理无用镜像",
                "category": "Docker",
                "data": {"action": "docker_prune"},
            },
        ]

    @eventmanager.register(EventType.PluginAction)
    def on_plugin_action(self, event: Event) -> None:
        if not event:
            return
        data = getattr(event, "event_data", None) or {}
        action = str(data.get("action") or "").strip()
        if action not in ("docker_check", "docker_prune"):
            return
        if not self._enabled:
            if data.get("reply_via_tg"):
                self._send_notify("⚠️ Docker管理未启用", "插件当前处于停用状态，请先在 MoviePilot 插件设置中启用。")
            return
        if _RUN_LOCK.locked():
            if data.get("reply_via_tg"):
                self._send_notify("⏳ Docker 任务运行中", "上一轮 Docker 任务仍在执行中，请稍后再试。")
            return
        if action == "docker_check":
            threading.Thread(target=self.run_scheduled_task, kwargs={"trigger_source": "TG 命令"}, daemon=True).start()
        elif action == "docker_prune":
            threading.Thread(target=self.run_prune_images, kwargs={"trigger_source": "TG 命令"}, daemon=True).start()

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/status",
                "endpoint": self.api_status,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "获取 Docker 容器、镜像统计与历史记录",
            },
            {
                "path": "/check_updates",
                "endpoint": self.api_check_updates,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "立即检测容器镜像更新",
            },
            {
                "path": "/update_container",
                "endpoint": self.api_update_container,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "手动升级指定容器",
            },
            {
                "path": "/prune_images",
                "endpoint": self.api_prune_images,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "清理无用/悬空镜像",
            },
        ]

    def _build_trigger(self) -> Optional[Any]:
        spec = _parse_schedule_spec(self._schedule)
        if not spec:
            return None
        kind, val = spec
        if kind == "interval":
            return IntervalTrigger(hours=max(1, int(val)))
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
                logger.warning(f"[DockerManager] Cron 表达式无效（{val}）：{err}")
                return None
        return None

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        trigger = self._build_trigger()
        if trigger is None:
            return []
        return [
            {
                "id": "DockerManagerAutoTask",
                "name": "Docker 自动检测升级与镜像清理",
                "trigger": trigger,
                "func": self.run_scheduled_task,
                "kwargs": {"trigger_source": "定时任务"},
            }
        ]

    @staticmethod
    def _is_local_socket(client: DockerSocketClient) -> bool:
        sp = str(getattr(client, "socket_path", "") or "").strip().lower()
        return not (sp.startswith("tcp://") or sp.startswith("http://") or sp.startswith("https://"))

    def _is_container_allowed(self, cname: str, host_label: str = "", protect_self: bool = True) -> bool:
        low = cname.strip().casefold()
        hlow = host_label.strip().casefold()
        scoped = f"{hlow}/{low}" if hlow else ""
        if (protect_self and low in _PROTECTED_NAMES) or low in self._exclude_containers or (scoped and scoped in self._exclude_containers):
            return False
        if self._include_containers:
            return low in self._include_containers or (bool(scoped) and scoped in self._include_containers)
        return True

    def _snapshot(self) -> Dict[str, Any]:
        multi = len(self._clients) > 1
        containers: List[Dict[str, Any]] = []
        total_images = 0
        total_bytes = 0
        dangling_count = 0
        dangling_bytes = 0
        errors: List[str] = []
        ok_count = 0

        for host_label, client in self._clients:
            ok, msg = client.ping()
            if not ok:
                errors.append(f"[{host_label}] {msg}")
                continue
            ok_count += 1
            raw_containers = client.list_containers(all_containers=True)
            for c in raw_containers:
                names = [str(n).lstrip("/") for n in (c.get("Names") or []) if n]
                cname = names[0] if names else str(c.get("Id") or "")[:12]
                if "_bak_" in cname:
                    continue
                image = str(c.get("Image") or "")
                containers.append({
                    "id": str(c.get("Id") or "")[:12],
                    "host": host_label,
                    "name": cname,
                    "display_name": f"[{host_label}] {cname}" if multi else cname,
                    "image": image,
                    "state": str(c.get("State") or ""),
                    "status": str(c.get("Status") or ""),
                    "protected": cname.casefold() in _PROTECTED_NAMES,
                })
            images = client.list_images(dangling_only=False)
            dangling = client.list_images(dangling_only=True)
            total_images += len(images)
            total_bytes += sum(int(img.get("Size") or 0) for img in images)
            dangling_count += len(dangling)
            dangling_bytes += sum(int(img.get("Size") or 0) for img in dangling)

        if ok_count == 0:
            return {"docker_ok": False, "error": "；".join(errors) or "未连接任何 Docker 节点", "containers": [], "image_stats": {}}

        containers.sort(key=lambda x: (x["host"].casefold(), x["name"].casefold()))
        return {
            "docker_ok": True,
            "error": "；".join(errors),
            "containers": containers,
            "image_stats": {
                "total_count": total_images,
                "total_size": format_bytes(total_bytes),
                "dangling_count": dangling_count,
                "dangling_size": format_bytes(dangling_bytes),
            },
        }

    def api_status(self) -> Dict[str, Any]:
        snap = self._snapshot()
        return {
            "success": True,
            "running": _RUN_LOCK.locked(),
            **snap,
            "updates": self.get_data("last_updates") or {},
            "history": (self.get_data("history") or [])[:20],
        }

    def api_check_updates(self) -> Dict[str, Any]:
        if not self._enabled:
            return {"success": False, "message": "插件未启用"}
        if _RUN_LOCK.locked():
            return {"success": False, "message": "已有任务正在运行中"}
        threading.Thread(target=self.run_scheduled_task, kwargs={"trigger_source": "手动检测"}, daemon=True).start()
        return {"success": True, "message": "已启动后台镜像更新检测任务"}

    def api_prune_images(self) -> Dict[str, Any]:
        if not self._enabled:
            return {"success": False, "message": "插件未启用"}
        if _RUN_LOCK.locked():
            return {"success": False, "message": "已有任务正在运行中"}
        threading.Thread(target=self.run_prune_images, kwargs={"trigger_source": "手动清理"}, daemon=True).start()
        return {"success": True, "message": "已启动后台无用镜像清理任务"}

    def api_update_container(self, name: str = "", host: str = "") -> Dict[str, Any]:
        cname = str(name or "").strip()
        target_host = str(host or "").strip()
        if not cname:
            return {"success": False, "message": "缺少容器名称参数"}
        if cname.casefold() in _PROTECTED_NAMES:
            return {"success": False, "message": f"受保护容器（{cname}）禁止自动自我更新"}
        if _RUN_LOCK.locked():
            return {"success": False, "message": "已有任务正在运行中"}

        def _worker() -> None:
            if not _RUN_LOCK.acquire(blocking=False):
                return
            try:
                chosen_label = ""
                chosen_client: Optional[DockerSocketClient] = None
                info: Dict[str, Any] = {}
                for hlabel, client in self._clients:
                    if target_host and hlabel != target_host:
                        continue
                    try:
                        ok, _ = client.ping()
                        if not ok:
                            continue
                        info = client.inspect_container(cname)
                        chosen_label = hlabel
                        chosen_client = client
                        break
                    except Exception:
                        continue
                if not chosen_client:
                    msg = f"未在已配置节点中找到容器 {cname}"
                    logger.warning(f"[DockerManager] ❌ {msg}")
                    self._record_history("手动升级", msg, "failed")
                    return

                prefix = f"[{chosen_label}] " if len(self._clients) > 1 else ""
                image = str((info.get("Config") or {}).get("Image") or "")
                logger.info(f"[DockerManager] ⬇️ {prefix}开始手动升级：{cname}（{image}）")
                ok_pull, pull_msg = chosen_client.pull_image(image)
                if not ok_pull:
                    logger.warning(f"[DockerManager] ❌ {prefix}{cname} 拉取失败：{pull_msg}")
                    self._record_history("手动升级", f"{prefix}{cname}: {pull_msg}", "failed")
                    return
                logger.info(f"[DockerManager] 🔄 {prefix}正在重建容器：{cname}（{image}）")
                ok_rec, rec_msg = chosen_client.recreate_container(cname, image)
                if ok_rec:
                    logger.info(f"[DockerManager] ✅ {prefix}手动升级成功：{cname}（{image}）")
                else:
                    logger.warning(f"[DockerManager] ❌ {prefix}手动升级失败：{cname}（{rec_msg}）")
                if ok_rec and self._cleanup_after_update:
                    prune_res = chosen_client.prune_images(dangling_only=True)
                    if prune_res.get("deleted", 0) > 0:
                        logger.info(f"[DockerManager] 🧹 {prefix}已清理悬空镜像 {prune_res['deleted']} 个，释放 {prune_res['space_reclaimed_text']}")
                self._record_history("手动升级", f"{prefix}{rec_msg}", "success" if ok_rec else "failed")
                if self._notify_enabled:
                    self._send_notify("🐳 Docker 容器升级结果", f"• 节点：{chosen_label}\n• 容器：{cname}\n• 镜像：{image}\n• 结果：{rec_msg}")
            except Exception as err:
                logger.warning(f"[DockerManager] 手动升级 {cname} 异常：{err}")
                self._record_history("手动升级", f"{cname}: {err}", "failed")
            finally:
                _RUN_LOCK.release()

        threading.Thread(target=_worker, daemon=True).start()
        return {"success": True, "message": f"已启动后台升级容器 {cname}"}

    def run_prune_images(self, trigger_source: str = "手动清理") -> Dict[str, Any]:
        if not self._enabled:
            return {"success": False, "message": "插件未启用"}
        if not _RUN_LOCK.acquire(blocking=False):
            return {"success": False, "message": "已有任务正在运行中"}
        try:
            total_deleted = 0
            total_bytes = 0
            ok_hosts = 0
            errors: List[str] = []
            for hlabel, client in self._clients:
                ok, msg = client.ping()
                if not ok:
                    errors.append(f"[{hlabel}] {msg}")
                    continue
                ok_hosts += 1
                res = client.prune_images(dangling_only=not self._prune_unused_all)
                total_deleted += int(res.get("deleted") or 0)
                total_bytes += int(res.get("space_reclaimed") or 0)
                if len(self._clients) > 1:
                    logger.info(f"[DockerManager] 🧹 [{hlabel}] 删除 {res['deleted']} 个镜像层，释放 {res['space_reclaimed_text']}")

            if ok_hosts == 0:
                err_msg = "；".join(errors) or "未连接任何 Docker 节点"
                self._record_history(trigger_source, err_msg, "failed")
                return {"success": False, "message": err_msg}

            mode_str = "全部未使用镜像" if self._prune_unused_all else "悬空旧镜像"
            reclaimed_text = format_bytes(total_bytes)
            summary = f"清理{mode_str}：删除 {total_deleted} 个镜像层，释放 {reclaimed_text}"
            logger.info(f"[DockerManager] {summary}")
            self._record_history(trigger_source, summary, "success")
            if self._notify_enabled and (total_deleted > 0 or total_bytes > 0 or self._notify_on_empty):
                self._send_notify("🧹 Docker 镜像清理完成", f"• 类型：{mode_str}\n• 节点数：{ok_hosts}\n• 删除：{total_deleted} 个\n• 释放空间：{reclaimed_text}")
            return {"success": True, "deleted": total_deleted, "space_reclaimed": total_bytes, "space_reclaimed_text": reclaimed_text}
        except Exception as err:
            logger.warning(f"[DockerManager] 清理镜像失败：{err}")
            self._record_history(trigger_source, f"清理失败: {err}", "failed")
            return {"success": False, "message": str(err)}
        finally:
            _RUN_LOCK.release()

    def run_scheduled_task(self, trigger_source: str = "定时任务") -> Dict[str, Any]:
        if not self._enabled:
            return {"success": False, "message": "插件未启用"}
        if not _RUN_LOCK.acquire(blocking=False):
            logger.info(f"[DockerManager] 上一轮任务仍在运行，跳过本次（{trigger_source}）")
            return {"success": False, "message": "已有任务正在运行中"}
        try:
            multi = len(self._clients) > 1
            updates_map: Dict[str, Dict[str, Any]] = {}
            updatable_all: List[Dict[str, str]] = []
            updated_list: List[str] = []
            failed_list: List[str] = []
            checked = 0
            total_deleted = 0
            total_reclaimed = 0
            ok_hosts = 0

            for hlabel, client in self._clients:
                prefix = f"[{hlabel}] " if multi else ""
                try:
                    ok, msg = client.ping()
                    if not ok:
                        logger.warning(f"[DockerManagerPro] ❌ {prefix}{msg}")
                        failed_list.append(f"{prefix}连接失败（{msg}）")
                        continue
                    ok_hosts += 1
                    containers = client.list_containers(all_containers=True)
                    containers.sort(key=lambda item: (str((item.get("Names") or [""])[0]).lstrip("/")).casefold())
                    logger.info(
                        f"[DockerManagerPro] ▶️ {prefix}开始{trigger_source}（共 {len(containers)} 个容器，自动升级={'开启' if self._auto_update else '关闭'}）"
                    )
                    host_updatable: List[Dict[str, str]] = []
                    for c in containers:
                        names = [str(n).lstrip("/") for n in (c.get("Names") or []) if n]
                        cname = names[0] if names else ""
                        image = str(c.get("Image") or "").strip()
                        if not cname or "_bak_" in cname or not image or not self._is_container_allowed(cname, hlabel, protect_self=self._is_local_socket(client)):
                            continue
                        if image.startswith("sha256:"):
                            continue
                        checked += 1
                        repo, tag = split_image_ref(image)
                        ref = f"{repo}:{tag}"
                        local_digests = client.get_local_digests(ref)
                        remote_digest = client.get_remote_digest(ref)
                        has_update = bool(remote_digest and local_digests and remote_digest not in local_digests)
                        if has_update:
                            logger.info(f"[DockerManagerPro] 🆕 {prefix}发现更新：{cname}（{ref}）")
                        elif not remote_digest:
                            logger.warning(f"[DockerManagerPro] ⚠️ {prefix}未获取到远端版本（超时或无权限）：{cname}（{ref}）")
                        else:
                            logger.info(f"[DockerManagerPro] ✓ {prefix}已是最新：{cname}（{ref}）")
                        upd_key = f"{hlabel}/{cname}" if multi else cname
                        updates_map[upd_key] = {
                            "image": ref,
                            "has_update": has_update,
                            "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        if has_update:
                            item = {"host": hlabel, "name": cname, "image": ref}
                            host_updatable.append(item)
                            updatable_all.append(item)

                    if self._auto_update and host_updatable:
                        for item in host_updatable:
                            cname, ref = item["name"], item["image"]
                            logger.info(f"[DockerManagerPro] ⬇️ {prefix}正在拉取镜像：{cname} -> {ref}")
                            ok_pull, pull_msg = client.pull_image(ref)
                            if not ok_pull:
                                logger.warning(f"[DockerManagerPro] ❌ {prefix}拉取失败：{cname}（{pull_msg}）")
                                failed_list.append(f"{prefix}{cname}（{pull_msg}）")
                                continue
                            logger.info(f"[DockerManagerPro] 🔄 {prefix}正在重建容器：{cname}（{ref}）")
                            ok_rec, rec_msg = client.recreate_container(cname, ref)
                            if ok_rec:
                                logger.info(f"[DockerManagerPro] ✅ {prefix}升级成功：{cname}（{ref}）")
                                updated_list.append(f"{prefix}{cname}（{ref}）")
                                upd_key = f"{hlabel}/{cname}" if multi else cname
                                if upd_key in updates_map:
                                    updates_map[upd_key]["has_update"] = False
                            else:
                                logger.warning(f"[DockerManagerPro] ❌ {prefix}重建失败：{cname}（{rec_msg}）")
                                failed_list.append(f"{prefix}{cname}（{rec_msg}）")

                    if self._cleanup_after_update:
                        prune_res = client.prune_images(dangling_only=not self._prune_unused_all)
                        d_cnt = int(prune_res.get("deleted") or 0)
                        r_bytes = int(prune_res.get("space_reclaimed") or 0)
                        total_deleted += d_cnt
                        total_reclaimed += r_bytes
                        if d_cnt > 0 or r_bytes > 0:
                            logger.info(
                                f"[DockerManagerPro] 🧹 {prefix}镜像清理完成：删除 {d_cnt} 个，释放 {prune_res.get('space_reclaimed_text', '0 B')}"
                            )
                except Exception as host_err:
                    logger.warning(f"[DockerManagerPro] ❌ {prefix}节点检测异常：{host_err}")
                    failed_list.append(f"{prefix}异常（{host_err}）")

            self.save_data("last_updates", updates_map)
            if ok_hosts == 0:
                err_summary = "；".join(failed_list) or "未连接任何 Docker 节点"
                self._record_history(trigger_source, err_summary, "failed")
                return {"success": False, "message": err_summary}

            prune_text = format_bytes(total_reclaimed)
            parts = [f"检查 {checked} 个容器", f"发现更新 {len(updatable_all)} 个"]
            if multi:
                parts.insert(0, f"节点 {ok_hosts}/{len(self._clients)}")
            if updated_list:
                parts.append(f"已升级 {len(updated_list)} 个")
            if failed_list:
                parts.append(f"失败 {len(failed_list)} 个")
            if total_reclaimed > 0:
                parts.append(f"释放 {prune_text}")
            summary = " · ".join(parts)
            logger.info(f"[DockerManager] {trigger_source}完成：{summary}")
            self._record_history(trigger_source, summary, "failed" if (failed_list and not updated_list) else "success")

            should_notify = bool(
                updatable_all or updated_list or failed_list or total_reclaimed > 0 or self._notify_on_empty
            )
            if self._notify_enabled and should_notify:
                lines = [f"📊 {summary}"]
                if updated_list:
                    lines.append("✅ 已自动升级：\n" + "\n".join(f"  • {x}" for x in updated_list))
                elif updatable_all:
                    lines.append("🆕 发现新版本：\n" + "\n".join(
                        f"  • {('[' + u['host'] + '] ') if multi else ''}{u['name']}（{u['image']}）" for u in updatable_all
                    ))
                if failed_list:
                    lines.append("❌ 升级失败：\n" + "\n".join(f"  • {x}" for x in failed_list))
                if total_deleted > 0:
                    lines.append(f"🧹 清理镜像：{total_deleted} 个，释放 {prune_text}")
                self._send_notify("🐳 Docker 容器检查与更新", "\n".join(lines))

            return {
                "success": True,
                "checked": checked,
                "updatable": updatable_all,
                "updated": updated_list,
                "failed": failed_list,
                "prune": {"deleted": total_deleted, "space_reclaimed": total_reclaimed, "space_reclaimed_text": prune_text},
            }
        except Exception as err:
            logger.warning(f"[DockerManager] 任务执行异常：{err}")
            self._record_history(trigger_source, f"异常: {err}", "failed")
            return {"success": False, "message": str(err)}
        finally:
            _RUN_LOCK.release()

    def _record_history(self, trigger: str, summary: str, status: str) -> None:
        history = self.get_data("history") or []
        if not isinstance(history, list):
            history = []
        history.insert(0, {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trigger": trigger,
            "summary": summary,
            "status": status,
        })
        self.save_data("history", history[:25])

    def _resolve_proxies(self) -> Optional[Dict[str, str]]:
        if self._use_system_proxy:
            try:
                from app.runtime.settings import get_runtime_setting
                sys_proxy = _normalize_proxies(get_runtime_setting("PROXY_HOST"))
                if sys_proxy:
                    return sys_proxy
            except Exception:
                pass
        return _normalize_proxies(self._proxy)

    def _resolve_tg_credentials(self) -> Tuple[str, str]:
        tg_tok = str(self._tg_bot_token or "").strip()
        tg_cid = str(self._tg_chat_id or "").strip()
        if not tg_tok or not tg_cid:
            try:
                sht_cfg = self.get_config("SehuatangSign") or {}
                if isinstance(sht_cfg, dict):
                    tg_tok = tg_tok or str(sht_cfg.get("tg_bot_token") or "").strip()
                    tg_cid = tg_cid or str(sht_cfg.get("tg_chat_id") or "").strip()
            except Exception:
                pass
        return tg_tok, tg_cid

    def _send_notify(self, title: str, text: str) -> None:
        tg_tok, tg_cid = self._resolve_tg_credentials()
        if tg_tok and tg_cid:
            try:
                import requests
                resp = requests.post(
                    f"https://api.telegram.org/bot{tg_tok}/sendMessage",
                    json={"chat_id": tg_cid, "text": f"{title}\n{text}"[:4000]},
                    proxies=self._resolve_proxies(),
                    timeout=20,
                )
                if resp.status_code == 200 and resp.json().get("ok"):
                    logger.info("[DockerManager] 📨 TG 通知已发送")
                    return
                logger.warning(f"[DockerManager] TG 通知返回异常（{resp.status_code}），回退 MP 通知")
            except Exception as err:
                logger.warning(f"[DockerManager] TG 通知失败（{err}），回退 MP 通知")
        try:
            self.post_message(mtype=MessageType.Manual, title=title, text=text)
            logger.info("[DockerManager] 📨 MP 系统通知已发送")
        except Exception as err:
            logger.warning(f"[DockerManager] MP 通知失败：{err}")

    def _container_options(self) -> List[Dict[str, str]]:
        """读取所有已配置 Docker 节点的容器名称列表供下拉勾选（失败时静默跳过）。"""
        multi = len(self._clients) > 1
        opts: List[Dict[str, str]] = []
        seen: set[str] = set()
        for hlabel, client in self._clients:
            try:
                ok, _ = client.ping()
                if not ok:
                    continue
                for c in client.list_containers(all_containers=True):
                    names = [str(n).lstrip("/") for n in (c.get("Names") or []) if n]
                    cname = names[0] if names else ""
                    if not cname or "_bak_" in cname:
                        continue
                    val = f"{hlabel}/{cname}" if multi else cname
                    if val in seen:
                        continue
                    seen.add(val)
                    title = f"[{hlabel}] {cname}" if multi else cname
                    opts.append({"title": title, "value": val})
            except Exception:
                continue
        opts.sort(key=lambda x: x["title"].casefold())
        return opts

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        container_items = self._container_options()
        defaults = {
            "enabled": False,
            "socket_path": "/var/run/docker.sock",
            "schedule": "04:00",
            "auto_update": False,
            "cleanup_after_update": True,
            "prune_unused_all": False,
            "include_containers": [],
            "exclude_containers": ["qbittorrent", "redis", "moviepilot"],
            "notify_enabled": True,
            "notify_on_empty": False,
            "proxy": "",
            "use_system_proxy": False,
            "tg_bot_token": "",
            "tg_chat_id": "",
            "tg_notify_only": False,
            "show_tg_token": False,
            "run_check_now": False,
            "run_prune_now": False,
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
                            "density": "compact",
                            "class": "mb-3",
                            "text": "前提：本机请在飞牛 Docker 挂载 /var/run/docker.sock:/var/run/docker.sock；远程飞牛可填 副机=tcp://IP:2375（逗号分隔多台）。插件会自动保护本机 moviepilot 自身不触发自我更新，远程 tcp:// 节点可正常升级。",
                        },
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "enabled", "label": "启用插件", "color": "primary"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "auto_update", "label": "检测到更新自动升级", "color": "primary"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "cleanup_after_update", "label": "任务后自动清理旧镜像", "color": "primary"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VTextField", "props": {"model": "socket_path", "label": "Docker 连接地址（支持多台，逗号分隔）", "placeholder": "/var/run/docker.sock, 副机=tcp://192.168.1.20:2375", "variant": "outlined"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VTextField", "props": {"model": "schedule", "label": "定时计划（小时 / 时间 / Cron）", "placeholder": "例如：04:00 或 24 或 0 4 * * 0", "variant": "outlined"}}]},
                        ],
                    },
                    {
                        "component": "style",
                        "props": {"type": "text/css"},
                        "text": (
                            ".dm-compact-select .v-field__input{"
                            "flex-wrap:nowrap!important;"
                            "overflow-x:auto!important;"
                            "overflow-y:hidden!important;"
                            "max-height:44px!important;"
                            "scrollbar-width:none;"
                            "}"
                            ".dm-compact-select .v-combobox__selection,"
                            ".dm-compact-select .v-select__selection{"
                            "white-space:nowrap!important;"
                            "flex-shrink:0!important;"
                            "}"
                        ),
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VCombobox", "props": {"model": "include_containers", "class": "dm-compact-select", "label": f"容器白名单（已选 {len(self._include_containers)} 个，留空=全部）", "items": container_items, "itemTitle": "title", "itemValue": "value", "returnObject": False, "multiple": True, "clearable": True, "placeholder": "留空则检查全部容器", "variant": "outlined"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VCombobox", "props": {"model": "exclude_containers", "class": "dm-compact-select", "label": f"容器黑名单（已选 {len(self._exclude_containers)} 个，跳过不升级）", "items": container_items, "itemTitle": "title", "itemValue": "value", "returnObject": False, "multiple": True, "clearable": True, "placeholder": "例如：qbittorrent, redis, moviepilot", "variant": "outlined"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "prune_unused_all", "label": "清理全部未使用镜像（默认仅悬空）", "color": "warning"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "run_check_now", "label": "保存后立即检测/升级一次", "color": "success"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "run_prune_now", "label": "保存后立即清理镜像一次", "color": "error"}}]},
                        ],
                    },
                    {
                        "component": "VDivider",
                        "props": {"class": "my-3"},
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "notify_enabled", "label": "启用通知", "color": "primary"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "notify_on_empty", "label": "无更新/无清理也通知", "color": "primary"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "use_system_proxy", "label": "使用系统代理", "color": "primary"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "proxy", "label": "自定义代理（可选）", "placeholder": "http://10.0.0.100:7890", "variant": "outlined"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "tg_bot_token", "label": "TG 机器人 Token（可选）", "type": "text" if self._show_tg_token else "password", "variant": "outlined"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "tg_chat_id", "label": "TG Chat ID（可选）", "variant": "outlined"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VSwitch", "props": {"model": "tg_notify_only", "label": "TG 仅发通知（不轮询命令，多机共用同一 Bot 时副机开启）"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VSwitch", "props": {"model": "show_tg_token", "label": "显示 TG Token 明文（保存后重新打开可见）"}}]},
                        ],
                    },
                ],
            }
        ]
        return form, defaults

    def get_page(self) -> List[dict]:
        snap = self._snapshot()
        updates = self.get_data("last_updates") or {}
        history = (self.get_data("history") or [])[:15]
        img_stats = snap.get("image_stats") or {}

        if not snap.get("docker_ok"):
            return [
                {
                    "component": "VAlert",
                    "props": {
                        "type": "error",
                        "variant": "tonal",
                        "text": f"Docker 未连接：{snap.get('error', '未知错误')}",
                    },
                }
            ]

        rows = []
        for c in snap.get("containers") or []:
            upd = updates.get(f"{c.get('host', '')}/{c['name']}") or updates.get(c["name"]) or {}
            badge_text = "受保护" if c["protected"] else ("有新版本" if upd.get("has_update") else "正常")
            badge_color = "warning" if c["protected"] else ("info" if upd.get("has_update") else ("success" if c["state"] == "running" else "default"))
            rows.append({
                "component": "tr",
                "content": [
                    {"component": "td", "text": c.get("display_name") or c["name"]},
                    {"component": "td", "text": c["image"]},
                    {"component": "td", "text": c["status"]},
                    {
                        "component": "td",
                        "content": [{"component": "VChip", "props": {"size": "x-small", "color": badge_color, "variant": "tonal"}, "text": badge_text}],
                    },
                ],
            })

        hist_rows = []
        for h in history:
            hist_rows.append({
                "component": "tr",
                "content": [
                    {"component": "td", "text": h.get("time", "")},
                    {"component": "td", "text": h.get("trigger", "")},
                    {"component": "td", "text": h.get("summary", "")},
                ],
            })

        return [
            {
                "component": "VRow",
                "props": {"class": "mb-2"},
                "content": [
                    {
                        "component": "VCol",
                        "props": {"cols": 6, "md": 3},
                        "content": [{"component": "VCard", "props": {"variant": "outlined", "class": "pa-3"}, "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "容器总数"},
                            {"component": "div", "props": {"class": "text-h6"}, "text": str(len(snap.get("containers") or []))},
                        ]}],
                    },
                    {
                        "component": "VCol",
                        "props": {"cols": 6, "md": 3},
                        "content": [{"component": "VCard", "props": {"variant": "outlined", "class": "pa-3"}, "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "镜像总数 / 占用"},
                            {"component": "div", "props": {"class": "text-h6"}, "text": f"{img_stats.get('total_count', 0)} / {img_stats.get('total_size', '0 B')}"},
                        ]}],
                    },
                    {
                        "component": "VCol",
                        "props": {"cols": 6, "md": 3},
                        "content": [{"component": "VCard", "props": {"variant": "outlined", "class": "pa-3"}, "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "悬空旧镜像"},
                            {"component": "div", "props": {"class": "text-h6"}, "text": f"{img_stats.get('dangling_count', 0)} / {img_stats.get('dangling_size', '0 B')}"},
                        ]}],
                    },
                    {
                        "component": "VCol",
                        "props": {"cols": 6, "md": 3},
                        "content": [{"component": "VCard", "props": {"variant": "outlined", "class": "pa-3"}, "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "发现更新"},
                            {"component": "div", "props": {"class": "text-h6"}, "text": str(sum(1 for v in updates.values() if isinstance(v, dict) and v.get("has_update")))},
                        ]}],
                    },
                ],
            },
            {
                "component": "VCard",
                "props": {"variant": "outlined", "class": "mb-3"},
                "content": [
                    {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "容器列表"},
                    {
                        "component": "VTable",
                        "props": {"density": "compact"},
                        "content": [
                            {
                                "component": "thead",
                                "content": [{"component": "tr", "content": [
                                    {"component": "th", "text": "名称"},
                                    {"component": "th", "text": "镜像"},
                                    {"component": "th", "text": "状态"},
                                    {"component": "th", "text": "更新"},
                                ]}],
                            },
                            {"component": "tbody", "content": rows},
                        ],
                    },
                ],
            },
            {
                "component": "VCard",
                "props": {"variant": "outlined"},
                "content": [
                    {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "最近运行记录"},
                    {
                        "component": "VTable",
                        "props": {"density": "compact"},
                        "content": [
                            {
                                "component": "thead",
                                "content": [{"component": "tr", "content": [
                                    {"component": "th", "text": "时间"},
                                    {"component": "th", "text": "触发方式"},
                                    {"component": "th", "text": "结果"},
                                ]}],
                            },
                            {"component": "tbody", "content": hist_rows or [{"component": "tr", "content": [{"component": "td", "props": {"colspan": 3}, "text": "暂无运行记录"}]}]},
                        ],
                    },
                ],
            },
        ]

    def _stop_tg_bot(self) -> None:
        ev = getattr(self, "_tg_stop_event", None)
        if ev is not None:
            ev.set()
        self._tg_stop_event = None
        self._tg_thread = None

    def _restart_tg_bot(self) -> None:
        self._stop_tg_bot()
        if not self._enabled or self._tg_notify_only:
            return
        tok = str(self._tg_bot_token or "").strip()
        if not tok:
            return
        # Avoid 409 Conflict when sharing the exact same TG Bot token with SehuatangSign
        try:
            sht_cfg = self.get_config("SehuatangSign") or {}
            if isinstance(sht_cfg, dict) and sht_cfg.get("enabled") and str(sht_cfg.get("tg_bot_token") or "").strip() == tok:
                return
        except Exception:
            pass
        ev = threading.Event()
        self._tg_stop_event = ev
        t = threading.Thread(
            target=self._tg_cmd_loop,
            args=(ev, tok, str(self._tg_chat_id or "").strip()),
            daemon=True,
            name="DockerManagerPro-TGBot",
        )
        self._tg_thread = t
        t.start()

    def _tg_api(self, token: str, method: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 30) -> Dict[str, Any]:
        import requests
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/{method}",
            json=payload or {},
            proxies=self._resolve_proxies(),
            timeout=timeout,
        )
        return resp.json() if resp.content else {}

    def _tg_cmd_loop(self, stop_ev: threading.Event, token: str, allowed_chat: str) -> None:
        commands = [
            {"command": "docker_check", "description": "Docker 检测更新与按需升级"},
            {"command": "docker_prune", "description": "Docker 清理无用镜像"},
            {"command": "docker_help", "description": "查看 Docker 管理菜单"},
        ]
        try:
            self._tg_api(token, "deleteWebhook", {"drop_pending_updates": False}, timeout=10)
        except Exception:
            pass
        try:
            self._tg_api(token, "setMyCommands", {"commands": commands}, timeout=15)
            logger.info("[DockerManager] 🤖 独立 TG 机器人命令菜单已启动（/docker_check, /docker_prune, /docker_help）")
        except Exception as err:
            logger.warning(f"[DockerManager] TG 机器人注册菜单失败：{err}")

        offset = 0
        backoff = 3
        while not stop_ev.is_set() and self._enabled:
            try:
                data = self._tg_api(
                    token,
                    "getUpdates",
                    {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query"]},
                    timeout=35,
                )
                if not isinstance(data, dict) or not data.get("ok"):
                    time.sleep(backoff)
                    continue
                backoff = 3
                for upd in data.get("result") or []:
                    offset = max(offset, int(upd.get("update_id", 0)) + 1)
                    cb = upd.get("callback_query")
                    if isinstance(cb, dict):
                        cid = str(((cb.get("message") or {}).get("chat") or {}).get("id") or "")
                        cmd = str(cb.get("data") or "").strip().split()[0].split("@")[0]
                        try:
                            self._tg_api(token, "answerCallbackQuery", {"callback_query_id": cb.get("id")}, timeout=10)
                        except Exception:
                            pass
                    else:
                        msg = upd.get("message") or {}
                        cid = str((msg.get("chat") or {}).get("id") or "")
                        text = str(msg.get("text") or "").strip()
                        if not text.startswith("/"):
                            continue
                        cmd = text.split()[0].split("@")[0]

                    if allowed_chat and cid != allowed_chat:
                        continue
                    if cmd in ("/docker_check", "/check"):
                        if _RUN_LOCK.locked():
                            self._tg_api(token, "sendMessage", {"chat_id": cid, "text": "⏳ 上一轮 Docker 任务仍在运行中，请稍后再试。"}, timeout=15)
                        else:
                            self._tg_api(token, "sendMessage", {"chat_id": cid, "text": "🐳 已收到指令，正在检测容器更新…"}, timeout=15)
                            threading.Thread(target=self.run_scheduled_task, kwargs={"trigger_source": "TG 命令"}, daemon=True).start()
                    elif cmd in ("/docker_prune", "/prune"):
                        if _RUN_LOCK.locked():
                            self._tg_api(token, "sendMessage", {"chat_id": cid, "text": "⏳ 上一轮 Docker 任务仍在运行中，请稍后再试。"}, timeout=15)
                        else:
                            self._tg_api(token, "sendMessage", {"chat_id": cid, "text": "🧹 已收到指令，正在清理无用镜像…"}, timeout=15)
                            threading.Thread(target=self.run_prune_images, kwargs={"trigger_source": "TG 命令"}, daemon=True).start()
                    elif cmd in ("/docker_help", "/start", "/help"):
                        kb = {
                            "inline_keyboard": [
                                [
                                    {"text": "🐳 检测并升级", "callback_data": "/docker_check"},
                                    {"text": "🧹 清理镜像", "callback_data": "/docker_prune"},
                                ]
                            ]
                        }
                        self._tg_api(
                            token,
                            "sendMessage",
                            {
                                "chat_id": cid,
                                "text": "🐳 Docker 管理机器人菜单\n────────────────\n/docker_check  检测更新与按需升级\n/docker_prune  清理无用/悬空镜像\n/docker_help   显示本菜单",
                                "reply_markup": kb,
                            },
                            timeout=15,
                        )
            except Exception as err:
                if stop_ev.is_set():
                    break
                logger.debug(f"[DockerManager] TG 轮询异常：{err}")
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)

    def stop_service(self) -> None:
        self._stop_tg_bot()
