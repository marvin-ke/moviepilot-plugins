var WidgetMetadata = {
  id: "marvin.emby.recent",
  title: "Emby 最近更新",
  description: "展示 Emby / Jellyfin 最近更新的剧集（含最新季集数与更新时间提示）及最近入库电影，支持关联 TMDB 直接在 Rex 点播",
  author: "marvin",
  version: "1.0.0",
  requiredVersion: "0.0.1",
  globalParams: [
    {
      name: "serverUrl",
      title: "Emby 服务器地址",
      type: "input",
      value: "",
      placeholder: "例如：http://192.168.1.10:8096 或 https://emby.example.com",
    },
    {
      name: "apiKey",
      title: "Emby API Key",
      type: "input",
      value: "",
      placeholder: "在 Emby 后台 -> API 密钥 中生成",
    },
    {
      name: "userId",
      title: "用户 ID（可选）",
      type: "input",
      value: "",
      placeholder: "留空自动获取第一个用户",
    },
  ],
  modules: [
    {
      id: "recentEpisodes",
      title: "最近更新剧集",
      description: "按入库时间倒序展示最近更新的剧集及最新集数提示",
      requiresWebView: false,
      functionName: "loadRecentEpisodes",
      cacheDuration: 300,
      params: [
        {
          name: "limit",
          title: "每页显示剧集数",
          type: "enumeration",
          value: "24",
          enumOptions: [
            { title: "20 部", value: "20" },
            { title: "24 部", value: "24" },
            { title: "36 部", value: "36" },
            { title: "50 部", value: "50" },
          ],
        },
        {
          name: "page",
          title: "页码",
          type: "page",
          value: "1",
        },
      ],
    },
    {
      id: "recentMovies",
      title: "最近更新电影",
      description: "按入库时间倒序展示最近入库的电影",
      requiresWebView: false,
      functionName: "loadRecentMovies",
      cacheDuration: 300,
      params: [
        {
          name: "limit",
          title: "每页显示电影数",
          type: "enumeration",
          value: "24",
          enumOptions: [
            { title: "20 部", value: "20" },
            { title: "24 部", value: "24" },
            { title: "36 部", value: "36" },
            { title: "50 部", value: "50" },
          ],
        },
        {
          name: "page",
          title: "页码",
          type: "page",
          value: "1",
        },
      ],
    },
    {
      id: "recentAll",
      title: "最近更新（全部）",
      description: "合并展示最近更新的剧集（含集数提示）与电影",
      requiresWebView: false,
      functionName: "loadRecentAll",
      cacheDuration: 300,
      params: [
        {
          name: "limit",
          title: "显示数量",
          type: "enumeration",
          value: "30",
          enumOptions: [
            { title: "20 条", value: "20" },
            { title: "30 条", value: "30" },
            { title: "50 条", value: "50" },
          ],
        },
      ],
    },
  ],
};

function parseJsonBody(res) {
  const raw = res && res.data !== undefined ? res.data : res;
  if (typeof raw === "string") {
    return JSON.parse(raw);
  }
  return raw || {};
}

function getBaseConfig(params) {
  const serverUrl = String((params && params.serverUrl) || "").trim().replace(/\/+$/, "");
  const apiKey = String((params && params.apiKey) || "").trim();
  const userId = String((params && params.userId) || "").trim();
  if (!serverUrl || !apiKey) {
    throw new Error("请先在模块设置中填写 Emby 服务器地址和 API Key");
  }
  return { serverUrl, apiKey, userId };
}

async function resolveUserId(cfg) {
  if (cfg.userId) return cfg.userId;
  const res = await Widget.http.get(`${cfg.serverUrl}/emby/Users?api_key=${encodeURIComponent(cfg.apiKey)}`, {
    headers: { Accept: "application/json" },
  });
  const users = parseJsonBody(res);
  if (Array.isArray(users) && users.length > 0 && users[0].Id) {
    return String(users[0].Id);
  }
  throw new Error("无法自动获取 Emby 用户 ID，请检查 API Key 或手动填写用户 ID");
}

function formatRelativeTime(isoStr) {
  if (!isoStr) return "";
  const ts = Date.parse(isoStr);
  if (Number.isNaN(ts)) return "";
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diffSec < 60) return "刚刚";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}分钟前`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}小时前`;
  if (diffSec < 86400 * 7) return `${Math.floor(diffSec / 86400)}天前`;
  const d = new Date(ts);
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  return `${mm}-${dd}`;
}

function formatEpisodeBadge(ep) {
  const s = ep.ParentIndexNumber;
  const e = ep.IndexNumber;
  const parts = [];
  if (typeof s === "number" && s >= 0) {
    parts.push(`第${s}季`);
  }
  if (typeof e === "number" && e >= 0) {
    parts.push(`第${e}集`);
  }
  return parts.join("·") || "最新集";
}

function buildEmbyImageUrl(cfg, itemId, kind) {
  if (!itemId) return "";
  const imgType = kind === "backdrop" ? "Backdrop" : "Primary";
  const maxWidth = kind === "backdrop" ? 1280 : 600;
  return `${cfg.serverUrl}/emby/Items/${encodeURIComponent(itemId)}/Images/${imgType}?maxWidth=${maxWidth}&quality=90&api_key=${encodeURIComponent(cfg.apiKey)}`;
}

async function fetchSeriesMap(cfg, uid, seriesIds) {
  const map = {};
  if (!seriesIds.length) return map;
  const url = `${cfg.serverUrl}/emby/Users/${encodeURIComponent(uid)}/Items?Ids=${encodeURIComponent(seriesIds.join(","))}&Fields=ProviderIds,Overview,PremiereDate,CommunityRating&api_key=${encodeURIComponent(cfg.apiKey)}`;
  const res = await Widget.http.get(url, { headers: { Accept: "application/json" } });
  const data = parseJsonBody(res);
  const items = Array.isArray(data.Items) ? data.Items : [];
  for (const s of items) {
    if (s && s.Id) map[String(s.Id)] = s;
  }
  return map;
}

async function fetchRecentEpisodeItems(cfg, uid, targetCount, page) {
  const fetchSize = Math.min(200, Math.max(60, targetCount * 4));
  const startIndex = Math.max(0, (Math.max(1, page) - 1) * fetchSize);
  const url =
    `${cfg.serverUrl}/emby/Users/${encodeURIComponent(uid)}/Items` +
    `?IncludeItemTypes=Episode&Recursive=true&SortBy=DateCreated&SortOrder=Descending` +
    `&StartIndex=${startIndex}&Limit=${fetchSize}` +
    `&Fields=ProviderIds,Overview,PremiereDate,DateCreated,SeriesName,SeriesId,ParentIndexNumber,IndexNumber,CommunityRating` +
    `&api_key=${encodeURIComponent(cfg.apiKey)}`;

  const res = await Widget.http.get(url, { headers: { Accept: "application/json" } });
  const data = parseJsonBody(res);
  const episodes = Array.isArray(data.Items) ? data.Items : [];

  const seenSeries = new Set();
  const latestPerSeries = [];
  for (const ep of episodes) {
    const sid = String(ep.SeriesId || ep.Id || "");
    if (!sid || seenSeries.has(sid)) continue;
    seenSeries.add(sid);
    latestPerSeries.push(ep);
    if (latestPerSeries.length >= targetCount) break;
  }

  const seriesIds = latestPerSeries.map((ep) => String(ep.SeriesId || "")).filter(Boolean);
  const seriesMap = await fetchSeriesMap(cfg, uid, seriesIds);

  return latestPerSeries.map((ep) => {
    const sid = String(ep.SeriesId || ep.Id || "");
    const series = seriesMap[sid] || {};
    const tmdbId = (series.ProviderIds && series.ProviderIds.Tmdb) || (ep.ProviderIds && ep.ProviderIds.Tmdb) || "";
    const epBadge = formatEpisodeBadge(ep);
    const relTime = formatRelativeTime(ep.DateCreated || ep.PremiereDate);
    const subTitle = relTime ? `${epBadge} · ${relTime}` : epBadge;
    const epTitle = ep.Name ? `最新：${epBadge} - ${ep.Name}` : `最新：${epBadge}`;
    const overview = series.Overview || ep.Overview || "";
    const posterPath = buildEmbyImageUrl(cfg, sid, "primary");
    const backdropPath = buildEmbyImageUrl(cfg, sid, "backdrop");
    const dateStr = String(ep.DateCreated || series.PremiereDate || "").slice(0, 10);

    return {
      id: tmdbId ? String(tmdbId) : `emby_tv_${sid}`,
      type: tmdbId ? "tmdb" : "url",
      mediaType: "tv",
      title: String(ep.SeriesName || series.Name || ep.Name || "未知剧集"),
      subTitle,
      releaseDate: dateStr,
      posterPath,
      backdropPath,
      description: overview ? `${epTitle}\n${overview}` : epTitle,
      rating: series.CommunityRating || ep.CommunityRating || undefined,
      _dateCreated: ep.DateCreated || "",
    };
  });
}

async function fetchRecentMovieItems(cfg, uid, limit, page) {
  const startIndex = Math.max(0, (Math.max(1, page) - 1) * limit);
  const url =
    `${cfg.serverUrl}/emby/Users/${encodeURIComponent(uid)}/Items` +
    `?IncludeItemTypes=Movie&Recursive=true&SortBy=DateCreated&SortOrder=Descending` +
    `&StartIndex=${startIndex}&Limit=${limit}` +
    `&Fields=ProviderIds,Overview,PremiereDate,DateCreated,ProductionYear,CommunityRating` +
    `&api_key=${encodeURIComponent(cfg.apiKey)}`;

  const res = await Widget.http.get(url, { headers: { Accept: "application/json" } });
  const data = parseJsonBody(res);
  const movies = Array.isArray(data.Items) ? data.Items : [];

  return movies.map((m) => {
    const mid = String(m.Id || "");
    const tmdbId = (m.ProviderIds && m.ProviderIds.Tmdb) || "";
    const relTime = formatRelativeTime(m.DateCreated || m.PremiereDate);
    const year = m.ProductionYear ? String(m.ProductionYear) : "";
    const subParts = [];
    if (year) subParts.push(year);
    if (relTime) subParts.push(`${relTime}入库`);

    return {
      id: tmdbId ? String(tmdbId) : `emby_movie_${mid}`,
      type: tmdbId ? "tmdb" : "url",
      mediaType: "movie",
      title: String(m.Name || "未知电影"),
      subTitle: subParts.join(" · ") || "最新入库",
      releaseDate: String(m.PremiereDate || m.DateCreated || "").slice(0, 10),
      posterPath: buildEmbyImageUrl(cfg, mid, "primary"),
      backdropPath: buildEmbyImageUrl(cfg, mid, "backdrop"),
      description: String(m.Overview || ""),
      rating: m.CommunityRating || undefined,
      _dateCreated: m.DateCreated || "",
    };
  });
}

function stripInternalFields(items) {
  return items.map((item) => {
    const copy = Object.assign({}, item);
    delete copy._dateCreated;
    return copy;
  });
}

async function loadRecentEpisodes(params) {
  const cfg = getBaseConfig(params);
  const uid = await resolveUserId(cfg);
  const limit = Math.max(1, parseInt((params && params.limit) || "24", 10) || 24);
  const page = Math.max(1, parseInt((params && params.page) || "1", 10) || 1);
  const items = await fetchRecentEpisodeItems(cfg, uid, limit, page);
  return stripInternalFields(items);
}

async function loadRecentMovies(params) {
  const cfg = getBaseConfig(params);
  const uid = await resolveUserId(cfg);
  const limit = Math.max(1, parseInt((params && params.limit) || "24", 10) || 24);
  const page = Math.max(1, parseInt((params && params.page) || "1", 10) || 1);
  const items = await fetchRecentMovieItems(cfg, uid, limit, page);
  return stripInternalFields(items);
}

async function loadRecentAll(params) {
  const cfg = getBaseConfig(params);
  const uid = await resolveUserId(cfg);
  const limit = Math.max(1, parseInt((params && params.limit) || "30", 10) || 30);
  const [eps, movies] = await Promise.all([
    fetchRecentEpisodeItems(cfg, uid, limit, 1),
    fetchRecentMovieItems(cfg, uid, limit, 1),
  ]);
  const merged = eps.concat(movies).sort((a, b) => {
    return String(b._dateCreated || "").localeCompare(String(a._dateCreated || ""));
  });
  return stripInternalFields(merged.slice(0, limit));
}
