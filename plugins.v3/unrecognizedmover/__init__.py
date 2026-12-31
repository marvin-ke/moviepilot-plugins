from datetime import datetime
from pathlib import Path
import re
import shutil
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
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.cron import CronTrigger

from app.schemas.types import MessageType as NotificationType
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase


_VIDEO_EXTS = {
    ".mkv", ".mp4", ".ts", ".m2ts", ".iso", ".avi", ".mov",
    ".wmv", ".flv", ".rmvb", ".webm", ".m4v", ".mpg", ".mpeg",
}

_MAX_RECORDS = 150
_MAX_RECOGNIZED_PREVIEW = 60

_TMDB_RE = re.compile(r"(?i)(?:tmdb|tmdbid)[=:\-\s]*(\d{2,9})")
_IMDB_RE = re.compile(r"(?i)(?:^|[^A-Za-z0-9])(tt\d{7,9})(?:[^A-Za-z0-9]|$)")
_YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z]{2,}")
_BRACKET_RE = re.compile(r"【([^】]+)】|\[([^\]]+)\]|《([^》]+)》")
_LEADING_INDEX_RE = re.compile(r"^\s*\d{1,4}\s*\.\s*")
_FS_BAD_CHARS_RE = re.compile(r'[\\/:*?"<>|]+')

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
_EDITION_NOISE_RE = re.compile(
    r"(?i)(?:[\s._\-]+(?:collector['’]?s|director['’]?s|ultimate|special|limited|anniversary|criterion|extended|unrated|uncut|theatrical|remastered|restored|deluxe)\s*(?:edition|cut|collection|version|boxset|box\s*set)?)"
)
_ALIAS_REGION_RE = re.compile(r"\s*\((?:港|台|港\s*台|台\s*港|中|英)\)|\s*(?:港|台)(?=\s|$)")


def _strip_accents(text: str) -> str:
    """将带音标的拉丁字符归一化为基础 ASCII 字母（如 ô -> o, é -> e）。"""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _split_camel_case_title(text: str) -> str:
    """
    拆分无空格连写驼峰英文片名，例如：
    'ViolenceinaWomen\'sPrison' -> "Violence in a Women's Prison"
    """
    if not text or _CJK_RE.search(text):
        return text
    # 只在存在明显连写词（长度>=8的无空格英文片段且含小写->大写跳变）时触发
    if not re.search(r"[a-z][A-Z]", text):
        return text
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    # 处理常见连写介词/冠词（如 'Violence ina Women's Prison'）
    s = re.sub(r"(?i)\b([a-z]{3,})(ina|ofa|inthe|ofthe|onthe|tothe)\b", lambda m: f"{m.group(1)} {m.group(2)}", s)
    s = re.sub(r"(?i)\bina\b", "in a", s)
    s = re.sub(r"(?i)\bofa\b", "of a", s)
    s = re.sub(r"(?i)\binthe\b", "in the", s)
    s = re.sub(r"(?i)\bofthe\b", "of the", s)
    s = re.sub(r"(?i)\bonthe\b", "on the", s)
    s = re.sub(r"(?i)\btothe\b", "to the", s)
    return re.sub(r"\s+", " ", s).strip()


def _safe_filename(text: str) -> str:
    return _FS_BAD_CHARS_RE.sub(" ", str(text or "")).strip(" ._-")


def _extract_media_ids(name: str, path: str = "") -> Tuple[Optional[str], Optional[str]]:
    """从文件名/路径中提取 tmdbid 与 imdbid（ttxxxxxxx）。"""
    tmdb_m = _TMDB_RE.search(path) or _TMDB_RE.search(name)
    imdb_m = _IMDB_RE.search(name) or _IMDB_RE.search(path)
    tmdb_id = tmdb_m.group(1) if tmdb_m else None
    imdb_id = imdb_m.group(1).lower() if imdb_m else None
    return tmdb_id, imdb_id


def _clean_title_piece(text: str) -> Tuple[str, Optional[str]]:
    """清洗单个候选片名片段，返回 (clean_title, year)。"""
    s = str(text or "").strip(" ._-[]【】《》")
    s = re.sub(r"@[A-Za-z0-9._\-]+$", "", s)
    s = _TAIL_TECH_RE.sub("", s)
    year_ms = list(_YEAR_RE.finditer(s))
    # 兼容片名本身就是 4 位数字年份的情况（如 '1917 2019'、'2012 2009'、'2046 2004'）
    year_m = year_ms[1] if (len(year_ms) >= 2 and year_ms[0].start() == 0) else (year_ms[0] if year_ms else None)
    year = year_m.group(1) if year_m else None
    if year_m:
        s = s[: year_m.start()]
    s = _ALIAS_REGION_RE.sub("", s)
    s = _EDITION_NOISE_RE.sub("", s)
    s = re.sub(r"(?i)(?:4k|uhdbd|uhd|fhd|diy|remux|hdr10\+?|hdr|dovi)$", "", s)
    s = re.sub(r"(?i)\b(?:4k|uhd|uhdbd|hd|diy|豆瓣电影top\s*\d*)\b", " ", s)
    s = s.replace(".", " ").replace("_", " ")
    s = re.sub(r"\s+", " ", s).strip(" ._-:：")
    return s, year


def _split_bilingual_candidates(piece: str) -> List[str]:
    """把 '王牌保镖 The Hitman's Bodyguard 2017' 拆成英文优先 + 中文兜底候选。"""
    raw_title, year = _clean_title_piece(piece)
    if not raw_title or len(raw_title) < 2:
        return []
    out: List[str] = []
    has_cjk = bool(_CJK_RE.search(raw_title))
    has_latin = bool(_LATIN_RE.search(raw_title))

    if has_cjk and has_latin:
        # 提取连续英文片名（去掉前面的中文）
        m_en = re.search(r"([A-Za-z][A-Za-z0-9'’&:\-\s]{2,})$", raw_title)
        if m_en:
            en = m_en.group(1).strip(" ._-")
            if len(en) >= 3:
                out.append(f"{en} ({year})" if year else en)
            zh = raw_title[: m_en.start()].strip(" ._-")
            if len(zh) >= 2:
                out.append(f"{zh} ({year})" if year else zh)
    elif has_cjk:
        # 处理 '泰坦尼克号 铁达尼号' 或 '敢死队 4 最终章 浴血任务4' 这类多别名
        parts = [p.strip() for p in re.split(r"\s{1,}", raw_title) if p.strip()]
        out.append(f"{raw_title} ({year})" if year else raw_title)
        if len(parts) >= 2 and not re.match(r"^\d+$", parts[0]):
            first = parts[0]
            if len(parts) >= 2 and re.match(r"^\d+$", parts[1]):
                first = f"{parts[0]} {parts[1]}"
            if first != raw_title and len(first) >= 2:
                out.append(f"{first} ({year})" if year else first)
    else:
        out.append(f"{raw_title} ({year})" if year else raw_title)
    return out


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
    # 关键修复：即使末尾带 -sGnB@CHDBits / -BHYS@OurBits，只要前半段是清晰的英文/数字片名+年份（无中文垃圾说明），必须保留！
    # 例如 'The.Lord.of.the.Rings.The.Return.of.the.King.2003.HKG.Extended.Disc1.Blu-ray.UHD.2160p...-sGnB@CHDBits'
    # 或 '1917 2019 V2 ULTRAHD BluRay...-sGnb@CHDBits' / 'Fast X 2023 V2 ULTRAHD BluRay...-sGnb@CHDBits'
    if not _CJK_RE.search(re.sub(r"@[^\s\[\]【】]+$", "", s)):
        head, year = _clean_title_piece(s)
        if year and head and len(head) >= 2 and not re.fullmatch(r"(?i)sgnb[-_\s]*\d+", head):
            return False
    if _STRONG_NOISE_RE.search(s):
        return True
    if "@" in s and len(s) < 35:
        return True
    # 如果包含技术词（如 Blu-ray/1080p），但前面本身有清晰片名（如 'Perfect Stranger 2007 Blu-ray CEE 1080p'），保留！
    if _TECH_ONLY_NOISE_RE.search(s):
        head, _ = _clean_title_piece(s)
        if len(head) >= 3 and (_CJK_RE.search(head) or _LATIN_RE.search(head)):
            return False
        return True
    return False


def _extract_smart_candidates(filename: str) -> List[str]:
    """
    针对 115 常见原盘/BDMV/PT 混合命名提取有序候选识别名（最多 5 个）。
    兼容：
    - 【SGNB-329】[海王 2 失落的王国][SGNB第329部UHD...]
    - 【蓝光原盘DIY中字】远方.Uzak.2002.1080p...
    - 145. 利刃出鞘 Knives Out 2019 [SGNB第145部...]
    - 158.UHD原盘DIY][SGNB第158部UHD原盘DIY][绝地战...]
    - 《黑衣人2》[DIY简繁字幕]Men.in.Black.II.2002...
    - [王牌保镖 The Hitman's Bodyguard 2017][DIY...]
    """
    stem = Path(filename).stem
    stem = _LEADING_INDEX_RE.sub("", stem).strip()

    book_titles: List[str] = []
    bracket_titles: List[str] = []

    for m in _BRACKET_RE.finditer(stem):
        g_black, g_sq, g_book = m.group(1), m.group(2), m.group(3)
        if g_book:
            if not _is_noise_bracket(g_book):
                book_titles.append(g_book.strip())
        elif g_black:
            if not _is_noise_bracket(g_black):
                bracket_titles.append(g_black.strip())
        elif g_sq:
            if not _is_noise_bracket(g_sq):
                bracket_titles.append(g_sq.strip())

    # 剥掉成对括号，保留剩余文本（兼容 '158.UHD原盘DIY][绝地战...' 这种缺左括号格式）
    rest = _BRACKET_RE.sub(" ", stem)
    if "]" in rest or "[" in rest:
        rest_parts = [p.strip() for p in re.split(r"[\[\]【】]+", rest) if p.strip()]
        for rp in rest_parts:
            if not _is_noise_bracket(rp):
                bracket_titles.append(rp)
        rest = ""

    # 英文+年份候选优先级最高，其次《书名号》，其次括号片名，其次正文
    en_cands: List[str] = []
    zh_cands: List[str] = []

    def _add(text: str):
        for c in _split_bilingual_candidates(text):
            if _LATIN_RE.search(c) and not _CJK_RE.search(c):
                if c not in en_cands:
                    en_cands.append(c)
            else:
                if c not in zh_cands:
                    zh_cands.append(c)

    if rest.strip():
        # 处理 '+' 双片合集原盘（如 'Five Shaolin Masters+Shaolin Temple.1974...'、
        # 'Draguse.or.the.Infernal.Mansion.1976+Le.bi...'）
        cleaned_rest = re.sub(r"(?i)hdr10\+", "HDR10", rest)
        if "+" in cleaned_rest:
            plus_parts = [p.strip() for p in cleaned_rest.split("+") if p.strip()]
            if len(plus_parts) >= 2:
                shared_year_m = _YEAR_RE.search(_TAIL_TECH_RE.sub("", cleaned_rest))
                shared_year = shared_year_m.group(1) if shared_year_m else None
                for pp in plus_parts[:2]:
                    pt, py = _clean_title_piece(pp)
                    if pt and len(pt) >= 3:
                        use_y = py or shared_year
                        _add(f"{pt} {use_y}" if use_y else pt)
        _add(rest)
    for bt in book_titles:
        _add(bt)
    for bt in bracket_titles:
        _add(bt)

    merged: List[str] = []
    for c in en_cands + zh_cands:
        if c not in merged:
            merged.append(c)
        # 音标归一化兜底（如 'Shuudôjo' -> 'Shuudojo'）
        if _LATIN_RE.search(c):
            ascii_c = _strip_accents(c)
            if ascii_c and ascii_c != c and ascii_c not in merged:
                merged.append(ascii_c)
            # 无空格连写驼峰拆分兜底（如 "ViolenceinaWomen'sPrison" -> "Violence in a Women's Prison"）
            camel_c = _split_camel_case_title(ascii_c or c)
            if camel_c and camel_c != c and camel_c != ascii_c and camel_c not in merged:
                merged.append(camel_c)

    # 英文候选逐词截短兜底（例如 'My Father Is A Hero Letter (1995)' -> 'My Father Is A Hero (1995)'，
    # 'Pirate Radio The Boat That Rocked (2009)' -> 'Pirate Radio (2009)'）
    if en_cands:
        base_en = en_cands[0]
        ym = re.search(r"\((\d{4})\)$", base_en)
        yr_str = f" ({ym.group(1)})" if ym else ""
        title_only = base_en[: ym.start()].strip() if ym else base_en
        words = title_only.split()
        if len(words) >= 4:
            for cut in (len(words) - 1, 2):
                if 2 <= cut < len(words):
                    trimmed = f"{' '.join(words[:cut])}{yr_str}"
                    if trimmed not in merged:
                        merged.append(trimmed)
        # 英文冠词兜底（如 'Confucian Confusion (1994)' -> 'A Confucian Confusion (1994)'）
        if 1 <= len(words) <= 5 and not re.match(r"(?i)^(?:a|an|the)\s+", title_only):
            for art in ("A ", "The "):
                art_cand = f"{art}{title_only}{yr_str}"
                if art_cand not in merged:
                    merged.append(art_cand)
    return merged[:12]


_RELEASE_TOKEN_RE = re.compile(
    r"(?i)(?:blu-?ray|ultrahd|uhd|2160p|1080p|1080i|720p|4k|hevc|avc|h\.?265|h\.?264|x265|x264|"
    r"atmos|truehd|dts-?hd|dts:x|dts|ddp?\d|lpcm|hdr10\+?|hdr|dovi|dolby|remux|web-?dl|webdl|sgnb|chdbits|ourbits|hdsky|mteam|ttg|adweb|hhweb|ubweb|qhstudio|bhys)"
)


def _extract_original_english_tail(file_path: str) -> str:
    """
    提取原文件名中的英文发布名/英文片名尾巴（不含中文、体积标签、冗余括号），
    例如：
    '【SGNB-321】[伸冤人] [SGNB 第 321部...BDJ菜单修改]The Equalizer 2014 ULTRAHD BluRay 2160p HEVC Atmos TrueHD7.1-sGnb@CHDBits][84.33GB].iso'
    -> 'The Equalizer 2014 ULTRAHD BluRay 2160p HEVC Atmos TrueHD7.1-sGnb@CHDBits'
    """
    stem = Path(file_path).stem
    # 去掉末尾体积标签如 [84.33GB] / [54.6GB]
    stem = re.sub(r"[\[\(【]\s*\d+(?:\.\d+)?\s*[GMKT]B\s*[\]\)】]\s*$", "", stem, flags=re.IGNORECASE).strip()
    stem = _LEADING_INDEX_RE.sub("", stem).strip()

    # 按括号边界拆段，从后往前找最像「原英文发布名」的一段
    parts = [p.strip(" ._-") for p in re.split(r"[\[\]【】《》]+", stem) if p.strip(" ._-")]
    best_with_release = ""
    best_with_year = ""
    for seg in reversed(parts):
        # 允许末尾 @组名 包含中文（如 -FFansDIY@至尊宝）
        seg_no_at_cjk = re.sub(r"@[^\s\[\]【】]+$", "", seg)
        # 如果主体不含中文，且是英文/数字开头
        if not _CJK_RE.search(seg_no_at_cjk) and re.search(r"^[A-Za-z0-9]", seg) and _LATIN_RE.search(seg_no_at_cjk):
            if re.fullmatch(r"(?i)(?:4k|uhd|uhdbd|hd|bd|diy|remux|2160p|1080p|720p|tt\d{7,9}|\d+(?:\.\d+)?[gt]b)", seg):
                continue
            if re.fullmatch(r"(?i)sgnb[-_\s]*\d+", seg):
                continue
            if re.fullmatch(r"[A-Za-z0-9]+-[A-Za-z0-9]+-\d+", seg):
                continue
            if re.fullmatch(r"(?i)(?:tmdb|tmdbid)[=:\-\s]*\d+", seg):
                continue
            if _RELEASE_TOKEN_RE.search(seg) or "@" in seg:
                best_with_release = seg
                break
            if _YEAR_RE.search(seg) and not best_with_year:
                best_with_year = seg

    if best_with_release:
        return _safe_filename(best_with_release)
    if best_with_year:
        return _safe_filename(best_with_year)

    # 兜底：从混合中文+英文段里截取英文部分（如 '王牌保镖 The Hitman's Bodyguard 2017'）
    for seg in parts:
        if _CJK_RE.search(seg) and _LATIN_RE.search(seg):
            m_en = re.search(r"([A-Za-z][A-Za-z0-9'’&:\-\s.@_]{3,})$", seg)
            if m_en:
                en = m_en.group(1).strip(" ._-")
                if not re.fullmatch(r"(?i)(?:4k|uhd|uhdbd|hd|bd|diy|remux|hdr|dovi)", en):
                    if _YEAR_RE.search(en) or _RELEASE_TOKEN_RE.search(en):
                        return _safe_filename(en)
    return ""


def _build_folder_name(title: str, year: str, tmdb_id: Any, imdb_id: Any) -> str:
    """生成片名文件夹：片名 (年份) [tmdbid=xxx]（与 /【至尊宝原盘】 结构一致）。"""
    safe_title = _safe_filename(title)
    if tmdb_id:
        return f"{safe_title} ({year}) [tmdbid={tmdb_id}]" if year else f"{safe_title} [tmdbid={tmdb_id}]"
    if imdb_id:
        return f"{safe_title} ({year}) [imdbid={imdb_id}]" if year else f"{safe_title} [imdbid={imdb_id}]"
    return f"{safe_title} ({year})" if year else safe_title


def _build_规范_filename(title: str, year: str, tmdb_id: Any, imdb_id: Any, file_path: str) -> str:
    """
    生成规范名：名称 年份 [tmdbid=xxx]原英文发布名.ext
    自动保留长度 <= 240 字符，避免 115 文件名超限。
    """
    ext = Path(file_path).suffix
    safe_title = _safe_filename(title)
    if tmdb_id:
        prefix = f"{safe_title} {year} [tmdbid={tmdb_id}]" if year else f"{safe_title} [tmdbid={tmdb_id}]"
    elif imdb_id:
        prefix = f"{safe_title} {year} [imdbid={imdb_id}]" if year else f"{safe_title} [imdbid={imdb_id}]"
    else:
        prefix = f"{safe_title} {year}" if year else safe_title

    en_tail = _extract_original_english_tail(file_path)
    # 避免重复粘贴已有 tmdbid 标记
    if en_tail:
        en_tail = re.sub(r"(?i)[\{\[]?(?:tmdb|tmdbid)[=:\-\s]*\d+[\}\]]?", "", en_tail).strip(" ._-")
        # 去掉末尾 115 重名生成的 (1) / (2) 等后缀（如 -FFansDIY@至尊宝(1) -> -FFansDIY@至尊宝）
        en_tail = re.sub(r"\s*\(\d+\)\s*$", "", en_tail).strip(" ._-")
        # 若尾巴纯等于片名本身且没有任何额外信息，就不重复拼
        if re.sub(r"\W+", "", en_tail).lower() == re.sub(r"\W+", "", safe_title).lower():
            en_tail = ""

    if en_tail:
        sep = "" if (tmdb_id or imdb_id) else " "
        max_tail = max(0, 240 - len(prefix) - len(ext) - len(sep))
        if len(en_tail) > max_tail:
            en_tail = en_tail[:max_tail].rstrip(" ._-")
        if en_tail:
            return f"{prefix}{sep}{en_tail}{ext}"
    return f"{prefix}{ext}"


def _human_size(num_bytes: int) -> str:
    size = float(max(0, int(num_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.2f} TB"


def _norm_path(path: str) -> str:
    text = str(path or "").strip().replace("\\", "/")
    if not text:
        return "/"
    if not text.startswith("/"):
        text = "/" + text
    while "//" in text:
        text = text.replace("//", "/")
    return text.rstrip("/") or "/"


class UnrecognizedMover(_PluginBase):
    """
    未识别媒体分拣助手：
    - 只调用 MoviePilot 原生元数据识别链路（MetaInfoPath + MediaChain.recognize_by_meta），
      不改名、不写 NFO、不下载海报
    - 识别成功的留在源目录不动
    - 识别失败的（默认仅预览报告）可一键挪到指定的未识别文件夹，支持保留相对子目录结构
    - 支持本地目录与 P115DiskPro / P115DiskPro2 存储
    - 全程后台守护线程执行，绝不占用 MP 生命周期准入锁
    """

    plugin_name = "未识别媒体分拣助手"
    plugin_desc = (
        "对指定目录（支持本地 / 115网盘Pro / 115网盘Pro2）仅做元数据识别："
        "识别成功的留在源目录不动，未识别的自动挪入指定文件夹。"
    )
    plugin_icon = (
        "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/"
        "main/icons/UnrecognizedMover.png"
    )
    plugin_version = "3.4.10"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "unrecognizedmover_"
    plugin_order = 34
    auth_level = 2

    def __init__(self):
        super().__init__()
        self._enabled: bool = False
        self._onlyonce: bool = False
        self._cron: str = ""
        self._storage: str = "local"  # local | P115DiskPro | P115DiskPro2
        self._scan_dirs: str = ""
        self._exclude_dirs: str = ""
        self._target_dir: str = ""
        self._preserve_structure: bool = True
        self._action_mode: str = "dry_run"  # dry_run | move
        self._rename_mode: str = "preview"  # preview | rename_recognized
        self._create_movie_folder: bool = False
        self._throttle_sec: float = 5.0
        self._batch_rest_every: int = 50
        self._min_size_mb: int = 50
        self._only_video: bool = True
        self._enable_smart_parse: bool = True
        self._notify: bool = True

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._running: bool = False
        self._progress_text: str = ""
        self._last_scan_at: str = ""
        self._last_error: str = ""

    def init_plugin(self, config: dict = None):
        self.stop_service()
        if config:
            self._enabled = bool(config.get("enabled", False))
            self._onlyonce = bool(config.get("onlyonce", False))
            self._cron = str(config.get("cron") or "").strip()
            st = str(config.get("storage") or "local").strip()
            self._storage = st if st in ("local", "P115DiskPro", "P115DiskPro2") else "local"
            self._scan_dirs = str(config.get("scan_dirs") or "").strip()
            self._exclude_dirs = str(config.get("exclude_dirs") or "").strip()
            self._target_dir = str(config.get("target_dir") or "").strip()
            self._preserve_structure = bool(config.get("preserve_structure", True))
            am = str(config.get("action_mode") or "dry_run").strip()
            self._action_mode = am if am in ("dry_run", "move") else "dry_run"
            rm = str(config.get("rename_mode") or "preview").strip()
            self._rename_mode = rm if rm in ("preview", "rename_recognized") else "preview"
            self._create_movie_folder = bool(config.get("create_movie_folder", False))
            self._throttle_sec = float(self._clamp_int(config.get("throttle_sec"), 5, 1, 60))
            self._batch_rest_every = self._clamp_int(config.get("batch_rest_every"), 50, 0, 500)
            self._min_size_mb = self._clamp_int(config.get("min_size_mb"), 50, 0, 102400)
            self._only_video = bool(config.get("only_video", True))
            self._enable_smart_parse = bool(config.get("enable_smart_parse", True))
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
            "target_dir": self._target_dir,
            "preserve_structure": self._preserve_structure,
            "action_mode": self._action_mode,
            "rename_mode": self._rename_mode,
            "create_movie_folder": self._create_movie_folder,
            "throttle_sec": int(self._throttle_sec),
            "batch_rest_every": self._batch_rest_every,
            "min_size_mb": self._min_size_mb,
            "only_video": self._only_video,
            "enable_smart_parse": self._enable_smart_parse,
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
                "summary": "获取识别分拣状态与最近报告",
            },
            {
                "path": "/scan",
                "endpoint": self.api_scan,
                "auth": "bear",
                "methods": ["POST"],
                "summary": "立即触发一次识别与未识别分拣",
            },
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled or not self._cron:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.warning(f"【UnrecognizedMover】Cron 表达式无效 ({self._cron}): {err}")
            return []
        return [
            {
                "id": "UnrecognizedMover.Scan",
                "name": f"{self.plugin_name}定时识别",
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
        return {
            "success": True,
            "enabled": self._enabled,
            "running": self._running,
            "progress_text": self._progress_text,
            "last_scan_at": self._last_scan_at,
            "last_error": self._last_error,
            "report": self.get_data("last_report") or {},
        }

    def api_scan(self) -> Dict[str, Any]:
        ok = self._kick_scan(reason="api_manual")
        return {
            "success": ok,
            "message": "已在后台启动元数据识别与分拣任务" if ok else "已有任务正在运行中",
        }

    # -------------------- 后台线程 --------------------

    def _kick_scan(self, reason: str = "manual") -> bool:
        with self._lock:
            if self._running:
                logger.info(f"【UnrecognizedMover】已有任务在运行，跳过本次触发 ({reason})")
                return False
            self._running = True
            self._stop_event.clear()
            self._progress_text = "正在初始化识别..."
            self._last_error = ""
        t = threading.Thread(
            target=self._run_worker,
            args=(reason,),
            daemon=True,
            name="UnrecognizedMoverWorker",
        )
        t.start()
        return True

    def _parse_dir_list(self, text: str) -> List[str]:
        dirs: List[str] = []
        for line in (text or "").replace(";", "\n").splitlines():
            p = line.strip()
            if p:
                dirs.append(_norm_path(p))
        return dirs

    def _is_excluded(self, path: str, excludes: List[str], target_norm: str) -> bool:
        np = _norm_path(path)
        if target_norm and (np == target_norm or np.startswith(target_norm + "/")):
            return True
        for ex in excludes:
            if np == ex or np.startswith(ex + "/"):
                return True
        return False

    def _format_recognized(self, mediainfo: Any, file_path: str) -> Tuple[bool, str, str, str]:
        if not mediainfo:
            return False, "", "", ""
        tmdb_id = getattr(mediainfo, "tmdb_id", None)
        douban_id = getattr(mediainfo, "douban_id", None)
        imdb_id = getattr(mediainfo, "imdb_id", None)
        if not (tmdb_id or douban_id or imdb_id):
            return False, "", "", ""
        title = getattr(mediainfo, "title", "") or getattr(mediainfo, "cn_name", "") or ""
        year = getattr(mediainfo, "year", "") or ""
        id_tag = f"TMDB:{tmdb_id}" if tmdb_id else (f"DB:{douban_id}" if douban_id else f"IMDb:{imdb_id}")
        label = f"{title} ({year}) [{id_tag}]".strip() if year else f"{title} [{id_tag}]".strip()
        rename_hint = _build_规范_filename(title, year, tmdb_id, imdb_id, file_path)
        folder_name = _build_folder_name(title, year, tmdb_id, imdb_id)
        return True, label, rename_hint, folder_name

    @staticmethod
    def _extract_expected_year(fname: str) -> Optional[int]:
        """提取文件名中最可信的 4 位上映年份（忽略 2160/1080 等分辨率）。"""
        years = [int(m.group(1)) for m in _YEAR_RE.finditer(fname)]
        for y in years:
            if 1900 <= y <= 2030:
                return y
        return None

    @staticmethod
    def _is_year_or_type_mismatch(mediainfo: Any, fname: str, expected_year: Optional[int]) -> Optional[str]:
        """
        防误识别校验：
        1) 文件名不含 SxxExx 却被识别成电视剧 -> 拒绝（防止 生化危机2002/生死狙击2007 误配电视剧）
        2) 文件名带明确年份且与 TMDB 返回年份相差 > 1 年 -> 拒绝（防止 Vision 2024 / 惊奇队长2019 / 疾速追杀2014 等误配）
        """
        if not mediainfo:
            return "空结果"
        mtype = str(getattr(mediainfo, "type", "") or "").lower()
        has_ep = bool(re.search(r"(?i)(?:^|[\s._\-\[\(])s\d{1,2}e\d{1,3}(?:$|[\s._\-\]\)])", fname))
        if not has_ep and ("tv" in mtype or "电视剧" in mtype):
            return f"类型不符(疑似电影却识别为电视剧:{getattr(mediainfo, 'title', '')})"
        mi_year_raw = str(getattr(mediainfo, "year", "") or "").strip()
        if expected_year and mi_year_raw.isdigit():
            mi_year = int(mi_year_raw)
            if abs(mi_year - expected_year) > 1:
                return f"年份不符(文件名={expected_year}, TMDB={mi_year}:{getattr(mediainfo, 'title', '')})"
        return None

    def _search_tmdb_adult_fallback(
        self,
        media_chain: Any,
        candidates: List[str],
        expected_year: Optional[int],
        file_path: str,
    ) -> Tuple[bool, str, str, str, str]:
        """
        常规识别完全失败后的兜底：直连 TMDB API 开启 include_adult=true 搜索电影。
        严格校验年份差 <= 1 年，不影响正常电影识别。
        """
        if not candidates:
            return False, "", "", "", ""
        try:
            import json as _json
            import urllib.parse as _up
            import urllib.request as _ur
            from app.core.config import settings

            api_key = str(getattr(settings, "TMDB_API_KEY", "") or "").strip()
            domain = str(getattr(settings, "TMDB_API_DOMAIN", "") or "api.themoviedb.org").strip().strip("/")
            if not api_key:
                return False, "", "", "", ""
        except Exception:
            return False, "", "", "", ""

        tried = set()
        for cand in candidates[:4]:
            # 去掉末尾 (YYYY) 作为纯片名 query
            q = re.sub(r"\s*\(\d{4}\)$", "", cand).strip()
            if not q or len(q) < 2 or q.lower() in tried:
                continue
            tried.add(q.lower())
            params = {
                "api_key": api_key,
                "query": q,
                "include_adult": "true",
                "language": "zh-CN",
            }
            if expected_year:
                params["year"] = str(expected_year)
            url = f"https://{domain}/3/search/movie?{_up.urlencode(params)}"
            try:
                req = _ur.Request(url, headers={"User-Agent": "MoviePilot-UnrecognizedMover/3.4.9"})
                with _ur.urlopen(req, timeout=8) as resp:
                    data = _json.loads(resp.read().decode("utf-8", errors="ignore"))
                results = data.get("results") or []
                for item in results[:5]:
                    rdate = str(item.get("release_date") or "").strip()
                    ryear = int(rdate[:4]) if (len(rdate) >= 4 and rdate[:4].isdigit()) else None
                    if expected_year and ryear and abs(ryear - expected_year) > 1:
                        continue
                    tmdbid = item.get("id")
                    if not tmdbid:
                        continue
                    try:
                        mi = media_chain.recognize_media(tmdbid=int(tmdbid))
                        ok, label, hint, folder_name = self._format_recognized(mi, file_path)
                        if ok:
                            return True, label, f"TMDB成人兜底({q})", hint, folder_name
                    except Exception:
                        continue
            except Exception as err:
                logger.debug(f"【UnrecognizedMover】TMDB adult fallback 异常 ({q}): {err}")
                continue
        return False, "", "", "", ""

    def _recognize_file(self, media_chain: Any, meta_cls: Any, file_path: str) -> Tuple[bool, str, str, str, str, str]:
        """
        仅做识别，不刮削、不改名、不写盘。
        返回 (recognized, media_label, method, rename_hint, folder_name, candidates_text)。
        """
        fname = Path(file_path).name
        candidates: List[str] = []
        reject_reasons: List[str] = []
        expected_year = self._extract_expected_year(fname)
        try:
            # 1) 智能模式：优先用文件名/路径中的 tmdbid / imdbid 直查（ID 直查最准，不做年份拦截）
            if self._enable_smart_parse:
                tmdb_id, imdb_id = _extract_media_ids(fname, file_path)
                if tmdb_id:
                    try:
                        mi = media_chain.recognize_media(tmdbid=int(tmdb_id))
                        ok, label, hint, folder_name = self._format_recognized(mi, file_path)
                        if ok:
                            return True, label, "TMDB ID直查", hint, folder_name, f"tmdbid={tmdb_id}"
                    except Exception:
                        pass
                if imdb_id:
                    try:
                        mi = media_chain.recognize_media(imdbid=imdb_id)
                        ok, label, hint, folder_name = self._format_recognized(mi, file_path)
                        if ok:
                            return True, label, "IMDb ID直查", hint, folder_name, imdb_id
                    except Exception:
                        pass

            # 2) MoviePilot 原生 MetaInfoPath 识别（加年份差>1年 & 误配电视剧拦截）
            meta = meta_cls(Path(file_path))
            mediainfo = media_chain.recognize_by_meta(meta)
            ok, label, hint, folder_name = self._format_recognized(mediainfo, file_path)
            if ok:
                mismatch = self._is_year_or_type_mismatch(mediainfo, fname, expected_year) if self._enable_smart_parse else None
                if not mismatch:
                    return True, label, "原生识别", hint, folder_name, "-"
                reject_reasons.append(f"原生:{mismatch}")

            # 3) 智能多候选清洗重试（兼容 SGNB / 【蓝光原盘】 / 《书名号》 / 编号前缀 / 缺左括号）
            if self._enable_smart_parse:
                candidates = _extract_smart_candidates(fname)
                # 如果候选里没有带年份但文件名有年份，补一个带年份版本优先试
                if expected_year:
                    enriched: List[str] = []
                    for c in candidates:
                        if not _YEAR_RE.search(c):
                            enriched.append(f"{c} ({expected_year})")
                        enriched.append(c)
                    candidates = enriched[:8]
                ext = Path(fname).suffix
                for cand in candidates:
                    try:
                        cand_meta = meta_cls(Path(f"{cand}{ext}"))
                        mi = media_chain.recognize_by_meta(cand_meta)
                        ok, label, hint, folder_name = self._format_recognized(mi, file_path)
                        if ok:
                            mismatch = self._is_year_or_type_mismatch(mi, fname, expected_year)
                            if not mismatch:
                                return True, label, f"智能候选({cand})", hint, folder_name, " | ".join(candidates)
                            reject_reasons.append(f"{cand}:{mismatch}")
                    except Exception:
                        continue

                # 4) TMDB include_adult=true 兜底（救回被 MP 默认过滤的欧美/日本老 R18 原盘）
                a_ok, a_label, a_method, a_hint, a_folder = self._search_tmdb_adult_fallback(
                    media_chain, candidates, expected_year, file_path
                )
                if a_ok:
                    return True, a_label, a_method, a_hint, a_folder, " | ".join(candidates)
            diag = " | ".join(reject_reasons + candidates) if (reject_reasons or candidates) else "-"
            return False, "", "未命中", "", "", diag
        except Exception as err:
            logger.debug(f"【UnrecognizedMover】识别异常 {file_path}: {err}")
            return False, f"异常: {err}", "异常", "", "", " | ".join(candidates) if candidates else "-"

    def _compute_dest_path(self, scan_root: str, file_path: str, target_dir: str) -> str:
        root_n = _norm_path(scan_root)
        file_n = _norm_path(file_path)
        target_n = _norm_path(target_dir)
        if self._preserve_structure and file_n.startswith(root_n + "/"):
            rel = file_n[len(root_n) + 1 :]
            return _norm_path(f"{target_n}/{rel}")
        return _norm_path(f"{target_n}/{Path(file_n).name}")

    def _move_local(self, src: str, dest: str) -> Tuple[bool, str]:
        try:
            src_p = Path(src)
            dest_p = Path(dest)
            if dest_p.exists():
                return False, f"目标已存在: {dest_p}"
            dest_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src_p), str(dest_p))
            return True, f"已移动到 {dest_p}"
        except Exception as err:
            return False, f"移动失败: {err}"

    def _get_p115_client(self) -> Any:
        """复用 P115DiskPro / P115DiskPro2 插件内部的 p115client。"""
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
                    if hasattr(obj, "fs_files") or hasattr(obj, "fs_dir_getid"):
                        return obj
        except Exception as err:
            logger.debug(f"【UnrecognizedMover】复用 P115Client 失败: {err}")
        return None

    def _ensure_p115_dir(self, client: Any, path: str) -> int:
        norm = _norm_path(path)
        if norm == "/":
            return 0
        try:
            resp = client.fs_dir_getid(norm)
            cid = int((resp or {}).get("id") or 0)
            if cid > 0:
                return cid
        except Exception:
            pass
        resp = client.fs_makedirs_app(norm)
        return int((resp or {}).get("cid") or (resp or {}).get("id") or 0)

    def _move_cloud(self, storage_chain: Any, schemas_mod: Any, fileitem: Any, dest: str, p115_client: Any = None) -> Tuple[bool, str]:
        if p115_client is not None and isinstance(fileitem, dict) and fileitem.get("fileid"):
            try:
                fid = int(fileitem["fileid"])
                dest_parent = str(Path(dest).parent)
                dest_cid = self._ensure_p115_dir(p115_client, dest_parent)
                if dest_cid <= 0:
                    return False, f"无法创建或定位目标目录: {dest_parent}"
                resp = p115_client.fs_move([fid], pid=dest_cid)
                if isinstance(resp, dict) and not resp.get("state", True):
                    return False, f"115 移动失败: {resp.get('error') or resp}"
                return True, f"已移动到 {dest}"
            except Exception as err:
                return False, f"115 移动失败: {err}"
        try:
            dest_p = Path(dest)
            ok = _call_with_timeout(
                lambda: storage_chain.move_file(
                    fileitem,
                    dest_p.parent,
                    dest_p.name,
                ),
                timeout_sec=60.0,
                label=f"移动云盘文件 {dest_p.name}",
            )
            if ok:
                return True, f"已移动到 {dest}"
            src_dir = _call_with_timeout(
                lambda: storage_chain.get_file_item(self._storage, dest_p.parent),
                timeout_sec=60.0,
                label=f"查询云盘目录 {dest_p.parent}",
            )
            if not src_dir:
                storage_chain.get_folder(
                    schemas_mod.FileItem(storage=self._storage, path=str(dest_p.parent), type="dir")
                )
            return False, "StorageChain 移动返回 False（请检查目标目录是否存在及存储插件权限）"
        except Exception as err:
            return False, f"网盘移动失败: {err}"

    def _rename_local(self, src: str, new_name: str) -> Tuple[bool, str]:
        try:
            src_p = Path(src)
            if src_p.name == new_name:
                return True, "已是规范名，跳过"
            dest_p = src_p.parent / new_name
            if dest_p.exists():
                return False, f"目标已存在: {dest_p.name}"
            src_p.rename(dest_p)
            return True, f"已改名为 {new_name}"
        except Exception as err:
            return False, f"改名失败: {err}"

    def _rename_cloud(self, storage_chain: Any, fileitem: Any, old_name: str, new_name: str, p115_client: Any = None) -> Tuple[bool, str]:
        if old_name == new_name:
            return True, "已是规范名，跳过"
        if p115_client is not None and isinstance(fileitem, dict) and fileitem.get("fileid"):
            try:
                fid = int(fileitem["fileid"])
                resp = p115_client.fs_rename((fid, new_name))
                if isinstance(resp, dict) and not resp.get("state", True):
                    return False, f"115 改名失败: {resp.get('error') or resp}"
                return True, f"已改名为 {new_name}"
            except Exception as err:
                return False, f"115 改名失败: {err}"
        try:
            ok = storage_chain.rename_file(fileitem, new_name)
            if ok:
                return True, f"已改名为 {new_name}"
            return False, "StorageChain 改名返回 False"
        except Exception as err:
            return False, f"网盘改名失败: {err}"

    def _organize_into_folder_local(self, src: str, scan_root: str, folder_name: str, new_name: str) -> Tuple[bool, str]:
        try:
            src_p = Path(src)
            dest_dir = Path(scan_root) / folder_name
            if src_p.parent == dest_dir:
                if src_p.name == new_name:
                    return True, "已在目标文件夹且已是规范名，跳过"
                return self._rename_local(src, new_name)
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_p = dest_dir / new_name
            if dest_p.exists():
                return False, f"目标已存在: {folder_name}/{new_name}"
            shutil.move(str(src_p), str(dest_p))
            return True, f"已归入 {folder_name}/{new_name}"
        except Exception as err:
            return False, f"归入文件夹失败: {err}"

    @staticmethod
    def _is_rate_limit_text(text: str) -> bool:
        low = str(text or "")
        return bool(
            re.search(
                r"(?i)(?:http(?:\s+error)?\s*(?:403|405|429)\b|status\s*[:=]?\s*(?:403|405|429)\b|method\s+not\s+allowed|too\s+many\s+requests|频繁|captcha|verify)",
                low,
            )
        )

    def _wait_for_rate_limit_recovery(self, p115_client: Any, reason: str, remaining: int) -> bool:
        """
        触发 405/403/429 后挂起等待（每 5 分钟轻探 1 次根目录，最多等 6 小时）。
        恢复返回 True（自动从断点继续），被 stop_service 取消或超时返回 False。
        """
        self._report_rate_limit_to_disk(reason)
        if p115_client is None:
            return False
        self._last_error = f"触发 115 风控，挂起等待恢复: {reason}"
        logger.warning(f"【UnrecognizedMover】触发 115 风控，已挂起等待恢复（每 5 分钟探测 1 次，剩余 {remaining} 部）: {reason}")
        if self._notify:
            try:
                self.post_message(
                    mtype=NotificationType.Manual,
                    title="⏸️ 未识别媒体分拣暂停（等待风控恢复）",
                    text=(
                        f"原因：{reason[:180]}\n"
                        f"剩余待处理：{remaining} 部\n"
                        f"策略：每 5 分钟自动轻探 1 次（最多等 6 小时），恢复后自动从断点继续！"
                    ),
                )
            except Exception:
                pass

        for attempt in range(1, 73):
            self._progress_text = f"风控挂起等待恢复 ({attempt}/72，每 5 分钟探测 1 次)"
            if self._stop_event.wait(300.0):
                logger.info("【UnrecognizedMover】风控等待期间收到停止信号，退出")
                return False
            try:
                resp = p115_client.fs_files({"cid": 0, "limit": 1})
                if isinstance(resp, dict) and not resp.get("state", True):
                    err_msg = str(resp.get("error") or resp.get("message") or resp)
                    if self._is_rate_limit_text(err_msg):
                        logger.info(f"【UnrecognizedMover】第 {attempt} 次探测仍在风控中，继续等待 5 分钟...")
                        continue
                    raise RuntimeError(err_msg)
                logger.info(f"【UnrecognizedMover】第 {attempt} 次探测成功，115 风控已恢复！继续处理剩余 {remaining} 部")
                self._last_error = ""
                if self._notify:
                    try:
                        self.post_message(
                            mtype=NotificationType.Manual,
                            title="▶️ 115 风控已恢复，继续整理任务",
                            text=f"探测已恢复正常，自动从断点继续处理剩余 {remaining} 部文件。",
                        )
                    except Exception:
                        pass
                return True
            except Exception as err:
                err_msg = str(err)
                logger.info(f"【UnrecognizedMover】第 {attempt} 次探测异常，继续等待 5 分钟: {err_msg}")
        logger.error("【UnrecognizedMover】等待 6 小时仍未恢复风控，本次任务退出")
        return False

    def _report_rate_limit_to_disk(self, err_text: str):
        """通知 115网盘Pro/Pro2 的风控监视器，便于恢复后自动 MP 机器人提醒。"""
        try:
            from app.core.plugin import PluginManager
            pm = PluginManager()
            inst = getattr(pm, "_running_plugins", {}).get(self._storage)
            if inst and hasattr(inst, "report_rate_limit"):
                inst.report_rate_limit(err_text)
        except Exception:
            pass

    def _organize_into_folder_cloud(
        self,
        p115_client: Any,
        fileitem: Any,
        src_path: str,
        scan_root: str,
        old_name: str,
        folder_name: str,
        new_name: str,
        dir_cache: Dict[str, int],
    ) -> Tuple[bool, str]:
        if p115_client is None or not isinstance(fileitem, dict) or not fileitem.get("fileid"):
            return False, "缺少 p115client 或 fileid，无法自动建文件夹移动"
        try:
            fid = int(fileitem["fileid"])
            dest_dir = _norm_path(f"{scan_root}/{folder_name}")
            if _norm_path(str(Path(src_path).parent)) == dest_dir:
                if old_name == new_name:
                    return True, "已在目标文件夹且已是规范名，跳过"
                return self._rename_cloud(None, fileitem, old_name, new_name, p115_client=p115_client)

            dest_cid = dir_cache.get(dest_dir, 0)
            if dest_cid <= 0:
                tm = _TMDB_RE.search(folder_name)
                if tm:
                    dest_cid = dir_cache.get(f"{_norm_path(scan_root)}::tmdb::{tm.group(1)}", 0)
            if dest_cid <= 0:
                dest_cid = self._ensure_p115_dir(p115_client, dest_dir)
                if dest_cid > 0:
                    dir_cache[dest_dir] = dest_cid
                    tm = _TMDB_RE.search(folder_name)
                    if tm:
                        dir_cache.setdefault(f"{_norm_path(scan_root)}::tmdb::{tm.group(1)}", dest_cid)
            if dest_cid <= 0:
                return False, f"创建文件夹失败: {folder_name}"

            resp = p115_client.fs_move([fid], pid=dest_cid)
            if isinstance(resp, dict) and not resp.get("state", True):
                return False, f"115 移入文件夹失败: {resp.get('error') or resp}"
            if old_name != new_name:
                if self._stop_event.wait(1.2):
                    return False, "已取消"
                rresp = p115_client.fs_rename((fid, new_name))
                if isinstance(rresp, dict) and not rresp.get("state", True):
                    return False, f"已移入 {folder_name}，但改名失败: {rresp.get('error') or rresp}"
            return True, f"已归入 {folder_name}/{new_name}"
        except Exception as err:
            return False, f"115 归入文件夹失败: {err}"

    def _collect_with_p115client(
        self,
        client: Any,
        scan_dirs: List[str],
        excludes: List[str],
        target_norm: str,
        dir_cache: Optional[Dict[str, int]] = None,
    ) -> List[Tuple[str, str, int, Any]]:
        from collections import deque
        from p115client.tool.attr import normalize_attr
        from p115client.tool.fs_files import fs_files_iter

        min_bytes = int(self._min_size_mb) * 1024 * 1024
        collected: List[Tuple[str, str, int, Any]] = []
        seen_cids = set()

        for root_dir in scan_dirs:
            if self._is_excluded(root_dir, excludes, target_norm):
                continue
            self._progress_text = f"正在通过 115 API 扫描: {root_dir}"
            logger.info(f"【UnrecognizedMover】开始通过 p115client 扫描 115 目录: {root_dir}")
            try:
                root_cid = 0
                if root_dir != "/":
                    resp = client.fs_dir_getid(root_dir)
                    root_cid = int((resp or {}).get("id") or 0)
                    if root_cid <= 0:
                        logger.warning(f"【UnrecognizedMover】115 目录不存在或无法定位 cid: {root_dir}")
                        continue

                queue = deque([(root_cid, _norm_path(root_dir))])
                rate_limited = False
                skipped_organized = 0
                while queue:
                    if self._stop_event.is_set():
                        logger.info("【UnrecognizedMover】收到停止信号，中止 115 目录遍历")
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
                                if self._is_excluded(fpath, excludes, target_norm):
                                    continue
                                if info.get("is_dir"):
                                    # 已整理好的片名目录（如 '英雄本色2 (1987) [tmdbid=18305]'）直接跳过不深入，省请求防 405
                                    sub_cid = int(info.get("id") or 0)
                                    tm = _TMDB_RE.search(name)
                                    if tm:
                                        skipped_organized += 1
                                        if dir_cache is not None and sub_cid > 0 and _norm_path(cur_path) == _norm_path(root_dir):
                                            dir_cache.setdefault(fpath, sub_cid)
                                            # 同片多版本复用同一个已有文件夹，避免 115 生成 (1) 重复文件夹
                                            if not re.search(r"\(\d+\)\s*$", name):
                                                dir_cache[f"{_norm_path(root_dir)}::tmdb::{tm.group(1)}"] = sub_cid
                                            else:
                                                dir_cache.setdefault(f"{_norm_path(root_dir)}::tmdb::{tm.group(1)}", sub_cid)
                                        continue
                                    if sub_cid > 0 and sub_cid not in seen_cids:
                                        queue.append((sub_cid, fpath))
                                    continue
                                size = int(info.get("size") or 0)
                                if size < min_bytes:
                                    continue
                                if self._only_video and Path(name).suffix.lower() not in _VIDEO_EXTS:
                                    continue
                                collected.append((
                                    root_dir,
                                    fpath,
                                    size,
                                    {"fileid": str(info.get("id") or ""), "name": name, "path": fpath},
                                ))
                                self._progress_text = f"正在列出 115 文件: {len(collected)} 个"
                        if queue:
                            time.sleep(0.5)
                    except Exception as err:
                        err_text = str(err)
                        logger.warning(f"【UnrecognizedMover】遍历目录 {cur_path} (cid={cid}) 异常: {err_text}")
                        if any(tok in err_text.lower() for tok in ("405", "403", "429", "method not allowed", "频繁", "captcha", "verify")):
                            self._last_error = f"触发 115 频率风控，已熔断停止遍历: {err_text}"
                            logger.error("【UnrecognizedMover】检测到 115 频率风控 (405/403/429)，已立即熔断停止遍历！")
                            rate_limited = True
                            break
                if skipped_organized:
                    logger.info(f"【UnrecognizedMover】已自动跳过 {skipped_organized} 个带 tmdbid 的已整理文件夹")
                if rate_limited:
                    break
            except Exception as err:
                logger.error(f"【UnrecognizedMover】扫描 {root_dir} 失败: {err}")
                self._last_error = f"{root_dir}: {err}"
        logger.info(f"【UnrecognizedMover】通过 p115client 共扫描到 {len(collected)} 个待识别文件")
        return collected

    def _collect_local_files(self, scan_dirs: List[str], excludes: List[str], target_norm: str) -> List[Tuple[str, str, int, Any]]:
        min_bytes = int(self._min_size_mb) * 1024 * 1024
        collected: List[Tuple[str, str, int, Any]] = []
        for root_dir in scan_dirs:
            base = Path(root_dir)
            if not base.exists() or not base.is_dir():
                logger.warning(f"【UnrecognizedMover】目录不存在: {base}")
                continue
            for fp in base.rglob("*"):
                if not fp.is_file():
                    continue
                fp_str = str(fp)
                if self._is_excluded(fp_str, excludes, target_norm):
                    continue
                if self._only_video and fp.suffix.lower() not in _VIDEO_EXTS:
                    continue
                try:
                    size = fp.stat().st_size
                except OSError:
                    continue
                if size < min_bytes:
                    continue
                collected.append((root_dir, fp_str, size, None))
        return collected

    def _collect_cloud_files(
        self,
        storage_chain: Any,
        schemas_mod: Any,
        scan_dirs: List[str],
        excludes: List[str],
        target_norm: str,
    ) -> List[Tuple[str, str, int, Any]]:
        min_bytes = int(self._min_size_mb) * 1024 * 1024
        collected: List[Tuple[str, str, int, Any]] = []
        for root_dir in scan_dirs:
            if self._is_excluded(root_dir, excludes, target_norm):
                continue
            self._progress_text = f"正在列出 {self._storage} 目录: {root_dir}"
            try:
                items = _call_with_timeout(
                    lambda: storage_chain.list_files(
                        schemas_mod.FileItem(storage=self._storage, path=root_dir, type="dir"),
                        recursion=True,
                    ) or [],
                    timeout_sec=60.0,
                    label=f"列出云盘目录 {root_dir}",
                )
            except Exception as err:
                logger.error(f"【UnrecognizedMover】列出 {root_dir} 失败: {err}")
                self._last_error = f"{root_dir}: {err}"
                continue
            for it in items:
                if getattr(it, "type", "") != "file":
                    continue
                fpath = str(getattr(it, "path", "") or "")
                if not fpath or self._is_excluded(fpath, excludes, target_norm):
                    continue
                if self._only_video and Path(fpath).suffix.lower() not in _VIDEO_EXTS:
                    continue
                size = int(getattr(it, "size", 0) or 0)
                if size < min_bytes:
                    continue
                collected.append((root_dir, fpath, size, it))
        return collected

    def _run_worker(self, reason: str):
        started = time.time()
        try:
            self._last_scan_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            scan_dirs = self._parse_dir_list(self._scan_dirs)
            excludes = self._parse_dir_list(self._exclude_dirs)
            target_norm = _norm_path(self._target_dir) if self._target_dir else ""

            if not scan_dirs:
                self._last_error = "未配置扫描目录"
                logger.warning("【UnrecognizedMover】未配置扫描目录，跳过")
                return
            if self._action_mode == "move" and not target_norm:
                self._last_error = "移动模式必须配置「未识别目标目录」"
                logger.warning(f"【UnrecognizedMover】{self._last_error}")
                return

            from app.chain.media import MediaChain
            from app.core.metainfo import MetaInfoPath

            media_chain = MediaChain()
            storage_chain = None
            schemas_mod = None

            dir_cache: Dict[str, int] = {}
            p115_client = None
            if self._storage == "local":
                files = self._collect_local_files(scan_dirs, excludes, target_norm)
            else:
                p115_client = self._get_p115_client()
                if p115_client is not None:
                    files = self._collect_with_p115client(p115_client, scan_dirs, excludes, target_norm, dir_cache=dir_cache)
                else:
                    logger.warning("【UnrecognizedMover】未获取到 P115Client，回退到 StorageChain.list_files")
                    from app.chain.storage import StorageChain
                    from app import schemas as schemas_mod
                    storage_chain = StorageChain()
                    files = self._collect_cloud_files(storage_chain, schemas_mod, scan_dirs, excludes, target_norm)

            total = len(files)
            recognized_count = 0
            renamed_count = 0
            rename_failed_count = 0
            unrecognized_count = 0
            moved_count = 0
            move_failed_count = 0
            records: List[Dict[str, Any]] = []
            recognized_records: List[Dict[str, Any]] = []

            for idx, (scan_root, fpath, size, fileitem) in enumerate(files, start=1):
                if self._stop_event.is_set():
                    logger.info("【UnrecognizedMover】收到停止信号，中止后续识别/处理")
                    break
                fname = Path(fpath).name
                self._progress_text = f"[{idx}/{total}] 识别: {fname}"
                ok, label, method, rename_hint, folder_name, cands_text = self._recognize_file(media_chain, MetaInfoPath, fpath)
                if ok:
                    recognized_count += 1
                    display_target = f"{folder_name}/{rename_hint}" if (self._create_movie_folder and folder_name) else rename_hint
                    rename_status = "preview"
                    rename_note = "仅预览"
                    abort_run = False
                    if self._rename_mode == "rename_recognized" and rename_hint:
                        rok, rmsg = True, ""
                        for _try in range(2):
                            rename_status = "preview"
                            if self._create_movie_folder and folder_name:
                                if self._storage == "local":
                                    rok, rmsg = self._organize_into_folder_local(fpath, scan_root, folder_name, rename_hint)
                                else:
                                    rok, rmsg = self._organize_into_folder_cloud(
                                        p115_client, fileitem, fpath, scan_root, fname, folder_name, rename_hint, dir_cache
                                    )
                            elif fname == rename_hint:
                                rok, rmsg = True, "已是规范名"
                                rename_status = "skipped"
                            elif self._storage == "local":
                                rok, rmsg = self._rename_local(fpath, rename_hint)
                            else:
                                rok, rmsg = self._rename_cloud(storage_chain, fileitem, fname, rename_hint, p115_client=p115_client)

                            if not rok and self._storage != "local" and rename_status != "skipped" and self._is_rate_limit_text(rmsg):
                                remaining = max(0, total - idx + 1)
                                if _try == 0 and self._wait_for_rate_limit_recovery(p115_client, rmsg, remaining):
                                    continue
                                abort_run = True
                            break

                        if rename_status != "skipped":
                            if rok:
                                renamed_count += 1
                                rename_status = "renamed"
                            else:
                                rename_failed_count += 1
                                rename_status = "failed"
                        rename_note = rmsg
                        if abort_run:
                            break
                        if self._storage != "local" and rename_status != "skipped":
                            if self._stop_event.wait(self._throttle_sec):
                                break
                            if self._batch_rest_every > 0 and renamed_count > 0 and renamed_count % self._batch_rest_every == 0:
                                logger.info(f"【UnrecognizedMover】已处理 {renamed_count} 部，主动休眠 30s 防 115 风控...")
                                if self._stop_event.wait(30.0):
                                    break
                    elif self._storage != "local":
                        time.sleep(0.12)

                    if recognized_count <= 15 or idx % 50 == 0:
                        logger.info(
                            f"【UnrecognizedMover】[{idx}/{total}] 已识别 ({method}): {fname} -> {display_target} [{rename_note}]"
                        )
                    else:
                        logger.debug(f"【UnrecognizedMover】已识别保留: {fname} -> {label} ({method}) [{rename_note}]")
                    if len(recognized_records) < _MAX_RECOGNIZED_PREVIEW:
                        recognized_records.append({
                            "name": fname,
                            "method": method,
                            "media": label,
                            "rename_hint": display_target,
                            "rename_status": rename_status,
                            "rename_note": rename_note,
                            "size_text": _human_size(size),
                        })
                    continue

                unrecognized_count += 1
                if unrecognized_count <= 15 or idx % 50 == 0:
                    logger.info(
                        f"【UnrecognizedMover】[{idx}/{total}] 未识别: {fname} (已试: {cands_text})"
                    )
                dest = self._compute_dest_path(scan_root, fpath, target_norm) if target_norm else "-"
                action_status = "preview"
                note = f"未识别（已试: {cands_text}）" if cands_text and cands_text != "-" else "未识别（仅预览，未移动）"

                if self._action_mode == "move" and target_norm:
                    if self._storage == "local":
                        moved, msg = self._move_local(fpath, dest)
                    else:
                        moved, msg = self._move_cloud(storage_chain, schemas_mod, fileitem, dest, p115_client=p115_client)
                        # 网盘移动节流，避免大量未识别文件连续请求触发 115 风控
                        time.sleep(1.5)
                    if moved:
                        moved_count += 1
                        action_status = "moved"
                    else:
                        move_failed_count += 1
                        action_status = "failed"
                    note = msg
                elif self._storage != "local":
                    # 轻微节流，保护 TMDB / 豆瓣识别频率
                    time.sleep(0.15)

                records.append({
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "name": fname,
                    "source": fpath,
                    "dest": dest,
                    "size_text": _human_size(size),
                    "status": action_status,
                    "note": note,
                })
                if idx % 50 == 0:
                    logger.info(
                        f"【UnrecognizedMover】进度 [{idx}/{total}] 已识别={recognized_count}, 未识别={unrecognized_count}, 已改名={renamed_count}, 已挪出={moved_count}"
                    )

            elapsed = round(time.time() - started, 1)
            report = {
                "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "storage": self._storage,
                "action_mode": self._action_mode,
                "rename_mode": self._rename_mode,
                "elapsed_sec": elapsed,
                "total": total,
                "recognized": recognized_count,
                "renamed": renamed_count,
                "rename_failed": rename_failed_count,
                "unrecognized": unrecognized_count,
                "moved": moved_count,
                "move_failed": move_failed_count,
                "recognized_records": recognized_records,
                "records": records[:_MAX_RECORDS],
            }
            self.save_data("last_report", report)

            logger.info(
                f"【UnrecognizedMover】({reason}) 完成: 总计={total}, "
                f"已识别保留={recognized_count}, 未识别={unrecognized_count}, "
                f"已挪出={moved_count}, 失败={move_failed_count}, 耗时={elapsed}s"
            )

            if self._notify:
                self.post_message(
                    mtype=NotificationType.Manual,
                    title="📂 未识别媒体分拣完成",
                    text=(
                        f"存储：{self._storage}｜模式：{'仅预览' if self._action_mode == 'dry_run' else '挪出未识别'}\n"
                        f"扫描文件：{total} 个\n"
                        f"已识别（留在源目录）：{recognized_count} 个\n"
                        f"未识别：{unrecognized_count} 个\n"
                        f"已挪出 / 失败：{moved_count} / {move_failed_count}"
                    ),
                )
        except Exception as err:
            self._last_error = str(err)
            logger.error(f"【UnrecognizedMover】执行异常: {err}", exc_info=True)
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
                                                "只调用 MoviePilot 原生元数据识别（不改名、不写 NFO、不下载海报）："
                                                "能识别出 TMDB / 豆瓣 / IMDb ID 的文件留在源目录原封不动；"
                                                "识别不出的按策略仅预览或挪到指定「未识别目标目录」。"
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
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "onlyonce", "label": "立即识别一次"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "preserve_structure", "label": "保留相对子目录"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "notify", "label": "完成后通知"}}]},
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
                                            "label": "存储位置",
                                            "items": [
                                                {"title": "本地存储 (local)", "value": "local"},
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
                                            "model": "action_mode",
                                            "label": "未识别处理方式",
                                            "items": [
                                                {"title": "仅预览报告（不动文件）", "value": "dry_run"},
                                                {"title": "自动挪到目标目录", "value": "move"},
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
                                        "component": "VTextField",
                                        "props": {
                                            "model": "target_dir",
                                            "label": "未识别目标目录",
                                            "placeholder": "/待人工整理",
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
                                            "label": "扫描源目录（每行一个路径）",
                                            "placeholder": "/media/movies\n/media/tv",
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
                                            "placeholder": "/待人工整理",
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
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 6},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "rename_mode",
                                            "label": "已识别文件命名方式",
                                            "items": [
                                                {"title": "仅预览建议名（名称 年份 [tmdbid=xxx]原英文名）", "value": "preview"},
                                                {"title": "直接重命名已识别文件（名称 年份 [tmdbid=xxx]原英文名）", "value": "rename_recognized"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VTextField", "props": {"model": "min_size_mb", "label": "最小体积 (MB)", "type": "number"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VTextField", "props": {"model": "cron", "label": "定时扫描 Cron（可选）", "placeholder": "0 3 * * *"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "only_video", "label": "仅识别视频文件"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 3}, "content": [{"component": "VSwitch", "props": {"model": "enable_smart_parse", "label": "原盘智能清洗与ID直查"}}]},
                            {"component": "VCol", "props": {"cols": 12, "md": 6}, "content": [{"component": "VSwitch", "props": {"model": "create_movie_folder", "label": "新建片名文件夹并移入（片名 (年份) [tmdbid=xxx]/）"}}]},
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {"component": "VCol", "props": {"cols": 6, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "throttle_sec", "label": "115 写入间隔(秒)", "type": "number"}}]},
                            {"component": "VCol", "props": {"cols": 6, "md": 4}, "content": [{"component": "VTextField", "props": {"model": "batch_rest_every", "label": "每 N 部自动休眠 30s (0禁用)", "type": "number"}}]},
                        ],
                    },
                ],
            }
        ]
        return form, self._build_config_dict()

    # -------------------- 数据详情页 (Vuetify) --------------------

    def get_page(self) -> List[dict]:
        report = self.get_data("last_report") or {}
        records = report.get("records") or []
        recognized_records = report.get("recognized_records") or []
        status_text = (
            f"运行中：{self._progress_text or '识别中...'}"
            if self._running
            else (f"上次扫描：{report.get('scan_time')}" if report.get("scan_time") else "尚未运行")
        )

        rec_rows = []
        for rr in recognized_records[:_MAX_RECOGNIZED_PREVIEW]:
            rst = rr.get("rename_status")
            r_color = "success" if rst == "renamed" else ("error" if rst == "failed" else "info")
            r_text = "已改名" if rst == "renamed" else ("改名失败" if rst == "failed" else ("跳过" if rst == "skipped" else "预览"))
            rec_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(rr.get("name") or "-")},
                        {"component": "td", "text": str(rr.get("method") or "-")},
                        {"component": "td", "text": str(rr.get("media") or "-")},
                        {"component": "td", "text": str(rr.get("rename_hint") or "-")},
                        {
                            "component": "td",
                            "content": [
                                {
                                    "component": "VChip",
                                    "props": {"size": "x-small", "color": r_color, "variant": "tonal"},
                                    "text": r_text,
                                }
                            ],
                        },
                    ],
                }
            )
        if not rec_rows:
            rec_rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 5, "class": "text-center text-medium-emphasis py-4"},
                            "text": "暂无已识别预览记录",
                        }
                    ],
                }
            )

        rows = []
        for rec in records[:60]:
            st = rec.get("status")
            chip_color = "success" if st == "moved" else ("error" if st == "failed" else "warning")
            chip_text = "已挪出" if st == "moved" else ("失败" if st == "failed" else "预览")
            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {"component": "td", "text": str(rec.get("name") or "-")},
                        {"component": "td", "text": str(rec.get("size_text") or "-")},
                        {"component": "td", "text": str(rec.get("source") or "-")},
                        {"component": "td", "text": str(rec.get("dest") or "-")},
                        {
                            "component": "td",
                            "content": [
                                {
                                    "component": "VChip",
                                    "props": {"size": "x-small", "color": chip_color, "variant": "tonal"},
                                    "text": chip_text,
                                }
                            ],
                        },
                        {"component": "td", "text": str(rec.get("note") or "-")},
                    ],
                }
            )
        if not rows:
            rows.append(
                {
                    "component": "tr",
                    "content": [
                        {
                            "component": "td",
                            "props": {"colspan": 6, "class": "text-center text-medium-emphasis py-6"},
                            "text": "暂无未识别文件记录",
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "状态 / 总数"},
                                            {"component": "div", "props": {"class": "text-subtitle-2 font-weight-bold mt-1"}, "text": f"{status_text}（{report.get('total', 0)} 个）"},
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "已识别（留在源目录）"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": str(report.get("recognized", 0))},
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "未识别"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": str(report.get("unrecognized", 0))},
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
                                            {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": "已挪出 / 失败"},
                                            {"component": "div", "props": {"class": "text-subtitle-1 font-weight-bold mt-1"}, "text": f"{report.get('moved', 0)} / {report.get('move_failed', 0)}"},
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
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "已识别结果与规范名（名称 年份 [tmdbid=xxx]原英文名，前 60 条）"},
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
                                                    {"component": "th", "text": "原文件名"},
                                                    {"component": "th", "text": "命中方式"},
                                                    {"component": "th", "text": "识别结果 (TMDB)"},
                                                    {"component": "th", "text": "规范名（保留原英文名）"},
                                                    {"component": "th", "text": "状态"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": rec_rows},
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VCard",
                        "props": {"variant": "outlined", "class": "mt-4"},
                        "content": [
                            {"component": "VCardTitle", "props": {"class": "text-subtitle-1"}, "text": "未识别文件明细（前 60 条）"},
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
                                                    {"component": "th", "text": "源路径"},
                                                    {"component": "th", "text": "目标路径"},
                                                    {"component": "th", "text": "状态"},
                                                    {"component": "th", "text": "说明"},
                                                ],
                                            }
                                        ],
                                    },
                                    {"component": "tbody", "content": rows},
                                ],
                            },
                        ],
                    },
                ],
            }
        ]
