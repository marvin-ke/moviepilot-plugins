"""AVBase scraper supporting structured Next.js metadata (__NEXT_DATA__) with HTML fallback."""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..models import ActorInfo, JavMetadata
from .base import HttpClient, clean_text


def _parse_avbase_date(raw: Any) -> str:
    txt = clean_text(str(raw or ""))
    if not txt:
        return ""
    iso = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", txt)
    if iso:
        return f"{iso.group(1)}-{int(iso.group(2)):02d}-{int(iso.group(3)):02d}"
    # JS Date string e.g. "Tue Oct 26 2021 09:00:00 GMT+0900 (Japan Standard Time)"
    js_m = re.search(r"[A-Za-z]{3}\s+([A-Za-z]{3})\s+(\d{1,2})\s+(\d{4})", txt)
    if js_m:
        try:
            dt = datetime.strptime(f"{js_m.group(1)} {int(js_m.group(2)):02d} {js_m.group(3)}", "%b %d %Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass
    return ""


def _named_field(val: Any) -> str:
    if isinstance(val, dict):
        return clean_text(str(val.get("name") or ""))
    return clean_text(str(val or ""))


def scrape(client: HttpClient, number: str) -> Optional[JavMetadata]:
    upper_num = number.upper().strip()
    url = f"https://www.avbase.net/works/{upper_num}"
    soup = client.get_soup(url)
    if not soup:
        return None

    work: Dict[str, Any] = {}
    nd = soup.select_one("script#__NEXT_DATA__")
    if nd and nd.string:
        try:
            data = json.loads(nd.string)
            candidate = ((data.get("props") or {}).get("pageProps") or {}).get("work")
            if isinstance(candidate, dict):
                work = candidate
        except Exception:
            work = {}

    h1 = soup.select_one("h1")
    raw_title = clean_text(str(work.get("title") or "")) or clean_text(h1.get_text() if h1 else "")
    if not raw_title or "404" in raw_title:
        return None
    title = re.sub(rf"^{re.escape(upper_num)}\s*", "", raw_title, flags=re.IGNORECASE).strip() or raw_title

    products = [p for p in (work.get("products") or []) if isinstance(p, dict)]
    prod: Dict[str, Any] = next((p for p in products if p.get("image_url") or p.get("thumbnail_url")), products[0] if products else {})

    cover_url = clean_text(str(prod.get("image_url") or prod.get("thumbnail_url") or ""))
    if not cover_url:
        og_img = soup.select_one("meta[property='og:image']")
        if og_img and og_img.get("content"):
            cover_url = clean_text(og_img["content"])

    studio = _named_field(prod.get("maker"))
    label = _named_field(prod.get("label"))
    series = _named_field(prod.get("series"))
    iteminfo = prod.get("iteminfo") if isinstance(prod.get("iteminfo"), dict) else {}
    plot = clean_text(str(iteminfo.get("description") or work.get("note") or ""))

    actors: List[ActorInfo] = []
    for cast in (work.get("casts") or []):
        if not isinstance(cast, dict):
            continue
        actor_obj = cast.get("actor") if isinstance(cast.get("actor"), dict) else {}
        aname = clean_text(str(actor_obj.get("name") or ""))
        if aname and not any(x.name == aname for x in actors):
            actors.append(ActorInfo(name=aname, role="女优"))
    if not actors:
        for a in soup.select("a[href^='/talents/']"):
            aname = clean_text(a.get_text())
            if aname and not any(x.name == aname for x in actors):
                actors.append(ActorInfo(name=aname, role="女优"))

    genres: List[str] = []
    for g_obj in (work.get("genres") or []):
        gname = _named_field(g_obj)
        if gname and gname not in genres:
            genres.append(gname)
    if not genres:
        for a in soup.select("a[href*='/works?genre=']"):
            gname = clean_text(a.get_text())
            if gname and gname not in genres:
                genres.append(gname)

    release_date = _parse_avbase_date(prod.get("date")) or _parse_avbase_date(work.get("min_date"))
    if not release_date:
        text_all = soup.get_text(" ", strip=True)
        dm = re.search(r"(\d{4})[/-](\d{2})[/-](\d{2})", text_all)
        if dm:
            release_date = f"{dm.group(1)}-{dm.group(2)}-{dm.group(3)}"
    year = release_date[:4] if len(release_date) >= 4 and release_date[:4].isdigit() else ""

    sample_images: List[str] = []
    for s in (prod.get("sample_image_urls") or []):
        if isinstance(s, dict):
            s_url = clean_text(str(s.get("l") or s.get("s") or ""))
            if s_url and s_url not in sample_images:
                sample_images.append(s_url)

    return JavMetadata(
        number=upper_num,
        title=title,
        original_title=title,
        plot=plot,
        release_date=release_date,
        year=year,
        studio=studio,
        maker=studio,
        label=label,
        series=series,
        actors=actors,
        genres=genres,
        cover_url=cover_url,
        sample_images=sample_images[:12],
        source="avbase",
        source_url=url,
        sources_used=["avbase"],
    )
