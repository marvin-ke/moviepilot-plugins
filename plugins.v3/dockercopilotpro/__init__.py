import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import jwt
import pytz
import requests
from apscheduler.triggers.cron import CronTrigger
from fastapi import Body

from app.core.config import settings
from app.core.event import eventmanager, Event
from app.log import logger
from app.plugins import _PluginBase
from app.schemas.types import EventType, NotificationType


class DockerCopilotPro(_PluginBase):
    plugin_name = "DC容器助手"
    plugin_desc = "配合 DockerCopilot（原版及 l429609201 二开版），提供更新通知、自动更新、旧镜像清理与定时备份。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/DockerCopilotPro.png"
    plugin_version = "3.0.6"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "dockercopilotpro_"
    plugin_order = 17
    auth_level = 1

    def __init__(self):
        super().__init__()
        self._enabled = False
        self._config: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._token_cache: Tuple[str, float] = ("", 0.0)
        self._defer_timer: Optional[threading.Timer] = None

    def init_plugin(self, config: dict = None):
        self.stop_service()
        self._config = dict(config or {})
        self._enabled = bool(self._config.get("enabled", False))
        self._token_cache = ("", 0.0)

        if bool(self._config.get("run_once", False)):
            self._config["run_once"] = False
            self.update_config(self._config)
            threading.Thread(
                target=self.run_check_updates,
                kwargs={"trigger": "manual"},
                name="DockerCopilotPro-Manual",
                daemon=True,
            ).start()

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return [
            {
                "cmd": "/dc_check",
                "event": EventType.PluginAction,
                "desc": "DC检测容器更新",
                "category": "Docker",
                "data": {"action": "dc_check"},
            },
            {
                "cmd": "/dc_update",
                "event": EventType.PluginAction,
                "desc": "DC立即更新可更新容器",
                "category": "Docker",
                "data": {"action": "dc_update"},
            },
        ]

    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/update_container",
                "endpoint": self.api_update_container,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "手动立即更新指定容器",
            },
            {
                "path": "/backup_now",
                "endpoint": self.api_backup_now,
                "methods": ["GET", "POST"],
                "auth": "bear",
                "summary": "手动立即备份容器配置",
            },
        ]

    def api_update_container(
        self,
        container_id: str = "",
        container_name: str = "",
        payload: Optional[Dict[str, Any]] = Body(default=None),
    ) -> Dict[str, Any]:
        body_dict = payload if isinstance(payload, dict) else {}
        cid = str(container_id or body_dict.get("container_id") or "").strip()
        cname = str(container_name or body_dict.get("container_name") or "").strip()
        if not cid and not cname:
            return {"success": False, "message": "缺少容器参数"}

        def _do_one():
            if not self._lock.acquire(blocking=False):
                logger.info(f"[DC容器助手] 已有更新任务运行中，跳过 {cname or cid}")
                return
            try:
                containers = self._fetch_containers()
                target = None
                for c in containers:
                    if (cid and str(c.get("id") or "") == cid) or (cname and str(c.get("name") or "") == cname):
                        target = c
                        break
                if not target:
                    logger.warn(f"[DC容器助手] 未找到容器: {cname or cid}")
                    return
                t_name = str(target.get("name") or cname)
                t_id = str(target.get("id") or cid)
                logger.info(f"[DC容器助手] 手动点击立即更新容器: {t_name}")
                r = self._request(
                    "POST",
                    f"/api/container/{t_id}/update",
                    data={
                        "containerName": t_name,
                        "imageNameAndTag": target.get("usingImage") or target.get("image") or "",
                        "delOldContainer": "true",
                    },
                    timeout=30,
                )
                ok = False
                if r and r.status_code == 200:
                    body = r.json() or {}
                    task_id = (body.get("data") or {}).get("taskID") if isinstance(body.get("data"), dict) else None
                    if task_id:
                        for _ in range(30):
                            time.sleep(4)
                            pr = self._request("GET", f"/api/progress/{task_id}", timeout=10)
                            if pr and pr.status_code == 200:
                                pdata = (pr.json() or {}).get("data") or {}
                                if isinstance(pdata, dict) and pdata.get("isDone"):
                                    ok = bool(pdata.get("isSuccess", True))
                                    break
                    else:
                        ok = True
                if ok and bool(self._config.get("delete_old_images", False)):
                    for img in self._fetch_images():
                        if img.get("inUse") is False or str(img.get("tag") or "") == "<none>":
                            iid = str(img.get("id") or "")
                            if iid:
                                self._delete_image(iid)
                self.save_data("last_update_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                self.save_data("last_containers", self._fetch_containers())
                if bool(self._config.get("auto_update_notify", True)):
                    self.post_message(
                        mtype=NotificationType.Plugin,
                        title="🐳 DC容器手动更新结果",
                        text=f"容器：{t_name}\n状态：{'✅ 更新成功' if ok else '❌ 更新失败，请查看插件日志'}",
                    )
            finally:
                self._lock.release()

        threading.Thread(target=_do_one, name=f"DC-Update-{cname or cid}", daemon=True).start()
        return {"success": True, "message": f"已提交更新 {cname or cid}，正在后台执行"}

    def api_backup_now(self) -> Dict[str, Any]:
        threading.Thread(target=self.run_backup, kwargs={"trigger": "manual"}, daemon=True).start()
        return {"success": True, "message": "已提交容器配置备份"}

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        services: List[Dict[str, Any]] = []
        jobs = [
            ("DockerCopilotPro-Check", "DC容器更新检测", "check_cron", self.run_check_updates),
            ("DockerCopilotPro-Update", "DC容器自动更新", "auto_update_cron", self.run_auto_update),
            ("DockerCopilotPro-Backup", "DC容器自动备份", "backup_cron", self.run_backup),
        ]
        for jid, jname, cfg_key, fn in jobs:
            expr = str(self._config.get(cfg_key) or "").strip()
            if not expr:
                continue
            try:
                services.append(
                    {
                        "id": jid,
                        "name": jname,
                        "func": fn,
                        "trigger": CronTrigger.from_crontab(expr),
                        "kwargs": {"trigger": "cron"},
                    }
                )
            except Exception as e:
                logger.error(f"[DC容器助手] {jname} Cron 表达式无效 ({expr}): {e}")
        return services

    # ------------------------------------------------------------------
    # Auth & HTTP Helpers (兼容原版 & l429609201 二开版)
    # ------------------------------------------------------------------
    def _normalized_host(self) -> str:
        raw = str(self._config.get("host") or "").strip().rstrip("/")
        if raw and not raw.startswith(("http://", "https://")):
            raw = f"http://{raw}"
        return raw

    def _get_auth_header(self, force_refresh: bool = False) -> str:
        secret = str(self._config.get("secret_key") or "").strip()
        host = self._normalized_host()
        if not secret:
            return ""
        now = time.time()
        if not force_refresh and self._token_cache[0] and now < self._token_cache[1]:
            return self._token_cache[0]

        # 1) 优先尝试 /api/auth 登录换取真实 Bearer JWT (l429609201 使用 form 表单参数 secretKey)
        if host:
            for kwargs in (
                {"data": {"secretKey": secret}},
                {"json": {"secretKey": secret}},
            ):
                try:
                    r = requests.post(f"{host}/api/auth", timeout=8, **kwargs)
                    if r.status_code == 200:
                        body = r.json() or {}
                        data = body.get("data") if isinstance(body.get("data"), dict) else body
                        tok = (
                            (data or {}).get("jwt")
                            or (data or {}).get("token")
                            or body.get("jwt")
                            or body.get("token")
                        )
                        if tok and isinstance(tok, str):
                            bearer = tok if tok.startswith("Bearer ") else f"Bearer {tok}"
                            self._token_cache = (bearer, now + 36000)
                            return bearer
                        logger.debug(f"[DC容器助手] /api/auth 200 但未包含 token: {str(body)[:200]}")
                    else:
                        logger.debug(f"[DC容器助手] /api/auth 返回 HTTP {r.status_code}: {r.text[:200]}")
                except Exception as e:
                    logger.debug(f"[DC容器助手] /api/auth 请求失败: {e}")

        # 2) 回退本地 HS256 JWT 签发（原版 DockerCopilot 模式）
        tz = pytz.timezone(settings.TZ)
        now_dt = datetime.now(tz)
        payload = {
            "iat": int(now_dt.timestamp()),
            "exp": int((now_dt + timedelta(hours=12)).timestamp()),
        }
        tok = jwt.encode(payload, secret, algorithm="HS256")
        if isinstance(tok, bytes):
            tok = tok.decode("utf-8")
        bearer = f"Bearer {tok}"
        self._token_cache = (bearer, now + 36000)
        return bearer

    def _request(self, method: str, path: str, **kwargs) -> Optional[requests.Response]:
        host = self._normalized_host()
        secret = str(self._config.get("secret_key") or "").strip()
        if not host or not secret:
            return None
        url = f"{host}{path}"
        headers = dict(kwargs.pop("headers", {}) or {})
        headers["Authorization"] = self._get_auth_header()
        try:
            r = requests.request(method, url, headers=headers, timeout=kwargs.pop("timeout", 15), **kwargs)
            if r.status_code == 401:
                headers["Authorization"] = self._get_auth_header(force_refresh=True)
                r = requests.request(method, url, headers=headers, timeout=15, **kwargs)
            return r
        except Exception as e:
            logger.error(f"[DC容器助手] 请求异常 ({method} {path}): {e}")
            return None

    def _fetch_containers(self) -> List[Dict[str, Any]]:
        r = self._request("GET", "/api/containers", timeout=10)
        if not r:
            return []
        if r.status_code != 200:
            logger.warn(f"[DC容器助手] /api/containers 返回 HTTP {r.status_code}: {r.text[:200]}")
            return []
        try:
            body = r.json() or {}
            data = body.get("data")
            if isinstance(data, list):
                if not data:
                    logger.warn(f"[DC容器助手] /api/containers 返回空列表 (code={body.get('code')}, msg={body.get('msg') or body.get('message')})")
                return data
            if isinstance(data, dict):
                items = list(data.get("containers") or data.get("list") or [])
                if not items:
                    logger.warn(f"[DC容器助手] /api/containers 返回空列表: {str(body)[:200]}")
                return items
            logger.warn(f"[DC容器助手] /api/containers 返回结构异常: {str(body)[:200]}")
        except Exception as e:
            logger.warn(f"[DC容器助手] 解析容器列表失败: {e}")
        return []

    def _fetch_images(self) -> List[Dict[str, Any]]:
        r = self._request("GET", "/api/images", timeout=10)
        if not r or r.status_code != 200:
            return []
        try:
            body = r.json() or {}
            data = body.get("data")
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                return list(data.get("images") or data.get("list") or [])
        except Exception:
            pass
        return []

    def _delete_image(self, image_id: str) -> bool:
        r = self._request("DELETE", f"/api/image/{image_id}?force=false", timeout=15)
        if not r or r.status_code != 200:
            return False
        try:
            code = (r.json() or {}).get("code")
            return code in (0, 200, "0", "200", None)
        except Exception:
            return True

    @staticmethod
    def _has_update(c: Dict[str, Any]) -> bool:
        return bool(c.get("haveUpdate") or c.get("hasUpdate") or c.get("updatable"))

    @staticmethod
    def _is_running(c: Dict[str, Any]) -> bool:
        st = str(c.get("status") or c.get("state") or "").lower()
        return "up" in st or "running" in st

    # ------------------------------------------------------------------
    # Scheduled / Manual Tasks
    # ------------------------------------------------------------------
    def run_check_updates(self, trigger: str = "manual") -> None:
        if not self._lock.acquire(blocking=False):
            logger.info("[DC容器助手] 已有任务运行中，跳过本次检测")
            return
        try:
            containers = self._fetch_containers()
            if not containers:
                logger.warn("[DC容器助手] 未获取到容器列表，请检查 Host、SecretKey 或 Docker 连接")
                return
            self.save_data("last_containers", containers)
            watch_names = set(self._config.get("updatable_list") or [])
            updatable = [
                c for c in containers
                if self._has_update(c) and (not watch_names or c.get("name") in watch_names)
            ]
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.save_data("last_check_time", now_str)
            logger.info(f"[DC容器助手] 检测完成: 共 {len(containers)} 个容器，可更新 {len(updatable)} 个")

            if bool(self._config.get("check_notify", True)) and (updatable or trigger == "manual"):
                lines = [
                    f"容器总数：{len(containers)} 个 · 可更新：{len(updatable)} 个",
                    "──────────────────",
                ]
                if updatable:
                    for c in updatable[:20]:
                        lines.append(f"• {c.get('name')}（{c.get('usingImage') or c.get('image') or '-'}）")
                else:
                    lines.append("• 所有关注容器均为最新版本")
                buttons = None
                if updatable:
                    buttons = [
                        [
                            {"text": "🚀 立即更新", "callback_data": "[PLUGIN]DockerCopilotPro|update"},
                            {"text": "⏰ 稍后更新(2h)", "callback_data": "[PLUGIN]DockerCopilotPro|later"},
                        ],
                        [
                            {"text": "💾 立即备份", "callback_data": "[PLUGIN]DockerCopilotPro|backup"},
                            {"text": "🔄 重新检测", "callback_data": "[PLUGIN]DockerCopilotPro|check"},
                        ],
                    ]
                self.post_message(
                    mtype=NotificationType.Plugin,
                    title="🐳 DC容器更新检测",
                    text="\n".join(lines),
                    buttons=buttons,
                )
        finally:
            self._lock.release()

    def run_auto_update(self, trigger: str = "cron", force_all_updatable: bool = False) -> None:
        if not self._lock.acquire(blocking=False):
            logger.info("[DC容器助手] 已有任务运行中，跳过本次自动更新")
            return
        try:
            containers = self._fetch_containers()
            if not containers:
                return
            self.save_data("last_containers", containers)
            target_names = set() if force_all_updatable else set(self._config.get("auto_update_list") or [])
            to_update = [
                c for c in containers
                if self._has_update(c) and (not target_names or c.get("name") in target_names)
            ]
            if not to_update:
                logger.info("[DC容器助手] 自动更新检测：暂无需要更新的容器")
                return

            updated_names: List[str] = []
            failed_names: List[str] = []
            delete_old = bool(self._config.get("delete_old_images", False))

            for c in to_update:
                cname = str(c.get("name") or "")
                cid = str(c.get("id") or "")
                if not cid:
                    continue
                logger.info(f"[DC容器助手] 开始更新容器: {cname}")
                r = self._request(
                    "POST",
                    f"/api/container/{cid}/update",
                    data={
                        "containerName": cname,
                        "imageNameAndTag": c.get("usingImage") or c.get("image") or "",
                        "delOldContainer": "true",
                    },
                    timeout=30,
                )
                if not r or r.status_code != 200:
                    failed_names.append(cname)
                    continue
                body = r.json() or {}
                task_id = (body.get("data") or {}).get("taskID") if isinstance(body.get("data"), dict) else None
                if task_id:
                    done = False
                    for _ in range(30):
                        time.sleep(4)
                        pr = self._request("GET", f"/api/progress/{task_id}", timeout=10)
                        if pr and pr.status_code == 200:
                            pdata = (pr.json() or {}).get("data") or {}
                            if isinstance(pdata, dict) and pdata.get("isDone"):
                                done = bool(pdata.get("isSuccess", True))
                                break
                    if done:
                        updated_names.append(cname)
                    else:
                        failed_names.append(cname)
                else:
                    updated_names.append(cname)

            cleaned_imgs = 0
            if delete_old and updated_names:
                for img in self._fetch_images():
                    in_use = img.get("inUse")
                    if in_use is False or str(img.get("tag") or "") == "<none>":
                        iid = str(img.get("id") or "")
                        if iid and self._delete_image(iid):
                            cleaned_imgs += 1

            self.save_data("last_update_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            self.save_data("last_containers", self._fetch_containers())

            if bool(self._config.get("auto_update_notify", True)):
                lines = [
                    f"更新成功：{len(updated_names)} 个 · 失败：{len(failed_names)} 个",
                    "──────────────────",
                ]
                for n in updated_names:
                    lines.append(f"• 已更新：{n}")
                for n in failed_names:
                    lines.append(f"• 更新失败：{n}")
                if delete_old:
                    lines.append(f"• 清理旧镜像：{cleaned_imgs} 个")
                self.post_message(
                    mtype=NotificationType.Plugin,
                    title="🐳 DC容器自动更新结果",
                    text="\n".join(lines),
                )
        finally:
            self._lock.release()

    def run_backup(self, trigger: str = "cron") -> None:
        r = self._request("GET", "/api/container/backup", timeout=30)
        if not r or r.status_code == 405:
            r = self._request("POST", "/api/container/backup", timeout=30)
        ok = bool(r and r.status_code == 200)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if ok:
            self.save_data("last_backup_time", now_str)
            logger.info("[DC容器助手] 容器配置备份成功")
        else:
            logger.error("[DC容器助手] 容器配置备份失败")
        if bool(self._config.get("backup_notify", True)):
            self.post_message(
                mtype=NotificationType.Plugin,
                title="🐳 DC容器备份通知",
                text=f"时间：{now_str}\n状态：{'备份成功' if ok else '备份失败，请检查 DC 连接或日志'}",
            )

    # ------------------------------------------------------------------
    # UI Schema & Dashboard
    # ------------------------------------------------------------------
    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        containers = self._fetch_containers() or list(self.get_data("last_containers") or [])
        c_options = [
            {"title": f"{c.get('name')} ({c.get('usingImage') or c.get('image') or ''})", "value": c.get("name")}
            for c in containers
            if c.get("name")
        ]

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
                            "text": "独立全新版 DC容器助手（v3.0.0 起）：兼容原版 DockerCopilot 与 l429609201 二开版（优先 /api/auth 登录，自动回退本地 JWT）。填写 Host 与密钥保存后即可自动加载容器列表。",
                        },
                    },
                    _row(
                        _col("VSwitch", {"model": "enabled", "label": "启用插件"}, md=3),
                        _col("VSwitch", {"model": "run_once", "label": "立即检测一次"}, md=3),
                        _col("VSwitch", {"model": "check_notify", "label": "可更新通知"}, md=3),
                        _col("VSwitch", {"model": "auto_update_notify", "label": "自动更新通知"}, md=3),
                    ),
                    _row(
                        _col("VTextField", {"model": "host", "label": "DockerCopilot 地址", "placeholder": "http://10.0.0.10:12712"}, md=6),
                        _col("VTextField", {"model": "secret_key", "label": "DockerCopilot 密钥 (secretKey)", "type": "password", "placeholder": "填写登录密码 / secretKey"}, md=6),
                    ),
                    _row(
                        _col("VTextField", {"model": "check_cron", "label": "更新检测 Cron", "placeholder": "例如：0 9,21 * * *"}, md=4),
                        _col("VTextField", {"model": "auto_update_cron", "label": "自动更新 Cron（可选）", "placeholder": "例如：0 4 * * *"}, md=4),
                        _col("VTextField", {"model": "backup_cron", "label": "自动备份 Cron（可选）", "placeholder": "例如：0 3 * * 0"}, md=4),
                    ),
                    _row(
                        _col("VCombobox", {"model": "updatable_list", "label": "关注更新通知的容器（留空监控全部）", "items": c_options, "multiple": True, "chips": True, "clearable": True}, md=6),
                        _col("VCombobox", {"model": "auto_update_list", "label": "允许自动更新的容器（留空更新全部）", "items": c_options, "multiple": True, "chips": True, "clearable": True}, md=6),
                    ),
                    _row(
                        _col("VSwitch", {"model": "delete_old_images", "label": "自动更新后清理旧镜像"}, md=6),
                        _col("VSwitch", {"model": "backup_notify", "label": "备份完成发送通知"}, md=6),
                    ),
                ],
            }
        ]
        defaults = {
            "enabled": False,
            "run_once": False,
            "check_notify": True,
            "auto_update_notify": True,
            "delete_old_images": True,
            "backup_notify": True,
            "host": "",
            "secret_key": "",
            "check_cron": "0 9,21 * * *",
            "auto_update_cron": "",
            "backup_cron": "",
            "updatable_list": [],
            "auto_update_list": [],
        }
        return form, defaults

    def get_page(self) -> List[dict]:
        containers = self._fetch_containers() or list(self.get_data("last_containers") or [])
        containers = sorted(
            containers,
            key=lambda c: (not self._has_update(c), not self._is_running(c), str(c.get("name") or "")),
        )
        total = len(containers)
        running = sum(1 for c in containers if self._is_running(c))
        updatable = sum(1 for c in containers if self._has_update(c))
        last_check_raw = str(self.get_data("last_check_time") or "-")
        last_backup_raw = str(self.get_data("last_backup_time") or "-")
        last_check = last_check_raw[5:16] if len(last_check_raw) >= 16 else last_check_raw
        last_backup = last_backup_raw[5:16] if len(last_backup_raw) >= 16 else last_backup_raw

        def _card(title: str, val: str, sub: str, color: str):
            return {
                "component": "VCol",
                "props": {"cols": 6, "md": 3},
                "content": [
                    {
                        "component": "VCard",
                        "props": {"variant": "tonal", "color": color, "class": "pa-3"},
                        "content": [
                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": title},
                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": val},
                            {"component": "div", "props": {"class": "text-caption mt-1"}, "text": sub},
                        ],
                    }
                ],
            }

        rows = []
        for c in containers:
            cname = str(c.get("name") or "-")
            cid = str(c.get("id") or "")
            has_upd = self._has_update(c)
            if has_upd:
                ver_cell = {
                    "component": "td",
                    "content": [
                        {
                            "component": "div",
                            "props": {"class": "d-flex align-center ga-2"},
                            "content": [
                                {
                                    "component": "VChip",
                                    "props": {"size": "x-small", "color": "warning", "variant": "tonal"},
                                    "text": "有新版本",
                                },
                                {
                                    "component": "VBtn",
                                    "props": {"size": "x-small", "color": "warning", "variant": "elevated"},
                                    "text": "立即更新",
                                    "events": {
                                        "click": {
                                            "api": "plugin/DockerCopilotPro/update_container",
                                            "method": "POST",
                                            "params": {"container_id": cid, "container_name": cname},
                                        }
                                    },
                                },
                            ],
                        }
                    ],
                }
            else:
                ver_cell = {"component": "td", "text": "最新"}

            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": cname},
                        {"component": "td", "text": str(c.get("usingImage") or c.get("image") or "-")},
                        {"component": "td", "text": "运行中" if self._is_running(c) else "已停止"},
                        ver_cell,
                    ],
                }
            )

        return [
            {
                "component": "VRow",
                "props": {"class": "mb-3"},
                "content": [
                    _card("总容器数", f"{total} 个", f"运行中 {running} 个", "primary"),
                    _card("可更新容器", f"{updatable} 个", "等待更新", "warning" if updatable else "success"),
                    _card("最近检测", last_check, "更新检查时间", "info"),
                    _card("最近备份", last_backup, "配置备份时间", "secondary"),
                ],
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
                                    {"component": "th", "text": "容器名称"},
                                    {"component": "th", "text": "镜像"},
                                    {"component": "th", "text": "运行状态"},
                                    {"component": "th", "text": "版本状态"},
                                ],
                            }
                        ],
                    },
                    {"component": "tbody", "content": rows},
                ],
            },
        ]

    @eventmanager.register(EventType.PluginAction)
    def handle_plugin_action(self, event: Event) -> None:
        if not self._enabled or not event or not event.event_data:
            return
        action = str(event.event_data.get("action") or "").strip()
        if action not in ("dc_check", "dc_update"):
            return
        channel = event.event_data.get("channel")
        source = event.event_data.get("source")
        userid = event.event_data.get("user")
        if action == "dc_check":
            self.post_message(channel=channel, source=source, userid=userid, title="🐳 DC容器助手", text="🔍 正在检测容器更新，请稍候...")
            threading.Thread(target=self.run_check_updates, kwargs={"trigger": "manual"}, daemon=True).start()
        elif action == "dc_update":
            self.post_message(channel=channel, source=source, userid=userid, title="🐳 DC容器助手", text="🚀 正在更新可更新容器，完成后将发送结果通知...")
            threading.Thread(target=self.run_auto_update, kwargs={"trigger": "command", "force_all_updatable": True}, daemon=True).start()

    @eventmanager.register(EventType.MessageAction)
    def handle_message_action(self, event: Event) -> None:
        if not event or not event.event_data:
            return
        data = event.event_data
        raw = str(data.get("text") or data.get("callback_data") or "").strip()
        prefix = "[PLUGIN]DockerCopilotPro|"
        if not raw.startswith(prefix):
            return
        cmd = raw[len(prefix):].strip()
        channel = data.get("channel")
        source = data.get("source")
        userid = data.get("userid")

        if cmd == "update":
            self.post_message(
                channel=channel,
                source=source,
                userid=userid,
                title="🐳 DC容器助手",
                text="🚀 已确认立即更新，正在后台拉取最新镜像并重建容器，完成后通知你。",
            )
            threading.Thread(
                target=self.run_auto_update,
                kwargs={"trigger": "button", "force_all_updatable": True},
                daemon=True,
            ).start()
        elif cmd == "later":
            if self._defer_timer:
                try:
                    self._defer_timer.cancel()
                except Exception:
                    pass
            self._defer_timer = threading.Timer(
                7200,
                lambda: self.run_check_updates(trigger="manual"),
            )
            self._defer_timer.daemon = True
            self._defer_timer.start()
            self.post_message(
                channel=channel,
                source=source,
                userid=userid,
                title="🐳 DC容器助手",
                text="⏰ 已选择稍后更新，将在 2 小时后再次检测并发送提醒。",
            )
        elif cmd == "backup":
            self.post_message(
                channel=channel,
                source=source,
                userid=userid,
                title="🐳 DC容器助手",
                text="💾 正在执行容器配置备份，请稍候...",
            )
            threading.Thread(target=self.run_backup, kwargs={"trigger": "button"}, daemon=True).start()
        elif cmd == "check":
            self.post_message(
                channel=channel,
                source=source,
                userid=userid,
                title="🐳 DC容器助手",
                text="🔄 正在重新检测容器更新，请稍候...",
            )
            threading.Thread(target=self.run_check_updates, kwargs={"trigger": "manual"}, daemon=True).start()

    def stop_service(self):
        if self._defer_timer:
            try:
                self._defer_timer.cancel()
            except Exception:
                pass
            self._defer_timer = None
