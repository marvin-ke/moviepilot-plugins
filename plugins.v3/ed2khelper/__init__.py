"""MoviePilot V3: generate eD2k for a video or a folder of videos."""
from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
import time
from base64 import b64encode
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from json import dumps
from pathlib import Path, PurePosixPath
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from zipfile import BadZipFile

from fastapi import Depends
from pydantic import BaseModel, Field

from app.api.dependencies.auth import get_current_active_superuser
from app.chain.storage import StorageChain
from app.helper.storage import StorageHelper
from app.log import logger
from app.plugins import _PluginBase
from app.schemas import FileItem
from app.schemas.types import MessageType, NotificationChannel
from app.sdk.config import settings
from app.sdk.services import NotificationHelper

from . import jobs
from urllib.parse import quote
from .hashing import (PART_SIZE, VIDEO_EXTENSIONS, _md4, absolute_path, checked_path, file_link, file_stamp,
                      matches_extension, matching_root, parse_extensions)
from .reports import MIME, Report, read_report, remove_report, report_names, report_stamp, validate_report

_JOB_LOCK = threading.Lock()
_API = "plugin/Ed2kHelper/"
_CHANNEL_NAMES = {
    "wechat": "Wechat", "wechatclawbot": "WechatClawBot", "telegram": "Telegram",
    "feishu": "Feishu", "slack": "Slack", "discord": "Discord", "dingtalk": "DingTalk",
    "synologychat": "SynologyChat", "vocechat": "VoceChat", "qqbot": "QQ",
    "webpush": "WebPush", "apppush": "AppPush",
}
_PAGE_SIZE = 30
_REPORT_PAGE_SIZE = 8
_CLOUD_UI_TIMEOUT = 20.0
_CLOUD_JOB_TIMEOUT = 60.0


def _call_with_timeout(fn, timeout_sec: float, label: str = "云盘操作"):
    """Run a blocking callable in a daemon thread and abort waiting after timeout_sec."""
    box = {"ok": False, "val": None, "err": None}

    def _runner():
        try:
            box["val"] = fn()
            box["ok"] = True
        except BaseException as exc:
            box["err"] = exc

    t = threading.Thread(target=_runner, name=f"ed2k-timeout-{int(timeout_sec)}s", daemon=True)
    t.start()
    t.join(timeout=timeout_sec)
    if t.is_alive():
        raise TimeoutError(f"{label} 超时（超过 {int(timeout_sec)} 秒已自动中断）")
    if not box["ok"]:
        raise box["err"] or RuntimeError(f"{label} 执行失败")
    return box["val"]
_DIRECTORY_LIMIT = 30_000
_ROOT_FIELDS = tuple(f"local_root_{i}" for i in range(1, 9))
# Reactive in Vue, but omitted from the JSON the host saves.
_ROOT_COUNT_JS = 'model[Symbol.for("ed2khelper.directoryRows")]'
_ROOT_KEYS_JS = dumps(_ROOT_FIELDS)
_DEFAULT_EXTENSIONS = ", ".join(sorted(ext[1:] for ext in VIDEO_EXTENSIONS))
# Computed in MoviePilot FormRender; existing paths stay visible even if an older
# configuration did not save a row count, or has a blank slot between paths.
_COUNT_JS = (
    f"Math.max(1, Math.min({len(_ROOT_FIELDS)}, Number({_ROOT_COUNT_JS}) || 1), "
    f"...{_ROOT_KEYS_JS}.map((key, i) => String(model[key] || '').trim() ? i + 1 : 0))"
)
_ATTACHMENT_CHANNELS = frozenset({"Telegram", "WechatClawBot", "Feishu", "Slack", "Discord"})
_PROGRESS_INTERVAL = 20


def _bounded_workers(value):
    try:
        return max(1, min(5, int(value)))
    except (TypeError, ValueError):
        return 1


def _size_text(value):
    amount = float(max(0, value))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
        amount /= 1024


def _duration_text(seconds):
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours} 小时 {minutes} 分"
    if minutes:
        return f"{minutes} 分 {seconds} 秒"
    return f"{seconds} 秒"


class _Progress:
    """Aggregate worker byte counters; publishing is throttled to 20 seconds."""

    def __init__(self, plugin, epoch, sizes, *, saved, skipped, failed, total_files=0, target_path="", batch=False):
        self.plugin = plugin
        self.epoch = epoch
        self.sizes = sizes
        self.read = dict.fromkeys(sizes, 0)
        self.saved, self.skipped, self.failed = saved, skipped, failed
        self.total_files = total_files or len(sizes)
        self.target_path = target_path
        self.batch = batch
        self.started = time.monotonic()
        self.last = 0.0
        self.last_ui = 0.0
        self.lock = threading.Lock()

    def callback(self, number):
        def update(value):
            with self.lock:
                self.read[number] = min(self.sizes[number], max(0, value))
                self._publish()
        return update

    def completed(self, *, saved=None, skipped=None, failed=None):
        with self.lock:
            if saved is not None:
                self.saved = saved
            if skipped is not None:
                self.skipped = skipped
            if failed is not None:
                self.failed = failed
            self._publish(force=True)

    def _publish(self, force=False):
        now = time.monotonic()
        done, total = sum(self.read.values()), sum(self.sizes.values())
        elapsed = max(0.001, now - self.started)
        speed = done / elapsed
        percent = (done / total * 100.0) if total else 100.0
        eta = (total - done) / speed if speed > 0 else 0
        if force or (now - self.last_ui >= 1.0):
            prog_payload = {
                "running": True,
                "label": "进行中",
                "mode": "批量" if self.batch else "单文件",
                "target_path": self.target_path,
                "percent": round(percent, 1),
                "done_text": _size_text(done),
                "total_text": _size_text(total),
                "speed_text": f"{_size_text(speed)}/s" if speed > 0 else "-",
                "eta_text": _duration_text(eta) if eta > 0 else "-",
                "saved": self.saved,
                "skipped": self.skipped,
                "failed": self.failed,
                "processed_files": self.saved + self.skipped + self.failed,
                "total_files": self.total_files,
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            with self.plugin._state_lock:
                if not self.plugin._cancelled(self.epoch):
                    self.plugin._progress_info = prog_payload
            self.last_ui = now
        if not force and now - self.last < _PROGRESS_INTERVAL:
            return
        text = (f"正在计算：已读取 {_size_text(done)} / {_size_text(total)}（{percent:.1f}%），"
                f"速度 {_size_text(speed)}/s")
        if eta > 0:
            text += f"，预计剩余 {_duration_text(eta)}"
        text += f"。已写入 Excel：{self.saved} 条，已跳过 {self.skipped} 条，失败 {self.failed} 条。"
        with self.plugin._state_lock:
            if not self.plugin._cancelled(self.epoch):
                self.plugin._status = text
        self.last = now


def _root_values(config):
    # MoviePilot merges stored settings over get_form defaults. New fields are
    # authoritative once saved, including when the user clears all of them.
    if any(key in config for key in _ROOT_FIELDS):
        return tuple(value.strip() if isinstance(value, str) else ""
                     for value in (config.get(key) for key in _ROOT_FIELDS))
    legacy = config.get("roots")
    return tuple(line.strip() for line in legacy.splitlines()[:len(_ROOT_FIELDS)]) if isinstance(legacy, str) else ()


def _root_editor():
    rows = []
    for index, key in enumerate(_ROOT_FIELDS):
        remove = (
            f"() => {{ const count = {_COUNT_JS}; const keys = {_ROOT_KEYS_JS}; "
            f"for (let i = {index}; i < count - 1; i++) model[keys[i]] = model[keys[i + 1]] || ''; "
            f"model[keys[count - 1]] = ''; {_ROOT_COUNT_JS} = Math.max(1, count - 1); }}"
        )
        # FormRender uses inline display:none; Vuetify's d-flex uses !important.
        # Keep the visibility condition on a plain wrapper, not the flex row.
        rows.append({"component": "div", "props": ({"show": f"{_COUNT_JS} > {index}"} if index else {}),
                     "content": [{"component": "VSheet", "props": {
            "class": "d-flex align-center ga-2 pa-2 mb-2", "border": True, "rounded": "lg",
        }, "content": [
            {"component": "VPathField", "props": {
                "model": key, "storage": "local", "class": "flex-grow-1", "style": {"minWidth": 0},
                "label": f"本地目录 {index + 1}",
                "appendInnerIcon": "mdi-folder-open-outline", "hideDetails": True,
            }},
            {"component": "VBtn", "props": {
                "type": "button", "variant": "tonal", "color": "error", "size": "small",
                "icon": "mdi-trash-can-outline", "title": f"删除本地目录 {index + 1}",
                "aria-label": f"删除本地目录 {index + 1}", "onClick": remove,
                **({"disabled": "{{ " + f"{_COUNT_JS} === 1 && !String(model.{key} || '').trim()" + " }}"}
                   if index == 0 else {}),
            }},
        ]}]})
    return {"component": "div", "content": [
        {"component": "h4", "text": "文件浏览起始目录"},
        {"component": "p", "props": {"class": "text-caption mt-1 mb-2"},
         "text": "只用于「查看数据」中的目录入口。生成 eD2k 时不再校验文件是否位于这些目录。最多 8 个。"},
        *rows,
        {"component": "VBtn", "props": {
            "type": "button", "variant": "tonal", "color": "info", "size": "small", "prependIcon": "mdi-plus",
            "disabled": "{{ " + f"{_COUNT_JS} >= {len(_ROOT_FIELDS)}" + " }}",
            "onClick": f"() => {{ {_ROOT_COUNT_JS} = Math.min({len(_ROOT_FIELDS)}, {_COUNT_JS} + 1); }}",
        }, "text": "添加目录"},
    ]}


def _readable_directory(raw):
    path = absolute_path(raw)
    if path == path.parent or path.resolve(strict=True) != path or not path.is_dir():
        raise ValueError("目录不是可用的本地绝对路径。")
    with os.scandir(path):
        pass  # Check read access without scanning the contents.
    return path


class DirectoryTooLarge(ValueError):
    pass


def _directory_entries(path, *, include_dirs, extensions):
    children = []
    with os.scandir(path) as entries:
        for index, entry in enumerate(entries):
            if index >= _DIRECTORY_LIMIT:
                raise DirectoryTooLarge
            if entry.is_symlink():
                continue
            if include_dirs and entry.is_dir(follow_symlinks=False):
                children.append((False, entry.name))
            elif matches_extension(entry.name, extensions) and entry.is_file(follow_symlinks=False):
                children.append((True, entry.name))
    return sorted(children, key=lambda item: (item[0], item[1].casefold(), item[1]))


class Target(BaseModel):
    storage: str = Field(default="local", min_length=1, max_length=128)
    type: Literal["file"] = "file"
    path: str = Field(min_length=1, max_length=4096)


class Directory(BaseModel):
    storage: str = Field(default="local", min_length=1, max_length=128)
    path: str = Field(min_length=1, max_length=4096)


class Browse(Directory):
    page: int = Field(default=1, ge=1, le=1000)


class ListDirsRequest(BaseModel):
    storage: str = Field(default="local", min_length=1, max_length=128)
    path: str = Field(default="/", max_length=4096)


def _parse_root_entry(raw: str) -> tuple[str, str]:
    s = str(raw or "").strip()
    if "::" in s:
        st, p = s.split("::", 1)
        st = st.strip() or "local"
        p = p.strip() or "/"
        return st, p
    return "local", s


class ReportChoice(BaseModel):
    filename: str | None = Field(default=None, min_length=1, max_length=96)
    page: int = Field(default=1, ge=1)


class ResumeChoice(BaseModel):
    job_id: int = Field(ge=1, le=2**63 - 1)


class CleanupChoice(BaseModel):
    filename: str = Field(min_length=1, max_length=96)
    action: Literal["prepare", "confirm", "cancel"]

def _result(success, message, **data):
    return {"success": success, "message": message, "data": data}


def _button(label, endpoint, **params):
    return {
        "component": "VBtn", "props": {"variant": "tonal", "class": "ma-1"},
        "text": label, "events": {"click": {"api": _API + endpoint, "method": "POST", "params": params}},
    }


def _card(title, icon, content):
    return {"component": "VCard", "props": {"variant": "outlined", "rounded": "lg", "class": "mb-3"},
            "content": [
                {"component": "VCardTitle", "props": {"class": "d-flex align-center ga-2 text-subtitle-1 font-weight-bold"},
                 "content": [{"component": "VIcon", "props": {"icon": icon, "size": "small", "color": "primary"}},
                             {"component": "span", "text": title}]},
                {"component": "VDivider"},
                {"component": "VCardText", "content": content},
            ]}


def _task_start():
    try:
        return datetime.now(ZoneInfo(settings.TZ))
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        return datetime.now().astimezone()


class Ed2kHelper(_PluginBase):
    plugin_name = "ed2k生成助手"
    plugin_desc = "为本地视频/文件并行生成 eD2k 链接，支持断点续跑、历史去重与 Excel 报表导出。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/Ed2kHelper.png"
    plugin_version = "3.0.7"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "ed2khelper_"
    plugin_order = 45
    auth_level = 1

    @staticmethod
    def get_render_mode() -> tuple[str, str]:
        return "vue", "dist/assets"

    def __init__(self):
        super().__init__()
        self._state_lock = threading.RLock()
        self._epoch = 0
        self._enabled = False
        self._root_config = ()
        self._extensions = VIDEO_EXTENSIONS
        self._skip_existing = True
        self._workers = 1
        self._selected = ""
        self._view = None
        self._report_choice = (None, 1)
        self._cleanup_choice = None
        self._status = "尚未提交计算。"
        self._progress_info = None
        self._cloud_dir_cache = {}

    def init_plugin(self, config=None):
        config = config or {}
        with self._state_lock:
            self._epoch += 1
            self._enabled = config.get("enabled") is True
            self._root_config = _root_values(config)
            self._extensions = parse_extensions(config.get("extensions"))
            self._skip_existing = config.get("skip_existing") is not False
            self._workers = _bounded_workers(config.get("parallel_tasks"))
            self._selected = str(config.get("notification") or "")
            self._view = None
            self._report_choice = (None, 1)
            self._cleanup_choice = None
            self._status = "尚未提交计算。"
            self._cloud_dir_cache = {}

    def get_state(self):
        return self._enabled

    def stop_service(self):
        with self._state_lock:
            self._enabled = False
            self._epoch += 1

    def _roots(self):
        result = []
        for line in self._root_config:
            if not line:
                continue
            st, p = _parse_root_entry(line)
            if st != "local":
                continue
            try:
                path = _readable_directory(p)
            except (ValueError, OSError, RuntimeError):
                continue
            if path not in result:
                result.append(path)
        return tuple(sorted(result, key=lambda path: -len(path.parts)))

    def _all_roots(self):
        items = []
        seen = set()
        for line in self._root_config:
            if not line:
                continue
            st, p = _parse_root_entry(line)
            if st == "local":
                try:
                    lp = str(_readable_directory(p))
                except (ValueError, OSError, RuntimeError):
                    continue
                key = ("local", lp)
                if key not in seen:
                    seen.add(key)
                    items.append({"storage": "local", "path": lp, "label": lp, "raw": lp})
            else:
                norm = "/" + p.strip("/") if p.strip("/") else "/"
                key = (st, norm)
                if key not in seen:
                    seen.add(key)
                    items.append({"storage": st, "path": norm, "label": f"[{st}] {norm}", "raw": f"{st}::{norm}"})
        return items

    @staticmethod
    def _storage_options():
        opts = [
            {"title": "本地存储 (local)", "value": "local"},
            {"title": "115网盘Pro", "value": "115网盘Pro"},
            {"title": "115网盘Pro2", "value": "115网盘Pro2"},
        ]
        seen = {"local", "115网盘Pro", "115网盘Pro2"}
        skip = {"u115", "115网盘Plus"}
        try:
            for item in (StorageHelper().get_storagies() or []):
                stype = getattr(item, "type", None) or (item.get("type") if isinstance(item, dict) else None)
                sname = getattr(item, "name", None) or (item.get("name") if isinstance(item, dict) else None) or stype
                if not stype or stype in seen or stype in skip:
                    continue
                opts.append({"title": f"{sname} ({stype})" if sname != stype else stype, "value": stype})
                seen.add(stype)
        except Exception:
            pass
        return opts

    @staticmethod
    def _channels():
        result = {}
        for name, conf in NotificationHelper().get_configs().items():
            kind = str(conf.type or "").lower()
            channel = getattr(NotificationChannel, _CHANNEL_NAMES.get(kind, ""), None)
            if name and conf.enabled and channel:
                result[name] = (channel, MessageType.Plugin.value in (conf.switchs or []))
        return result

    def _active_channel(self, name):
        try:
            return self._channels().get(name)
        except Exception:
            # Treat host unavailability as no channel. Never broadcast as a fallback.
            return None

    def get_form(self):
        try:
            channels = self._channels()
        except Exception:
            channels = {}
        items = [
            {"title": name if ready else f"{name}（未开启「插件」通知）", "value": name}
            for name, (_, ready) in sorted(channels.items())
        ]
        if self._selected and self._selected not in channels:
            items.append({"title": self._selected + "（已停用或已删除）", "value": self._selected})
        controls = [
            {"component": "VSwitch", "props": {"model": "enabled", "label": "启用 eD2k 通知"}},
            _root_editor(),
            {"component": "VTextField", "props": {
                "model": "extensions", "label": "生成 eD2k 的文件扩展名", "clearable": True,
                "prependInnerIcon": "mdi-file-cog-outline", "persistentHint": True,
                "hint": "用英文逗号分隔，例如 mp4, mkv, iso。可带前导点，不区分大小写；清空恢复默认视频格式。",
            }},
            {"component": "VSwitch", "props": {
                "model": "skip_existing", "label": "跳过 Excel 已记录且未变更的文件",
                "hint": "默认开启。关闭后，新任务会重新计算；续跑仍保留本任务已经完成的记录。",
                "persistentHint": True,
            }},
            {"component": "VSelect", "props": {
                "model": "parallel_tasks", "label": "并行任务数",
                "items": [{"title": str(value), "value": value} for value in range(1, 6)],
                "hint": "默认 1。如果是 CD2 挂载，不推荐超过 3；本地存储不建议超过 5。",
                "persistentHint": True,
            }},
            {"component": "VSelect", "props": {
                "model": "notification", "label": "通知渠道", "items": items, "clearable": True,
                "hint": "所选渠道须启用「插件」通知。批量 Excel 可在查看数据中下载；支持附件的渠道还可直接接收。",
                "persistentHint": True,
            }},
        ]
        with self._state_lock:
            configured = self._root_config
        defaults = {"enabled": False, "notification": "", "extensions": _DEFAULT_EXTENSIONS,
                    "skip_existing": True, "parallel_tasks": 1,
                    **dict.fromkeys(_ROOT_FIELDS, "")}
        defaults.update(zip(_ROOT_FIELDS, configured))  # Prefill fields for legacy multiline settings.
        return [{"component": "VForm", "content": [
            {"component": "VRow", "content": [
                {"component": "VCol", "props": {"cols": 12}, "content": [control]}
                for control in controls
            ]}
        ]}], defaults

    def get_api(self):
        return [
            {"path": "/status", "endpoint": self.api_status, "methods": ["GET", "POST"], "auth": "bear"},
            {"path": "/dashboard", "endpoint": self.api_dashboard, "methods": ["GET"], "auth": "bear"},
            {"path": "/download_report", "endpoint": self.api_download_report, "methods": ["GET"], "auth": "bear"},
            {"path": "/list_dirs", "endpoint": self.api_list_dirs, "methods": ["POST"], "auth": "bear"},
            {"path": "/browse", "endpoint": self.api_browse, "methods": ["POST"], "auth": "bear"},
            {"path": "/select_report", "endpoint": self.api_select_report, "methods": ["POST"], "auth": "bear"},
            {"path": "/cleanup_report", "endpoint": self.api_cleanup_report, "methods": ["POST"], "auth": "bear"},
            {"path": "/generate", "endpoint": self.api_generate, "methods": ["POST"], "auth": "bear"},
            {"path": "/generate_batch", "endpoint": self.api_generate_batch, "methods": ["POST"], "auth": "bear"},
            {"path": "/resume", "endpoint": self.api_resume, "methods": ["POST"], "auth": "bear"},
            {"path": "/clear_records", "endpoint": self.api_clear_records, "methods": ["POST"], "auth": "bear"},
        ]

    def _record_ed2k_item(self, *, mode: str, name: str, size_bytes: int, ed2k: str, status: str) -> None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today_str = now_str[:10]
        try:
            records = list(self.get_data("ed2k_records") or [])
        except Exception:
            records = []
        records.insert(0, {
            "time": now_str,
            "mode": mode,
            "name": name,
            "size": _size_text(size_bytes) if size_bytes > 0 else "-",
            "ed2k": ed2k or "",
            "status": status,
        })
        try:
            self.save_data("ed2k_records", records[:100])
        except Exception:
            pass
        if status == "成功":
            try:
                st = dict(self.get_data("ed2k_stats") or {})
            except Exception:
                st = {}
            if st.get("today_date") != today_str:
                st["today_date"] = today_str
                st["today_generated"] = 0
            st["total_generated"] = int(st.get("total_generated") or 0) + 1
            st["today_generated"] = int(st.get("today_generated") or 0) + 1
            try:
                self.save_data("ed2k_stats", st)
            except Exception:
                pass

    def _save_progress_snapshot(self, payload: dict) -> None:
        with self._state_lock:
            self._progress_info = payload
        try:
            self.save_data("ed2k_progress", payload)
        except Exception:
            pass

    def api_clear_records(self, _=Depends(get_current_active_superuser)):
        try:
            self.save_data("ed2k_records", [])
            return _result(True, "已清空生成记录。")
        except Exception as err:
            return _result(False, f"清空失败：{err}")

    def api_dashboard(self, lite: int = 0, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            enabled = self._enabled
            view = self._view
            status = self._status
            extensions = sorted(self._extensions)
            choice = self._report_choice
            cleanup = self._cleanup_choice
            roots = self._roots() if enabled else ()
            all_roots = self._all_roots() if enabled else []
        running = enabled and _JOB_LOCK.locked()

        if lite:
            try:
                saved_prog = dict(self._progress_info or self.get_data("ed2k_progress") or {})
            except Exception:
                saved_prog = {}
            try:
                st = dict(self.get_data("ed2k_stats") or {})
            except Exception:
                st = {}
            today_str = datetime.now().strftime("%Y-%m-%d")
            today_cnt = int(st.get("today_generated") or 0) if st.get("today_date") == today_str else 0
            try:
                records = list(self.get_data("ed2k_records") or [])[:50]
            except Exception:
                records = []
            return {
                "success": True,
                "lite": True,
                "enabled": enabled,
                "running": running,
                "status": status,
                "stats": {
                    "total_generated": int(st.get("total_generated") or 0),
                    "today_generated": today_cnt,
                    "state_label": "计算中" if running else ("空闲" if enabled else "未启用"),
                },
                "progress": saved_prog if saved_prog else {
                    "running": False, "label": "空闲", "mode": "-", "target_path": "",
                    "percent": 0.0, "done_text": "0 B", "total_text": "0 B",
                    "speed_text": "-", "eta_text": "-", "saved": 0, "skipped": 0,
                    "failed": 0, "processed_files": 0, "total_files": 0, "updated_at": "-",
                },
                "records": records,
            }

        storage_options = self._storage_options()

        # Channels for Config.vue
        try:
            channels_map = self._channels()
        except Exception:
            channels_map = {}
        channels = [
            {"title": name if ready else f"{name}（未开启「插件」通知）", "value": name}
            for name, (_, ready) in sorted(channels_map.items())
        ]

        # Unfinished jobs
        unfinished_jobs = []
        if enabled and not running:
            try:
                with jobs.open_jobs(self.get_data_path()) as db:
                    for job in jobs.unfinished(db):
                        unfinished_jobs.append({
                            "id": job["id"],
                            "started": datetime.fromisoformat(job["started"]).strftime("%Y-%m-%d %H:%M:%S"),
                            "path": job["path"],
                            "remaining": job["remaining"],
                            "total": job["total"],
                            "planned": job["planned"],
                        })
            except Exception:
                pass

        # Reports
        rep_sel, rep_page = choice
        rep_items = []
        rep_pages = 1
        rep_total = 0
        rep_protected = False
        try:
            directory = self.get_data_path()
            names = report_names(directory)
            rep_total = len(names)
            if names:
                rep_sel = rep_sel if rep_sel in names else names[0]
                rep_pages = max(1, (len(names) + _REPORT_PAGE_SIZE - 1) // _REPORT_PAGE_SIZE)
                rep_page = min(rep_page, rep_pages)
                rep_items = names[(rep_page - 1) * _REPORT_PAGE_SIZE:rep_page * _REPORT_PAGE_SIZE]
                try:
                    with jobs.open_jobs(directory) as db:
                        rep_protected = jobs.report_in_use(db, rep_sel)
                except Exception:
                    rep_protected = True
            else:
                rep_sel = None
        except Exception:
            rep_sel = None

        # Browser
        browser = None
        if enabled and all_roots:
            if not view:
                first_r = all_roots[0]
                view = (first_r["storage"], first_r["path"], 1)
                with self._state_lock:
                    self._view = view
            elif len(view) == 2:
                view = ("local", str(view[0]), view[1])
            b_storage, b_path, b_page = view
            if b_storage == "local":
                try:
                    checked = checked_path(str(b_path), roots, directory=True)
                    b_root = matching_root(checked, roots)
                    children = _directory_entries(checked, include_dirs=True, extensions=self._extensions)
                    b_pages = max(1, (len(children) + _PAGE_SIZE - 1) // _PAGE_SIZE)
                    b_page = min(b_page, b_pages)
                    file_count = sum(1 for is_file, _ in children if is_file)
                    entries = [
                        {"is_file": bool(is_f), "name": name, "path": str(checked / name), "storage": "local"}
                        for is_f, name in children[(b_page - 1) * _PAGE_SIZE:b_page * _PAGE_SIZE]
                    ]
                    browser = {
                        "storage": "local",
                        "path": str(checked),
                        "root": str(b_root),
                        "parent": str(checked.parent) if checked != b_root else None,
                        "page": b_page,
                        "pages": b_pages,
                        "file_count": file_count,
                        "entries": entries,
                        "error": "",
                    }
                except DirectoryTooLarge:
                    browser = {"storage": "local", "path": str(b_path), "error": "此目录过大；请配置更具体的子目录后再浏览。", "entries": []}
                except (ValueError, OSError, RuntimeError):
                    browser = {"storage": "local", "path": str(b_path), "error": "此目录暂不可访问。", "entries": []}
            else:
                try:
                    norm_path = "/" + str(b_path).strip("/") if str(b_path).strip("/") else "/"
                    cache_key = (b_storage, norm_path)
                    now_ts = time.monotonic()
                    cached = self._cloud_dir_cache.get(cache_key)
                    if cached and (now_ts - cached[0]) < 30.0:
                        raw_items = cached[1]
                    else:
                        sc = StorageChain()
                        raw_items = _call_with_timeout(
                            lambda: sc.list_files(FileItem(storage=b_storage, path=norm_path, type="dir"), recursion=False) or [],
                            timeout_sec=_CLOUD_UI_TIMEOUT,
                            label=f"读取 {b_storage} 目录",
                        )
                        self._cloud_dir_cache[cache_key] = (now_ts, raw_items)
                    children = []
                    for it in raw_items:
                        if getattr(it, "type", "") == "dir":
                            children.append((False, it.name, it.path))
                        elif matches_extension(it.name, self._extensions):
                            children.append((True, it.name, it.path))
                    children.sort(key=lambda x: (x[0], x[1].casefold(), x[1]))
                    b_pages = max(1, (len(children) + _PAGE_SIZE - 1) // _PAGE_SIZE)
                    b_page = min(b_page, b_pages)
                    file_count = sum(1 for is_f, _, _ in children if is_f)
                    entries = [
                        {"is_file": is_f, "name": name, "path": p, "storage": b_storage}
                        for is_f, name, p in children[(b_page - 1) * _PAGE_SIZE:b_page * _PAGE_SIZE]
                    ]
                    matching_r = next((r["path"] for r in all_roots if r["storage"] == b_storage and (norm_path == r["path"] or norm_path.startswith(r["path"].rstrip("/") + "/") or r["path"] == "/")), norm_path)
                    parent_p = str(PurePosixPath(norm_path).parent) if norm_path != matching_r and norm_path != "/" else None
                    browser = {
                        "storage": b_storage,
                        "path": norm_path,
                        "root": matching_r,
                        "parent": parent_p,
                        "page": b_page,
                        "pages": b_pages,
                        "file_count": file_count,
                        "entries": entries,
                        "error": "",
                    }
                except Exception as err:
                    browser = {"storage": b_storage, "path": str(b_path), "error": f"读取云盘目录失败：{err}", "entries": []}

        try:
            saved_prog = dict(self._progress_info or self.get_data("ed2k_progress") or {})
        except Exception:
            saved_prog = {}
        try:
            st = dict(self.get_data("ed2k_stats") or {})
        except Exception:
            st = {}
        today_str = datetime.now().strftime("%Y-%m-%d")
        if st.get("today_date") != today_str:
            today_cnt = 0
        else:
            today_cnt = int(st.get("today_generated") or 0)
        try:
            records = list(self.get_data("ed2k_records") or [])[:50]
        except Exception:
            records = []

        return {
            "success": True,
            "enabled": enabled,
            "running": running,
            "status": status,
            "roots": all_roots,
            "storage_options": storage_options,
            "extensions": extensions,
            "channels": channels,
            "stats": {
                "total_generated": int(st.get("total_generated") or 0),
                "today_generated": today_cnt,
                "reports_count": rep_total,
                "state_label": "计算中" if running else ("空闲" if enabled else "未启用"),
            },
            "progress": saved_prog if saved_prog else {
                "running": False,
                "label": "空闲",
                "mode": "-",
                "target_path": "",
                "percent": 0.0,
                "done_text": "0 B",
                "total_text": "0 B",
                "speed_text": "-",
                "eta_text": "-",
                "saved": 0,
                "skipped": 0,
                "failed": 0,
                "processed_files": 0,
                "total_files": 0,
                "updated_at": "-",
            },
            "records": records,
            "unfinished_jobs": unfinished_jobs,
            "reports": {
                "total": rep_total,
                "page": rep_page,
                "pages": rep_pages,
                "selected": rep_sel,
                "protected": rep_protected,
                "items": rep_items,
                "cleanup_pending": cleanup[0] if cleanup else None,
            },
            "browser": browser,
        }

    def api_download_report(self, filename: str, _=Depends(get_current_active_superuser)):
        try:
            directory = self.get_data_path()
            validate_report(directory, filename)
            payload = b64encode(read_report(directory, filename)).decode("ascii")
            return {"success": True, "filename": filename, "mime": MIME, "b64": payload}
        except Exception as err:
            return {"success": False, "message": f"无法读取报表: {err}"}

    def api_status(self, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            enabled, extensions = self._enabled, sorted(self._extensions)
        # video_extensions is the field used by the optional native file menu.
        return _result(True, "", enabled=enabled, video_extensions=extensions)

    def api_select_report(self, request: ReportChoice, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            selected, _ = self._report_choice
            if request.filename is not None:
                try:
                    validate_report(self.get_data_path(), request.filename)
                except (OSError, ValueError, RuntimeError):
                    return _result(False, "找不到这份报表。")
                selected = request.filename
            self._report_choice = (selected, request.page)
            self._cleanup_choice = None
        return _result(True, "")

    def api_cleanup_report(self, request: CleanupChoice, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            if request.action == "cancel":
                self._cleanup_choice = None
                return _result(True, "")
            if request.action == "confirm" and (
                not self._cleanup_choice or self._cleanup_choice[0] != request.filename
            ):
                return _result(False, "清理确认已失效，请重新选择报表。")
            if not _JOB_LOCK.acquire(blocking=False):
                return _result(False, "任务正在运行，请完成后再清理报表。")
            try:
                data_path = self.get_data_path()
                stamp = report_stamp(data_path, request.filename)
                with jobs.open_jobs(data_path) as db:
                    if jobs.report_in_use(db, request.filename):
                        return _result(False, "未完成任务仍在使用这份报表，暂不能清理。")
                if request.action == "prepare":
                    self._cleanup_choice = (request.filename, stamp)
                    self._report_choice = (request.filename, self._report_choice[1])
                else:
                    expected = self._cleanup_choice
                    self._cleanup_choice = None
                    if expected != (request.filename, stamp):
                        return _result(False, "报表已变更，请重新确认。")
                    remove_report(data_path, request.filename)
                    self._report_choice = (None, 1)
                    return _result(True, "已清理所选 Excel。")
            except (OSError, ValueError, RuntimeError, sqlite3.Error):
                self._cleanup_choice = None
                return _result(False, "报表不存在或不能清理。")
            finally:
                _JOB_LOCK.release()
        return _result(True, "")

    def api_list_dirs(self, request: ListDirsRequest, _=Depends(get_current_active_superuser)):
        st = (request.storage or "local").strip() or "local"
        raw_path = (request.path or "/").strip() or "/"
        if st == "local":
            p = Path(raw_path)
            if not p.exists() or not p.is_dir():
                p = Path("/")
            cur = str(p.resolve()) if p != Path("/") else "/"
            parent = str(p.parent) if cur != "/" else None
            dirs = []
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        try:
                            if entry.is_dir(follow_symlinks=True) and not entry.name.startswith("."):
                                dirs.append({"name": entry.name, "path": str(Path(cur) / entry.name)})
                        except OSError:
                            continue
                dirs.sort(key=lambda x: x["name"].casefold())
            except OSError as err:
                return {"success": False, "message": f"无法读取目录 {cur}: {err}", "path": cur, "parent": parent, "dirs": []}
            return {"success": True, "storage": "local", "path": cur, "parent": parent, "dirs": dirs[:200]}
        else:
            norm = "/" + raw_path.strip("/") if raw_path.strip("/") else "/"
            parent = str(PurePosixPath(norm).parent) if norm != "/" else None
            dirs = []
            try:
                sc = StorageChain()
                items = _call_with_timeout(
                    lambda: sc.list_files(FileItem(storage=st, path=norm, type="dir"), recursion=False) or [],
                    timeout_sec=_CLOUD_UI_TIMEOUT,
                    label=f"读取 {st} 目录",
                )
                for item in items:
                    if getattr(item, "type", "") == "dir":
                        dirs.append({"name": item.name, "path": item.path})
                dirs.sort(key=lambda x: x["name"].casefold())
            except Exception as err:
                return {"success": False, "message": f"读取 {st} 目录失败: {err}", "path": norm, "parent": parent, "dirs": []}
            return {"success": True, "storage": st, "path": norm, "parent": parent, "dirs": dirs[:200]}

    def api_browse(self, request: Browse, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            if not self._enabled:
                return _result(False, "插件尚未启用。")
            st = (request.storage or "local").strip() or "local"
            if st == "local":
                try:
                    path = checked_path(request.path, self._roots(), directory=True)
                except (ValueError, OSError, RuntimeError):
                    return _result(False, "目录不可访问或不在允许范围内。")
                self._view = ("local", str(path), request.page)
            else:
                norm = "/" + request.path.strip("/") if request.path.strip("/") else "/"
                self._view = (st, norm, request.page)
        return _result(True, "")

    def api_generate(self, request: Target, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            if not self._enabled:
                return _result(False, "插件尚未启用。")
            extensions = self._extensions
            if not matches_extension(request.path, extensions):
                return _result(False, "文件扩展名不在插件设置的允许列表中。")
            st = (request.storage or "local").strip() or "local"
            if st == "local":
                try:
                    path = checked_path(request.path, extensions=extensions)
                except (ValueError, OSError, RuntimeError):
                    return _result(False, "只能处理可读的普通本地文件。")
                return self._start_job(path, batch=False)
            return self._start_cloud_job(st, request.path, batch=False)

    def api_generate_batch(self, request: Directory, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            if not self._enabled:
                return _result(False, "插件尚未启用。")
            st = (request.storage or "local").strip() or "local"
            if st == "local":
                try:
                    path = checked_path(request.path, directory=True)
                except (ValueError, OSError, RuntimeError):
                    return _result(False, "目录不可访问。")
                return self._start_job(path, batch=True)
            return self._start_cloud_job(st, request.path, batch=True)

    def _start_cloud_job(self, storage: str, raw_path: str, *, batch: bool):
        if not _JOB_LOCK.acquire(blocking=False):
            return _result(False, "已有 eD2k 任务在运行，请等完成后再试。")
        norm = "/" + raw_path.strip("/") if raw_path.strip("/") else "/"
        message = f"正在从「{storage}」读取并计算 eD2k..."
        self._status = message
        self._cleanup_choice = None
        try:
            data_path = self.get_data_path()
            args = (data_path, storage, norm, batch, self._selected, self._epoch, self._extensions)
            threading.Thread(target=self._run_cloud_job, args=args, name="ed2k-cloud-hash", daemon=True).start()
        except Exception:
            _JOB_LOCK.release()
            self._status = "无法启动云盘计算任务。"
            return _result(False, self._status)
        return _result(True, message)

    def _get_p115_client_for_storage(self, storage: str):
        """Directly obtain P115Client from P115DiskPro/P115DiskPro2 without going through dispatcher download_file."""
        try:
            from app.core.plugin import PluginManager
            pm = PluginManager()
            inst = pm.get_plugin_instance(storage)
            if inst is None:
                for pid in ("P115DiskPro", "P115DiskPro2"):
                    cand = pm.get_plugin_instance(pid)
                    if cand is not None and getattr(cand, "_disk_name", None) == storage:
                        inst = cand
                        break
            if inst is None:
                return None
            api = getattr(inst, "_p115_api", None)
            if api is not None and getattr(api, "client", None) is not None:
                return api.client, api
            client = getattr(inst, "client", None)
            if client is not None:
                return client, None
        except Exception:
            pass
        return None

    def _stream_ed2k_from_115(self, storage: str, fitem: FileItem, epoch: int, idx: int, total_cnt: int,
                              mode_label: str, norm_path: str, saved: int, failed: int):
        """Stream file bytes from 115 direct URL directly into MD4 eD2k hasher with strict timeouts and cancellation."""
        resolved = self._get_p115_client_for_storage(storage)
        if not resolved:
            return None
        client, api = resolved
        pickcode = str(getattr(fitem, "pickcode", "") or "").strip()
        if not pickcode and api is not None:
            detail = _call_with_timeout(
                lambda: api.get_item(Path(fitem.path)),
                timeout_sec=_CLOUD_JOB_TIMEOUT,
                label=f"获取 115 文件信息 ({fitem.name})",
            )
            if detail:
                pickcode = str(getattr(detail, "pickcode", "") or "").strip()
                if not int(getattr(fitem, "size", 0) or 0):
                    fitem.size = int(getattr(detail, "size", 0) or 0)
        if not pickcode:
            return None

        ua = str(getattr(settings, "USER_AGENT", "") or "Mozilla/5.0")
        download_info = _call_with_timeout(
            lambda: client.download_url(pickcode, user_agent=ua),
            timeout_sec=_CLOUD_JOB_TIMEOUT,
            label=f"获取 115 下载直链 ({fitem.name})",
        )
        download_url = download_info.geturl() if download_info else None
        if not download_url:
            return None

        headers = {"user-agent": ua}
        headers.update({str(k).lower(): str(v) for k, v in (download_info.get("headers") or {}).items()})

        import httpx
        timeout = httpx.Timeout(connect=15.0, read=60.0, write=30.0, pool=15.0)
        fsize = int(getattr(fitem, "size", 0) or 0)
        t_start = time.monotonic()
        last_ui = t_start
        done_bytes = 0
        buf = bytearray()
        final_hash = _md4()

        with httpx.stream("GET", download_url, headers=headers, timeout=timeout, follow_redirects=True) as resp:
            resp.raise_for_status()
            cl = resp.headers.get("content-length")
            if cl and cl.isdigit():
                fsize = int(cl)
            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                if self._cancelled(epoch):
                    raise InterruptedError("Cancelled")
                if not chunk:
                    continue
                done_bytes += len(chunk)
                if fsize < PART_SIZE and fsize > 0:
                    final_hash.update(chunk)
                else:
                    buf.extend(chunk)
                    while len(buf) >= PART_SIZE:
                        part_hash = _md4()
                        part_hash.update(buf[:PART_SIZE])
                        final_hash.update(part_hash.digest())
                        del buf[:PART_SIZE]
                now = time.monotonic()
                if now - last_ui >= 2.0:
                    last_ui = now
                    elapsed = max(0.1, now - t_start)
                    speed_mb = (done_bytes / (1024 * 1024)) / elapsed
                    pct = round((done_bytes / fsize * 100.0), 1) if fsize > 0 else 0.0
                    eta_s = int((fsize - done_bytes) / max(1.0, done_bytes / elapsed)) if fsize > done_bytes else 0
                    self._save_progress_snapshot({
                        "running": True, "label": "进行中", "mode": mode_label,
                        "target_path": f"[{storage}] {norm_path}",
                        "percent": round(((idx - 1) + (pct / 100.0)) / total_cnt * 100.0, 1),
                        "done_text": f"第 {idx}/{total_cnt} 个 ({pct}%)", "total_text": fitem.name,
                        "speed_text": f"流式 {speed_mb:.1f} MB/s",
                        "eta_text": f"{eta_s}s" if eta_s > 0 else "-",
                        "saved": saved, "skipped": 0, "failed": failed,
                        "processed_files": idx - 1, "total_files": total_cnt,
                        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    })

        if self._cancelled(epoch):
            raise InterruptedError("Cancelled")
        if fsize <= 0:
            fsize = done_bytes
        elif done_bytes != fsize:
            raise OSError(f"Incomplete stream read: {done_bytes}/{fsize}")
        if fsize >= PART_SIZE:
            tail_hash = _md4()
            tail_hash.update(buf)
            final_hash.update(tail_hash.digest())
        digest = final_hash.hexdigest()
        return (fitem.name, f"ed2k://|file|{quote(fitem.name, safe='')}|{fsize}|{digest}|/")

    def _run_cloud_job(self, data_path: Path, storage: str, norm_path: str, batch: bool, selected: str, epoch: int, extensions):
        status = "云盘计算任务未完成。"
        try:
            sc = StorageChain()
            if batch:
                raw_items = _call_with_timeout(
                    lambda: sc.list_files(FileItem(storage=storage, path=norm_path, type="dir"), recursion=False) or [],
                    timeout_sec=_CLOUD_JOB_TIMEOUT,
                    label=f"列出 {storage} 目录",
                )
                file_items = [it for it in raw_items if getattr(it, "type", "") != "dir" and matches_extension(it.name, extensions)]
                file_items.sort(key=lambda it: (it.name.casefold(), it.name))
            else:
                file_items = [FileItem(storage=storage, path=norm_path, name=PurePosixPath(norm_path).name, type="file")]
                try:
                    info = _call_with_timeout(
                        lambda: sc.get_file_item(storage=storage, path=Path(norm_path)),
                        timeout_sec=_CLOUD_JOB_TIMEOUT,
                        label=f"读取 {storage} 文件信息",
                    )
                    if info:
                        file_items = [info]
                except Exception:
                    pass

            total_cnt = len(file_items)
            if not total_cnt:
                status = "当前云盘目录没有匹配扩展名的文件。"
                self._save_progress_snapshot({
                    "running": False, "label": "已完成", "mode": "批量" if batch else "单文件",
                    "target_path": f"[{storage}] {norm_path}", "percent": 100.0,
                    "done_text": "0", "total_text": "0", "speed_text": "-", "eta_text": "-",
                    "saved": 0, "skipped": 0, "failed": 0, "processed_files": 0, "total_files": 0,
                    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })
                return

            saved, failed = 0, 0
            first = None
            report = None
            mode_label = "批量" if batch else "单文件"
            for idx, fitem in enumerate(file_items, start=1):
                if self._cancelled(epoch):
                    status = "任务已中断。"
                    return
                fsize = int(getattr(fitem, "size", 0) or 0)
                self._save_progress_snapshot({
                    "running": True, "label": "进行中", "mode": mode_label,
                    "target_path": f"[{storage}] {norm_path}",
                    "percent": round((idx - 1) / total_cnt * 100.0, 1),
                    "done_text": f"第 {idx}/{total_cnt} 个", "total_text": fitem.name,
                    "speed_text": "下载计算中", "eta_text": "-",
                    "saved": saved, "skipped": 0, "failed": failed,
                    "processed_files": idx - 1, "total_files": total_cnt,
                    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })
                row = None
                try:
                    # 1) 优先直连 115 URL 流式分块计算（零落盘、带超时、不阻塞 dispatcher）
                    row = self._stream_ed2k_from_115(
                        storage=storage, fitem=fitem, epoch=epoch, idx=idx,
                        total_cnt=total_cnt, mode_label=mode_label,
                        norm_path=norm_path, saved=saved, failed=failed,
                    )
                except InterruptedError:
                    status = "任务已中断。"
                    return
                except Exception as err:
                    logger.warning(f"ed2k生成助手: 115 流式计算失败 ({fitem.name}): {err}")
                    row = None

                # 2) 仅对 <= 2GB 小文件允许回退临时下载，防止大文件/原盘拖死 MoviePilot
                if row is None and 0 < fsize <= 2 * 1024 * 1024 * 1024:
                    try:
                        with tempfile.TemporaryDirectory(prefix="ed2k115_") as tmp_dir:
                            dl_path = _call_with_timeout(
                                lambda: sc.download_file(fitem, Path(tmp_dir)),
                                timeout_sec=_CLOUD_JOB_TIMEOUT,
                                label=f"临时下载 ({fitem.name})",
                            )
                            if dl_path and Path(dl_path).exists():
                                row = file_link(Path(dl_path), cancelled=lambda: self._cancelled(epoch), extensions=extensions)
                                if row:
                                    row = (fitem.name, row[1])
                    except Exception as err:
                        logger.warning(f"ed2k生成助手: 临时下载回退失败 ({fitem.name}): {err}")
                        row = None
                if row:
                    if report is None:
                        report = Report(data_path, None)
                    report.append(*row)
                    saved += 1
                    first = first or row
                    self._record_ed2k_item(mode=mode_label, name=row[0], size_bytes=fsize, ed2k=row[1], status="成功")
                else:
                    failed += 1
                    self._record_ed2k_item(mode=mode_label, name=fitem.name, size_bytes=fsize, ed2k="", status="失败")

            self._save_progress_snapshot({
                "running": False, "label": "已完成", "mode": mode_label,
                "target_path": f"[{storage}] {norm_path}", "percent": 100.0,
                "done_text": str(saved + failed), "total_text": str(total_cnt),
                "speed_text": "-", "eta_text": "-",
                "saved": saved, "skipped": 0, "failed": failed,
                "processed_files": saved + failed, "total_files": total_cnt,
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })
            if report and saved:
                self._report_choice = (report.filename, 1)
                status = f"云盘批量完成：成功 {saved}，失败 {failed}。" if batch else "已生成云盘文件 eD2k 并保存 Excel。"
                status = self._notify(selected, saved, first, report.path, status, batch)
            else:
                status = f"云盘计算失败（成功 {saved}，失败 {failed}）。"
        except Exception as err:
            status = f"云盘任务异常：{err}"
        finally:
            with self._state_lock:
                if not self._cancelled(epoch):
                    self._status = status
                _JOB_LOCK.release()

    def api_resume(self, request: ResumeChoice, _=Depends(get_current_active_superuser)):
        with self._state_lock:
            if not self._enabled:
                return _result(False, "请先启用插件。")
            try:
                with jobs.open_jobs(self.get_data_path()) as db:
                    job = jobs.get_job(db, request.job_id)
                if job is None:
                    return _result(False, "未找到可继续的任务。")
                path = checked_path(job["path"], directory=True) if job["batch"] else absolute_path(job["path"])
            except (OSError, ValueError, RuntimeError, sqlite3.Error):
                return _result(False, "原任务位置不可访问，请检查容器挂载。")
            return self._start_job(path, batch=bool(job["batch"]), job_id=request.job_id)

    def _start_job(self, path, *, batch, job_id=None):
        if not _JOB_LOCK.acquire(blocking=False):
            return _result(False, "已有 eD2k 任务在运行，请等完成后再试。")
        message = ("正在恢复中断任务。" if job_id is not None else
                   "正在读取当前目录，准备批量计算 eD2k。" if batch else "正在计算文件的 eD2k。")
        self._status = message
        self._cleanup_choice = None
        try:
            data_path = self.get_data_path()
            if job_id is None:
                with jobs.open_jobs(data_path, create=True) as db:
                    job_id = jobs.create_job(db, data_path, path, batch, _task_start())
            args = (data_path, job_id, self._selected, self._epoch, self._extensions,
                    self._skip_existing, self._workers)
            threading.Thread(target=self._generate, args=args, name="ed2k-file-notify", daemon=True).start()
        except (RuntimeError, OSError, ValueError, sqlite3.Error):
            _JOB_LOCK.release()
            self._status = "无法启动计算，请检查插件目录能否写入。"
            return _result(False, self._status)
        return _result(True, message)

    def _cancelled(self, epoch):
        with self._state_lock:
            return self._epoch != epoch or not self._enabled

    def _generate(self, data_path, job_id, selected, epoch, extensions, skip_existing, workers):
        status = "任务未能完成，可以从「任务状态」继续。"
        try:
            with jobs.open_jobs(data_path) as db:
                status = self._run_job(db, data_path, job_id, selected, epoch, extensions, skip_existing, workers)
        except DirectoryTooLarge:
            status = "目录条目过多，请进入更具体的子目录再批量生成。"
        except ImportError:
            status = "当前环境缺少 MD4 支持，请检查 pycryptodome 后继续任务。"
        except (OSError, ValueError, RuntimeError, sqlite3.Error, BadZipFile):
            status = "任务中断，已记录进度。请检查文件与插件存储后重试。"
        finally:
            with self._state_lock:
                if not self._cancelled(epoch):
                    self._status = status
                _JOB_LOCK.release()

    def _run_job(self, db, data_path, job_id, selected, epoch, extensions, skip_existing, workers):
        if self._cancelled(epoch):
            return "任务已中断。"
        job = jobs.get_job(db, job_id)
        if job is None:
            return "未找到可继续的任务。"
        if not job["planned"]:
            path = absolute_path(job["path"])
            targets = [path]
            if job["batch"]:
                directory = checked_path(str(path), directory=True)
                try:
                    targets = [directory / name for _, name in _directory_entries(
                        directory, include_dirs=False, extensions=extensions)]
                except DirectoryTooLarge:
                    jobs.finish(db, job_id)
                    raise
            jobs.plan_job(db, job_id, targets)
        items = jobs.job_items(db, job_id)
        rows = [(Path(item["path"]).name, item["link"]) for item in items if item["status"] == "written"]
        saved, skipped, failed = len(rows), 0, 0
        first = rows[0] if rows else None
        report = None
        last_prior = None
        if rows:
            report = Report(data_path, None, filename=job["report"])
            report.add_rows(rows)
            through = max(item["number"] for item in items if item["status"] == "written")
            try:
                current = report_stamp(data_path, report.filename)
            except (OSError, ValueError, RuntimeError):
                current = None
            if through != job["published_through"] or not current or current != job["report_stamp"]:
                with self._state_lock:
                    if self._cancelled(epoch):
                        return "任务已中断。"
                    report.write()
                    jobs.mark_published(db, job_id, through, report_stamp(data_path, report.filename))
        pending = []
        for item in items:
            if self._cancelled(epoch):
                return "任务已中断。"
            if item["status"] == "written":
                continue
            if item["status"] == "skipped":
                skipped += 1
                last_prior = item["prior_report"]
                continue
            if item["status"] == "failed":
                failed += 1
                continue
            number, path = item["number"], item["path"]
            try:
                stamp = file_stamp(path, extensions=extensions)
                prior = jobs.existing_report(db, data_path, path, stamp) if skip_existing else None
            except (OSError, ValueError, RuntimeError):
                jobs.record(db, job_id, number, "failed")
                failed += 1
                continue
            if prior:
                jobs.record(db, job_id, number, "skipped", prior_report=prior)
                skipped += 1
                last_prior = prior
            else:
                pending.append((number, path, stamp, int(stamp.split(":", 1)[0])))
        tracker = _Progress(self, epoch, {number: size for number, _, _, size in pending},
                            saved=saved, skipped=skipped, failed=failed,
                            total_files=len(items), target_path=str(job["path"]), batch=bool(job["batch"]))
        tracker.completed()
        abort = threading.Event()
        mode_label = "批量" if job["batch"] else "单文件"

        def hash_one(target):
            number, path, stamp, _ = target
            try:
                row = file_link(
                    path, cancelled=lambda: abort.is_set() or self._cancelled(epoch),
                    progress=tracker.callback(number), extensions=extensions,
                )
                if stamp != file_stamp(path, extensions=extensions):
                    row = None
                return number, stamp, row
            except InterruptedError:
                return number, stamp, "cancelled"
            except (OSError, ValueError, RuntimeError, UnicodeError):
                return number, stamp, None

        queue = iter(pending)
        futures = {}
        executor = ThreadPoolExecutor(max_workers=min(workers, len(pending)) or 1,
                                      thread_name_prefix="ed2k-hash")
        try:
            for target in list(pending)[:workers]:
                futures[executor.submit(hash_one, target)] = target
                next(queue)
            while futures:
                if self._cancelled(epoch):
                    abort.set()
                    return "任务已中断。"
                completed, _ = wait(futures, timeout=1, return_when=FIRST_COMPLETED)
                for future in completed:
                    target = futures.pop(future)
                    number, stamp, row = future.result()
                    _, t_path, _, t_size = target
                    if row == "cancelled":
                        if self._cancelled(epoch):
                            abort.set()
                            return "任务已中断。"
                        row = None
                    with self._state_lock:
                        if self._cancelled(epoch):
                            abort.set()
                            return "任务已中断。"
                        if row:
                            jobs.record(db, job_id, number, "written", stamp=stamp, link=row[1])
                            if report is None:
                                report = Report(data_path, None, filename=job["report"])
                            report.append(*row)
                            jobs.mark_published(db, job_id, number, report_stamp(data_path, report.filename))
                            saved += 1
                            first = first or row
                            self._record_ed2k_item(mode=mode_label, name=row[0], size_bytes=t_size, ed2k=row[1], status="成功")
                        else:
                            jobs.record(db, job_id, number, "failed")
                            failed += 1
                            self._record_ed2k_item(mode=mode_label, name=Path(t_path).name, size_bytes=t_size, ed2k="", status="失败")
                    tracker.completed(saved=saved, skipped=skipped, failed=failed)
                    try:
                        target = next(queue)
                    except StopIteration:
                        continue
                    futures[executor.submit(hash_one, target)] = target
        except Exception:
            abort.set()
            raise
        finally:
            if abort.is_set():
                for future in futures:
                    future.cancel()
            executor.shutdown(wait=True, cancel_futures=True)
        with self._state_lock:
            if self._cancelled(epoch):
                return "任务已中断。"
            jobs.finish(db, job_id)
            total_cnt = len(items)
            self._save_progress_snapshot({
                "running": False,
                "label": "已完成" if total_cnt > 0 else "空闲",
                "mode": mode_label,
                "target_path": str(job["path"]),
                "percent": 100.0 if total_cnt > 0 else 0.0,
                "done_text": str(saved + skipped + failed),
                "total_text": str(total_cnt),
                "speed_text": "-",
                "eta_text": "-",
                "saved": saved,
                "skipped": skipped,
                "failed": failed,
                "processed_files": saved + skipped + failed,
                "total_files": total_cnt,
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })
            if not items:
                return "当前目录没有匹配扩展名的文件（不包含子目录）。"
            if not saved and last_prior:
                self._report_choice = (last_prior, 1)
            if job["batch"]:
                status = f"批量完成：成功 {saved}，未生成 {failed}，已跳过 {skipped}。"
            elif saved:
                status = "已生成 eD2k 并保存 Excel。"
            elif skipped:
                return "文件未变更，已跳过。可在「历史 Excel」下载原报表。"
            else:
                return "计算失败：文件无法完整读取或正在变化。"
            if not saved:
                return status + (" 可在「历史 Excel」下载原报表。" if skipped else "")
            self._report_choice = (report.filename, 1)
            return self._notify(selected, saved, first, report.path, status, bool(job["batch"]))

    def _notify(self, selected, count, first, path, status, batch):
        target = self._active_channel(selected)
        if not target or not target[1]:
            return status + " 未配置可用通知渠道，可直接下载 Excel。"
        channel = target[0]
        text = status + " 可在插件的「查看数据」下载 Excel。"
        attachment = {}
        if count == 1:
            name, link = first
            text = (f"{status}\n" if batch else "") + f"文件名：{name}\neD2k：{link}"
        elif channel.name in _ATTACHMENT_CHANNELS:
            attachment = {"file_path": str(path), "file_name": path.name}
        else:
            status += " 所选渠道不支持附件，改发摘要。"
        try:
            self.post_message(channel=channel, source=selected, mtype=MessageType.Plugin,
                              title="eD2k 批量结果" if batch else "eD2k 链接已生成", text=text, parse_mode="plain",
                              save_history=False, **attachment)
        except Exception:
            return status + " 通知提交失败，仍可下载 Excel。"
        return status + f" 已向「{selected}」提交{' Excel 附件' if attachment else '通知'}，实际送达以渠道为准。"

    def get_page(self):
        with self._state_lock:
            enabled, view, status = self._enabled, self._view, self._status
            extensions, choice = self._extensions, self._report_choice
            cleanup = self._cleanup_choice
            roots = self._roots() if enabled else ()
        running = enabled and _JOB_LOCK.locked()
        return [
            _card("任务状态", "mdi-progress-clock", [
                {"component": "div", "props": {"class": "d-flex align-center flex-wrap ga-2 mb-2"}, "content": [
                    {"component": "VChip", "props": {"size": "small", "variant": "tonal",
                                                     "color": "warning" if running else "success" if enabled else "grey"},
                     "text": "计算中" if running else "已启用" if enabled else "未启用"},
                    _button("刷新计算状态", "status"),
                ]},
                {"component": "VAlert", "props": {"type": "info", "variant": "tonal", "density": "compact"},
                 "text": status if enabled else "启用插件后可生成新报表；仍可下载已有报表。"},
                *(self._resume_actions() if enabled and not running else ()),
            ]),
            _card("历史 Excel", "mdi-file-excel-outline", self._history(*choice, cleanup=cleanup, running=running)),
            _card("本地文件", "mdi-folder-open-outline", self._file_browser(roots, view, extensions, running))
            if enabled else _card("本地文件", "mdi-folder-open-outline", [{"component": "p", "text": "请先启用插件。"}]),
        ]

    def _resume_actions(self):
        try:
            with jobs.open_jobs(self.get_data_path()) as db:
                records = jobs.unfinished(db)
        except (OSError, ValueError, RuntimeError, sqlite3.Error):
            return [{"component": "p", "props": {"class": "mt-2"}, "text": "无法读取任务进度，请检查插件数据目录。"}]
        result = []
        for job in records:
            button = _button("继续中断任务", "resume", job_id=job["id"])
            button["props"].update(color="primary", prependIcon="mdi-play", size="small")
            start = datetime.fromisoformat(job["started"]).strftime("%Y-%m-%d %H:%M:%S")
            detail = (f"还剩 {job['remaining']}/{job['total']} 个文件待处理" if job["remaining"] else
                      "等待完成报表" if job["planned"] else "尚未扫描文件")
            result.append({"component": "div", "props": {"class": "border-b mt-2 py-1 d-flex flex-wrap align-center ga-2"},
                           "content": [
                               {"component": "div", "props": {"class": "text-body-2", "style": {"overflowWrap": "anywhere"}},
                                "text": f"{start} · {job['path']} · {detail}"},
                               button,
                           ]})
        return result

    def _history(self, selected, page, *, cleanup, running):
        try:
            directory = self.get_data_path()
            names = report_names(directory)
        except (OSError, ValueError, RuntimeError):
            return [{"component": "p", "text": "报表目录暂不可读。"}]
        if not names:
            return [{"component": "p", "text": "还没有报表。生成第一个 eD2k 后，Excel 会自动出现在这里。"}]
        selected = selected if selected in names else names[0]
        pages = (len(names) + _REPORT_PAGE_SIZE - 1) // _REPORT_PAGE_SIZE
        page = min(page, pages)
        result = [{"component": "p", "props": {"class": "text-medium-emphasis mb-2"},
                   "text": f"共 {len(names)} 份 · 第 {page}/{pages} 页。选择报表后点击下载；运行中的任务可下载已写入的记录。"}]
        choices = []
        for filename in names[(page - 1) * _REPORT_PAGE_SIZE:page * _REPORT_PAGE_SIZE]:
            button = _button(filename, "select_report", filename=filename, page=page)
            button["props"].update({"size": "small", "aria-pressed": filename == selected,
                                    "prependIcon": "mdi-check" if filename == selected else "mdi-file-excel-outline"})
            if filename == selected:
                button["props"]["color"] = "primary"
            choices.append(button)
        result.append({"component": "div", "props": {"class": "d-flex flex-wrap"}, "content": choices})
        nav = []
        if page > 1:
            nav.append(_button("上一页报表", "select_report", page=page - 1))
        if page < pages:
            nav.append(_button("下一页报表", "select_report", page=page + 1))
        if nav:
            result.append({"component": "div", "content": nav})
        try:
            payload = b64encode(read_report(directory, selected)).decode("ascii")
        except (OSError, ValueError, RuntimeError):
            return result + [{"component": "p", "text": "所选报表暂不可下载，请刷新或选择其他报表。"}]
        cleanup_button = _button("清理所选 Excel", "cleanup_report", filename=selected, action="prepare")
        try:
            with jobs.open_jobs(directory) as db:
                protected = jobs.report_in_use(db, selected)
        except (OSError, ValueError, RuntimeError, sqlite3.Error):
            protected = True
        cleanup_button["props"].update(color="error", prependIcon="mdi-trash-can-outline", disabled=running or protected)
        if protected:
            result.append({"component": "p", "props": {"class": "text-caption"},
                           "text": "报表仍可能被未完成的任务使用，暂不能清理。"})
        result += [
            {"component": "VDivider", "props": {"class": "my-3"}},
            {"component": "div", "props": {"class": "d-flex align-center flex-wrap ga-2"}, "content": [
                {"component": "a", "props": {
                    "href": f"data:{MIME};base64,{payload}", "download": selected,
                    "class": "v-btn v-btn--variant-tonal text-primary rounded px-4",
                }, "text": "下载所选 Excel"},
                cleanup_button,
                {"component": "span", "props": {"class": "text-caption", "style": {"overflowWrap": "anywhere"}},
                 "text": selected},
            ]},
        ]
        if cleanup and cleanup[0] == selected and not running:
            confirm = _button("确认删除", "cleanup_report", filename=selected, action="confirm")
            confirm["props"]["color"] = "error"
            result += [
                {"component": "VAlert", "props": {"type": "warning", "variant": "tonal", "class": "mt-2"},
                 "text": f"将永久删除 {selected}，不删除源文件。以后遇到该报表中的文件时可能需要重新计算。"},
                confirm,
                _button("取消", "cleanup_report", filename=selected, action="cancel"),
            ]
        return result

    def _file_browser(self, roots, view, extensions, running):
        if not roots:
            return [{"component": "p", "text": "没有可访问的目录，请检查插件设置和容器挂载。"}]
        result = [
            {"component": "p", "props": {"class": "text-medium-emphasis mb-2"},
             "text": "选择本地目录。仅显示符合设置扩展名的文件；批量处理不进入子目录。"},
            {"component": "div", "props": {"class": "d-flex flex-wrap"},
             "content": [_button(str(root), "browse", path=str(root)) for root in roots]},
        ]
        if not view:
            return result
        path, page = view
        try:
            path = checked_path(str(path), roots, directory=True)
            root = matching_root(path, roots)
            children = _directory_entries(path, include_dirs=True, extensions=extensions)
        except DirectoryTooLarge:
            return result + [{"component": "p", "text": "此目录过大；请配置更具体的子目录后再浏览。"}]
        except (ValueError, OSError, RuntimeError):
            return result + [{"component": "p", "text": "此目录暂不可访问。"}]
        pages = max(1, (len(children) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        page = min(page, pages)
        result.append({"component": "VDivider", "props": {"class": "my-3"}})
        result.append({"component": "p", "props": {"class": "text-body-2", "style": {"overflowWrap": "anywhere"}},
                       "text": f"{path} · 第 {page}/{pages} 页"})
        nav = []
        if path != root:
            nav.append(_button("上一级", "browse", path=str(path.parent)))
        file_count = sum(is_file for is_file, _ in children)
        if file_count:
            batch = _button(f"批量生成本目录 eD2k（{file_count} 个文件）", "generate_batch", path=str(path))
            batch["props"].update(color="primary", disabled=running)
            nav.append(batch)
        if page > 1:
            nav.append(_button("上一页", "browse", path=str(path), page=page - 1))
        if page < pages:
            nav.append(_button("下一页", "browse", path=str(path), page=page + 1))
        result.append({"component": "div", "props": {"class": "d-flex flex-wrap mb-2"}, "content": nav})
        if not children:
            result.append({"component": "p", "text": "当前目录没有子目录或匹配扩展名的文件。"})
        for is_file, name in children[(page - 1) * _PAGE_SIZE:page * _PAGE_SIZE]:
            child = str(path / name)
            if is_file:
                action = _button("生成 eD2k", "generate", storage="local", type="file", path=child)
                action["props"].update(disabled=running, size="small")
                result.append({"component": "div", "props": {"class": "d-flex flex-wrap align-center justify-space-between border-b py-1"}, "content": [
                    {"component": "span", "props": {"class": "text-body-2", "style": {"overflowWrap": "anywhere"}},
                     "text": name},
                    action,
                ]})
            else:
                result.append({"component": "div", "content": [_button("📁 " + name, "browse", path=child)]})
        return result
