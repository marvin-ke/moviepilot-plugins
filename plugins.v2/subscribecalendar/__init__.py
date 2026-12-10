"""MoviePilot v3 plugin: SubscribeCalendar (订阅追剧日历)."""
from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.log import logger
from app.plugins import _PluginBase


class SubscribeCalendar(_PluginBase):
    plugin_name = "订阅追剧日历"
    plugin_desc = "日历视图展示已订阅影片下载与入库进度，点击剧集可查看完整下载详情。"
    plugin_icon = "https://raw.githubusercontent.com/marvin-ke/moviepilot-plugins/main/icons/SubscribeCalendar.png"
    plugin_version = "1.1.1"
    plugin_author = "marvin"
    author_url = "https://github.com/marvin-ke"
    plugin_config_prefix = "subscribecalendar_"
    plugin_order = 25
    auth_level = 1

    _config: Dict[str, Any] = {}

    def init_plugin(self, config: dict = None):
        self._config = dict(config or {})

    def get_state(self) -> bool:
        return bool(self._config.get("enabled", True))

    def stop_service(self):
        pass

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        return []

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        return [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "enabled",
                                            "label": "启用插件",
                                            "hint": "开启后可在「查看数据」中查看订阅追剧日历",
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
                                            "model": "media_type",
                                            "label": "媒体类型筛选",
                                            "items": [
                                                {"title": "全部", "value": "all"},
                                                {"title": "电影", "value": "电影"},
                                                {"title": "电视剧", "value": "电视剧"},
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
                                            "model": "month_offset",
                                            "label": "显示月份",
                                            "items": [
                                                {"title": "本月", "value": 0},
                                                {"title": "上个月", "value": -1},
                                                {"title": "两个月前", "value": -2},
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
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "include_completed",
                                            "label": "包含已完成订阅",
                                            "hint": "同时显示历史已完成订阅的影片记录",
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                ],
            }
        ], {
            "enabled": True,
            "media_type": "all",
            "month_offset": 0,
            "include_completed": True,
        }

    @staticmethod
    def _parse_dt(raw: Any) -> Optional[datetime]:
        if isinstance(raw, datetime):
            return raw
        s = str(raw or "").strip()
        if not s:
            return None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S"):
            try:
                return datetime.strptime(s[:19], fmt)
            except ValueError:
                continue
        return None

    @staticmethod
    def _relative_time(dt: Optional[datetime], now: datetime) -> str:
        if not dt:
            return "-"
        diff = max(0, int((now - dt).total_seconds()))
        if diff < 3600:
            return f"{max(1, diff // 60)} 分钟前"
        if diff < 86400:
            return f"{diff // 3600} 小时前"
        days = diff // 86400
        if days < 30:
            return f"{days} 天前"
        return f"{days // 30} 个月前"

    @staticmethod
    def _extract_episodes(episodes_str: str, torrent_name: str) -> List[int]:
        eps: List[int] = []
        raw = str(episodes_str or "").strip()
        if raw:
            for m in re.findall(r"\d+", raw):
                try:
                    eps.append(int(m))
                except ValueError:
                    pass
        if not eps and torrent_name:
            m_range = re.search(r"(?i)S\d{1,2}E(\d{1,4})(?:\s*[-~]\s*E?(\d{1,4}))?", torrent_name)
            if m_range:
                start_e = int(m_range.group(1))
                end_e = int(m_range.group(2)) if m_range.group(2) else start_e
                if end_e >= start_e and (end_e - start_e) <= 50:
                    eps.extend(range(start_e, end_e + 1))
                else:
                    eps.append(start_e)
            else:
                m_ep = re.search(r"(?i)(?:EP?|第)\s*(\d{1,4})(?:\s*集)?", torrent_name)
                if m_ep:
                    eps.append(int(m_ep.group(1)))
        return sorted(set(eps))

    @staticmethod
    def _format_episode_label(eps: List[int], media_type: str) -> str:
        if media_type == "电影":
            return "电影"
        if not eps:
            return "剧集"
        if len(eps) == 1:
            return f"第{eps[0]}集"
        if eps[-1] - eps[0] == len(eps) - 1:
            return f"第{eps[0]}-{eps[-1]}集"
        return f"第{eps[0]}..{eps[-1]}集({len(eps)}集)"

    def _load_data(self, target_year: int, target_month: int) -> Tuple[Dict[str, Any], Dict[int, List[dict]], List[dict]]:
        cfg = self._config or {}
        media_filter = str(cfg.get("media_type") or "all")
        include_completed = bool(cfg.get("include_completed", True))

        sub_by_tmdb: Dict[str, dict] = {}
        sub_by_douban: Dict[str, dict] = {}
        sub_by_title: Dict[str, dict] = {}
        shows_map: Dict[str, dict] = {}

        def _register_sub(item: Any, status_label: str):
            name = str(getattr(item, "name", "") or "").strip()
            year = str(getattr(item, "year", "") or "").strip()
            mtype = str(getattr(item, "type", "") or "").strip() or "电视剧"
            if media_filter != "all" and mtype != media_filter:
                return
            tmdb = str(getattr(item, "tmdbid", "") or "").strip()
            douban = str(getattr(item, "doubanid", "") or "").strip()
            poster = str(getattr(item, "poster", "") or "").strip()
            total_ep = int(getattr(item, "total_episode", 0) or 0)
            lack_ep = int(getattr(item, "lack_episode", 0) or 0)
            done_ep = max(0, total_ep - lack_ep) if total_ep > 0 else 0
            desc = str(getattr(item, "description", "") or "").strip()
            key = f"tmdb:{tmdb}" if (tmdb and tmdb != "0") else (f"douban:{douban}" if douban else f"title:{name.lower()}")
            info = shows_map.get(key) or {
                "key": key,
                "name": name or "-",
                "year": year,
                "type": mtype,
                "tmdbid": tmdb,
                "poster": poster,
                "status": status_label,
                "total_ep": total_ep,
                "done_ep": done_ep,
                "description": desc,
                "downloads": [],
                "latest_dt": None,
            }
            if poster and not info.get("poster"):
                info["poster"] = poster
            if total_ep > 0 and info.get("total_ep", 0) <= 0:
                info["total_ep"] = total_ep
                info["done_ep"] = done_ep
            if status_label == "订阅中":
                info["status"] = "订阅中"
            shows_map[key] = info
            if tmdb and tmdb != "0":
                sub_by_tmdb.setdefault(tmdb, info)
            if douban:
                sub_by_douban.setdefault(douban, info)
            if name:
                sub_by_title.setdefault(name.lower(), info)

        try:
            from app.db.subscribe_oper import SubscribeOper
            sub_oper = SubscribeOper()
            active_list = sub_oper.list() if hasattr(sub_oper, "list") else (sub_oper.get_all() if hasattr(sub_oper, "get_all") else [])
            for s in (active_list or []):
                _register_sub(s, "订阅中")

            if include_completed:
                done_list = []
                if hasattr(sub_oper, "list_history"):
                    done_list = sub_oper.list_history() or []
                else:
                    try:
                        from app.db.subscribehistory_oper import SubscribeHistoryOper
                        sh_oper = SubscribeHistoryOper()
                        if hasattr(sh_oper, "list"):
                            done_list = sh_oper.list() or []
                        elif hasattr(sh_oper, "list_by_type"):
                            done_list = (sh_oper.list_by_type("电影") or []) + (sh_oper.list_by_type("电视剧") or [])
                    except Exception:
                        pass
                for s in done_list:
                    _register_sub(s, "已完成")
        except Exception as e:
            logger.debug(f"加载订阅列表失败: {e}")

        # 索引整理历史（同时按 hash 与 title/tmdbid 匹配，避免未关联 hash 时误判为未整理）
        tr_hashes: set = set()
        tr_titles: set = set()
        tr_tmdbs: set = set()
        tr_oper = None
        try:
            from app.db.transferhistory_oper import TransferHistoryOper
            tr_oper = TransferHistoryOper()
            tr_list = []
            if hasattr(tr_oper, "list_by_date"):
                since_tr = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
                tr_list = tr_oper.list_by_date(since_tr) or []
            elif hasattr(tr_oper, "list_by_page"):
                tr_list = tr_oper.list_by_page(page=1, count=500) or []
            for th in tr_list:
                if not getattr(th, "status", True):
                    continue
                th_hash = str(getattr(th, "download_hash", "") or "").strip().lower()
                th_title = str(getattr(th, "title", "") or "").strip().lower()
                th_tmdb = str(getattr(th, "tmdbid", "") or "").strip()
                if th_hash:
                    tr_hashes.add(th_hash)
                if th_title:
                    tr_titles.add(th_title)
                if th_tmdb and th_tmdb != "0":
                    tr_tmdbs.add(th_tmdb)
        except Exception as e:
            logger.debug(f"索引整理历史失败: {e}")

        day_buckets: Dict[int, Dict[str, dict]] = {}
        matched_count = 0

        try:
            from app.db.downloadhistory_oper import DownloadHistoryOper
            dl_oper = DownloadHistoryOper()
            dl_list = []
            if hasattr(dl_oper, "list_by_page"):
                dl_list = dl_oper.list_by_page(page=1, count=500) or []
            elif hasattr(dl_oper, "list"):
                dl_list = dl_oper.list() or []
            elif hasattr(dl_oper, "get_by_date"):
                since_dt = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
                dl_list = dl_oper.get_by_date(since_dt) or []

            for dl in dl_list:
                tmdb = str(getattr(dl, "tmdbid", "") or "").strip()
                douban = str(getattr(dl, "doubanid", "") or "").strip()
                title = str(getattr(dl, "title", "") or "").strip()
                show = (
                    (sub_by_tmdb.get(tmdb) if tmdb and tmdb != "0" else None)
                    or (sub_by_douban.get(douban) if douban else None)
                    or (sub_by_title.get(title.lower()) if title else None)
                )
                if not show:
                    continue

                matched_count += 1
                dl_hash = str(getattr(dl, "download_hash", "") or "").strip().lower()
                t_name = str(getattr(dl, "torrent_name", "") or "-")
                ep_list = self._extract_episodes(str(getattr(dl, "episodes", "") or ""), t_name)
                dl_dt = self._parse_dt(getattr(dl, "date", None))
                dl_img = str(getattr(dl, "image", "") or "").strip()
                if dl_img and not show.get("poster"):
                    show["poster"] = dl_img

                organized = False
                if dl_hash and dl_hash in tr_hashes:
                    organized = True
                elif tr_oper and dl_hash and hasattr(tr_oper, "get_by"):
                    try:
                        th = tr_oper.get_by(download_hash=dl_hash)
                        th_items = th if isinstance(th, list) else ([th] if th else [])
                        organized = any(getattr(x, "status", True) for x in th_items)
                    except Exception:
                        pass
                if not organized:
                    if (tmdb and tmdb in tr_tmdbs) or (title and title.lower() in tr_titles):
                        organized = True
                    elif show.get("total_ep", 0) > 0 and show.get("done_ep", 0) >= show.get("total_ep", 0):
                        organized = True

                dl_entry = {
                    "dt": dl_dt,
                    "date_str": str(getattr(dl, "date", "") or "-"),
                    "torrent_name": t_name,
                    "ep_label": self._format_episode_label(ep_list, show["type"]),
                    "site": str(getattr(dl, "torrent_site", "") or "-"),
                    "downloader": str(getattr(dl, "downloader", "") or "-"),
                    "organized": organized,
                }
                show["downloads"].append(dl_entry)
                if dl_dt and (show["latest_dt"] is None or dl_dt > show["latest_dt"]):
                    show["latest_dt"] = dl_dt

                if dl_dt and dl_dt.year == target_year and dl_dt.month == target_month:
                    d_num = dl_dt.day
                    day_map = day_buckets.setdefault(d_num, {})
                    card = day_map.get(show["key"])
                    if not card:
                        card = {
                            "show": show,
                            "episodes": [],
                            "latest_dt": dl_dt,
                            "organized": organized,
                        }
                        day_map[show["key"]] = card
                    card["episodes"].extend(ep_list)
                    if dl_dt > card["latest_dt"]:
                        card["latest_dt"] = dl_dt
                    if organized:
                        card["organized"] = True
        except Exception as e:
            logger.debug(f"加载订阅下载历史失败: {e}")

        calendar_days: Dict[int, List[dict]] = {}
        for d_num, show_cards in day_buckets.items():
            cards_list = list(show_cards.values())
            cards_list.sort(key=lambda c: c["latest_dt"], reverse=True)
            for c in cards_list:
                c["ep_label"] = self._format_episode_label(sorted(set(c["episodes"])), c["show"]["type"])
            calendar_days[d_num] = cards_list

        shows_with_downloads = [s for s in shows_map.values() if s["downloads"]]
        shows_with_downloads.sort(key=lambda s: s["latest_dt"] or datetime.min, reverse=True)

        summary = {
            "total_shows": len(shows_map),
            "active_shows": sum(1 for s in shows_map.values() if s["status"] == "订阅中"),
            "done_shows": sum(1 for s in shows_map.values() if s["status"] == "已完成"),
            "matched_downloads": matched_count,
        }
        return summary, calendar_days, shows_with_downloads

    def get_page(self) -> List[dict]:
        now = datetime.now()
        try:
            offset = int((self._config or {}).get("month_offset", 0) or 0)
        except (TypeError, ValueError):
            offset = 0

        y, m = now.year, now.month + offset
        while m <= 0:
            m += 12
            y -= 1
        while m > 12:
            m -= 12
            y += 1

        summary, calendar_days, shows_list = self._load_data(target_year=y, target_month=m)

        def _stat_card(label: str, value: str, icon: str, color: str) -> dict:
            return {
                "component": "VCol",
                "props": {"cols": 6, "md": 3},
                "content": [{
                    "component": "VCard",
                    "props": {"variant": "tonal", "color": color},
                    "content": [{
                        "component": "VCardText",
                        "props": {"class": "d-flex align-center justify-space-between py-3 px-4"},
                        "content": [{
                            "component": "div",
                            "content": [
                                {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": label},
                                {"component": "div", "props": {"class": "text-h6 font-weight-bold"}, "text": value},
                            ],
                        }, {
                            "component": "VIcon",
                            "props": {"icon": icon, "size": "large"},
                        }],
                    }],
                }],
            }

        def _chip(text: str, color: str) -> dict:
            return {
                "component": "VChip",
                "props": {"size": "x-small", "variant": "tonal", "color": color, "class": "me-1"},
                "text": text,
            }

        # 构造 7 列日历网格
        weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        header_cells = [
            {
                "component": "div",
                "props": {"class": "text-center text-caption text-medium-emphasis py-2 font-weight-bold"},
                "text": w,
            }
            for w in weekdays
        ]

        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(y, m)
        grid_cells: List[dict] = []
        for week in weeks:
            for d in week:
                in_month = (d.year == y and d.month == m)
                is_today = (d == now.date())
                day_cards = calendar_days.get(d.day, []) if in_month else []

                item_nodes: List[dict] = []
                for c in day_cards[:5]:
                    s = c["show"]
                    prog_txt = f"已入库 ({s['done_ep']}/{s['total_ep']})" if s["total_ep"] > 0 else ("已整理" if c["organized"] else "未整理")
                    prog_color = "#4caf50" if (c["organized"] or (s["total_ep"] > 0 and s["done_ep"] > 0)) else "#fb8c00"
                    poster_node = (
                        {
                            "component": "VImg",
                            "props": {
                                "src": s["poster"],
                                "width": 40,
                                "height": 56,
                                "cover": True,
                                "class": "rounded flex-shrink-0",
                            },
                        }
                        if s.get("poster")
                        else {
                            "component": "VIcon",
                            "props": {"icon": "mdi-movie-open", "size": "large", "class": "flex-shrink-0"},
                        }
                    )
                    item_nodes.append({
                        "component": "div",
                        "props": {
                            "class": "d-flex ga-2 pa-2 mb-1 rounded",
                            "style": "background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.08);",
                        },
                        "content": [
                            poster_node,
                            {
                                "component": "div",
                                "props": {"style": "min-width: 0; flex: 1;"},
                                "content": [
                                    {"component": "div", "props": {"class": "text-caption font-weight-bold text-truncate"}, "text": s["name"]},
                                    {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": c["ep_label"]},
                                    {"component": "div", "props": {"class": "text-caption", "style": f"color: {prog_color};"}, "text": prog_txt},
                                    {"component": "div", "props": {"class": "text-caption text-medium-emphasis"}, "text": self._relative_time(c["latest_dt"], now)},
                                ],
                            },
                        ],
                    })

                if len(day_cards) > 5:
                    item_nodes.append({
                        "component": "div",
                        "props": {"class": "text-caption text-medium-emphasis text-center"},
                        "text": f"+ 还有 {len(day_cards) - 5} 部",
                    })

                cell_border = "1.5px solid rgb(var(--v-theme-primary))" if is_today else "1px solid rgba(255,255,255,0.08)"
                cell_opacity = "1" if in_month else "0.35"
                grid_cells.append({
                    "component": "div",
                    "props": {
                        "class": "pa-2 rounded",
                        "style": f"min-height: 110px; border: {cell_border}; opacity: {cell_opacity}; background: rgba(255,255,255,0.02);",
                    },
                    "content": [
                        {
                            "component": "div",
                            "props": {"class": "text-caption text-end mb-1 " + ("text-primary font-weight-bold" if is_today else "text-medium-emphasis")},
                            "text": f"{d.day}日",
                        },
                        *item_nodes,
                    ],
                })

        # 点击一部剧展开详情（VExpansionPanels）
        detail_panels: List[dict] = []
        for s in shows_list[:40]:
            ep_progress = f"已入库 {s['done_ep']}/{s['total_ep']} 集" if s["total_ep"] > 0 else f"共 {len(s['downloads'])} 条下载"
            panel_title = f"{s['name']}" + (f" ({s['year']})" if s.get("year") else "") + f" · {s['status']} · {ep_progress}"

            dl_rows = []
            for d in s["downloads"][:30]:
                short_t = d["torrent_name"][:46] + ("…" if len(d["torrent_name"]) > 46 else "")
                dl_rows.append({
                    "component": "tr",
                    "content": [
                        {"component": "td", "props": {"class": "text-caption text-no-wrap"}, "text": d["date_str"]},
                        {"component": "td", "props": {"class": "text-caption text-no-wrap"}, "text": d["ep_label"]},
                        {"component": "td", "props": {"class": "text-caption"}, "text": short_t},
                        {"component": "td", "props": {"class": "text-caption text-no-wrap"}, "text": f"{d['site']} / {d['downloader']}"},
                        {"component": "td", "props": {"class": "text-no-wrap"}, "content": [
                            _chip("已整理" if d["organized"] else "未整理", "success" if d["organized"] else "warning"),
                        ]},
                    ],
                })

            detail_panels.append({
                "component": "VExpansionPanel",
                "props": {"title": panel_title},
                "content": [{
                    "component": "VExpansionPanelText",
                    "content": [
                        {
                            "component": "div",
                            "props": {"class": "d-flex ga-3 mb-3 align-center"},
                            "content": [
                                *(
                                    [{
                                        "component": "VImg",
                                        "props": {"src": s["poster"], "width": 54, "height": 76, "cover": True, "class": "rounded flex-shrink-0"},
                                    }]
                                    if s.get("poster")
                                    else []
                                ),
                                {
                                    "component": "div",
                                    "content": [
                                        {
                                            "component": "div",
                                            "props": {"class": "d-flex align-center ga-1 mb-1"},
                                            "content": [
                                                _chip(s["status"], "primary" if s["status"] == "订阅中" else "success"),
                                                _chip(s["type"], "secondary"),
                                                *([_chip(f"TMDB: {s['tmdbid']}", "info")] if s.get("tmdbid") and s["tmdbid"] != "0" else []),
                                            ],
                                        },
                                        {
                                            "component": "div",
                                            "props": {"class": "text-caption text-medium-emphasis"},
                                            "text": (s["description"][:140] + "…") if len(s.get("description") or "") > 140 else (s.get("description") or "暂无简介"),
                                        },
                                    ],
                                },
                            ],
                        },
                        {
                            "component": "VTable",
                            "props": {"density": "compact"},
                            "content": [
                                {
                                    "component": "thead",
                                    "content": [{
                                        "component": "tr",
                                        "content": [
                                            {"component": "th", "text": "下载时间"},
                                            {"component": "th", "text": "剧集"},
                                            {"component": "th", "text": "种子名称"},
                                            {"component": "th", "text": "站点 / 下载器"},
                                            {"component": "th", "text": "整理状态"},
                                        ],
                                    }],
                                },
                                {
                                    "component": "tbody",
                                    "content": dl_rows,
                                },
                            ],
                        },
                    ],
                }],
            })

        return [
            {
                "component": "VRow",
                "content": [
                    _stat_card("订阅总数", str(summary["total_shows"]), "mdi-bookmark-multiple", "primary"),
                    _stat_card("订阅中", str(summary["active_shows"]), "mdi-play-circle-outline", "info"),
                    _stat_card("已完成", str(summary["done_shows"]), "mdi-check-circle-outline", "success"),
                    _stat_card("关联下载记录", str(summary["matched_downloads"]), "mdi-download-multiple", "warning"),
                ],
            },
            {
                "component": "VCard",
                "props": {"variant": "outlined", "rounded": "lg", "class": "mt-4"},
                "content": [
                    {
                        "component": "VCardTitle",
                        "props": {"class": "text-subtitle-1 font-weight-bold text-center py-3"},
                        "text": f"{y}年{m}月 · 订阅追剧日历",
                    },
                    {
                        "component": "VCardText",
                        "props": {"class": "pt-0"},
                        "content": [
                            {
                                "component": "div",
                                "props": {"style": "display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px;"},
                                "content": header_cells,
                            },
                            {
                                "component": "div",
                                "props": {"style": "display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px;"},
                                "content": grid_cells,
                            },
                        ],
                    },
                ],
            },
            {
                "component": "VCard",
                "props": {"variant": "outlined", "rounded": "lg", "class": "mt-4"},
                "content": [
                    {
                        "component": "VCardTitle",
                        "props": {"class": "text-subtitle-1 font-weight-bold px-4 pt-3 pb-2"},
                        "text": "剧集下载与整理详情（点击剧名展开）",
                    },
                    {
                        "component": "VCardText",
                        "props": {"class": "pt-0"},
                        "content": (
                            [{
                                "component": "VExpansionPanels",
                                "props": {"variant": "accordion"},
                                "content": detail_panels,
                            }]
                            if detail_panels
                            else [{
                                "component": "div",
                                "props": {"class": "text-center text-medium-emphasis py-6"},
                                "text": "暂无已订阅影片的下载记录...",
                            }]
                        ),
                    },
                ],
            },
        ]
