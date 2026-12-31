from collections import defaultdict
from datetime import datetime
from pathlib import Path
import re
import threading


def _call_with_timeout(fn, timeout_sec: float = 60.0, label: str = "云盘操作"):
    """Run a blocking cloud/storage call in a daemon thread and abort waiting after timeout_sec."""
    box = {"ok": False, "val": None, "err": None}

    def _runner():
        try:
            box["val"] = fn()
            box["ok"] = True
        except BaseException as exc:
            box["err"] = exc

    t = threading.Thread(target=_runner, name=f"mp-timeout-{int(timeout_sec)}s", daemon=True)
    t.start()
    t.join(timeout=timeout_sec)
    if t.is_alive():
        raise TimeoutError(f"{label} 超时（超过 {int(timeout_sec)} 秒已自动中断）")
    if not box["ok"]:
        raise box["err"] or RuntimeError(f"{label} 执行失败")
    return box["val"]
import time
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.cron import CronTrigger

from app.schemas.types import MessageType as NotificationType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase


_VIDEO_EXTS = {
    ".mkv", ".mp4", ".ts", ".m2ts", ".iso", ".avi", ".mov",
    ".wmv", ".flv", ".rmvb", ".webm", ".m4v", ".mpg", ".mpeg",
}

_RELEASE_NOISE_RE = re.compile(
    r"(?i)\b("
    r"2160p|1080p|1080i|720p|480p|4k|uhd|fhd|hd|sd|"
    r"bluray|blu-ray|bdrip|brrip|remux|web-dl|webdl|webrip|hdtv|dvdrip|dvd|iso|bdmv|"
    r"x264|x265|h264|h265|h\.264|h\.265|hevc|avc|av1|vp9|mpeg2|vc-1|"
    r"10bit|8bit|hdr10\+?|hdr|dv|dovi|dolby\.?vision|hlg|sdr|"
    r"atmos|truehd|dts-hd|dts-?x|dtshd|dts|ddp?\d\.?\d|ac3|eac3|aac|flac|lpcm|pcm|opus|"
    r"hq|60fps|30fps|120fps|extended|uncut|unrated|repack|proper|v\d+|"
    r"complete|internal|limited|director'?s\.?cut|imax|nf|amzn|dsnp|atvp|hmax|iqiyi|youku|baha|bilibili|"
    r"chs|cht|zh|eng|jpn|kor|sub|subs|dub|diy|sgnb|bhys|chdbits|ourbits|hdsky|mteam|ttg|adweb|hhweb|ubweb|qhstudio"
    r")\b"
)

_EPISODE_RE = re.compile(r"(?i)(?:^|[\s._\-\[\(])(s(\d{1,2})e(\d{1,3}))(?:$|[\s._\-\]\)])")
_YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")
_TMDB_RE = re.compile(r"(?i)(?:tmdb|tmdbid)[=:\-\s]*(\d{2,9})")
_IMDB_RE = re.compile(r"(?i)(?:^|[^A-Za-z0-9])(tt\d{7,9})(?:[^A-Za-z0-9]|$)")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z]{2,}")
_BRACKET_RE = re.compile(r"【([^】]+)】|\[([^\]]+)\]|《([^》]+)》")
_LEADING_INDEX_RE = re.compile(r"^\s*\d{1,4}\s*\.\s*")
_STRONG_NOISE_RE = re.compile(
    r"(?i)("
    r"sgnb|bhys|chdbits|ourbits|hdsky|mteam|ttg|adweb|hhweb|ubweb|qhstudio|ffansdiy|ptsbao|pter|frds|"
    r"第\s*\d+\s*部|豆瓣.{0,6}top\s*\d*|top\s*250|"
    r"蓝光原盘|uhd原盘|原盘diy|原盘中字|diy中字|diy简繁|diy国语|diy次国|diy次世代|"
    r"简繁英?|双语特效|特效四?字幕|国配|粤语|台配|音轨|菜单修改|菜单汉化|全花絮|花絮中字|"
    r"次时代|次世代|重制版|狮门锁|原生中字|自带中字|双国语|三国语|四国语|临境声|"
    r"欧版原盘|美版原盘|港版原盘|德版原盘|英版原盘|日版原盘|cc版|bdj|"
    r"^\s*\d+(?:\.\d+)?\s*[gt]b\s*$"
    r")"
)
_TECH_ONLY_NOISE_RE = re.compile(
    r"(?i)(?:dolby\s*vision|dovi|hdr10\+?|truehd|dts-?hd|dts:x|atmos|lpcm|hevc|avc|2160p|1080p|1080i|720p|blu-?ray|uhdbd|web-?dl|remux|bdrip|dvdrip)"
)
_TAIL_TECH_RE = re.compile(
    r"(?i)(?:[\s._\-]+(?:4k|uhd|uhdbd|bd|fhd|hd|2160p|1080p|1080i|720p|blu-?ray|remux|web-?dl|webdl|diy|dovi|hdr10\+?|hdr|cee|gbr|usa|fra|ger|jpn|kor|hkg).*)$"
)
_ALIAS_REGION_RE = re.compile(r"\s*\((?:港|台|港\s*台|台\s*港|中|英)\)|\s*(?:港|台)(?=\s|$)")
_MAX_GROUPS_PREVIEW = 100

_DEFAULT_PT_KEYWORDS = (
    "CHDBits,OurBits,HDSky,MTeam,TTG,Wiki,CMCT,PTer,FRDS,"
    "ADWeb,HHWEB,UBWEB,QHstudIo,sGnb,BHYS,DIY,FFansDIY,PTsbao,"
    "Hares,CHD,HDHome,LeagueHD,Beast,BeiTai,ZmWeb,Panda,GodDramas,"
    "KOGi,NTb,HQC,Dream,Sunny,TJUPT,PuTao,HDTime,HDFans,HDAREA,"
    "Audiences,UBits,KamePT,PTTime,OpenCD,SSD,CMCTV,BYRPT,ZHUQUE"
)


_GROUP_TAIL_RE = re.compile(
    r"(?:[-–—](?P<grp>[A-Za-z0-9._]+(?:@[^\s\[\]【】\)\]]+)?)|@(?P<site>[^\s\[\]【】\)\]]+))$"
)


def _extract_release_group(filename: str, pt_keywords: List[str]) -> str:
    """提取文件后缀制作组/站点标识（用于多版本不同制作组均保留判定）。"""
    stem = Path(filename).stem
    # 去掉末尾体积标签如 [84.33GB] / 23.32GB]
    stem = re.sub(r"[\[\(【]?\s*\d+(?:\.\d+)?\s*[GMKT]B\s*[\]\)】]?\s*$", "", stem, flags=re.IGNORECASE).strip(" ._-[]【】")
    m = _GROUP_TAIL_RE.search(stem)
    if m:
        val = (m.group("grp") or m.group("site") or "").strip(" ._-").lower()
        if val and len(val) >= 2:
            return val
    low = stem.lower()
    for kw in pt_keywords:
        if kw and kw in low:
            return kw
    return ""


def _human_size(num_bytes: int) -> str:
    size = float(max(0, int(num_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.2f} TB"


def _fmt_time(ts: Any) -> str:
    try:
        val = float(ts or 0)
        if val <= 0:
            return "-"
        return datetime.fromtimestamp(val).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return "-"


def _norm_path(path: str) -> str:
    text = str(path or "").strip().replace("\\", "/")
    if not text:
        return "/"
    if not text.startswith("/"):
        text = "/" + text
    return re.sub(r"/{2,}", "/", text).rstrip("/") or "/"


def _quality_score(item: Dict[str, Any]) -> Tuple[int, int]:
    """给视频文件打画质/版本分，用于多版本筛查时推荐保留项。"""
    name = str(item.get("name") or "").lower()
    score = 0
    if name.endswith(".iso") or "bdmv" in name:
        score += 500
    elif "remux" in name:
        score += 450
    elif "bluray" in name or "blu-ray" in name:
        score += 360
    elif "web-dl" in name or "webdl" in name:
        score += 280
    elif "webrip" in name:
        score += 200

    if "2160p" in name or "4k" in name or "uhd" in name:
        score += 300
    elif "1080p" in name:
        score += 200
    elif "720p" in name:
        score += 100

    if "dv" in name or "dovi" in name or "dolby" in name:
        score += 60
    if "hdr" in name:
        score += 40
    if "atmos" in name or "truehd" in name:
        score += 30
    if "dts-hd" in name or "dtshd" in name or "dts:x" in name:
        score += 20
    if "hevc" in name or "h265" in name or "h.265" in name or "x265" in name:
        score += 15
    if "60fps" in name:
        score += 10
    if "diy" in name or "特效" in name:
        score += 10
    return score, int(item.get("size") or 0)


def _is_noise_bracket(seg: str) -> bool:
    s = seg.strip()
    if not s:
        return True
    if _IMDB_RE.fullmatch(s) or _TMDB_RE.search(s):
        return True
    if re.fullmatch(r"(?i)(?:4k|uhd|uhdbd|hd|bd|diy|remux|2160p|1080p|720p|\d+(?:\.\d+)?[gt]b)", s):
        return True
    if re.fullmatch(r"[A-Za-z0-9]+-[A-Za-z0-9]+-\d+", s):
        return True
    if _STRONG_NOISE_RE.search(s):
        return True
    if "@" in s and len(s) < 35:
        return True
    if _TECH_ONLY_NOISE_RE.search(s):
        head, _ = _clean_group_piece(s)
        if len(head) >= 3 and (_CJK_RE.search(head) or _LATIN_RE.search(head)):
            return False
        return True
    return False


def _clean_group_piece(text: str) -> Tuple[str, Optional[str]]:
    s = str(text or "").strip(" ._-[]【】《》")
    s = re.sub(r"@[A-Za-z0-9._\-]+$", "", s)
    s = _TAIL_TECH_RE.sub("", s)
    year_m = _YEAR_RE.search(s)
    year = year_m.group(1) if year_m else None
    if year_m:
        s = s[: year_m.start()]
    s = _ALIAS_REGION_RE.sub("", s)
    s = re.sub(r"(?i)(?:4k|uhdbd|uhd|fhd|diy|remux|hdr10\+?|hdr|dovi)$", "", s)
    s = re.sub(r"(?i)\b(?:4k|uhd|uhdbd|hd|diy|豆瓣电影top\s*\d*)\b", " ", s)
    s = s.replace(".", " ").replace("_", " ")
    s = re.sub(r"\s+", " ", s).strip(" ._-:：")
    return s, year


def _media_group_key(item: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """
    提取用于「同片多版本」归组的 key（兼容 SGNB / 【蓝光原盘】 / 《书名号》 / 编号前缀 / 缺左括号 / IMDb / TMDB ID）。
    返回 (group_key, display_label)，无法可靠识别时返回 None。
    """
    name = str(item.get("name") or "")
    path = str(item.get("path") or "")
    ext = Path(name).suffix.lower()
    if ext not in _VIDEO_EXTS:
        return None

    stem = _LEADING_INDEX_RE.sub("", Path(name).stem).strip()
    tmdb_m = _TMDB_RE.search(path) or _TMDB_RE.search(name)
    imdb_m = _IMDB_RE.search(name) or _IMDB_RE.search(path)

    # 剧集仍按原逻辑识别 SxxExx
    cleaned_all = re.sub(r"@[A-Za-z0-9._\-]+$", "", stem)
    cleaned_no_brk = re.sub(r"\[[^\]]*\]|【[^】]*】", " ", cleaned_all)
    ep_m = _EPISODE_RE.search(cleaned_no_brk)
    if ep_m:
        season = int(ep_m.group(2))
        episode = int(ep_m.group(3))
        if tmdb_m:
            return f"tv:tmdb:{tmdb_m.group(1)}:s{season:02d}e{episode:02d}", f"TMDB#{tmdb_m.group(1)} S{season:02d}E{episode:02d}"
        if imdb_m:
            iid = imdb_m.group(1).lower()
            return f"tv:imdb:{iid}:s{season:02d}e{episode:02d}", f"IMDb#{iid} S{season:02d}E{episode:02d}"
        title_part = _RELEASE_NOISE_RE.sub(" ", cleaned_no_brk[: ep_m.start()])
        title_norm = re.sub(r"[\s._\-\(\)（）:：]+", "", title_part).lower()
        if len(title_norm) < 2:
            return None
        return f"tv:{title_norm}:s{season:02d}e{episode:02d}", f"{title_part.strip(' ._-')} S{season:02d}E{episode:02d}"

    # 电影：优先 TMDB ID / IMDb ID（100% 精准）
    if tmdb_m:
        return f"movie:tmdb:{tmdb_m.group(1)}", f"TMDB#{tmdb_m.group(1)}"
    if imdb_m:
        iid = imdb_m.group(1).lower()
        return f"movie:imdb:{iid}", f"IMDb#{iid}"

    # 智能提取片名片段
    book_titles: List[str] = []
    bracket_titles: List[str] = []
    for m in _BRACKET_RE.finditer(stem):
        g_black, g_sq, g_book = m.group(1), m.group(2), m.group(3)
        if g_book and not _is_noise_bracket(g_book):
            book_titles.append(g_book.strip())
        elif g_black and not _is_noise_bracket(g_black):
            bracket_titles.append(g_black.strip())
        elif g_sq and not _is_noise_bracket(g_sq):
            bracket_titles.append(g_sq.strip())

    rest = _BRACKET_RE.sub(" ", stem)
    if "]" in rest or "[" in rest:
        for rp in re.split(r"[\[\]【】]+", rest):
            rp = rp.strip()
            if rp and not _is_noise_bracket(rp):
                bracket_titles.append(rp)
        rest = ""

    pieces = []
    if rest.strip():
        pieces.append(rest.strip())
    pieces.extend(book_titles)
    pieces.extend(bracket_titles)

    best_title = ""
    best_year: Optional[str] = None
    fallback_title = ""
    for p in pieces:
        ct, cy = _clean_group_piece(p)
        if len(ct) < 2:
            continue
        # 若混有中英文，优先取英文部分用于稳定归组
        if _CJK_RE.search(ct) and _LATIN_RE.search(ct):
            m_en = re.search(r"([A-Za-z][A-Za-z0-9'’&:\-\s]{2,})$", ct)
            if m_en:
                ct = m_en.group(1).strip(" ._-")
        if cy and not best_title:
            best_title, best_year = ct, cy
        elif not fallback_title:
            fallback_title = ct
        if cy and not best_year:
            best_year = cy

    use_title = best_title or fallback_title
    if not use_title:
        return None
    title_norm = re.sub(r"[\s._\-\(\)（）:：'’]+", "", use_title).lower()
    if len(title_norm) < 2:
        return None
    if best_year:
        return f"movie:{title_norm}:{best_year}", f"{use_title} ({best_year})"
    return f"movie:{title_norm}", use_title


class P115Dedup(_PluginBase):
    """
    115 网盘去重助手：
    - 真重复检测：基于 115 元数据 SHA1 + 文件大小（字节级 100% 一致，零下载、零误删）
    - 同片多版本筛查：按片名/年份/TMDB ID/剧集 SxxExx 归组，自动标出推荐保留版本，供人工核对
    - 安全保护：默认 Dry-Run 只预览；支持将真重复移入指定 115 待删除目录或回收站；绝不自动删除多版本
    - 后台守护线程执行，不占用 MP 生命周期准入锁
    """

    plugin_name = "115网盘去重助手"
    plugin_desc = (
        "115 网盘零下载秒级去重：支持「SHA1 + 大小」字节级真重复检测与「同片多版本」画质筛查；"
        "默认仅预览报告，可选将真重复安全移入待删除目录或回收站。"
    )
    plugin_icon = (
        "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/"
        "main/icons/P115Dedup.png"
    )
    plugin_version = "3.5.5"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "p115dedup_"
    plugin_order = 33
    auth_level = 2

    def __init__(self):
        super().__init__()
        self._enabled: bool = False
        self._onlyonce: bool = False
        self._cron: str = ""
        self._storage: str = "P115DiskPro"
        self._scan_dirs: str = "/"
        self._exclude_dirs: str = ""
        self._cookie: str = ""
        self._min_size_mb: int = 50
        self._only_video: bool = True
        self._keep_strategy: str = "earliest"  # earliest | latest | shortest_path | prefer_dir
        self._prefer_dir: str = ""
        self._action_mode: str = "dry_run"  # dry_run | move | delete
        self._trash_dir: str = "/待删除去重"
        self._enable_exact: bool = True
        self._enable_multiversion: bool = True
        self._mv_action: str = "dry_run"  # dry_run | move
        self._mv_target_dir: str = "/多版本待核对"
        self._mv_keep_diff_groups: bool = True
        self._enable_non_pt: bool = True
        self._pt_keywords: str = _DEFAULT_PT_KEYWORDS
        self._non_pt_action: str = "dry_run"  # dry_run | move
        self._non_pt_target_dir: str = "/非PT视频"
        self._enable_compare: bool = False
        self._compare_base_dirs: str = ""
        self._compare_target_dirs: str = ""
        self._compare_match_mode: str = "sha1"  # sha1 | sha1_or_media
        self._compare_action: str = "dry_run"  # dry_run | move | delete
        self._compare_fast_folder_mode: bool = True
        self._enable_merge_move: bool = False
        self._merge_src_dir: str = ""
        self._merge_dst_dir: str = ""
        self._merge_dup_action: str = "move_trash"  # move_trash | skip
        self._merge_action: str = "dry_run"  # dry_run | execute
        self._enable_dup_suffix_clean: bool = False
        self._dup_suffix_dir: str = ""
        self._dup_suffix_require_orig: bool = True
        self._dup_suffix_action: str = "dry_run"  # dry_run | move_trash | delete
        self._notify: bool = True

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._running: bool = False
        self._progress_text: str = ""
        self._scanned_files: int = 0
        self._last_scan_at: str = ""
        self._last_error: str = ""

    def init_plugin(self, config: dict = None):
        self.stop_service()
        if config:
            self._enabled = bool(config.get("enabled", False))
            self._onlyonce = bool(config.get("onlyonce", False))
            self._cron = str(config.get("cron") or "").strip()
            self._storage = str(config.get("storage") or "P115DiskPro").strip() or "P115DiskPro"
            self._scan_dirs = str(config.get("scan_dirs") or "/").strip() or "/"
            self._exclude_dirs = str(config.get("exclude_dirs") or "").strip()
            self._cookie = str(config.get("cookie") or "").strip()
            self._min_size_mb = self._clamp_int(config.get("min_size_mb"), 50, 0, 102400)
            self._only_video = bool(config.get("only_video", True))
            ks = str(config.get("keep_strategy") or "earliest").strip()
            self._keep_strategy = ks if ks in ("earliest", "latest", "shortest_path", "prefer_dir") else "earliest"
            self._prefer_dir = str(config.get("prefer_dir") or "").strip()
            am = str(config.get("action_mode") or "dry_run").strip()
            self._action_mode = am if am in ("dry_run", "move", "delete") else "dry_run"
            self._trash_dir = _norm_path(str(config.get("trash_dir") or "/待删除去重"))
            self._enable_exact = bool(config.get("enable_exact", True))
            self._enable_multiversion = bool(config.get("enable_multiversion", True))
            mva = str(config.get("mv_action") or "dry_run").strip()
            self._mv_action = mva if mva in ("dry_run", "move") else "dry_run"
            self._mv_target_dir = _norm_path(str(config.get("mv_target_dir") or "/多版本待核对"))
            self._mv_keep_diff_groups = bool(config.get("mv_keep_diff_groups", True))
            self._enable_non_pt = bool(config.get("enable_non_pt", True))
            self._pt_keywords = str(config.get("pt_keywords") or _DEFAULT_PT_KEYWORDS).strip() or _DEFAULT_PT_KEYWORDS
            npa = str(config.get("non_pt_action") or "dry_run").strip()
            self._non_pt_action = npa if npa in ("dry_run", "move") else "dry_run"
            self._non_pt_target_dir = _norm_path(str(config.get("non_pt_target_dir") or "/非PT视频"))
            self._enable_compare = bool(config.get("enable_compare", False))
            self._compare_base_dirs = str(config.get("compare_base_dirs") or "").strip()
            self._compare_target_dirs = str(config.get("compare_target_dirs") or "").strip()
            cmm = str(config.get("compare_match_mode") or "sha1").strip()
            self._compare_match_mode = cmm if cmm in ("sha1", "sha1_or_media") else "sha1"
            ca = str(config.get("compare_action") or "dry_run").strip()
            self._compare_action = ca if ca in ("dry_run", "move", "delete") else "dry_run"
            self._compare_fast_folder_mode = bool(config.get("compare_fast_folder_mode", True))
            self._enable_merge_move = bool(config.get("enable_merge_move", False))
            self._merge_src_dir = _norm_path(str(config.get("merge_src_dir") or "")) if str(config.get("merge_src_dir") or "").strip() else ""
            self._merge_dst_dir = _norm_path(str(config.get("merge_dst_dir") or "")) if str(config.get("merge_dst_dir") or "").strip() else ""
            mda = str(config.get("merge_dup_action") or "move_trash").strip()
            self._merge_dup_action = mda if mda in ("move_trash", "skip") else "move_trash"
            ma = str(config.get("merge_action") or "dry_run").strip()
            self._merge_action = ma if ma in ("dry_run", "execute") else "dry_run"
            self._enable_dup_suffix_clean = bool(config.get("enable_dup_suffix_clean", False))
            self._dup_suffix_dir = _norm_path(str(config.get("dup_suffix_dir") or "")) if str(config.get("dup_suffix_dir") or "").strip() else ""
            self._dup_suffix_require_orig = bool(config.get("dup_suffix_require_orig", True))
            dsa = str(config.get("dup_suffix_action") or "dry_run").strip()
            self._dup_suffix_action = dsa if dsa in ("dry_run", "move_trash", "delete") else "dry_run"
            self._notify = bool(config.get("notify", True))

        if self._onlyonce:
            self._onlyonce = False
            self.update_config(self._build_config_dict())
            self._kick_scan(reason="manual_onlyonce")

    def _build_config_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "onlyonce": self._onlyonce,
            "cron": self._cron,
            "storage": self._storage,
            "scan_dirs": self._scan_dirs,
            "exclude_dirs": self._exclude_dirs,
            "cookie": self._cookie,
            "min_size_mb": self._min_size_mb,
            "only_video": self._only_video,
            "keep_strategy": self._keep_strategy,
            "prefer_dir": self._prefer_dir,
            "action_mode": self._action_mode,
            "trash_dir": self._trash_dir,
            "enable_exact": self._enable_exact,
            "enable_multiversion": self._enable_multiversion,
            "mv_action": self._mv_action,
            "mv_target_dir": self._mv_target_dir,
            "mv_keep_diff_groups": self._mv_keep_diff_groups,
            "enable_non_pt": self._enable_non_pt,
            "pt_keywords": self._pt_keywords,
            "non_pt_action": self._non_pt_action,
            "non_pt_target_dir": self._non_pt_target_dir,
            "enable_compare": self._enable_compare,
            "compare_base_dirs": self._compare_base_dirs,
            "compare_target_dirs": self._compare_target_dirs,
            "compare_match_mode": self._compare_match_mode,
            "compare_action": self._compare_action,
            "compare_fast_folder_mode": self._compare_fast_folder_mode,
            "enable_merge_move": self._enable_merge_move,
            "merge_src_dir": self._merge_src_dir,
            "merge_dst_dir": self._merge_dst_dir,
            "merge_dup_action": self._merge_dup_action,
            "merge_action": self._merge_action,
            "enable_dup_suffix_clean": self._enable_dup_suffix_clean,
            "dup_suffix_dir": self._dup_suffix_dir,
            "dup_suffix_require_orig": self._dup_suffix_require_orig,
            "dup_suffix_action": self._dup_suffix_action,
            "notify": self._notify,
        }

    @staticmethod
    def _clamp_int(value: Any, default: int, min_val: int, max_val: int) -> int:
        try:
            num = int(str(value).strip())
        except (TypeError, ValueError):
            return default
        return max(min_val, min(max_val, num))

    def get_state(self) -> bool:
        return self._enabled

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
                "summary": "获取 115 去重扫描状态与报告",
            },
            {
                "path": "/scan",
                "endpoint": self.api_scan,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即启动 115 去重扫描",
            },
            {
                "path": "/clean_exact",
                "endpoint": self.api_clean_exact,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "按当前策略清理最近一次扫描出的 SHA1 真重复",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled or not self._cron:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.warning(f"【P115Dedup】Cron 表达式无效 ({self._cron}): {err}")
            return []
        return [
            {
                "id": "P115Dedup.Scan",
                "name": f"{self.plugin_name}定时扫描",
                "trigger": trigger,
                # 统一走后台守护线程，绝不占用 MP 生命周期准入锁
                "func": self._kick_scan,
                "kwargs": {"reason": "cron"},
            }
        ]

    def stop_service(self):
        self._stop_event.set()
        with self._lock:
            if self._running:
                self._progress_text = "正在取消任务..."

    # -------------------- API --------------------

    def api_status(self) -> Dict[str, Any]:
        report = self.get_data("last_report") or {}
        return {
            "success": True,
            "enabled": self._enabled,
            "running": self._running,
            "progress_text": self._progress_text,
            "scanned_files": self._scanned_files,
            "last_scan_at": self._last_scan_at,
            "last_error": self._last_error,
            "report": report,
        }

    def api_scan(self) -> Dict[str, Any]:
        ok = self._kick_scan(reason="api_manual")
        return {
            "success": ok,
            "message": "已在后台启动 115 去重扫描" if ok else "已有扫描任务正在运行中",
        }

    def api_clean_exact(self, mode: str = "move") -> Dict[str, Any]:
        if mode not in ("move", "delete"):
            return {"success": False, "message": "无效操作模式，仅支持 move 或 delete"}
        report = self.get_data("last_report") or {}
        exact_groups = report.get("exact_groups") or []
        if not exact_groups:
            return {"success": False, "message": "没有待清理的 SHA1 真重复组"}
        ok = self._kick_clean(exact_groups, mode=mode)
        return {
            "success": ok,
            "message": f"已在后台启动真重复清理（模式：{mode}）" if ok else "已有任务正在运行中",
        }

    # -------------------- 后台线程 --------------------

    def _kick_scan(self, reason: str = "manual") -> bool:
        with self._lock:
            if self._running:
                logger.info(f"【P115Dedup】已有任务在运行，跳过触发 ({reason})")
                return False
            self._running = True
            self._stop_event.clear()
            self._progress_text = "正在初始化 115 客户端..."
            self._scanned_files = 0
            self._last_error = ""
        t = threading.Thread(target=self._run_scan_worker, args=(reason,), daemon=True, name="P115DedupScan")
        t.start()
        return True

    def _kick_clean(self, exact_groups: List[Dict[str, Any]], mode: str) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
            self._progress_text = f"正在清理真重复 ({mode})..."
            self._last_error = ""
        t = threading.Thread(target=self._run_clean_worker, args=(exact_groups, mode), daemon=True, name="P115DedupClean")
        t.start()
        return True

    # -------------------- 115 客户端获取 --------------------

    def _get_p115_client(self) -> Any:
        """优先使用自定义 Cookie，其次复用 P115DiskPro / P115DiskPro2 插件的 p115client。"""
        if self._cookie:
            try:
                from p115client import P115Client
                return P115Client(self._cookie, check_for_relogin=True)
            except Exception as err:
                logger.warning(f"【P115Dedup】使用自定义 Cookie 创建 P115Client 失败: {err}")

        try:
            from app.core.plugin import PluginManager
            pm = PluginManager()
            for plugin_id in (self._storage, "P115DiskPro", "P115DiskPro2"):
                inst = getattr(pm, "_running_plugins", {}).get(plugin_id)
                if not inst:
                    continue
                for attr in ("_client", "_p115_api", "client"):
                    obj = getattr(inst, attr, None)
                    if obj is None:
                        continue
                    if hasattr(obj, "client") and obj.client is not None:
                        return obj.client
                    if hasattr(obj, "fs_files") or hasattr(obj, "fs_delete"):
                        return obj
        except Exception as err:
            logger.debug(f"【P115Dedup】尝试复用插件 P115Client 失败: {err}")
        return None

    def _parse_dir_list(self, text: str) -> List[str]:
        result: List[str] = []
        for line in (text or "").replace(";", "\n").splitlines():
            p = line.strip()
            if p:
                result.append(_norm_path(p))
        return result

    def _is_excluded(self, path: str, excludes: List[str]) -> bool:
        np = _norm_path(path)
        for ex in excludes:
            if np == ex or np.startswith(ex + "/"):
                return True
        if self._trash_dir and (np == self._trash_dir or np.startswith(self._trash_dir + "/")):
            return True
        if self._non_pt_target_dir and (np == self._non_pt_target_dir or np.startswith(self._non_pt_target_dir + "/")):
            return True
        if self._mv_target_dir and (np == self._mv_target_dir or np.startswith(self._mv_target_dir + "/")):
            return True
        return False

    def _parse_pt_keywords(self) -> List[str]:
        parts: List[str] = []
        for raw in (self._pt_keywords or _DEFAULT_PT_KEYWORDS).replace(";", ",").replace("\n", ",").split(","):
            kw = raw.strip().lower()
            if kw and kw not in parts:
                parts.append(kw)
        return parts

    def _looks_like_pt_name(self, filename: str, keywords: List[str]) -> bool:
        """仅按 PT 官组/站点后缀关键词判定（不区分大小写），避免通用规格词误判。"""
        low = Path(filename).stem.lower()
        return any(kw in low for kw in keywords)

    # -------------------- 核心扫描逻辑 --------------------

    def _scan_with_p115client(self, client: Any, scan_dirs: List[str], excludes: List[str]) -> List[Dict[str, Any]]:
        from collections import deque
        from p115client.tool.attr import normalize_attr
        from p115client.tool.fs_files import fs_files_iter

        files: List[Dict[str, Any]] = []
        min_bytes = int(self._min_size_mb) * 1024 * 1024
        seen_cids = set()

        for root_dir in scan_dirs:
            if self._is_excluded(root_dir, excludes):
                continue
            self._progress_text = f"正在通过 115 API 扫描: {root_dir}"
            logger.info(f"【P115Dedup】开始扫描 115 目录: {root_dir}")
            try:
                root_cid = 0
                if root_dir != "/":
                    resp = client.fs_dir_getid(root_dir)
                    root_cid = int((resp or {}).get("id") or 0)
                    if root_cid <= 0:
                        logger.warning(f"【P115Dedup】目录不存在或无法定位 cid: {root_dir}")
                        continue

                queue = deque([(root_cid, _norm_path(root_dir))])
                rate_limited = False
                while queue:
                    if self._stop_event.is_set():
                        logger.info("【P115Dedup】收到停止信号，中止 115 目录遍历")
                        rate_limited = True
                        break
                    cid, cur_path = queue.popleft()
                    if cid in seen_cids:
                        continue
                    seen_cids.add(cid)
                    try:
                        pages = fs_files_iter(client, cid, cooldown=2.0)
                        for data in pages:
                            for raw in (data or {}).get("data", []):
                                info = normalize_attr(raw)
                                name = str(info.get("name") or "").strip()
                                if not name:
                                    continue
                                fpath = _norm_path(f"{cur_path}/{name}")
                                if self._is_excluded(fpath, excludes):
                                    continue
                                if info.get("is_dir"):
                                    sub_cid = int(info.get("id") or 0)
                                    if sub_cid > 0 and sub_cid not in seen_cids:
                                        queue.append((sub_cid, fpath))
                                    continue
                                size = int(info.get("size") or 0)
                                if size < min_bytes:
                                    continue
                                if self._only_video and Path(name).suffix.lower() not in _VIDEO_EXTS:
                                    continue
                                files.append({
                                    "fileid": str(info.get("id") or ""),
                                    "name": name,
                                    "path": fpath,
                                    "size": size,
                                    "size_text": _human_size(size),
                                    "sha1": str(info.get("sha1") or raw.get("sha") or raw.get("sha1") or "").upper(),
                                    "pickcode": str(info.get("pickcode") or ""),
                                    "ctime": float(info.get("ctime") or info.get("ptime") or 0),
                                })
                                self._scanned_files = len(files)
                                if len(files) % 200 == 0:
                                    self._progress_text = f"已扫描 {len(files)} 个文件（当前: {cur_path}）"
                        if queue:
                            time.sleep(0.5)
                    except Exception as dir_err:
                        err_text = str(dir_err)
                        logger.warning(f"【P115Dedup】读取目录 {cur_path} (cid={cid}) 失败: {err_text}")
                        if any(tok in err_text.lower() for tok in ("405", "403", "429", "method not allowed", "频繁", "captcha", "verify")):
                            self._last_error = f"触发 115 频率风控，已熔断停止: {err_text}"
                            logger.error("【P115Dedup】检测到 115 频率风控 (405/403/429)，已立即熔断停止遍历，避免加重风控！请等待 10~30 分钟后再试。")
                            rate_limited = True
                            break
                        time.sleep(2.0)
                if rate_limited:
                    break
            except Exception as err:
                logger.error(f"【P115Dedup】扫描 {root_dir} 异常: {err}", exc_info=True)
                self._last_error = f"{root_dir}: {err}"
        return files

    def _scan_with_storage_chain(self, scan_dirs: List[str], excludes: List[str]) -> List[Dict[str, Any]]:
        """回退方案：通过 MP StorageChain 遍历（无 sha1 时仅用于多版本筛查与大小比对提示）。"""
        from app.chain.storage import StorageChain
        from app import schemas
        sc = StorageChain()
        files: List[Dict[str, Any]] = []
        min_bytes = int(self._min_size_mb) * 1024 * 1024

        for root_dir in scan_dirs:
            if self._is_excluded(root_dir, excludes):
                continue
            self._progress_text = f"正在通过 StorageChain 扫描: {root_dir}"
            try:
                items = _call_with_timeout(
                    lambda: sc.list_files(
                        schemas.FileItem(storage=self._storage, path=root_dir, type="dir"),
                        recursion=True,
                    ) or [],
                    timeout_sec=60.0,
                    label=f"扫描云盘目录 {root_dir}",
                )
            except Exception as err:
                logger.error(f"【P115Dedup】StorageChain 扫描 {root_dir} 失败: {err}")
                self._last_error = f"{root_dir}: {err}"
                continue
            for it in items:
                if getattr(it, "type", "") != "file":
                    continue
                fpath = str(getattr(it, "path", "") or "")
                fname = str(getattr(it, "name", "") or Path(fpath).name)
                if not fpath or self._is_excluded(fpath, excludes):
                    continue
                size = int(getattr(it, "size", 0) or 0)
                if size < min_bytes:
                    continue
                if self._only_video and Path(fname).suffix.lower() not in _VIDEO_EXTS:
                    continue
                files.append({
                    "fileid": str(getattr(it, "fileid", "") or ""),
                    "name": fname,
                    "path": fpath,
                    "size": size,
                    "size_text": _human_size(size),
                    "sha1": "",
                    "pickcode": str(getattr(it, "pickcode", "") or ""),
                    "ctime": float(getattr(it, "modify_time", 0) or 0),
                })
                self._scanned_files = len(files)
        return files

    def _pick_keep_exact(self, items: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        prefer = _norm_path(self._prefer_dir) if self._prefer_dir else ""

        def sort_key(it: Dict[str, Any]):
            if self._keep_strategy == "latest":
                return (-float(it.get("ctime") or 0), len(it.get("path") or ""))
            if self._keep_strategy == "shortest_path":
                return (len(it.get("path") or ""), float(it.get("ctime") or 0))
            if self._keep_strategy == "prefer_dir" and prefer:
                in_prefer = 0 if _norm_path(it.get("path") or "").startswith(prefer) else 1
                return (in_prefer, float(it.get("ctime") or 0), len(it.get("path") or ""))
            # earliest
            return (float(it.get("ctime") or 0) or float("inf"), len(it.get("path") or ""))

        ordered = sorted(items, key=sort_key)
        return ordered[0], ordered[1:]

    def _analyze(self, files: List[Dict[str, Any]], has_sha1: bool) -> Dict[str, Any]:
        exact_groups: List[Dict[str, Any]] = []
        exact_reclaim_bytes = 0
        exact_dup_files = 0
        exact_member_paths = set()

        # 1) 真重复：SHA1 + 精确字节大小（无 sha1 时回退为「大小相同」，仅作提示不自动删）
        if self._enable_exact:
            buckets: Dict[Tuple[str, int], List[Dict[str, Any]]] = defaultdict(list)
            for it in files:
                key_hash = it.get("sha1") if has_sha1 else ""
                if has_sha1 and not key_hash:
                    continue
                buckets[(key_hash, int(it.get("size") or 0))].append(it)
            for (sha1, size), items in buckets.items():
                if len(items) < 2:
                    continue
                keep, dupes = self._pick_keep_exact(items)
                reclaim = size * len(dupes)
                exact_reclaim_bytes += reclaim
                exact_dup_files += len(dupes)
                for it in items:
                    exact_member_paths.add(it["path"])
                exact_groups.append({
                    "match_type": "sha1+size" if has_sha1 else "size_only",
                    "sha1": sha1,
                    "size": size,
                    "size_text": _human_size(size),
                    "reclaim_bytes": reclaim,
                    "reclaim_text": _human_size(reclaim),
                    "keep": keep,
                    "dupes": dupes,
                })
            exact_groups.sort(key=lambda g: g["reclaim_bytes"], reverse=True)

        # 2) 同片多版本筛查（排除已归入真重复的重复副本，只留不同版本对比）
        multiversion_groups: List[Dict[str, Any]] = []
        multi_extra_bytes = 0
        if self._enable_multiversion:
            mv_buckets: Dict[str, Tuple[str, List[Dict[str, Any]]]] = {}
            for it in files:
                res = _media_group_key(it)
                if not res:
                    continue
                gkey, glabel = res
                if gkey not in mv_buckets:
                    mv_buckets[gkey] = (glabel, [])
                mv_buckets[gkey][1].append(it)

            pt_keywords = self._parse_pt_keywords()
            for gkey, (glabel, items) in mv_buckets.items():
                # 按 sha1（无 sha1 按 size+name）去重，只保留真正不同的版本
                uniq_map = {}
                for it in items:
                    ukey = it.get("sha1") or f"{it.get('size')}|{it.get('name')}"
                    if ukey not in uniq_map:
                        uniq_map[ukey] = it
                variants = list(uniq_map.values())
                if len(variants) < 2:
                    continue
                ordered = sorted(variants, key=_quality_score, reverse=True)
                if self._mv_keep_diff_groups:
                    # 不同制作组各自保留画质最高分；仅同制作组内出现多版本时才将低分列入 others
                    grp_best: Dict[str, Dict[str, Any]] = {}
                    others: List[Dict[str, Any]] = []
                    kept_list: List[Dict[str, Any]] = []
                    for v in ordered:
                        grp = _extract_release_group(str(v.get("name") or ""), pt_keywords)
                        bucket_key = grp if grp else f"__nogrp__:{v.get('fileid') or v.get('name')}"
                        if bucket_key not in grp_best:
                            grp_best[bucket_key] = v
                            kept_list.append(v)
                        else:
                            others.append(v)
                    if not others:
                        continue
                    keep = kept_list[0]
                else:
                    keep = ordered[0]
                    others = ordered[1:]
                extra_bytes = sum(int(x.get("size") or 0) for x in others)
                multi_extra_bytes += extra_bytes
                multiversion_groups.append({
                    "key": gkey,
                    "label": glabel,
                    "keep": keep,
                    "others": others,
                    "extra_bytes": extra_bytes,
                    "extra_text": _human_size(extra_bytes),
                })
            multiversion_groups.sort(key=lambda g: g["extra_bytes"], reverse=True)

        # 3) 非 PT 命名视频筛查
        non_pt_files: List[Dict[str, Any]] = []
        non_pt_bytes = 0
        if self._enable_non_pt:
            pt_keywords = self._parse_pt_keywords()
            for it in files:
                fname = str(it.get("name") or "")
                if Path(fname).suffix.lower() not in _VIDEO_EXTS:
                    continue
                if not self._looks_like_pt_name(fname, pt_keywords):
                    non_pt_files.append(it)
                    non_pt_bytes += int(it.get("size") or 0)
            non_pt_files.sort(key=lambda x: int(x.get("size") or 0), reverse=True)

        return {
            "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "has_sha1": has_sha1,
            "total_files": len(files),
            "exact_group_count": len(exact_groups),
            "exact_dup_files": exact_dup_files,
            "exact_reclaim_bytes": exact_reclaim_bytes,
            "exact_reclaim_text": _human_size(exact_reclaim_bytes),
            "multiversion_group_count": len(multiversion_groups),
            "multiversion_extra_bytes": multi_extra_bytes,
            "multiversion_extra_text": _human_size(multi_extra_bytes),
            "non_pt_count": len(non_pt_files),
            "non_pt_bytes": non_pt_bytes,
            "non_pt_text": _human_size(non_pt_bytes),
            "exact_groups": exact_groups[:_MAX_GROUPS_PREVIEW],
            "multiversion_groups": multiversion_groups[:_MAX_GROUPS_PREVIEW],
            "non_pt_files": non_pt_files[:_MAX_GROUPS_PREVIEW],
            "_mv_all_others": [it for g in multiversion_groups for it in (g.get("others") or [])],
            "_non_pt_all_files": non_pt_files,
        }

    # -------------------- 清理执行（仅针对真重复） --------------------

    def _ensure_dir_cid(self, client: Any, target_path: str) -> int:
        norm = _norm_path(target_path)
        resp = client.fs_dir_getid(norm)
        cid = int((resp or {}).get("id") or 0)
        if cid > 0:
            return cid
        parts = [p for p in norm.split("/") if p]
        cur = 0
        for part in parts:
            sub = client.fs_makedirs_app(f"/{part}", pid=cur) if hasattr(client, "fs_makedirs_app") else None
            if isinstance(sub, dict) and sub.get("cid"):
                cur = int(sub["cid"])
            else:
                res = client.fs_mkdir(part, pid=cur)
                cur = int((res or {}).get("file_id") or (res or {}).get("cid") or 0)
        return cur

    def _move_file_items(self, client: Any, items: List[Dict[str, Any]], target_dir: str) -> Tuple[int, int]:
        ids: List[int] = []
        for it in items:
            fid = str(it.get("fileid") or "").strip()
            if fid.isdigit():
                ids.append(int(fid))
        if not ids:
            return 0, 0
        target_cid = self._ensure_dir_cid(client, target_dir)
        if target_cid <= 0:
            self._last_error = f"创建或定位目标目录失败: {target_dir}"
            return 0, len(ids)
        ok_count = 0
        fail_count = 0
        for i in range(0, len(ids), 30):
            batch = ids[i : i + 30]
            try:
                resp = client.fs_move(batch, pid=target_cid)
                if resp and resp.get("state", True):
                    ok_count += len(batch)
                else:
                    fail_count += len(batch)
                    logger.warning(f"【P115Dedup】移动批次返回失败: {resp}")
            except Exception as err:
                fail_count += len(batch)
                logger.error(f"【P115Dedup】移动批次异常: {err}")
            if i + 30 < len(ids):
                time.sleep(2.0)
        return ok_count, fail_count

    def _ensure_trash_cid(self, client: Any) -> int:
        return self._ensure_dir_cid(client, self._trash_dir)

    def _execute_clean(self, exact_groups: List[Dict[str, Any]], mode: str) -> Tuple[int, int]:
        client = self._get_p115_client()
        if not client:
            self._last_error = "无法获取 P115Client，请在插件中填写 115 Cookie 或确保 P115DiskPro 已登录"
            logger.error(f"【P115Dedup】{self._last_error}")
            return 0, 0

        ids: List[int] = []
        for g in exact_groups:
            if g.get("match_type") != "sha1+size":
                # 严禁自动清理非 SHA1 校验的组
                continue
            for dup in g.get("dupes") or []:
                fid = str(dup.get("fileid") or "").strip()
                if fid.isdigit():
                    ids.append(int(fid))

        if not ids:
            logger.info("【P115Dedup】没有符合 SHA1+大小 条件的待清理文件")
            return 0, 0

        ok_count = 0
        fail_count = 0
        if mode == "move":
            trash_cid = self._ensure_trash_cid(client)
            if trash_cid <= 0:
                self._last_error = f"创建或定位待删除目录失败: {self._trash_dir}"
                return 0, len(ids)
            for i in range(0, len(ids), 30):
                batch = ids[i : i + 30]
                try:
                    resp = client.fs_move(batch, pid=trash_cid)
                    if resp and resp.get("state", True):
                        ok_count += len(batch)
                    else:
                        fail_count += len(batch)
                        logger.warning(f"【P115Dedup】移动批次返回失败: {resp}")
                except Exception as err:
                    fail_count += len(batch)
                    logger.error(f"【P115Dedup】移动批次异常: {err}")
                if i + 30 < len(ids):
                    time.sleep(2.0)
        elif mode == "delete":
            for i in range(0, len(ids), 30):
                batch = ids[i : i + 30]
                try:
                    resp = client.fs_delete(batch)
                    if resp and resp.get("state", True):
                        ok_count += len(batch)
                    else:
                        fail_count += len(batch)
                        logger.warning(f"【P115Dedup】删除批次返回失败: {resp}")
                except Exception as err:
                    fail_count += len(batch)
                    logger.error(f"【P115Dedup】删除批次异常: {err}")
                if i + 30 < len(ids):
                    time.sleep(2.0)
        return ok_count, fail_count

    def _scan_base_shallow_with_p115client(self, client: Any, base_dirs: List[str], excludes: List[str]) -> List[Dict[str, Any]]:
        """
        极速模式：只读基准目录第一层（不深入电影子目录，几乎零风控！）。
        - 对子文件夹（如 '英雄本色2 (1987) [tmdbid=18305]'）：标 is_dir_entry=True，直接提取 TMDB/片名+年份
        - 对平铺视频文件（如 '满天神佛 [...].iso'）：正常记录 sha1+size+name
        """
        from p115client.tool.attr import normalize_attr
        from p115client.tool.fs_files import fs_files_iter

        entries: List[Dict[str, Any]] = []
        min_bytes = int(self._min_size_mb) * 1024 * 1024
        for root_dir in base_dirs:
            if self._is_excluded(root_dir, excludes):
                continue
            self._progress_text = f"极速读取基准目录一级: {root_dir}"
            logger.info(f"【P115Dedup】极速读取基准目录一级（不递归子文件夹）: {root_dir}")
            try:
                root_cid = 0
                if root_dir != "/":
                    resp = client.fs_dir_getid(root_dir)
                    root_cid = int((resp or {}).get("id") or 0)
                    if root_cid <= 0:
                        logger.warning(f"【P115Dedup】基准目录不存在或无法定位 cid: {root_dir}")
                        continue
                pages = fs_files_iter(client, root_cid, cooldown=2.0)
                for data in pages:
                    for raw in (data or {}).get("data", []):
                        info = normalize_attr(raw)
                        name = str(info.get("name") or "").strip()
                        if not name:
                            continue
                        fpath = _norm_path(f"{root_dir}/{name}")
                        if self._is_excluded(fpath, excludes):
                            continue
                        if info.get("is_dir"):
                            entries.append({
                                "fileid": str(info.get("id") or ""),
                                "name": name,
                                "path": fpath,
                                "size": 0,
                                "size_text": "-",
                                "sha1": "",
                                "is_dir_entry": True,
                            })
                            continue
                        size = int(info.get("size") or 0)
                        if size < min_bytes:
                            continue
                        if self._only_video and Path(name).suffix.lower() not in _VIDEO_EXTS:
                            continue
                        entries.append({
                            "fileid": str(info.get("id") or ""),
                            "name": name,
                            "path": fpath,
                            "size": size,
                            "size_text": _human_size(size),
                            "sha1": str(info.get("sha1") or raw.get("sha") or raw.get("sha1") or "").upper(),
                            "is_dir_entry": False,
                        })
                time.sleep(0.5)
            except Exception as err:
                err_text = str(err)
                logger.warning(f"【P115Dedup】极速读取基准目录 {root_dir} 失败: {err_text}")
                if any(tok in err_text.lower() for tok in ("405", "403", "429", "method not allowed", "频繁", "captcha", "verify")):
                    self._last_error = f"触发 115 频率风控，已熔断停止: {err_text}"
                    logger.error("【P115Dedup】检测到 115 频率风控 (405/403/429)，已立即熔断停止。")
                    break
        logger.info(f"【P115Dedup】极速读取基准目录共获得 {len(entries)} 条记录（含电影文件夹与平铺视频）")
        return entries

    def _run_compare_dedup(
        self,
        client: Any,
        excludes: List[str],
        has_sha1: bool,
    ) -> Dict[str, Any]:
        """
        目录对比去重：
        - compare_base_dirs 作为基准保留目录（绝不删除）
        - compare_target_dirs 中凡是与基准目录匹配的文件，按策略预览/移入待删除目录/移入回收站
        """
        base_dirs = self._parse_dir_list(self._compare_base_dirs)
        target_dirs = self._parse_dir_list(self._compare_target_dirs)
        if not base_dirs or not target_dirs:
            return {"enabled": False, "count": 0, "bytes": 0, "text": "0 B", "matches": [], "note": "未配置基准或目标目录"}

        if client is not None:
            if self._compare_fast_folder_mode:
                base_files = self._scan_base_shallow_with_p115client(client, base_dirs, excludes)
            else:
                base_files = self._scan_with_p115client(client, base_dirs, excludes)
            target_files = self._scan_with_p115client(client, target_dirs, excludes)
        else:
            base_files = self._scan_with_storage_chain(base_dirs, excludes)
            target_files = self._scan_with_storage_chain(target_dirs, excludes)

        sha1_index: Dict[Tuple[str, int], Dict[str, Any]] = {}
        media_index: Dict[str, Tuple[str, Dict[str, Any]]] = {}
        base_paths = set()
        use_media_match = self._compare_match_mode == "sha1_or_media" or self._compare_fast_folder_mode
        for bf in base_files:
            bp = _norm_path(bf.get("path") or "")
            base_paths.add(bp)
            bsha = str(bf.get("sha1") or "")
            bsize = int(bf.get("size") or 0)
            if has_sha1 and bsha and bsize > 0 and not bf.get("is_dir_entry"):
                sha1_index.setdefault((bsha, bsize), bf)
            if use_media_match:
                probe = {"name": f"{bf.get('name')}.iso", "path": bp} if bf.get("is_dir_entry") else bf
                mk = _media_group_key(probe)
                if mk:
                    media_index.setdefault(mk[0], (mk[1], bf))

        matches: List[Dict[str, Any]] = []
        total_bytes = 0
        seen_ids = set()
        for tf in target_files:
            tp = _norm_path(tf.get("path") or "")
            # 绝对保护基准目录文件不被删除
            if tp in base_paths or any(tp == _norm_path(bd) or tp.startswith(_norm_path(bd) + "/") for bd in base_dirs):
                continue
            tfid = str(tf.get("fileid") or "")
            if tfid and tfid in seen_ids:
                continue

            matched_base = None
            match_reason = ""
            tsha = str(tf.get("sha1") or "")
            tsize = int(tf.get("size") or 0)
            if has_sha1 and tsha and (tsha, tsize) in sha1_index:
                matched_base = sha1_index[(tsha, tsize)]
                match_reason = "SHA1+大小"
            elif use_media_match:
                mk = _media_group_key(tf)
                if mk and mk[0] in media_index:
                    label, matched_base = media_index[mk[0]]
                    src_tag = "基准文件夹" if matched_base.get("is_dir_entry") else "同片"
                    match_reason = f"{src_tag}({label})"

            if matched_base is not None:
                if tfid:
                    seen_ids.add(tfid)
                total_bytes += tsize
                matches.append({
                    "fileid": tfid,
                    "name": str(tf.get("name") or ""),
                    "path": tp,
                    "size": tsize,
                    "size_text": _human_size(tsize),
                    "match_reason": match_reason,
                    "base_path": str(matched_base.get("path") or ""),
                    "base_name": str(matched_base.get("name") or ""),
                    "status": "preview",
                })

        note = "仅预览（未改动文件）"
        if self._compare_action in ("move", "delete") and client is not None and matches:
            # 仅当 SHA1 校验可用时才执行自动动作
            runnable = [m for m in matches if m.get("fileid", "").isdigit() and (has_sha1 if self._compare_match_mode == "sha1" else True)]
            ids = [int(m["fileid"]) for m in runnable]
            ok_c = 0
            fail_c = 0
            if ids and self._compare_action == "move":
                trash_cid = self._ensure_trash_cid(client)
                if trash_cid <= 0:
                    note = f"创建待删除目录失败: {self._trash_dir}"
                else:
                    for i in range(0, len(ids), 30):
                        batch = ids[i : i + 30]
                        try:
                            resp = client.fs_move(batch, pid=trash_cid)
                            if resp and resp.get("state", True):
                                ok_c += len(batch)
                            else:
                                fail_c += len(batch)
                        except Exception as err:
                            fail_c += len(batch)
                            logger.error(f"【P115Dedup】对比移入批次异常: {err}")
                        if i + 30 < len(ids):
                            time.sleep(2.0)
                    note = f"移入 {self._trash_dir}: 成功 {ok_c} 个，失败 {fail_c} 个"
            elif ids and self._compare_action == "delete":
                for i in range(0, len(ids), 30):
                    batch = ids[i : i + 30]
                    try:
                        resp = client.fs_delete(batch)
                        if resp and resp.get("state", True):
                            ok_c += len(batch)
                        else:
                            fail_c += len(batch)
                    except Exception as err:
                        fail_c += len(batch)
                        logger.error(f"【P115Dedup】对比删除批次异常: {err}")
                    if i + 30 < len(ids):
                        time.sleep(2.0)
                note = f"移入 115 回收站: 成功 {ok_c} 个，失败 {fail_c} 个"
            status_val = "moved" if self._compare_action == "move" else "deleted"
            for m in matches:
                if m.get("fileid", "").isdigit():
                    m["status"] = status_val

        return {
            "enabled": True,
            "base_count": len(base_files),
            "target_count": len(target_files),
            "count": len(matches),
            "bytes": total_bytes,
            "text": _human_size(total_bytes),
            "note": note,
            "matches": matches[:100],
        }

    def _run_merge_move(self, client: Any, excludes: List[str], has_sha1: bool) -> Dict[str, Any]:
        """
        目录合并迁移（同 [tmdbid=xxx] 合并 + 迁前 SHA1+大小 去重）：
        - 目标不存在该电影文件夹：整文件夹直接 fs_move 移进目标目录（1 文件夹 = 1 次 API）
        - 目标已存在该电影文件夹：读取两侧文件夹内文件，先按 SHA1+大小 去重；
          重复文件按策略挪入待删除目录或跳过；不同版本文件直接放进目标已有文件夹；源文件夹变空后自动清理。
        """
        from p115client.tool.attr import normalize_attr
        from p115client.tool.fs_files import fs_files_iter

        src_dir = _norm_path(self._merge_src_dir)
        dst_dir = _norm_path(self._merge_dst_dir)
        if not src_dir or not dst_dir or src_dir == dst_dir or client is None:
            return {"enabled": False, "note": "未配置源/目标目录或目录相同"}

        if dst_dir.startswith(src_dir + "/"):
            return {"enabled": True, "note": "目标目录不能位于源目录内部（已阻止）"}

        self._progress_text = f"目录合并迁移：正在定位 {src_dir} 与 {dst_dir}..."
        logger.info(f"【P115Dedup】目录合并迁移开始: {src_dir} -> {dst_dir} (动作={self._merge_action}, 重复处理={self._merge_dup_action})")

        def _is_rl(err_s: str) -> bool:
            low = err_s.lower()
            return any(tok in low for tok in ("405", "403", "429", "method not allowed", "频繁", "captcha", "verify"))

        def _list_one_level(cid: int) -> List[Dict[str, Any]]:
            out: List[Dict[str, Any]] = []
            for page in fs_files_iter(client, cid, cooldown=1.5):
                if self._stop_event.is_set():
                    break
                for raw in (page or {}).get("data", []):
                    info = normalize_attr(raw)
                    name = str(info.get("name") or "").strip()
                    if not name:
                        continue
                    out.append({
                        "id": str(info.get("id") or ""),
                        "name": name,
                        "is_dir": bool(info.get("is_dir")),
                        "size": int(info.get("size") or 0),
                        "sha1": str(info.get("sha1") or raw.get("sha") or raw.get("sha1") or "").upper(),
                    })
            return out

        def _extract_tmdb(folder_name: str) -> Optional[str]:
            m = _TMDB_RE.search(folder_name)
            return m.group(1) if m else None

        try:
            src_cid = int((client.fs_dir_getid(src_dir) or {}).get("id") or 0)
            dst_cid = int((client.fs_dir_getid(dst_dir) or {}).get("id") or 0)
        except Exception as err:
            logger.error(f"【P115Dedup】目录合并迁移定位目录失败: {err}")
            return {"enabled": True, "note": f"定位目录失败: {err}"}

        if src_cid <= 0 or dst_cid <= 0:
            return {"enabled": True, "note": f"源或目标目录不存在 (src_cid={src_cid}, dst_cid={dst_cid})"}

        try:
            src_items = _list_one_level(src_cid)
            time.sleep(0.5)
            dst_items = _list_one_level(dst_cid)
        except Exception as err:
            err_s = str(err)
            if _is_rl(err_s):
                self._last_error = f"触发 115 风控，已熔断: {err_s}"
            return {"enabled": True, "note": f"扫描一级目录失败: {err_s}"}

        dst_by_tmdb: Dict[str, Dict[str, Any]] = {}
        dst_by_name: Dict[str, Dict[str, Any]] = {}
        dst_root_sha: set = set()
        for di in dst_items:
            if di["is_dir"]:
                tid = _extract_tmdb(di["name"])
                if tid:
                    dst_by_tmdb.setdefault(tid, di)
                dst_by_name.setdefault(di["name"].lower().strip(), di)
            elif has_sha1 and di["sha1"] and di["size"] > 0:
                dst_root_sha.add((di["sha1"], di["size"]))

        direct_move_dirs: List[Dict[str, Any]] = []
        merge_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
        loose_files: List[Dict[str, Any]] = []

        for si in src_items:
            spath = _norm_path(f"{src_dir}/{si['name']}")
            if self._is_excluded(spath, excludes):
                continue
            if si["is_dir"]:
                tid = _extract_tmdb(si["name"])
                matched = dst_by_tmdb.get(tid) if tid else None
                if matched is None:
                    matched = dst_by_name.get(si["name"].lower().strip())
                if matched is not None:
                    merge_pairs.append((si, matched))
                else:
                    direct_move_dirs.append(si)
            else:
                loose_files.append(si)

        logger.info(
            f"【P115Dedup】合并迁移预统计: 源一级={len(src_items)}, 目标一级={len(dst_items)}, "
            f"整文件夹直移={len(direct_move_dirs)}, 同片需合并={len(merge_pairs)}, 平铺文件={len(loose_files)}"
        )

        # 预览样例
        for si in direct_move_dirs[:10]:
            logger.info(f"【P115Dedup】[直移样例] {si['name']} -> {dst_dir}/{si['name']}")
        for si, di in merge_pairs[:10]:
            logger.info(f"【P115Dedup】[合并样例] {si['name']} -> 并入已有 {di['name']}")

        dup_count = 0
        dup_bytes = 0
        merged_file_count = 0
        moved_dir_ok = 0
        moved_dir_fail = 0
        cleaned_empty_dirs = 0
        trash_cid = 0
        aborted = False

        if self._merge_action == "execute" and self._merge_dup_action == "move_trash":
            trash_cid = self._ensure_trash_cid(client)

        # 1) 整文件夹直接移动（目标不存在同名/同 tmdbid）
        if self._merge_action == "execute" and direct_move_dirs:
            direct_ids = [int(si["id"]) for si in direct_move_dirs if si["id"].isdigit()]
            for i in range(0, len(direct_ids), 20):
                if self._stop_event.is_set() or aborted:
                    break
                batch = direct_ids[i : i + 20]
                self._progress_text = f"合并迁移：直移文件夹 {i}/{len(direct_ids)}"
                try:
                    resp = client.fs_move(batch, pid=dst_cid)
                    if resp and resp.get("state", True):
                        moved_dir_ok += len(batch)
                    else:
                        err_s = str((resp or {}).get("error") or resp)
                        if _is_rl(err_s):
                            self._last_error = f"触发 115 风控，已熔断: {err_s}"
                            logger.error(f"【P115Dedup】合并迁移触发风控已熔断: {err_s}")
                            aborted = True
                            break
                        moved_dir_fail += len(batch)
                        logger.warning(f"【P115Dedup】整文件夹直移批次失败: {err_s}")
                except Exception as err:
                    err_s = str(err)
                    if _is_rl(err_s):
                        self._last_error = f"触发 115 风控，已熔断: {err_s}"
                        aborted = True
                        break
                    moved_dir_fail += len(batch)
                    logger.warning(f"【P115Dedup】整文件夹直移异常: {err_s}")
                if i + 20 < len(direct_ids):
                    time.sleep(1.5)

        # 2) 同片文件夹合并 + 迁前 SHA1+大小 去重
        for idx, (si, di) in enumerate(merge_pairs, 1):
            if self._stop_event.is_set() or aborted:
                break
            self._progress_text = f"合并迁移：核对合并文件夹 {idx}/{len(merge_pairs)} ({si['name']})"
            try:
                s_files = _list_one_level(int(si["id"]))
                time.sleep(0.4)
                d_files = _list_one_level(int(di["id"]))
                time.sleep(0.4)
            except Exception as err:
                err_s = str(err)
                if _is_rl(err_s):
                    self._last_error = f"触发 115 风控，已熔断: {err_s}"
                    logger.error(f"【P115Dedup】读取合并目录触发风控已熔断: {err_s}")
                    aborted = True
                    break
                logger.warning(f"【P115Dedup】读取合并目录失败 {si['name']}: {err_s}")
                continue

            d_sha_set = {
                (f["sha1"], f["size"])
                for f in d_files
                if not f["is_dir"] and f["sha1"] and f["size"] > 0
            }
            to_merge_ids: List[int] = []
            to_trash_ids: List[int] = []
            skipped_in_src = 0
            for sf in s_files:
                if sf["is_dir"]:
                    skipped_in_src += 1
                    continue
                is_dup = bool(has_sha1 and sf["sha1"] and sf["size"] > 0 and (sf["sha1"], sf["size"]) in d_sha_set)
                if is_dup:
                    dup_count += 1
                    dup_bytes += sf["size"]
                    if idx <= 20:
                        logger.info(f"【P115Dedup】[迁前去重-重复] {si['name']}/{sf['name']} ({_human_size(sf['size'])})")
                    if self._merge_dup_action == "move_trash" and sf["id"].isdigit():
                        to_trash_ids.append(int(sf["id"]))
                    else:
                        skipped_in_src += 1
                else:
                    merged_file_count += 1
                    if idx <= 20:
                        logger.info(f"【P115Dedup】[并入已有目录] {si['name']}/{sf['name']} -> {di['name']}/")
                    if sf["id"].isdigit():
                        to_merge_ids.append(int(sf["id"]))

            if self._merge_action == "execute":
                move_ok = True
                if to_merge_ids:
                    try:
                        resp = client.fs_move(to_merge_ids, pid=int(di["id"]))
                        if not (resp and resp.get("state", True)):
                            err_s = str((resp or {}).get("error") or resp)
                            move_ok = False
                            if _is_rl(err_s):
                                self._last_error = f"触发 115 风控，已熔断: {err_s}"
                                aborted = True
                                break
                            logger.warning(f"【P115Dedup】并入目标失败 {si['name']}: {err_s}")
                        time.sleep(0.8)
                    except Exception as err:
                        move_ok = False
                        err_s = str(err)
                        if _is_rl(err_s):
                            self._last_error = f"触发 115 风控，已熔断: {err_s}"
                            aborted = True
                            break
                        logger.warning(f"【P115Dedup】并入目标异常 {si['name']}: {err_s}")

                if to_trash_ids and trash_cid > 0 and move_ok:
                    try:
                        resp = client.fs_move(to_trash_ids, pid=trash_cid)
                        if not (resp and resp.get("state", True)):
                            err_s = str((resp or {}).get("error") or resp)
                            move_ok = False
                            if _is_rl(err_s):
                                self._last_error = f"触发 115 风控，已熔断: {err_s}"
                                aborted = True
                                break
                            logger.warning(f"【P115Dedup】重复文件移入待删失败 {si['name']}: {err_s}")
                        time.sleep(0.8)
                    except Exception as err:
                        move_ok = False
                        err_s = str(err)
                        if _is_rl(err_s):
                            self._last_error = f"触发 115 风控，已熔断: {err_s}"
                            aborted = True
                            break
                elif to_trash_ids and trash_cid <= 0:
                    move_ok = False

                if move_ok and skipped_in_src == 0 and si["id"].isdigit():
                    try:
                        client.fs_delete(int(si["id"]))
                        cleaned_empty_dirs += 1
                        time.sleep(0.5)
                    except Exception as err:
                        logger.debug(f"【P115Dedup】删除已空源目录失败 {si['name']}: {err}")

        # 3) 根目录平铺文件
        if self._merge_action == "execute" and loose_files and not aborted:
            loose_merge: List[int] = []
            loose_trash: List[int] = []
            for lf in loose_files:
                if has_sha1 and lf["sha1"] and lf["size"] > 0 and (lf["sha1"], lf["size"]) in dst_root_sha:
                    dup_count += 1
                    dup_bytes += lf["size"]
                    if self._merge_dup_action == "move_trash" and lf["id"].isdigit():
                        loose_trash.append(int(lf["id"]))
                elif lf["id"].isdigit():
                    loose_merge.append(int(lf["id"]))
                    merged_file_count += 1
            if loose_merge:
                try:
                    client.fs_move(loose_merge, pid=dst_cid)
                    time.sleep(0.8)
                except Exception as err:
                    logger.warning(f"【P115Dedup】平铺文件移入目标失败: {err}")
            if loose_trash and trash_cid > 0:
                try:
                    client.fs_move(loose_trash, pid=trash_cid)
                except Exception as err:
                    logger.warning(f"【P115Dedup】平铺重复文件移入待删失败: {err}")

        note = (
            "仅预览（未改动文件）"
            if self._merge_action == "dry_run"
            else (
                f"已执行{'（中途风控熔断）' if aborted else ''}: "
                f"直移目录 {moved_dir_ok} 个(失败{moved_dir_fail}), "
                f"并入已有目录文件 {merged_file_count} 个, 迁前去重 {dup_count} 个({_human_size(dup_bytes)}), "
                f"清理空目录 {cleaned_empty_dirs} 个"
            )
        )
        logger.info(
            f"【P115Dedup】目录合并迁移完成: 直移={len(direct_move_dirs)}, 需合并目录={len(merge_pairs)}, "
            f"并入文件={merged_file_count}, 迁前重复={dup_count} ({_human_size(dup_bytes)}), 动作={note}"
        )
        return {
            "enabled": True,
            "direct_dirs": len(direct_move_dirs),
            "merge_dirs": len(merge_pairs),
            "merged_files": merged_file_count,
            "dup_count": dup_count,
            "dup_bytes": dup_bytes,
            "dup_text": _human_size(dup_bytes),
            "moved_dir_ok": moved_dir_ok,
            "moved_dir_fail": moved_dir_fail,
            "cleaned_empty_dirs": cleaned_empty_dirs,
            "note": note,
        }

    def _run_dup_suffix_clean(self, client: Any, excludes: List[str]) -> Dict[str, Any]:
        """
        检测并清理指定目录（含子文件夹）下所有带 (1)/(2)/（1） 等重复后缀的视频文件。
        默认要求同文件夹存在对应无后缀原文件（或同 SHA1/大小副本），防止误删唯一文件。
        """
        target_dir = _norm_path(self._dup_suffix_dir)
        if not target_dir or client is None:
            return {"enabled": False, "note": "未配置目录或无 P115Client"}

        suffix_re = re.compile(r"\s*[\(（](\d{1,2})[\)）]\s*$")
        logger.info(
            f"【P115Dedup】(1)后缀清理开始: 目录={target_dir}, "
            f"需存在原文件={self._dup_suffix_require_orig}, 动作={self._dup_suffix_action}"
        )
        self._progress_text = f"正在扫描 (1) 后缀视频: {target_dir}"
        files = self._scan_with_p115client(client, [target_dir], excludes)

        # 按所在父目录分组，便于校验是否存在无 (1) 原文件或同 SHA1/大小副本
        by_parent: Dict[str, List[Dict[str, Any]]] = {}
        for f in files:
            p = _norm_path(str(f.get("path") or ""))
            parent = str(Path(p).parent)
            by_parent.setdefault(parent, []).append(f)

        hits: List[Dict[str, Any]] = []
        skipped_no_orig = 0
        total_bytes = 0
        for parent, items in by_parent.items():
            # 建立同目录去后缀名 -> 文件列表 & (sha1, size) 计数
            sha_counts: Dict[Tuple[str, int], int] = {}
            size_counts: Dict[int, int] = {}
            non_suffix_stems = set()
            for it in items:
                name = str(it.get("name") or "")
                stem = Path(name).stem
                ext = Path(name).suffix.lower()
                sha = str(it.get("sha1") or "").upper()
                sz = int(it.get("size") or 0)
                if sha and sz > 0:
                    sha_counts[(sha, sz)] = sha_counts.get((sha, sz), 0) + 1
                if sz > 0:
                    size_counts[sz] = size_counts.get(sz, 0) + 1
                if not suffix_re.search(stem):
                    non_suffix_stems.add((stem.strip().lower(), ext))

            for it in items:
                name = str(it.get("name") or "")
                stem = Path(name).stem
                ext = Path(name).suffix.lower()
                m = suffix_re.search(stem)
                if not m:
                    continue
                base_stem = stem[: m.start()].strip().lower()
                sha = str(it.get("sha1") or "").upper()
                sz = int(it.get("size") or 0)
                has_orig = (
                    (base_stem, ext) in non_suffix_stems
                    or (sha and sz > 0 and sha_counts.get((sha, sz), 0) >= 2)
                    or (sz > 0 and size_counts.get(sz, 0) >= 2)
                )
                if self._dup_suffix_require_orig and not has_orig:
                    skipped_no_orig += 1
                    continue
                hits.append(it)
                total_bytes += sz

        for h in hits[:20]:
            logger.info(f"【P115Dedup】[(1)后缀命中] {h.get('path')} ({_human_size(int(h.get('size') or 0))})")

        note = "仅预览（未改动文件）"
        ok_c = 0
        fail_c = 0
        if self._dup_suffix_action == "move_trash" and hits:
            ok_c, fail_c = self._move_file_items(client, hits, self._trash_dir)
            note = f"移入 {self._trash_dir}: 成功 {ok_c} 个，失败 {fail_c} 个"
        elif self._dup_suffix_action == "delete" and hits:
            ids = [int(h["fileid"]) for h in hits if str(h.get("fileid") or "").isdigit()]
            for i in range(0, len(ids), 30):
                if self._stop_event.is_set():
                    break
                batch = ids[i : i + 30]
                try:
                    resp = client.fs_delete(batch)
                    if resp and resp.get("state", True):
                        ok_c += len(batch)
                    else:
                        fail_c += len(batch)
                except Exception as err:
                    fail_c += len(batch)
                    logger.warning(f"【P115Dedup】删除 (1) 后缀文件失败: {err}")
                if i + 30 < len(ids):
                    time.sleep(2.0)
            note = f"移入 115 回收站: 成功 {ok_c} 个，失败 {fail_c} 个"

        logger.info(
            f"【P115Dedup】(1)后缀清理完成: 命中={len(hits)}个 ({_human_size(total_bytes)}), "
            f"无原文件保护跳过={skipped_no_orig}个, 动作={note}"
        )
        return {
            "enabled": True,
            "count": len(hits),
            "bytes": total_bytes,
            "text": _human_size(total_bytes),
            "skipped_no_orig": skipped_no_orig,
            "ok": ok_c,
            "fail": fail_c,
            "note": note,
        }

    def _run_scan_worker(self, reason: str):
        started = time.time()
        try:
            self._last_scan_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            scan_dirs = self._parse_dir_list(self._scan_dirs) or ["/"]
            excludes = self._parse_dir_list(self._exclude_dirs)

            client = self._get_p115_client()
            has_sha1 = client is not None

            # 启用「(1)后缀副本清理」且填好了目录时，直通执行清理（跳过全盘去重与其它移动）
            if self._enable_dup_suffix_clean and self._dup_suffix_dir and not self._enable_merge_move:
                self._progress_text = "正在扫描并清理 (1) 后缀副本..."
                logger.info("【P115Dedup】检测到已启用「(1)后缀副本清理」，直通执行。")
                ds_summary = self._run_dup_suffix_clean(client, excludes)
                self.save_data("last_report", {"dup_suffix": ds_summary, "elapsed_sec": round(time.time() - started, 1)})
                if self._notify:
                    self.post_message(
                        mtype=NotificationType.Manual,
                        title="🧹 115 (1)后缀副本清理完成",
                        text=(
                            f"目录：{self._dup_suffix_dir}\n"
                            f"命中：{ds_summary.get('count', 0)} 个（{ds_summary.get('text', '0 B')}）\n"
                            f"无原文件保护跳过：{ds_summary.get('skipped_no_orig', 0)} 个\n"
                            f"结果：{ds_summary.get('note', '')}"
                        ),
                    )
                return

            # 启用「目录合并迁移」且填好了源/目标目录时，直通执行合并迁移：
            # 跳过全盘递归扫描与真重复/多版本/非PT 自动移动，避免误操作和多余 API 触发风控！
            if self._enable_merge_move and self._merge_src_dir and self._merge_dst_dir:
                self._progress_text = "正在执行目录合并迁移（已自动跳过全盘扫描）..."
                logger.info("【P115Dedup】检测到已启用「目录合并迁移」，自动跳过全盘扫描与其它自动移动，直通合并迁移。")
                merge_summary = self._run_merge_move(client, excludes, has_sha1=has_sha1)
                self.save_data("last_report", {"merge_move": merge_summary, "elapsed_sec": round(time.time() - started, 1)})
                if self._notify:
                    self.post_message(
                        mtype=NotificationType.Manual,
                        title="📁 115 目录合并迁移完成",
                        text=(
                            f"源目录：{self._merge_src_dir}\n"
                            f"目标目录：{self._merge_dst_dir}\n"
                            f"整文件夹直移：{merge_summary.get('direct_dirs', 0)} 个\n"
                            f"同片需合并目录：{merge_summary.get('merge_dirs', 0)} 个\n"
                            f"并入已有目录文件：{merge_summary.get('merged_files', 0)} 个\n"
                            f"迁前去重 (SHA1+大小)：{merge_summary.get('dup_count', 0)} 个（{merge_summary.get('dup_text', '0 B')}）\n"
                            f"结果：{merge_summary.get('note', '')}"
                        ),
                    )
                return

            if client is not None:
                files = self._scan_with_p115client(client, scan_dirs, excludes)
            else:
                logger.warning("【P115Dedup】未获取到 P115Client，回退到 StorageChain 扫描（仅支持大小与多版本提示）")
                files = self._scan_with_storage_chain(scan_dirs, excludes)

            self._progress_text = f"正在分析 {len(files)} 个文件..."
            report = self._analyze(files, has_sha1=has_sha1)
            mv_all_others = report.pop("_mv_all_others", [])
            non_pt_all_files = report.pop("_non_pt_all_files", [])

            compare_summary = {"enabled": False, "count": 0, "text": "0 B", "note": "未启用", "matches": []}
            if self._enable_compare:
                self._progress_text = "正在执行目录对比去重..."
                compare_summary = self._run_compare_dedup(client, excludes, has_sha1=has_sha1)
                logger.info(
                    f"【P115Dedup】目录对比去重: 基准={compare_summary.get('base_count', 0)}, "
                    f"目标={compare_summary.get('target_count', 0)}, "
                    f"命中重复={compare_summary['count']}个 ({compare_summary['text']}), "
                    f"动作={compare_summary['note']}"
                )
            report["compare"] = compare_summary
            merge_summary = {"enabled": False, "note": "未启用"}
            if self._enable_merge_move:
                self._progress_text = "正在执行目录合并迁移..."
                merge_summary = self._run_merge_move(client, excludes, has_sha1=has_sha1)
            report["merge_move"] = merge_summary
            report["elapsed_sec"] = round(time.time() - started, 1)
            self.save_data("last_report", report)

            logger.info(
                f"【P115Dedup】({reason}) 扫描完成: 文件={report['total_files']}, "
                f"真重复={report['exact_group_count']}组/{report['exact_dup_files']}个 "
                f"(可释放 {report['exact_reclaim_text']}), "
                f"多版本={report['multiversion_group_count']}组 "
                f"(冗余参考 {report['multiversion_extra_text']})"
            )

            action_note = "仅预览（未改动文件）"
            moved_ids = set()
            if self._action_mode in ("move", "delete") and has_sha1 and report["exact_dup_files"] > 0:
                ok_c, fail_c = self._execute_clean(report["exact_groups"], self._action_mode)
                for g in report["exact_groups"]:
                    if g.get("match_type") == "sha1+size":
                        for d in g.get("dupes") or []:
                            moved_ids.add(str(d.get("fileid") or ""))
                label = f"移入 {self._trash_dir}" if self._action_mode == "move" else "移入 115 回收站"
                action_note = f"{label}: 成功 {ok_c} 个，失败 {fail_c} 个"

            mv_note = "仅预览"
            if self._enable_multiversion and self._mv_action == "move" and has_sha1 and mv_all_others:
                mv_to_move = [f for f in mv_all_others if str(f.get("fileid") or "") not in moved_ids]
                if mv_to_move:
                    ok_m, fail_m = self._move_file_items(client, mv_to_move, self._mv_target_dir)
                    for f in mv_to_move:
                        moved_ids.add(str(f.get("fileid") or ""))
                    mv_note = f"移入 {self._mv_target_dir}: 成功 {ok_m} 个，失败 {fail_m} 个"

            non_pt_note = "仅预览"
            if self._enable_non_pt and self._non_pt_action == "move" and has_sha1 and non_pt_all_files:
                to_move = [f for f in non_pt_all_files if str(f.get("fileid") or "") not in moved_ids]
                if to_move:
                    ok_n, fail_n = self._move_file_items(client, to_move, self._non_pt_target_dir)
                    non_pt_note = f"移入 {self._non_pt_target_dir}: 成功 {ok_n} 个，失败 {fail_n} 个"

            if self._notify:
                self.post_message(
                    mtype=NotificationType.Manual,
                    title="🧹 115 网盘去重扫描完成",
                    text=(
                        f"扫描文件：{report['total_files']} 个（SHA1校验：{'是' if has_sha1 else '否-仅回退'}）\n"
                        f"真重复：{report['exact_group_count']} 组 / {report['exact_dup_files']} 个，可释放 {report['exact_reclaim_text']}\n"
                        f"同片多版本：{report['multiversion_group_count']} 组（参考体积 {report['multiversion_extra_text']}，{mv_note}）\n"
                        f"非PT命名：{report['non_pt_count']} 个（{report['non_pt_text']}，{non_pt_note}）\n"
                        + (
                            f"目录对比去重：{compare_summary['count']} 个（{compare_summary['text']}，{compare_summary['note']}）\n"
                            if compare_summary.get("enabled")
                            else ""
                        )
                        + (
                            f"目录合并迁移：直移 {merge_summary.get('direct_dirs', 0)} 个 / 合并 {merge_summary.get('merge_dirs', 0)} 个目录 / 迁前去重 {merge_summary.get('dup_count', 0)} 个（{merge_summary.get('dup_text', '0 B')}）\n  {merge_summary.get('note', '')}\n"
                            if merge_summary.get("enabled")
                            else ""
                        )
                        + f"去重动作：{action_note}"
                    ),
                )
        except Exception as err:
            self._last_error = str(err)
            logger.error(f"【P115Dedup】扫描异常: {err}", exc_info=True)
        finally:
            with self._lock:
                self._running = False
                self._progress_text = ""

    def _run_clean_worker(self, exact_groups: List[Dict[str, Any]], mode: str):
        try:
            ok_c, fail_c = self._execute_clean(exact_groups, mode)
            label = f"移入 {self._trash_dir}" if mode == "move" else "移入 115 回收站"
            logger.info(f"【P115Dedup】清理完成 ({label}): 成功 {ok_c}，失败 {fail_c}")
            if self._notify:
                self.post_message(
                    mtype=NotificationType.Manual,
                    title="🧹 115 真重复清理完成",
                    text=f"动作：{label}\n成功：{ok_c} 个\n失败：{fail_c} 个",
                )
        except Exception as err:
            self._last_error = str(err)
            logger.error(f"【P115Dedup】清理异常: {err}", exc_info=True)
        finally:
            with self._lock:
                self._running = False
                self._progress_text = ""

    # -------------------- 配置表单 (Vuetify) --------------------

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        form = [
            {
                "component": "VForm",
                "content": [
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
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "text": (
                                                "真重复使用 115 元数据 SHA1 + 精确字节大小比对（零下载、零误删）；"
                                                "同片多版本按片名/年份/TMDB ID/剧集 SxxExx 归组仅展示推荐，绝不自动删除。"
                                                "默认仅预览报告，推荐先看结果再开启「移入待删除目录」。"
                                            ),
                                        },
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enabled", "label": "启用插件"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enable_exact", "label": "SHA1真重复检测"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enable_multiversion", "label": "同片多版本筛查"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enable_non_pt", "label": "非PT命名筛查"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "mv_action",
                                            "label": "多版本处理方式（保留画质最高分）",
                                            "items": [
                                                {"title": "仅预览报告（安全）", "value": "dry_run"},
                                                {"title": "低分版本移入待核对目录（可逆）", "value": "move"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "mv_target_dir", "label": "多版本待核对目标目录", "placeholder": "/多版本待核对"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 2}, "content": [{"component": "VSwitch", "props": {"model": "mv_keep_diff_groups", "label": "不同组均保留"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "onlyonce", "label": "立即扫描一次"}}]},
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "non_pt_action",
                                            "label": "非PT视频处理",
                                            "items": [
                                                {"title": "仅预览报告（安全）", "value": "dry_run"},
                                                {"title": "移入非PT目录", "value": "move"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VTextField", "props": {"model": "non_pt_target_dir", "label": "非PT视频目标目录", "placeholder": "/非PT视频"}}]},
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
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "pt_keywords",
                                            "label": "PT 官组/站点后缀词（逗号分隔，仅按此列表判定）",
                                            "rows": 2,
                                        },
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "storage",
                                            "label": "复用 115 存储插件",
                                            "items": [
                                                {"title": "115网盘Pro (P115DiskPro)", "value": "P115DiskPro"},
                                                {"title": "115网盘Pro2 (P115DiskPro2)", "value": "P115DiskPro2"},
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
                                        "component": "VSelect",
                                        "props": {
                                            "model": "keep_strategy",
                                            "label": "真重复保留策略",
                                            "items": [
                                                {"title": "保留最早创建", "value": "earliest"},
                                                {"title": "保留最新创建", "value": "latest"},
                                                {"title": "保留路径最短", "value": "shortest_path"},
                                                {"title": "优先保留指定目录", "value": "prefer_dir"},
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
                                        "component": "VSelect",
                                        "props": {
                                            "model": "action_mode",
                                            "label": "真重复处理方式",
                                            "items": [
                                                {"title": "仅预览报告（最安全）", "value": "dry_run"},
                                                {"title": "移入待删除目录（推荐）", "value": "move"},
                                                {"title": "移入 115 回收站", "value": "delete"},
                                            ],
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
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "scan_dirs",
                                            "label": "扫描 115 目录（每行一个路径）",
                                            "placeholder": "/【115媒体库】\n/电影",
                                            "rows": 3,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "exclude_dirs",
                                            "label": "排除目录（每行一个路径）",
                                            "placeholder": "/待删除去重\n/重要备份",
                                            "rows": 3,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enable_compare", "label": "启用目录对比去重"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "compare_fast_folder_mode", "label": "极速仅读基准一级(防风控)"}}]},
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "compare_match_mode",
                                            "label": "对比匹配方式",
                                            "items": [
                                                {"title": "严格 SHA1 + 大小（零误删，推荐）", "value": "sha1"},
                                                {"title": "SHA1+大小 或 同片（TMDB/IMDb/片名+年份）", "value": "sha1_or_media"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "compare_action",
                                            "label": "对比命中后动作",
                                            "items": [
                                                {"title": "仅预览报告（安全）", "value": "dry_run"},
                                                {"title": "移入待删除目录（推荐）", "value": "move"},
                                                {"title": "移入 115 回收站", "value": "delete"},
                                            ],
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
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "compare_base_dirs",
                                            "label": "基准保留目录（每行一个，绝对不删）",
                                            "placeholder": "/【115媒体库】/【影库】/【电影】/【至尊宝原盘】\n/【115媒体库】/【影库】/【电影】/【SGNB原盘】",
                                            "rows": 3,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "compare_target_dirs",
                                            "label": "待清理目标目录（每行一个，只删这里面的重复）",
                                            "placeholder": "/【115媒体库】/【影库】/【蓝光原盘】",
                                            "rows": 3,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "enable_merge_move", "label": "启用目录合并迁移(同tmdbid合并+迁前SHA1去重)"}}]},
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "merge_dup_action",
                                            "label": "迁前发现完全重复(SHA1+大小)处理",
                                            "items": [
                                                {"title": "移入待删除目录（推荐）", "value": "move_trash"},
                                                {"title": "跳过不移（留在源目录）", "value": "skip"},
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
                                        "component": "VSelect",
                                        "props": {
                                            "model": "merge_action",
                                            "label": "目录合并迁移模式",
                                            "items": [
                                                {"title": "仅预览统计（安全，推荐先跑）", "value": "dry_run"},
                                                {"title": "执行合并迁移", "value": "execute"},
                                            ],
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
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "merge_src_dir",
                                            "label": "合并迁移源目录（图1）",
                                            "placeholder": "/【115媒体库】/【影库】/【蓝光原盘】",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "merge_dst_dir",
                                            "label": "合并迁移目标目录（图2）",
                                            "placeholder": "/【115媒体库】/【影库】/【电影】/【蓝光原盘】",
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "enable_dup_suffix_clean", "label": "启用 (1)/（1） 后缀副本清理"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VSwitch", "props": {"model": "dup_suffix_require_orig", "label": "仅在同目录有原文件/同大小副本时清理(防误删)"}}]},
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "dup_suffix_action",
                                            "label": "(1)后缀清理动作",
                                            "items": [
                                                {"title": "仅预览报告（安全）", "value": "dry_run"},
                                                {"title": "移入待删除目录（推荐）", "value": "move_trash"},
                                                {"title": "移入 115 回收站", "value": "delete"},
                                            ],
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
                                        "component": "VTextField",
                                        "props": {
                                            "model": "dup_suffix_dir",
                                            "label": "(1)后缀清理扫描目录",
                                            "placeholder": "/【115媒体库】/【影库】/【电影】/【蓝光原盘】",
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "trash_dir", "label": "待删除目录（移入模式）", "placeholder": "/待删除去重"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "prefer_dir", "label": "优先保留目录（可选）", "placeholder": "/【115媒体库】/【影库】"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 2}, "content": [{"component": "VTextField", "props": {"model": "min_size_mb", "label": "最小体积 (MB)", "type": "number"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 2}, "content": [{"component": "VTextField", "props": {"model": "cron", "label": "定时 Cron（可选）", "placeholder": "0 4 * * 0"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VTextField", "props": {"model": "cookie", "label": "115 Cookie（留空自动复用 P115DiskPro 登录态）", "type": "password"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "only_video", "label": "仅扫描视频文件"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "notify", "label": "完成后推送通知"}}]},
                        ],
                    },
                ],
            }
        ]
        return form, self._build_config_dict()

    # -------------------- 数据详情页 (Vuetify) --------------------

    def get_page(self) -> List[dict]:
        report = self.get_data("last_report") or {}
        exact_groups = report.get("exact_groups") or []
        mv_groups = report.get("multiversion_groups") or []
        compare = report.get("compare") or {}
        compare_matches = compare.get("matches") or []
        compare_rows = []
        for cm in compare_matches[:60]:
            compare_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(cm.get("name") or "-")},
                        {"component": "td", "text": str(cm.get("size_text") or "-")},
                        {"component": "td", "text": str(cm.get("match_reason") or "-")},
                        {"component": "td", "text": str(cm.get("base_path") or "-")},
                        {"component": "td", "text": str(cm.get("status") or "preview")},
                    ],
                }
            )
        if not compare_rows:
            compare_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 5, "class": "text-center text-medium-emphasis py-4"},
                            "text": "暂无目录对比命中记录",
                        }
                    ],
                }
            )
        non_pt_files = report.get("non_pt_files") or []

        status_text = (
            f"运行中：{self._progress_text or '扫描中...'}"
            if self._running
            else (f"上次扫描：{report.get('scan_time')}" if report.get("scan_time") else "尚未扫描")
        )

        exact_rows = []
        for g in exact_groups[:40]:
            keep = g.get("keep") or {}
            dupes = g.get("dupes") or []
            dupe_text = " / ".join(str(d.get("path") or "") for d in dupes[:3])
            if len(dupes) > 3:
                dupe_text += f" ...（共 {len(dupes)} 个）"
            exact_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(g.get("match_type") or "-")},
                        {"component": "td", "text": str(g.get("size_text") or "-")},
                        {"component": "td", "text": str(g.get("reclaim_text") or "-")},
                        {"component": "td", "text": str(keep.get("path") or "-")},
                        {"component": "td", "text": dupe_text or "-"},
                    ],
                }
            )
        if not exact_rows:
            exact_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 5, "class": "text-center text-medium-emphasis py-4"},
                            "text": "暂无真重复记录",
                        }
                    ],
                }
            )

        mv_rows = []
        for g in mv_groups[:40]:
            keep = g.get("keep") or {}
            others = g.get("others") or []
            other_text = " / ".join(f"{o.get('name')} ({o.get('size_text')})" for o in others[:3])
            if len(others) > 3:
                other_text += f" ...（共 {len(others)} 个）"
            mv_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(g.get("label") or "-")},
                        {"component": "td", "text": f"{keep.get('name')} ({keep.get('size_text')})"},
                        {"component": "td", "text": other_text or "-"},
                        {"component": "td", "text": str(g.get("extra_text") or "-")},
                    ],
                }
            )
        if not mv_rows:
            mv_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 4, "class": "text-center text-medium-emphasis py-4"},
                            "text": "暂无同片多版本记录",
                        }
                    ],
                }
            )

        non_pt_rows = []
        for f in non_pt_files[:40]:
            non_pt_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(f.get("name") or "-")},
                        {"component": "td", "text": str(f.get("size_text") or "-")},
                        {"component": "td", "text": str(f.get("path") or "-")},
                    ],
                }
            )
        if not non_pt_rows:
            non_pt_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 3, "class": "text-center text-medium-emphasis py-4"},
                            "text": "暂无非PT命名视频记录",
                        }
                    ],
                }
            )

        return [
            {
                "component": "div",
                "props": {"class": "pa-2"},
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "状态 / 文件数"},
                                            {"component": "div", "props": {"class": "text-subtitle-2 font-weight-bold mt-1"}, "text": f"{status_text}（{report.get('total_files', 0)} 个）"},
                                        ],
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "color": "success", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "SHA1 真重复"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": f"{report.get('exact_group_count', 0)} 组 / {report.get('exact_dup_files', 0)} 个"},
                                        ],
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "color": "warning", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "真重复可释放"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": str(report.get("exact_reclaim_text") or "0 B")},
                                        ],
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VCard",
                                        "props": {"variant": "tonal", "color": "info", "class": "pa-3"},
                                        "content": [
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "同片多版本"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": f"{report.get('multiversion_group_count', 0)} 组（{report.get('multiversion_extra_text') or '0 B'}）"},
                                        ],
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VCard",
                        "props": {"variant": "outlined", "class": "mt-4"},
                        "content": [
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "SHA1 真重复列表（前 40 组）"},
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
                                                    {"component": "th", "text": "校验方式"},
                                                    {"component": "th", "text": "单文件大小"},
                                                    {"component": "th", "text": "可释放"},
                                                    {"component": "th", "text": "保留路径"},
                                                    {"component": "th", "text": "重复副本"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": exact_rows},
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VCard",
                        "props": {"variant": "outlined", "class": "mt-4"},
                        "content": [
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "同片多版本列表（仅供人工核对，绝不自动删除）"},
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
                                                    {"component": "th", "text": "片名/集数"},
                                                    {"component": "th", "text": "推荐保留（按画质打分）"},
                                                    {"component": "th", "text": "其他版本"},
                                                    {"component": "th", "text": "参考冗余"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": mv_rows},
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VCard",
                        "props": {"variant": "outlined", "class": "mt-4"},
                        "content": [
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": f"目录对比去重明细（命中 {compare.get('count', 0)} 个 / {compare.get('text') or '0 B'}，基准目录绝不删除）"},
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
                                                    {"component": "th", "text": "待清理文件"},
                                                    {"component": "th", "text": "大小"},
                                                    {"component": "th", "text": "匹配依据"},
                                                    {"component": "th", "text": "基准保留文件"},
                                                    {"component": "th", "text": "状态"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": compare_rows},
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VCard",
                        "props": {"variant": "outlined", "class": "mt-4"},
                        "content": [
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": f"非 PT 命名视频列表（共 {report.get('non_pt_count', 0)} 个 / {report.get('non_pt_text') or '0 B'}，展示前 40 条）"},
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
                                                    {"component": "th", "text": "文件名"},
                                                    {"component": "th", "text": "大小"},
                                                    {"component": "th", "text": "路径"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": non_pt_rows},
                                ],
                            },
                        ],
                    },
                ],
            }
        ]
