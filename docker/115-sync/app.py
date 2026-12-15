import json
import logging
import os
import shutil
import threading
import time
import xml.etree.ElementTree as ET
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, unquote, urlparse

import requests
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

CONFIG_DIR = Path(os.environ.get("CONFIG_DIR", "/config"))
CONFIG_FILE = CONFIG_DIR / "config.json"
STATE_FILE = CONFIG_DIR / "state.json"

DEFAULT_EXCLUDES = ("@eaDir", ".DS_Store", "Thumbs.db", ".tmp", ".!qB", ".part", ".downloading")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("115-sync")

_LOG_BUFFER: deque[str] = deque(maxlen=300)
_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_RUNNING = False
_SCHEDULER = BackgroundScheduler(timezone=os.environ.get("TZ", "Asia/Shanghai"))


def log_msg(level: str, msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{level}] {msg}"
    _LOG_BUFFER.append(line)
    if level == "ERROR":
        logger.error(msg)
    elif level == "WARN":
        logger.warning(msg)
    else:
        logger.info(msg)


def default_config() -> Dict[str, Any]:
    return {
        "enabled": True,
        "conn_mode": "webdav",
        "sync_direction": "upload",
        "sync_pairs": "/local/downloads/LTX => /115/LTX",
        "webdav_url": "http://127.0.0.1:19798/dav",
        "webdav_user": "",
        "webdav_pass": "",
        "cron": "",
        "include_exts": "",
        "exclude_keywords": "",
        "file_delay": 0.5,
        "skip_existing": True,
        "delete_source": False,
        "dry_run": False,
        "notify_tg": False,
        "tg_bot_token": "",
        "tg_chat_id": "",
    }


def load_config() -> Dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg = default_config()
    if CONFIG_FILE.exists():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                cfg.update(saved)
        except Exception as e:
            log_msg("WARN", f"读取配置文件失败: {e}")
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"summary": {}, "records": []}


def save_state(state: Dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def format_size(size_bytes: int) -> str:
    if size_bytes <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    val = float(size_bytes)
    for u in units:
        if val < 1024 or u == units[-1]:
            return f"{val:.2f} {u}"
        val /= 1024.0
    return f"{size_bytes} B"


def parse_pairs(raw: str) -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    for line in str(raw or "").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        sep = "=>" if "=>" in s else ("->" if "->" in s else ("|" if "|" in s else ""))
        if not sep:
            continue
        left, right = s.split(sep, 1)
        l_clean = left.strip().rstrip("/") or "/"
        r_clean = right.strip().rstrip("/") or "/"
        if l_clean and r_clean:
            pairs.append((l_clean, r_clean))
    return pairs


def is_excluded(rel_path: str, extra_excludes: List[str], include_exts: set[str]) -> bool:
    parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
    for p in parts:
        if p in DEFAULT_EXCLUDES:
            return True
        if any(p.endswith(suf) for suf in (".tmp", ".!qB", ".part", ".downloading")):
            return True
        low_p = p.lower()
        if any(ex in low_p for ex in extra_excludes):
            return True
    if include_exts:
        ext = Path(rel_path).suffix.lower().lstrip(".")
        if ext not in include_exts:
            return True
    return False


def send_tg_notify(cfg: Dict[str, Any], text: str) -> None:
    if not bool(cfg.get("notify_tg")):
        return
    token = str(cfg.get("tg_bot_token") or "").strip()
    chat_id = str(cfg.get("tg_chat_id") or "").strip()
    if not token or not chat_id:
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=15,
        )
        if r.status_code != 200:
            log_msg("WARN", f"TG 通知发送失败: HTTP {r.status_code}")
    except Exception as e:
        log_msg("WARN", f"TG 通知发送异常: {e}")


# ------------------------------------------------------------------
# WebDAV Helpers
# ------------------------------------------------------------------
def dav_url(base: str, remote_path: str) -> str:
    clean = "/" + str(remote_path or "").strip("/")
    encoded = "/".join(quote(seg, safe="") for seg in clean.split("/") if seg)
    return f"{base}/{encoded}" if encoded else f"{base}/"


def dav_ensure_dir(sess: requests.Session, base: str, remote_dir: str) -> bool:
    parts = [p for p in str(remote_dir or "").strip("/").split("/") if p]
    cur = ""
    for p in parts:
        cur = f"{cur}/{p}"
        try:
            r = sess.request("MKCOL", dav_url(base, cur) + "/", timeout=15)
            if r.status_code not in (200, 201, 204, 301, 405):
                return False
        except Exception as e:
            log_msg("WARN", f"WebDAV 创建目录失败 ({cur}): {e}")
            return False
    return True


def dav_head_size(sess: requests.Session, base: str, remote_file: str) -> Optional[int]:
    try:
        r = sess.head(dav_url(base, remote_file), timeout=15, allow_redirects=True)
        if r.status_code == 200:
            cl = r.headers.get("Content-Length")
            return int(cl) if cl and cl.isdigit() else 0
    except Exception:
        pass
    return None


def dav_list_files_recursive(sess: requests.Session, base: str, remote_root: str) -> List[Tuple[str, int]]:
    results: List[Tuple[str, int]] = []
    root_clean = "/" + str(remote_root or "").strip("/")
    base_prefix = urlparse(base).path.rstrip("/")
    queue = [root_clean]
    visited: set[str] = set()
    while queue and not _STOP_EVENT.is_set():
        cur_dir = queue.pop(0)
        if cur_dir in visited:
            continue
        visited.add(cur_dir)
        try:
            r = sess.request("PROPFIND", dav_url(base, cur_dir) + "/", headers={"Depth": "1"}, timeout=30)
            if r.status_code not in (200, 207):
                log_msg("WARN", f"WebDAV 列目录失败 ({cur_dir}): HTTP {r.status_code}")
                continue
            tree = ET.fromstring(r.content)
            for resp in tree.findall(".//{DAV:}response"):
                href_el = resp.find("{DAV:}href")
                if href_el is None or not href_el.text:
                    continue
                href_path = unquote(urlparse(href_el.text).path)
                if base_prefix and href_path.startswith(base_prefix):
                    href_path = href_path[len(base_prefix):]
                href_clean = "/" + href_path.strip("/")
                if href_clean.rstrip("/") == cur_dir.rstrip("/"):
                    continue
                if resp.find(".//{DAV:}collection") is not None:
                    queue.append(href_clean)
                else:
                    size_el = resp.find(".//{DAV:}getcontentlength")
                    sz = int(size_el.text) if (size_el is not None and size_el.text and size_el.text.isdigit()) else 0
                    rel = href_clean[len(root_clean):].lstrip("/") if href_clean.startswith(root_clean) else href_clean.lstrip("/")
                    if rel:
                        results.append((rel, sz))
        except Exception as e:
            log_msg("WARN", f"WebDAV 遍历异常 ({cur_dir}): {e}")
    return results


# ------------------------------------------------------------------
# Core Sync Runner
# ------------------------------------------------------------------
def run_sync(trigger: str = "manual") -> None:
    global _RUNNING
    if not _LOCK.acquire(blocking=False):
        log_msg("INFO", "已有同步任务运行中，跳过本次触发")
        return
    _RUNNING = True
    _STOP_EVENT.clear()
    try:
        cfg = load_config()
        pairs = parse_pairs(cfg.get("sync_pairs", ""))
        if not pairs:
            log_msg("WARN", "未配置同步目录规则（格式：本地目录 => 115目录）")
            return

        conn_mode = str(cfg.get("conn_mode") or "webdav").lower()
        direction = str(cfg.get("sync_direction") or "upload").lower()
        dry_run = bool(cfg.get("dry_run", False))
        skip_existing = bool(cfg.get("skip_existing", True))
        delete_source = bool(cfg.get("delete_source", False))
        file_delay = max(0.0, float(cfg.get("file_delay") or 0.5))

        include_exts = {
            x.strip().lower().lstrip(".")
            for x in str(cfg.get("include_exts") or "").replace("，", ",").split(",")
            if x.strip()
        }
        extra_excludes = [
            x.strip().lower()
            for x in str(cfg.get("exclude_keywords") or "").replace("，", ",").split(",")
            if x.strip()
        ]

        webdav_base = ""
        sess: Optional[requests.Session] = None
        if conn_mode == "webdav":
            webdav_base = str(cfg.get("webdav_url") or "").strip().rstrip("/")
            if webdav_base and not webdav_base.startswith(("http://", "https://")):
                webdav_base = f"http://{webdav_base}"
            if not webdav_base:
                log_msg("ERROR", "WebDAV 模式未填写 WebDAV 地址")
                return
            sess = requests.Session()
            u, p = str(cfg.get("webdav_user") or "").strip(), str(cfg.get("webdav_pass") or "")
            if u or p:
                sess.auth = (u, p)

        synced_count = 0
        skipped_count = 0
        failed_count = 0
        synced_bytes = 0
        records: List[Dict[str, Any]] = []

        log_msg("INFO", f"开始同步 ({trigger}) | 模式={conn_mode} | 方向={direction} | 试运行={dry_run}")

        for local_root, remote_root in pairs:
            if _STOP_EVENT.is_set():
                break

            if direction == "upload":
                if not Path(local_root).exists():
                    log_msg("WARN", f"本地目录不存在，跳过: {local_root}")
                    continue
                for root_dir, _, files in os.walk(local_root):
                    if _STOP_EVENT.is_set():
                        break
                    for fname in sorted(files):
                        if _STOP_EVENT.is_set():
                            break
                        src_file = Path(root_dir) / fname
                        rel = os.path.relpath(str(src_file), local_root).replace("\\", "/")
                        if is_excluded(rel, extra_excludes, include_exts):
                            continue
                        try:
                            src_size = src_file.stat().st_size
                        except Exception:
                            continue

                        if conn_mode == "local":
                            dst_file = Path(remote_root) / rel
                            if skip_existing and dst_file.exists():
                                try:
                                    if dst_file.stat().st_size == src_size:
                                        skipped_count += 1
                                        continue
                                except Exception:
                                    pass
                            if dry_run:
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "试运行命中"})
                                continue
                            try:
                                dst_file.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(str(src_file), str(dst_file))
                                synced_count += 1
                                synced_bytes += src_size
                                if delete_source:
                                    src_file.unlink(missing_ok=True)
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "已同步"})
                                log_msg("INFO", f"上传完成: {rel} ({format_size(src_size)})")
                            except Exception as e:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "失败"})
                                log_msg("ERROR", f"复制失败 ({rel}): {e}")
                        else:
                            assert sess is not None
                            remote_file = f"{remote_root.rstrip('/')}/{rel}"
                            if skip_existing:
                                r_size = dav_head_size(sess, webdav_base, remote_file)
                                if r_size is not None and r_size == src_size:
                                    skipped_count += 1
                                    continue
                            if dry_run:
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "试运行命中"})
                                continue
                            dav_ensure_dir(sess, webdav_base, str(Path(remote_file).parent).replace("\\", "/"))
                            try:
                                with open(src_file, "rb") as fp:
                                    ur = sess.put(dav_url(webdav_base, remote_file), data=fp, timeout=600)
                                if ur.status_code in (200, 201, 204):
                                    synced_count += 1
                                    synced_bytes += src_size
                                    if delete_source:
                                        src_file.unlink(missing_ok=True)
                                    records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "已同步"})
                                    log_msg("INFO", f"WebDAV 上传完成: {rel} ({format_size(src_size)})")
                                else:
                                    failed_count += 1
                                    records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": f"HTTP {ur.status_code}"})
                                    log_msg("WARN", f"WebDAV 上传失败 ({rel}): HTTP {ur.status_code}")
                            except Exception as e:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "失败"})
                                log_msg("ERROR", f"WebDAV 上传异常 ({rel}): {e}")

                        if file_delay > 0 and not dry_run:
                            time.sleep(file_delay)
            else:
                if conn_mode == "local":
                    if not Path(remote_root).exists():
                        log_msg("WARN", f"CD2 挂载目录不存在，跳过: {remote_root}")
                        continue
                    for root_dir, _, files in os.walk(remote_root):
                        if _STOP_EVENT.is_set():
                            break
                        for fname in sorted(files):
                            if _STOP_EVENT.is_set():
                                break
                            src_file = Path(root_dir) / fname
                            rel = os.path.relpath(str(src_file), remote_root).replace("\\", "/")
                            if is_excluded(rel, extra_excludes, include_exts):
                                continue
                            try:
                                src_size = src_file.stat().st_size
                            except Exception:
                                continue
                            dst_file = Path(local_root) / rel
                            if skip_existing and dst_file.exists():
                                try:
                                    if dst_file.stat().st_size == src_size:
                                        skipped_count += 1
                                        continue
                                except Exception:
                                    pass
                            if dry_run:
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "试运行命中"})
                                continue
                            try:
                                dst_file.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(str(src_file), str(dst_file))
                                synced_count += 1
                                synced_bytes += src_size
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "已同步"})
                                log_msg("INFO", f"下载完成: {rel} ({format_size(src_size)})")
                            except Exception as e:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "失败"})
                                log_msg("ERROR", f"下载失败 ({rel}): {e}")
                            if file_delay > 0:
                                time.sleep(file_delay)
                else:
                    assert sess is not None
                    for rel, src_size in dav_list_files_recursive(sess, webdav_base, remote_root):
                        if _STOP_EVENT.is_set():
                            break
                        if is_excluded(rel, extra_excludes, include_exts):
                            continue
                        dst_file = Path(local_root) / rel
                        if skip_existing and dst_file.exists():
                            try:
                                if dst_file.stat().st_size == src_size:
                                    skipped_count += 1
                                    continue
                            except Exception:
                                pass
                        if dry_run:
                            synced_count += 1
                            synced_bytes += src_size
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "试运行命中"})
                            continue
                        try:
                            dst_file.parent.mkdir(parents=True, exist_ok=True)
                            with sess.get(dav_url(webdav_base, f"{remote_root.rstrip('/')}/{rel}"), stream=True, timeout=600) as gr:
                                if gr.status_code != 200:
                                    failed_count += 1
                                    records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": f"HTTP {gr.status_code}"})
                                    continue
                                with open(dst_file, "wb") as fp:
                                    for chunk in gr.iter_content(chunk_size=1024 * 1024):
                                        if _STOP_EVENT.is_set():
                                            break
                                        if chunk:
                                            fp.write(chunk)
                            synced_count += 1
                            synced_bytes += src_size
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "已同步"})
                            log_msg("INFO", f"WebDAV 下载完成: {rel} ({format_size(src_size)})")
                        except Exception as e:
                            failed_count += 1
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "失败"})
                            log_msg("ERROR", f"WebDAV 下载异常 ({rel}): {e}")
                        if file_delay > 0:
                            time.sleep(file_delay)

        summary = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trigger": trigger,
            "direction": "本地 → 115" if direction == "upload" else "115 → 本地",
            "synced": synced_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "size_str": format_size(synced_bytes),
        }
        save_state({"summary": summary, "records": records[:200]})
        log_msg("INFO", f"同步完成 | 已同步={synced_count} ({summary['size_str']}) | 跳过={skipped_count} | 失败={failed_count}")

        if trigger == "manual" or synced_count > 0 or failed_count > 0:
            send_tg_notify(
                cfg,
                f"☁️ 115同步助手{'（试运行）' if dry_run else ''}\n"
                f"方向：{summary['direction']}\n"
                f"──────────────────\n"
                f"• 已同步：{synced_count} 个（{summary['size_str']}）\n"
                f"• 跳过：{skipped_count} 个\n"
                f"• 失败：{failed_count} 个",
            )
    finally:
        _RUNNING = False
        _LOCK.release()


def reload_scheduler(cfg: Dict[str, Any]) -> None:
    _SCHEDULER.remove_all_jobs()
    cron_expr = str(cfg.get("cron") or "").strip()
    if bool(cfg.get("enabled", True)) and cron_expr:
        try:
            _SCHEDULER.add_job(
                run_sync,
                CronTrigger.from_crontab(cron_expr),
                kwargs={"trigger": "cron"},
                id="sync-115-cron",
                replace_existing=True,
            )
            log_msg("INFO", f"已更新定时任务 Cron: {cron_expr}")
        except Exception as e:
            log_msg("ERROR", f"Cron 表达式无效 ({cron_expr}): {e}")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cfg = load_config()
    _SCHEDULER.start()
    reload_scheduler(cfg)
    log_msg("INFO", "115同步助手已启动 (port 18115)")
    yield
    _STOP_EVENT.set()
    _SCHEDULER.shutdown(wait=False)


app = FastAPI(title="115同步助手", lifespan=lifespan)


class ConfigPayload(BaseModel):
    enabled: bool = True
    conn_mode: str = "webdav"
    sync_direction: str = "upload"
    sync_pairs: str = ""
    webdav_url: str = ""
    webdav_user: str = ""
    webdav_pass: str = ""
    cron: str = ""
    include_exts: str = ""
    exclude_keywords: str = ""
    file_delay: float = 0.5
    skip_existing: bool = True
    delete_source: bool = False
    dry_run: bool = False
    notify_tg: bool = False
    tg_bot_token: str = ""
    tg_chat_id: str = ""


@app.get("/api/status")
def api_status():
    return {
        "running": _RUNNING,
        "config": load_config(),
        "state": load_state(),
        "logs": list(_LOG_BUFFER)[-80:],
    }


@app.post("/api/config")
def api_save_config(payload: ConfigPayload):
    cfg = payload.model_dump()
    save_config(cfg)
    reload_scheduler(cfg)
    return {"ok": True, "message": "配置已保存"}


@app.post("/api/run")
def api_run():
    if _RUNNING:
        return {"ok": False, "message": "任务正在运行中"}
    threading.Thread(target=run_sync, kwargs={"trigger": "manual"}, daemon=True).start()
    return {"ok": True, "message": "已在后台启动同步任务"}


@app.post("/api/stop")
def api_stop():
    _STOP_EVENT.set()
    log_msg("WARN", "收到手动停止指令，正在安全中止...")
    return {"ok": True, "message": "已发送停止信号"}


@app.get("/", response_class=HTMLResponse)
def index():
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>115同步助手 - 飞牛NAS</title>
<style>
  :root { --bg:#0b1120; --card:#111a2e; --border:#1f2d4d; --text:#e2e8f0; --muted:#94a3b8; --accent:#38bdf8; --ok:#22c55e; --warn:#f59e0b; --err:#ef4444; }
  *{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;padding:20px}
  .wrap{max-width:1080px;margin:0 auto}
  .header{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px;flex-wrap:wrap;gap:12px}
  .title{font-size:22px;font-weight:700;display:flex;align-items:center;gap:10px}
  .badge{font-size:12px;padding:3px 10px;border-radius:999px;background:#172542;color:var(--accent);border:1px solid var(--border)}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:16px}
  .stat{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:14px}
  .stat .k{font-size:12px;color:var(--muted)} .stat .v{font-size:20px;font-weight:700;margin-top:4px}
  .card{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px;margin-bottom:16px}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
  label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px}
  input,select,textarea{width:100%;background:#0a1020;border:1px solid var(--border);color:var(--text);border-radius:8px;padding:9px 11px;font-size:13px;outline:none}
  input:focus,select:focus,textarea:focus{border-color:var(--accent)}
  .checks{display:flex;flex-wrap:wrap;gap:18px;margin-top:14px}
  .chk{display:flex;align-items:center;gap:7px;font-size:13px;cursor:pointer}
  .chk input{width:auto}
  .btns{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
  button{border:none;border-radius:8px;padding:9px 16px;font-size:13px;font-weight:600;cursor:pointer}
  .btn-primary{background:var(--accent);color:#06121f}
  .btn-ok{background:var(--ok);color:#052010}
  .btn-err{background:var(--err);color:#fff}
  .btn-ghost{background:#1b2844;color:var(--text)}
  .logs{background:#070b15;border:1px solid var(--border);border-radius:8px;padding:12px;font-family:ui-monospace,monospace;font-size:12px;max-height:240px;overflow:auto;white-space:pre-wrap;line-height:1.5;color:#cbd5e1}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--border)}
  th{color:var(--muted);font-weight:600}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div class="title">☁️ 115同步助手 <span class="badge" id="runBadge">空闲</span></div>
    <div id="toast" style="font-size:13px;color:var(--accent)"></div>
  </div>
  <div class="stats">
    <div class="stat"><div class="k">运行状态</div><div class="v" id="stStatus">空闲</div></div>
    <div class="stat"><div class="k">本次已同步</div><div class="v" id="stSynced">0 个</div></div>
    <div class="stat"><div class="k">跳过已存在</div><div class="v" id="stSkipped">0 个</div></div>
    <div class="stat"><div class="k">失败数</div><div class="v" id="stFailed">0 个</div></div>
  </div>
  <div class="card">
    <div class="grid">
      <div><label>CD2 连接方式</label><select id="conn_mode"><option value="webdav">CD2 WebDAV 远程接口（免挂载）</option><option value="local">CD2 本地挂载目录</option></select></div>
      <div><label>同步方向</label><select id="sync_direction"><option value="upload">本地目录 → 115 网盘</option><option value="download">115 网盘 → 本地目录</option></select></div>
      <div><label>定时 Cron（留空仅手动）</label><input id="cron" placeholder="例如：0 */1 * * *" /></div>
      <div><label>WebDAV 地址（WebDAV 模式）</label><input id="webdav_url" placeholder="http://127.0.0.1:19798/dav" /></div>
      <div><label>WebDAV 用户名</label><input id="webdav_user" placeholder="admin" /></div>
      <div><label>WebDAV 密码</label><input id="webdav_pass" type="password" /></div>
      <div><label>仅同步扩展名（逗号分隔，留空全部）</label><input id="include_exts" placeholder="mp4,mkv,srt,nfo" /></div>
      <div><label>排除关键词（逗号分隔）</label><input id="exclude_keywords" placeholder="sample,预告" /></div>
      <div><label>文件间隔（秒）</label><input id="file_delay" type="number" step="0.1" /></div>
      <div><label>TG Bot Token（可选）</label><input id="tg_bot_token" placeholder="留空不发 TG" /></div>
      <div><label>TG Chat ID（可选）</label><input id="tg_chat_id" placeholder="你的 Telegram ID" /></div>
    </div>
    <div style="margin-top:12px"><label>同步目录映射（一行一条：本地目录 => 115目录）</label><textarea id="sync_pairs" rows="3" placeholder="/local/downloads/LTX => /115/LTX"></textarea></div>
    <div class="checks">
      <label class="chk"><input type="checkbox" id="enabled" />启用定时</label>
      <label class="chk"><input type="checkbox" id="skip_existing" />跳过已存在且大小一致</label>
      <label class="chk"><input type="checkbox" id="dry_run" />试运行（仅比对不传输）</label>
      <label class="chk"><input type="checkbox" id="delete_source" />上传后删本地源文件</label>
      <label class="chk"><input type="checkbox" id="notify_tg" />完成后发 TG 通知</label>
    </div>
    <div class="btns">
      <button class="btn-primary" onclick="saveCfg()">保存配置</button>
      <button class="btn-ok" onclick="runNow()">立即同步</button>
      <button class="btn-err" onclick="stopNow()">停止任务</button>
      <button class="btn-ghost" onclick="refresh()">刷新状态</button>
    </div>
  </div>
  <div class="card"><label>实时运行日志</label><div class="logs" id="logs">加载中...</div></div>
  <div class="card"><label>最近同步明细</label><table><thead><tr><th>时间</th><th>文件</th><th>大小</th><th>方向</th><th>状态</th></tr></thead><tbody id="recs"></tbody></table></div>
</div>
<script>
const FIELDS = ["conn_mode","sync_direction","cron","webdav_url","webdav_user","webdav_pass","include_exts","exclude_keywords","file_delay","tg_bot_token","tg_chat_id","sync_pairs"];
const BFIELDS = ["enabled","skip_existing","dry_run","delete_source","notify_tg"];
let loaded = false;
function showToast(m){ const t=document.getElementById("toast"); t.textContent=m; setTimeout(()=>t.textContent="",3500); }
async function refresh(){
  const r = await fetch("/api/status"); const d = await r.json();
  document.getElementById("runBadge").textContent = d.running ? "同步中..." : "空闲";
  document.getElementById("stStatus").textContent = d.running ? "同步中..." : "空闲";
  const s = (d.state && d.state.summary) || {};
  document.getElementById("stSynced").textContent = (s.synced||0) + " 个 (" + (s.size_str||"0 B") + ")";
  document.getElementById("stSkipped").textContent = (s.skipped||0) + " 个";
  document.getElementById("stFailed").textContent = (s.failed||0) + " 个";
  document.getElementById("logs").textContent = (d.logs||[]).join("\\n") || "暂无日志";
  const tb = document.getElementById("recs");
  tb.innerHTML = ((d.state && d.state.records) || []).slice(0,100).map(x=>`<tr><td>${x.time}</td><td>${x.file}</td><td>${x.size}</td><td>${x.dir}</td><td>${x.status}</td></tr>`).join("");
  if(!loaded && d.config){
    FIELDS.forEach(k=>{ if(document.getElementById(k)) document.getElementById(k).value = d.config[k] ?? ""; });
    BFIELDS.forEach(k=>{ if(document.getElementById(k)) document.getElementById(k).checked = !!d.config[k]; });
    loaded = true;
  }
}
async function saveCfg(){
  const body = {};
  FIELDS.forEach(k=> body[k] = document.getElementById(k).value);
  body.file_delay = parseFloat(body.file_delay || "0.5");
  BFIELDS.forEach(k=> body[k] = document.getElementById(k).checked);
  const r = await fetch("/api/config",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const d = await r.json(); showToast(d.message || "已保存"); refresh();
}
async function runNow(){ const r=await fetch("/api/run",{method:"POST"}); const d=await r.json(); showToast(d.message); refresh(); }
async function stopNow(){ const r=await fetch("/api/stop",{method:"POST"}); const d=await r.json(); showToast(d.message); refresh(); }
refresh(); setInterval(refresh, 3000);
</script>
</body>
</html>"""
