import base64
import io
import json
import logging
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import qrcode
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from p115client import P115Client
from pydantic import BaseModel

CONFIG_DIR = Path(os.environ.get("CONFIG_DIR", "/config"))
CONFIG_FILE = CONFIG_DIR / "config.json"
COOKIE_FILE = CONFIG_DIR / "115_cookies.txt"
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
_QR_SESSION: Dict[str, Any] = {}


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
        "sync_direction": "upload",
        "sync_pairs": "/local/downloads/LTX => /LTX",
        "cron": "",
        "include_exts": "",
        "exclude_keywords": "",
        "file_delay": 1.0,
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
            log_msg("WARN", f"读取配置失败: {e}")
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
        r_clean = "/" + right.strip().strip("/")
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
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=15,
        )
    except Exception as e:
        log_msg("WARN", f"TG 通知发送异常: {e}")


# ------------------------------------------------------------------
# 115 Client Helpers (Built-in Login & File Operations)
# ------------------------------------------------------------------
def get_115_client() -> Optional[P115Client]:
    if not COOKIE_FILE.exists():
        return None
    cookie_str = COOKIE_FILE.read_text(encoding="utf-8").strip()
    if not cookie_str:
        return None
    try:
        return P115Client(cookie_str)
    except Exception as e:
        log_msg("WARN", f"初始化 115 客户端失败: {e}")
        return None


def save_115_cookie(cookie_str: str) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    COOKIE_FILE.write_text(cookie_str.strip(), encoding="utf-8")


def p115_ensure_dir(client: P115Client, remote_path: str) -> int:
    """Resolve or create a 115 directory path, returning its cid."""
    clean = "/" + str(remote_path or "").strip("/")
    if clean == "/":
        return 0
    try:
        resp = client.fs_dir_getid(clean)
        cid = int((resp or {}).get("id") or 0)
        if cid > 0:
            return cid
    except Exception:
        pass
    parts = [p for p in clean.split("/") if p]
    cur_cid = 0
    for seg in parts:
        # Check existing child folders
        found = 0
        try:
            listing = client.fs_files({"cid": cur_cid, "limit": 1000, "show_dir": 1})
            for item in (listing or {}).get("data") or []:
                if "fid" not in item and str(item.get("n") or "") == seg:
                    found = int(item.get("cid") or 0)
                    break
        except Exception:
            pass
        if found > 0:
            cur_cid = found
            continue
        mk = client.fs_mkdir({"pid": cur_cid, "cname": seg})
        if mk and (mk.get("state") or mk.get("cid")):
            cur_cid = int(mk.get("cid") or (mk.get("data") or {}).get("cid") or 0)
        else:
            # Fallback re-query
            resp = client.fs_dir_getid("/" + "/".join(parts[: parts.index(seg) + 1]))
            cur_cid = int((resp or {}).get("id") or 0)
        if cur_cid <= 0:
            raise RuntimeError(f"创建 115 目录失败: {clean} ({mk})")
    return cur_cid


def _parse_115_item(it: Dict[str, Any]) -> Tuple[str, bool, int, int, str]:
    """Return (name, is_dir, cid, size, pickcode) from either fs_files or fs_files_app."""
    name = str(it.get("n") or it.get("fn") or "")
    if "fc" in it:
        is_dir = str(it.get("fc")) == "0"
        cid = (int(it.get("fid") or 0) or int(it.get("cid") or 0) or int(it.get("id") or 0)) if is_dir else 0
    else:
        is_dir = ("fid" not in it) or (not it.get("fid"))
        cid = int(it.get("cid") or it.get("id") or 0) if is_dir else 0
    size = 0 if is_dir else int(it.get("s") or it.get("fs") or 0)
    pc = str(it.get("pc") or "")
    return name, is_dir, cid, size, pc


def p115_list_dir(client: P115Client, cid: int = 0) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    offset = 0
    while True:
        payload = {"cid": cid, "limit": 1150, "offset": offset, "show_dir": 1, "fc_mix": 0}
        try:
            resp = client.fs_files(payload)
        except Exception:
            resp = client.fs_files_app(payload)
        if not isinstance(resp, dict):
            break
        data = resp.get("data") or []
        if not data:
            break
        items.extend(data)
        total = int(resp.get("count") or 0)
        offset += len(data)
        if (total and offset >= total) or len(data) < 100:
            break
    return items


def p115_walk_files(client: P115Client, remote_root: str) -> List[Tuple[str, int, str]]:
    """Return [(rel_path, size_bytes, pickcode), ...] recursively under remote_root."""
    root_cid = p115_ensure_dir(client, remote_root)
    results: List[Tuple[str, int, str]] = []
    queue: List[Tuple[int, str]] = [(root_cid, "")]
    while queue and not _STOP_EVENT.is_set():
        cur_cid, prefix = queue.pop(0)
        for item in p115_list_dir(client, cur_cid):
            if _STOP_EVENT.is_set():
                break
            name, is_dir, sub_cid, sz, pc = _parse_115_item(item)
            if not name:
                continue
            rel = f"{prefix}/{name}".lstrip("/")
            if is_dir:
                if sub_cid > 0:
                    queue.append((sub_cid, rel))
            else:
                results.append((rel, sz, pc))
    return results


# ------------------------------------------------------------------
# Core Sync Engine
# ------------------------------------------------------------------
def run_sync(trigger: str = "manual") -> None:
    global _RUNNING
    if not _LOCK.acquire(blocking=False):
        log_msg("INFO", "已有同步任务运行中，跳过本次触发")
        return
    _RUNNING = True
    _STOP_EVENT.clear()
    try:
        client = get_115_client()
        if not client:
            log_msg("ERROR", "未登录 115 网盘，请先在页面上方扫码或填写 Cookie 登录")
            return

        cfg = load_config()
        pairs = parse_pairs(cfg.get("sync_pairs", ""))
        if not pairs:
            log_msg("WARN", "未配置同步目录规则（格式：本地目录 => /115目标目录）")
            return

        direction = str(cfg.get("sync_direction") or "upload").lower()
        dry_run = bool(cfg.get("dry_run", False))
        skip_existing = bool(cfg.get("skip_existing", True))
        delete_source = bool(cfg.get("delete_source", False))
        file_delay = max(0.0, float(cfg.get("file_delay") or 1.0))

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

        synced_count = 0
        skipped_count = 0
        failed_count = 0
        synced_bytes = 0
        records: List[Dict[str, Any]] = []

        log_msg("INFO", f"开始 115 直连同步 ({trigger}) | 方向={direction} | 试运行={dry_run}")

        for local_root, remote_root in pairs:
            if _STOP_EVENT.is_set():
                break

            if direction == "upload":
                if not Path(local_root).exists():
                    log_msg("WARN", f"本地目录不存在，跳过: {local_root}")
                    continue

                # 预缓存远程目录文件字典，减少重复列表请求
                dir_cache: Dict[str, Tuple[int, Dict[str, int]]] = {}

                def _get_remote_dir_info(r_dir: str) -> Tuple[int, Dict[str, int]]:
                    if r_dir in dir_cache:
                        return dir_cache[r_dir]
                    cid = p115_ensure_dir(client, r_dir)
                    fmap: Dict[str, int] = {}
                    for it in p115_list_dir(client, cid):
                        if "fid" in it:
                            fmap[str(it.get("n") or "")] = int(it.get("s") or 0)
                    dir_cache[r_dir] = (cid, fmap)
                    return cid, fmap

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

                        rel_parent = str(Path(rel).parent).replace("\\", "/")
                        target_rdir = remote_root if rel_parent in (".", "") else f"{remote_root.rstrip('/')}/{rel_parent}"
                        try:
                            target_cid, existing_map = _get_remote_dir_info(target_rdir)
                        except Exception as e:
                            failed_count += 1
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "建目录失败"})
                            log_msg("ERROR", f"创建/查询 115 目录失败 ({target_rdir}): {e}")
                            continue

                        if skip_existing and fname in existing_map and existing_map[fname] == src_size:
                            skipped_count += 1
                            continue

                        if dry_run:
                            synced_count += 1
                            synced_bytes += src_size
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "试运行命中"})
                            continue

                        try:
                            up_res = client.upload_file(str(src_file), pid=target_cid, filename=fname)
                            ok = bool(up_res and (up_res.get("state") or up_res.get("status") or up_res.get("file_id") or up_res.get("data")))
                            if ok:
                                synced_count += 1
                                synced_bytes += src_size
                                existing_map[fname] = src_size
                                if delete_source:
                                    src_file.unlink(missing_ok=True)
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "已上传"})
                                log_msg("INFO", f"115 上传完成: {rel} ({format_size(src_size)})")
                            else:
                                failed_count += 1
                                records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "上传失败"})
                                log_msg("WARN", f"115 上传失败 ({rel}): {up_res}")
                        except Exception as e:
                            failed_count += 1
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "本地→115", "status": "异常"})
                            log_msg("ERROR", f"115 上传异常 ({rel}): {e}")

                        if file_delay > 0:
                            time.sleep(file_delay)
            else:
                # 115 -> 本地
                try:
                    remote_files = p115_walk_files(client, remote_root)
                except Exception as e:
                    log_msg("ERROR", f"读取 115 目录失败 ({remote_root}): {e}")
                    continue
                for rel, src_size, pc in remote_files:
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
                        dl_url = client.download_url(pc)
                        if not dl_url:
                            failed_count += 1
                            records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "取链失败"})
                            continue
                        dst_file.parent.mkdir(parents=True, exist_ok=True)
                        with requests.get(
                            str(dl_url),
                            headers={"User-Agent": "Mozilla/5.0", "Cookie": COOKIE_FILE.read_text(encoding="utf-8").strip()},
                            stream=True,
                            timeout=600,
                        ) as gr:
                            if gr.status_code not in (200, 206):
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
                        records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "已下载"})
                        log_msg("INFO", f"115 下载完成: {rel} ({format_size(src_size)})")
                    except Exception as e:
                        failed_count += 1
                        records.append({"time": datetime.now().strftime("%H:%M:%S"), "file": rel, "size": format_size(src_size), "dir": "115→本地", "status": "异常"})
                        log_msg("ERROR", f"115 下载异常 ({rel}): {e}")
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
    log_msg("INFO", "115同步助手（直连免CD2版）已启动 (port 18115)")
    yield
    _STOP_EVENT.set()
    _SCHEDULER.shutdown(wait=False)


app = FastAPI(title="115同步助手", lifespan=lifespan)


class ConfigPayload(BaseModel):
    enabled: bool = True
    sync_direction: str = "upload"
    sync_pairs: str = ""
    cron: str = ""
    include_exts: str = ""
    exclude_keywords: str = ""
    file_delay: float = 1.0
    skip_existing: bool = True
    delete_source: bool = False
    dry_run: bool = False
    notify_tg: bool = False
    tg_bot_token: str = ""
    tg_chat_id: str = ""


class CookiePayload(BaseModel):
    cookies: str = ""


class QrStartPayload(BaseModel):
    app: str = "web"


@app.get("/api/115/info")
def api_115_info():
    client = get_115_client()
    if not client:
        return {"logged_in": False}
    try:
        resp = client.user_info()
        data = (resp or {}).get("data") or resp or {}
        if data.get("user_id") or data.get("uid") or data.get("user_name"):
            return {
                "logged_in": True,
                "user_name": data.get("user_name") or data.get("uname") or str(data.get("user_id") or ""),
                "user_id": data.get("user_id") or data.get("uid") or "",
                "vip": bool(data.get("vip") or data.get("is_vip")),
            }
    except Exception as e:
        log_msg("WARN", f"检查 115 登录状态失败: {e}")
    return {"logged_in": False}


@app.post("/api/115/cookie")
def api_115_cookie(payload: CookiePayload):
    c = str(payload.cookies or "").strip()
    if not c:
        return {"ok": False, "message": "Cookie 不能为空"}
    save_115_cookie(c)
    info = api_115_info()
    if info.get("logged_in"):
        log_msg("INFO", f"115 Cookie 登录成功: {info.get('user_name')}")
        return {"ok": True, "message": f"登录成功: {info.get('user_name')}", **info}
    return {"ok": False, "message": "Cookie 无效或已过期"}


@app.post("/api/115/logout")
def api_115_logout():
    if COOKIE_FILE.exists():
        COOKIE_FILE.unlink(missing_ok=True)
    return {"ok": True, "message": "已退出 115 登录"}


@app.post("/api/115/qr_start")
def api_115_qr_start(payload: QrStartPayload):
    global _QR_SESSION
    try:
        r = requests.get(
            "https://qrcodeapi.115.com/api/1.0/web/1.0/token/",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        tok_resp = r.json() if r.status_code == 200 else {}
        data = (tok_resp or {}).get("data") or tok_resp or {}
        uid = str(data.get("uid") or "")
        qr_url = str(data.get("qrcode") or "")
        if not uid or not qr_url:
            return {"ok": False, "message": f"获取二维码失败: {tok_resp}"}
        img = qrcode.make(qr_url)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        _QR_SESSION = {
            "uid": uid,
            "time": data.get("time"),
            "sign": data.get("sign"),
            "app": payload.app or "web",
        }
        return {"ok": True, "qr_base64": f"data:image/png;base64,{b64}", "uid": uid}
    except Exception as e:
        return {"ok": False, "message": f"生成二维码异常: {e}"}


@app.get("/api/115/qr_status")
def api_115_qr_status():
    if not _QR_SESSION.get("uid"):
        return {"status": -1, "message": "请先生成二维码"}
    try:
        r = requests.get(
            "https://qrcodeapi.115.com/get/status/",
            params={"uid": _QR_SESSION["uid"], "time": _QR_SESSION["time"], "sign": _QR_SESSION["sign"]},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        st_resp = r.json() if r.status_code == 200 else {}
        data = (st_resp or {}).get("data") or st_resp or {}
        status = int(data.get("status") or 0)
        if status == 2:
            app_name = _QR_SESSION.get("app") or "web"
            lr = requests.post(
                f"https://passportapi.115.com/app/1.0/{app_name}/1.0/login/qrcode/",
                data={"account": _QR_SESSION["uid"], "app": app_name},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            res = lr.json() if lr.status_code == 200 else {}
            rdata = (res or {}).get("data") or {}
            cookies = rdata.get("cookie") or {}
            if isinstance(cookies, dict) and cookies:
                cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
                save_115_cookie(cookie_str)
                _QR_SESSION.clear()
                log_msg("INFO", f"115 扫码登录成功 ({app_name})，已保存持久化 Cookie")
                return {"status": 2, "message": "扫码登录成功！"}
            return {"status": -1, "message": f"获取 Cookie 失败: {res}"}
        return {"status": status, "message": "等待扫码" if status == 0 else ("已扫码请在手机确认" if status == 1 else "二维码已失效")}
    except Exception as e:
        return {"status": -1, "message": str(e)}


@app.get("/api/115/ls")
def api_115_ls(cid: int = 0, path: str = "/"):
    client = get_115_client()
    if not client:
        return {"ok": False, "message": "未登录 115", "items": []}
    try:
        target_cid = int(cid or 0)
        if target_cid == 0 and path and path.strip("/") != "":
            clean = "/" + path.strip("/")
            try:
                resp = client.fs_dir_getid(clean)
                target_cid = int((resp or {}).get("id") or 0)
            except Exception:
                target_cid = 0
        raw = p115_list_dir(client, target_cid)
        log_msg("INFO", f"115 列目录 cid={target_cid} path={path} count={len(raw)}")
        items = []
        for it in raw:
            name, is_dir, item_cid, sz, _ = _parse_115_item(it)
            if not name:
                continue
            items.append(
                {
                    "name": name,
                    "is_dir": is_dir,
                    "cid": item_cid,
                    "size_str": "-" if is_dir else format_size(sz),
                }
            )
        items.sort(key=lambda x: (not x["is_dir"], x["name"]))
        return {"ok": True, "cid": target_cid, "items": items}
    except Exception as e:
        return {"ok": False, "message": str(e), "items": []}


@app.get("/api/local/ls")
def api_local_ls(path: str = "/local"):
    target = Path(path or "/local")
    if not target.exists() or not target.is_dir():
        return {"ok": False, "message": f"目录不存在: {target}", "items": []}
    items = []
    try:
        for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if entry.name.startswith(".") or entry.name == "@eaDir":
                continue
            try:
                sz = "-" if entry.is_dir() else format_size(entry.stat().st_size)
            except Exception:
                sz = "-"
            items.append({"name": entry.name, "is_dir": entry.is_dir(), "path": str(entry), "size_str": sz})
        return {"ok": True, "path": str(target), "items": items[:500]}
    except Exception as e:
        return {"ok": False, "message": str(e), "items": []}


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
  :root{--bg:#0d1117;--sidebar:#111622;--card:#151c2c;--border:#222c42;--text:#e2e8f0;--muted:#8b9bb4;--accent:#38bdf8;--accent-bg:rgba(56,189,248,.12);--ok:#22c55e;--warn:#f59e0b;--err:#ef4444}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;display:flex;min-height:100vh}
  .sidebar{width:230px;background:var(--sidebar);border-right:1px solid var(--border);display:flex;flex-direction:column;flex-shrink:0;padding:16px 10px}
  .brand{display:flex;align-items:center;gap:10px;padding:6px 10px 18px;font-size:16px;font-weight:700}
  .nav-group{font-size:11px;color:var(--muted);padding:12px 12px 6px;letter-spacing:.5px}
  .nav-item{display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:8px;cursor:pointer;font-size:13.5px;color:#cbd5e1;margin-bottom:2px;transition:.15s}
  .nav-item:hover{background:#192236}
  .nav-item.active{background:var(--accent-bg);color:var(--accent);font-weight:600}
  .main{flex:1;min-width:0;display:flex;flex-direction:column}
  .topbar{height:56px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;padding:0 24px;background:var(--sidebar)}
  .content{padding:22px 24px;max-width:1100px;width:100%}
  .badge{font-size:12px;padding:3px 10px;border-radius:999px;background:#172542;color:var(--accent);border:1px solid var(--border)}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin-bottom:18px}
  .stat{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:15px}
  .stat .k{font-size:12px;color:var(--muted)} .stat .v{font-size:20px;font-weight:700;margin-top:6px}
  .card{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px;margin-bottom:16px}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
  label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px}
  input,select,textarea{width:100%;background:#0b101b;border:1px solid var(--border);color:var(--text);border-radius:8px;padding:9px 11px;font-size:13px;outline:none}
  input:focus,select:focus,textarea:focus{border-color:var(--accent)}
  .checks{display:flex;flex-wrap:wrap;gap:18px;margin-top:14px}
  .chk{display:flex;align-items:center;gap:7px;font-size:13px;cursor:pointer}
  .chk input{width:auto}
  .btns{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}
  button{border:none;border-radius:8px;padding:8px 15px;font-size:13px;font-weight:600;cursor:pointer}
  .btn-primary{background:var(--accent);color:#06121f}
  .btn-ok{background:var(--ok);color:#052010}
  .btn-err{background:var(--err);color:#fff}
  .btn-ghost{background:#1b2844;color:var(--text)}
  .logs{background:#080c16;border:1px solid var(--border);border-radius:8px;padding:12px;font-family:ui-monospace,monospace;font-size:12px;height:420px;overflow:auto;white-space:pre-wrap;line-height:1.55;color:#cbd5e1}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--border)}
  th{color:var(--muted);font-weight:600}
  .dir-row{cursor:pointer} .dir-row:hover{background:#19233a}
  .tab{display:none} .tab.active{display:block}
  @media(max-width:760px){body{flex-direction:column}.sidebar{width:100%;flex-direction:row;overflow-x:auto;border-right:none;border-bottom:1px solid var(--border);padding:8px}.brand,.nav-group{display:none}.nav-item{white-space:nowrap}}
</style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">☁️ 115同步助手 <span style="font-size:11px;color:var(--muted);font-weight:400">v1.0.6</span></div>
    <div class="nav-group">概览</div>
    <div class="nav-item active" onclick="switchTab('dashboard',this)">🧭 仪表盘</div>
    <div class="nav-group">浏览</div>
    <div class="nav-item" onclick="switchTab('files115',this);loadDir(0,'/')">📁 115 文件</div>
    <div class="nav-item" onclick="switchTab('filesLocal',this);loadLocal('/local')">💾 本地目录</div>
    <div class="nav-group">管理</div>
    <div class="nav-item" onclick="switchTab('cloud',this)">☁️ 云存储</div>
    <div class="nav-item" onclick="switchTab('mounts',this)">💽 挂载</div>
    <div class="nav-item" onclick="switchTab('tasks',this)">📋 任务</div>
    <div class="nav-item" onclick="switchTab('backup',this)">🛡️ 备份</div>
    <div class="nav-group">系统</div>
    <div class="nav-item" onclick="switchTab('logs',this)">📄 日志</div>
  </aside>

  <div class="main">
    <div class="topbar">
      <div style="display:flex;align-items:center;gap:10px">
        <span style="font-weight:600" id="pageTitle">仪表盘</span>
        <span class="badge" id="runBadge">空闲</span>
        <span class="badge" id="authBadge">未登录 115</span>
      </div>
      <div id="toast" style="font-size:13px;color:var(--accent)"></div>
    </div>

    <div class="content">
      <!-- 仪表盘 -->
      <div id="tab-dashboard" class="tab active">
        <div class="stats">
          <div class="stat"><div class="k">运行状态</div><div class="v" id="stStatus">空闲</div></div>
          <div class="stat"><div class="k">本次已同步</div><div class="v" id="stSynced">0 个</div></div>
          <div class="stat"><div class="k">跳过已存在</div><div class="v" id="stSkipped">0 个</div></div>
          <div class="stat"><div class="k">失败数</div><div class="v" id="stFailed">0 个</div></div>
        </div>
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
            <div><b style="font-size:15px">快捷操作</b><div style="font-size:12px;color:var(--muted);margin-top:4px" id="lastRunInfo">等待首次同步</div></div>
            <div class="btns" style="margin-top:0">
              <button class="btn-ok" onclick="runNow()">▶ 立即同步</button>
              <button class="btn-err" onclick="stopNow()">⏹ 停止任务</button>
              <button class="btn-ghost" onclick="refresh()">↻ 刷新</button>
            </div>
          </div>
        </div>
        <div class="card">
          <label>最近同步明细</label>
          <table><thead><tr><th>时间</th><th>文件</th><th>大小</th><th>方向</th><th>状态</th></tr></thead><tbody id="recs"></tbody></table>
        </div>
      </div>

      <!-- 115 文件浏览 -->
      <div id="tab-files115" class="tab">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:13.5px" id="breadcrumb115">🏠 /</div>
            <div style="display:flex;align-items:center;gap:8px">
              <input id="filter115" oninput="render115Table()" placeholder="筛选..." style="width:180px;padding:6px 10px" />
              <button class="btn-ghost" onclick="refresh115Dir()">↻ 刷新</button>
              <button class="btn-ghost" onclick="goUp()">⬆ 上一级</button>
            </div>
          </div>
          <table><thead><tr><th>名称</th><th>大小</th><th style="width:140px;text-align:right">操作</th></tr></thead><tbody id="dirList"></tbody></table>
        </div>
      </div>

      <!-- 本地目录浏览 -->
      <div id="tab-filesLocal" class="tab">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px">
            <div><b>本地路径</b>：<span id="localPath" style="color:var(--accent)">/local</span></div>
            <div style="display:flex;align-items:center;gap:8px">
              <input id="filterLocal" oninput="renderLocalTable()" placeholder="筛选..." style="width:180px;padding:6px 10px" />
              <button class="btn-ghost" onclick="loadLocal(localCur)">↻ 刷新</button>
              <button class="btn-ghost" onclick="goUpLocal()">⬆ 上一级</button>
            </div>
          </div>
          <table><thead><tr><th>名称</th><th>大小</th><th style="width:140px;text-align:right">操作</th></tr></thead><tbody id="localList"></tbody></table>
        </div>
      </div>

      <!-- 云存储 -->
      <div id="tab-cloud" class="tab">
        <div class="card" id="cloudCardBtn" style="display:none;cursor:pointer;border-color:#26466d" onclick="open115Root()">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap">
            <div style="display:flex;align-items:center;gap:14px">
              <div style="width:48px;height:48px;border-radius:12px;background:linear-gradient(135deg,#0ea5e9,#2563eb);display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:800;color:#fff;flex-shrink:0">115</div>
              <div>
                <div style="font-weight:700;font-size:15px" id="cloudCardName">115 网盘</div>
                <div style="font-size:12px;color:var(--accent);margin-top:3px">点击进入 115 网盘目录 →</div>
              </div>
            </div>
            <span class="badge" style="background:rgba(34,197,94,.14);color:#4ade80;border-color:rgba(34,197,94,.3)">已连接</span>
          </div>
        </div>
        <div class="card">
          <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px">
            <div>
              <div style="font-weight:700;font-size:15px;margin-bottom:4px">115 云存储账号</div>
              <div style="font-size:12px;color:var(--muted)" id="authInfo">请点击扫码登录或粘贴 Cookie</div>
            </div>
            <div class="btns" style="margin-top:0">
              <select id="qr_app" style="width:auto">
                <optgroup label="115生活">
                  <option value="ios">115生活_苹果端</option>
                  <option value="android">115生活_安卓端</option>
                  <option value="wechatmini">115生活_微信小程序端</option>
                  <option value="alipaymini">115生活_支付宝小程序</option>
                </optgroup>
                <optgroup label="115">
                  <option value="web" selected>115_网页端</option>
                  <option value="ios">115_苹果端</option>
                  <option value="android">115_安卓端</option>
                  <option value="ipad">115_苹果平板端</option>
                  <option value="tv">115_TV端</option>
                </optgroup>
              </select>
              <button class="btn-primary" onclick="startQr()">115 扫码登录</button>
              <button class="btn-err" onclick="logout115()">移除账号</button>
            </div>
          </div>
          <div id="qrBox" style="display:none;margin-top:16px;align-items:center;gap:16px">
            <img id="qrImg" style="width:170px;height:170px;border-radius:10px;background:#fff;padding:6px" />
            <div style="font-size:13px;color:var(--accent)" id="qrMsg">请使用手机 115 App 扫码...</div>
          </div>
          <div style="display:flex;gap:10px;margin-top:14px;flex-wrap:wrap">
            <input id="cookie_input" style="flex:1;min-width:220px" placeholder="或直接粘贴 115 Cookie (UID=...; CID=...; SEID=...)" />
            <button class="btn-ghost" style="white-space:nowrap" onclick="saveCookie()">Cookie 登录</button>
          </div>
        </div>
      </div>

      <!-- 挂载 -->
      <div id="tab-mounts" class="tab">
        <div class="card">
          <div style="font-weight:700;font-size:15px;margin-bottom:10px">目录挂载映射（本地目录 ⇄ 115 网盘）</div>
          <div class="grid">
            <div><label>本地目录</label><input id="new_local" placeholder="/local/downloads/LTX" /></div>
            <div><label>115 网盘目标目录</label><input id="new_remote" placeholder="/LTX" /></div>
          </div>
          <div class="btns">
            <button class="btn-primary" onclick="addMount()">➕ 添加挂载映射</button>
          </div>
          <div style="margin-top:14px">
            <table><thead><tr><th>本地目录</th><th>115 目录</th><th>操作</th></tr></thead><tbody id="mountList"></tbody></table>
          </div>
          <div style="margin-top:14px"><label>高级文本编辑（一行一条：本地目录 => 115目录）</label><textarea id="sync_pairs" rows="3" placeholder="/local/downloads/LTX => /LTX"></textarea></div>
          <div class="btns"><button class="btn-ghost" onclick="saveCfg()">💾 保存挂载配置</button></div>
        </div>
      </div>

      <!-- 任务 -->
      <div id="tab-tasks" class="tab">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
            <div><b style="font-size:15px">同步任务队列</b><div style="font-size:12px;color:var(--muted);margin-top:4px" id="taskSub">可手动启动或停止当前同步</div></div>
            <div class="btns" style="margin-top:0">
              <button class="btn-ok" onclick="runNow()">▶ 立即同步</button>
              <button class="btn-err" onclick="stopNow()">⏹ 停止任务</button>
              <button class="btn-ghost" onclick="refresh()">↻ 刷新</button>
            </div>
          </div>
        </div>
        <div class="card">
          <label>任务传输明细</label>
          <table><thead><tr><th>时间</th><th>文件</th><th>大小</th><th>方向</th><th>状态</th></tr></thead><tbody id="taskRecs"></tbody></table>
        </div>
      </div>

      <!-- 备份 -->
      <div id="tab-backup" class="tab">
        <div class="card">
          <div class="grid">
            <div><label>备份 / 同步方向</label><select id="sync_direction"><option value="upload">本地目录 → 115 网盘（秒传/OSS直传）</option><option value="download">115 网盘 → 本地目录（高速直链）</option></select></div>
            <div><label>定时备份 Cron（留空仅手动）</label><input id="cron" placeholder="例如：0 */1 * * *" /></div>
            <div><label>仅备份扩展名（逗号分隔，留空全部）</label><input id="include_exts" placeholder="mp4,mkv,srt,nfo" /></div>
            <div><label>排除关键词（逗号分隔）</label><input id="exclude_keywords" placeholder="sample,预告" /></div>
            <div><label>文件间隔（秒）</label><input id="file_delay" type="number" step="0.1" /></div>
            <div><label>TG Bot Token（可选）</label><input id="tg_bot_token" placeholder="留空不发 TG" /></div>
            <div><label>TG Chat ID（可选）</label><input id="tg_chat_id" placeholder="你的 Telegram ID" /></div>
          </div>
          <div class="checks">
            <label class="chk"><input type="checkbox" id="enabled" />启用定时备份</label>
            <label class="chk"><input type="checkbox" id="skip_existing" />跳过已存在且大小一致</label>
            <label class="chk"><input type="checkbox" id="dry_run" />试运行（仅比对不传输）</label>
            <label class="chk"><input type="checkbox" id="delete_source" />上传后删本地源文件</label>
            <label class="chk"><input type="checkbox" id="notify_tg" />完成后发 TG 通知</label>
          </div>
          <div class="btns">
            <button class="btn-primary" onclick="saveCfg()">💾 保存备份设置</button>
            <button class="btn-ok" onclick="runNow()">▶ 立即执行备份</button>
          </div>
        </div>
      </div>

      <!-- 运行日志 -->
      <div id="tab-logs" class="tab">
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
            <b>实时运行日志（每 3 秒自动刷新）</b>
            <button class="btn-ghost" onclick="refresh()">↻ 立即刷新</button>
          </div>
          <div class="logs" id="logs">加载中...</div>
        </div>
      </div>
    </div>
  </div>

<script>
const FIELDS = ["sync_direction","cron","include_exts","exclude_keywords","file_delay","tg_bot_token","tg_chat_id","sync_pairs"];
const BFIELDS = ["enabled","skip_existing","dry_run","delete_source","notify_tg"];
let loaded = false, qrTimer = null, navStack = [{cid:0, path:"/"}], localCur = "/local", cur115Items = [], cur115Path = "/", cur115Cid = 0, curLocalItems = [];
const TITLES = {dashboard:"仪表盘",files115:"115 文件",filesLocal:"本地目录",cloud:"云存储",mounts:"挂载",tasks:"任务",backup:"备份",logs:"日志"};
function renderMounts(){
  const raw = document.getElementById("sync_pairs").value || "";
  const lines = raw.split(/\\r?\\n/).map(s=>s.trim()).filter(s=>s && !s.startsWith("#"));
  document.getElementById("mountList").innerHTML = lines.map((line, i)=>{
    const parts = line.split(/=>|->|\\|/);
    const l = (parts[0]||"").trim(), r = (parts[1]||"").trim();
    return `<tr><td>${l}</td><td>${r}</td><td><button class="btn-err" style="padding:4px 10px;font-size:12px" onclick="delMount(${i})">移除</button></td></tr>`;
  }).join("") || `<tr><td colspan="3" style="color:var(--muted)">暂无挂载映射</td></tr>`;
}
function addMount(){
  const l = document.getElementById("new_local").value.trim();
  const r = document.getElementById("new_remote").value.trim();
  if(!l || !r){ showToast("请填写本地目录和 115 目录"); return; }
  const ta = document.getElementById("sync_pairs");
  ta.value = (ta.value.trim() ? ta.value.trim() + "\\n" : "") + l + " => " + r;
  document.getElementById("new_local").value = "";
  document.getElementById("new_remote").value = "";
  renderMounts();
  saveCfg();
}
function delMount(idx){
  const ta = document.getElementById("sync_pairs");
  const lines = ta.value.split(/\\r?\\n/).map(s=>s.trim()).filter(s=>s && !s.startsWith("#"));
  lines.splice(idx, 1);
  ta.value = lines.join("\\n");
  renderMounts();
  saveCfg();
}
function switchTab(id, el){
  document.querySelectorAll(".tab").forEach(t=>t.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach(n=>n.classList.remove("active"));
  document.getElementById("tab-"+id).classList.add("active");
  if(el) el.classList.add("active");
  document.getElementById("pageTitle").textContent = TITLES[id] || "115同步助手";
}
function showToast(m){ const t=document.getElementById("toast"); t.textContent=m; setTimeout(()=>t.textContent="",3500); }
async function checkAuth(){
  const r = await fetch("/api/115/info"); const d = await r.json();
  document.getElementById("authBadge").textContent = d.logged_in ? ("已登录: " + d.user_name) : "未登录 115";
  document.getElementById("authInfo").textContent = d.logged_in ? ("当前账号: " + d.user_name + (d.vip ? " (VIP)" : "")) : "请点击扫码登录或粘贴 Cookie";
  const cb = document.getElementById("cloudCardBtn");
  if(cb){
    cb.style.display = d.logged_in ? "block" : "none";
    if(d.logged_in) document.getElementById("cloudCardName").textContent = "115 网盘 (" + d.user_name + (d.vip ? " · VIP" : "") + ")";
  }
}
function open115Root(){
  navStack = [{cid:0, path:"/"}];
  const nav = document.querySelectorAll(".nav-item")[1];
  switchTab("files115", nav);
  loadDir(0, "/");
}
async function startQr(){
  const app = document.getElementById("qr_app").value;
  const r = await fetch("/api/115/qr_start",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({app})});
  const d = await r.json();
  if(!d.ok){ showToast(d.message); return; }
  document.getElementById("qrBox").style.display="flex";
  document.getElementById("qrImg").src=d.qr_base64;
  document.getElementById("qrMsg").textContent="请用手机 115 App 扫码确认...";
  if(qrTimer) clearInterval(qrTimer);
  qrTimer = setInterval(async()=>{
    const sr = await fetch("/api/115/qr_status"); const sd = await sr.json();
    document.getElementById("qrMsg").textContent = sd.message;
    if(sd.status === 2 || sd.status < 0){
      clearInterval(qrTimer); qrTimer=null;
      if(sd.status === 2){ document.getElementById("qrBox").style.display="none"; checkAuth(); showToast("115 扫码登录成功"); }
    }
  }, 2000);
}
async function saveCookie(){
  const cookies = document.getElementById("cookie_input").value;
  const r = await fetch("/api/115/cookie",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({cookies})});
  const d = await r.json(); showToast(d.message); checkAuth();
}
async function logout115(){ await fetch("/api/115/logout",{method:"POST"}); checkAuth(); showToast("已退出 115 登录"); }
function renderBreadcrumb115(){
  const el = document.getElementById("breadcrumb115");
  if(!el) return;
  el.innerHTML = navStack.map((st, idx)=>{
    const label = idx === 0 ? "🏠 115" : st.path.split("/").pop();
    return `<span style="cursor:pointer;color:${idx===navStack.length-1?'var(--accent)':'#cbd5e1'}" onclick="jumpStack(${idx})">${label}</span>`;
  }).join(`<span style="color:var(--muted)"> › </span>`);
}
function jumpStack(idx){
  const target = navStack[idx];
  navStack = navStack.slice(0, idx+1);
  loadDir(target.cid, target.path);
}
function refresh115Dir(){ loadDir(cur115Cid, cur115Path); }
function pickRemote(p){
  document.getElementById("new_remote").value = p;
  showToast("已设为 115 目标目录: " + p);
  switchTab("mounts", document.querySelectorAll(".nav-item")[4]);
}
function pickLocal(p){
  document.getElementById("new_local").value = p;
  showToast("已设为本地源目录: " + p);
  switchTab("mounts", document.querySelectorAll(".nav-item")[4]);
}
function render115Table(){
  const q = (document.getElementById("filter115").value || "").trim().toLowerCase();
  const list = q ? cur115Items.filter(it=>it.name.toLowerCase().includes(q)) : cur115Items;
  document.getElementById("dirList").innerHTML = list.map(it=>{
    const nextPath = (cur115Path === "/" ? "" : cur115Path) + "/" + it.name;
    const esc = nextPath.replace(/'/g,"\\\\'");
    return it.is_dir
      ? `<tr class="dir-row"><td onclick="loadDir(${it.cid}, '${esc}')">📁 ${it.name}</td><td>-</td><td style="text-align:right"><button class="btn-ghost" style="padding:3px 9px;font-size:11.5px" onclick="event.stopPropagation();pickRemote('${esc}')">设为同步目标</button></td></tr>`
      : `<tr><td>📄 ${it.name}</td><td>${it.size_str}</td><td></td></tr>`;
  }).join("") || `<tr><td colspan="3" style="color:var(--muted)">暂无内容</td></tr>`;
}
async function loadDir(cid, path){
  cur115Path = path; cur115Cid = cid;
  if(path === "/") navStack = [{cid:0, path:"/"}];
  else if(navStack[navStack.length-1].path !== path) navStack.push({cid, path});
  renderBreadcrumb115();
  const r = await fetch("/api/115/ls?cid="+cid+"&path="+encodeURIComponent(path)); const d = await r.json();
  if(!d.ok){ showToast(d.message); return; }
  cur115Items = d.items || [];
  document.getElementById("filter115").value = "";
  render115Table();
}
function goUp(){ if(navStack.length>1){ navStack.pop(); const p=navStack[navStack.length-1]; loadDir(p.cid, p.path); } }
function renderLocalTable(){
  const q = (document.getElementById("filterLocal").value || "").trim().toLowerCase();
  const list = q ? curLocalItems.filter(it=>it.name.toLowerCase().includes(q)) : curLocalItems;
  document.getElementById("localList").innerHTML = list.map(it=>{
    const esc = it.path.replace(/'/g,"\\\\'");
    return it.is_dir
      ? `<tr class="dir-row"><td onclick="loadLocal('${esc}')">📁 ${it.name}</td><td>-</td><td style="text-align:right"><button class="btn-ghost" style="padding:3px 9px;font-size:11.5px" onclick="event.stopPropagation();pickLocal('${esc}')">设为本地源</button></td></tr>`
      : `<tr><td>📄 ${it.name}</td><td>${it.size_str}</td><td></td></tr>`;
  }).join("") || `<tr><td colspan="3" style="color:var(--muted)">暂无内容</td></tr>`;
}
async function loadLocal(path){
  localCur = path || "/local";
  document.getElementById("localPath").textContent = localCur;
  const r = await fetch("/api/local/ls?path="+encodeURIComponent(localCur)); const d = await r.json();
  if(!d.ok){ showToast(d.message); return; }
  curLocalItems = d.items || [];
  document.getElementById("filterLocal").value = "";
  renderLocalTable();
}
function goUpLocal(){
  if(localCur === "/" || localCur === "/local") return;
  const idx = localCur.lastIndexOf("/");
  loadLocal(idx > 0 ? localCur.slice(0, idx) : "/local");
}
async function refresh(){
  const r = await fetch("/api/status"); const d = await r.json();
  document.getElementById("runBadge").textContent = d.running ? "同步中..." : "空闲";
  document.getElementById("stStatus").textContent = d.running ? "同步中..." : "空闲";
  const s = (d.state && d.state.summary) || {};
  document.getElementById("stSynced").textContent = (s.synced||0) + " 个 (" + (s.size_str||"0 B") + ")";
  document.getElementById("stSkipped").textContent = (s.skipped||0) + " 个";
  document.getElementById("stFailed").textContent = (s.failed||0) + " 个";
  if(s.time) document.getElementById("lastRunInfo").textContent = "最近同步：" + s.time + " · 方向：" + (s.direction||"-");
  document.getElementById("logs").textContent = (d.logs||[]).join("\\n") || "暂无日志";
  const rowsHtml = ((d.state && d.state.records) || []).slice(0,100).map(x=>`<tr><td>${x.time}</td><td>${x.file}</td><td>${x.size}</td><td>${x.dir}</td><td>${x.status}</td></tr>`).join("");
  document.getElementById("recs").innerHTML = rowsHtml;
  document.getElementById("taskRecs").innerHTML = rowsHtml;
  if(!loaded && d.config){
    FIELDS.forEach(k=>{ if(document.getElementById(k)) document.getElementById(k).value = d.config[k] ?? ""; });
    BFIELDS.forEach(k=>{ if(document.getElementById(k)) document.getElementById(k).checked = !!d.config[k]; });
    renderMounts();
    loaded = true;
  }
}
async function saveCfg(){
  const body = {};
  FIELDS.forEach(k=> body[k] = document.getElementById(k).value);
  body.file_delay = parseFloat(body.file_delay || "1.0");
  BFIELDS.forEach(k=> body[k] = document.getElementById(k).checked);
  const r = await fetch("/api/config",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const d = await r.json(); showToast(d.message || "已保存"); refresh();
}
async function runNow(){ const r=await fetch("/api/run",{method:"POST"}); const d=await r.json(); showToast(d.message); refresh(); }
async function stopNow(){ const r=await fetch("/api/stop",{method:"POST"}); const d=await r.json(); showToast(d.message); refresh(); }
checkAuth(); refresh(); setInterval(refresh, 3000);
</script>
</body>
</html>"""
