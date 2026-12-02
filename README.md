# MoviePilot-Plugins — 成人电影刮削整理插件仓库（JavOrganizer V1.0.1）

专为 **MoviePilot v3** 打造的成人电影（JAV / 素人 / 无码 / FC2 / 国产传媒）全自动识别、多源刮削、AI 中文翻译、封面裁切角标、字幕同步、115 分流上传与 Emby / OneSTRM 联动插件。

## 一键订阅到 MoviePilot v3 插件市场

在 **MoviePilot v3 → 插件 → 插件市场 / 仓库设置** 中添加本仓库地址：

```text
https://github.com/wei9527633/MoviePilot-Plugins/
```

添加后在插件市场搜索「**JavOrganizer**」即可直接安装；后续更新只需在插件市场点击升级即可无损保留配置。

> 本仓库已完成隐私与环境信息脱敏（无任何个人 Cookie、API Key、内网 IP 或账号密码），所有敏感配置均需在 MoviePilot 插件界面中自行填写。

---

## 一、V1.0.1 更新日志

- **拦截 DMM `NOW PRINTING` / `noimage` 占位封面**：自动检测并跳过已下架或版权变更影片的灰底 `NOW PRINTING` 占位图，自动回退到 `JavDB` 等有效高清封面源，避免生成废封面并打上角标。
- **新增 `XCity` 日文简介兜底**：针对 Prestige（`ABW`/`ABF` 等）等退出 FANZA 的影片，在 `R18.dev` / `FANZA GraphQL` / `Jav321` 无简介时自动从 `XCity` 提取剧情简介并参与 AI 中文翻译。
- **精准过滤男优与增强女优头像匹配**：
  - 修复 `JavDB` 未登录时将无 `actor-male` 标记的男优混入演员表导致头像大量空白的问题，聚合时优先采用无男优主源。
  - 增强 `Gfriends` 别名查重与头像匹配，支持剥离日文/中文名字空格以及拆解中英文括号内的多个别名（如 `河北彩伽（河北彩花）`）。
- **延续 V1.0.0 稳定特性**：115 全局单并发锁与防风控限流、OneSTRM 原生 `TransferComplete` 完整载荷补发、多字体实时角标预览与简介翻译开关。

---

## 二、核心功能概览

1. **双入口自动化整理**
   - **qB 本地下载 → MP 原生整理链**：无缝接管 `MediaRecognize`、`TransferRename`、`TransferComplete` 与 `TransferFailed` 自动补救，不影响普通电影与剧集。
   - **115 云端转存监控**：支持自定义多个 115 监控目录（默认 `/云下载`），采用「115 生活事件 + 15 分钟保底增量快照」双引擎，云端秒移分流，不占本地下行带宽。
   - **115 防风控限流机制**：全局单并发串行锁、接口节流间隔与目录列表 10 分钟内存缓存，避免高并发触发 115 风控。
2. **多源聚合刮削**
   - 集成 **R18.dev、DMM/FANZA（含 GraphQL 与 Amazon JP 高清图回退）、XCity、Jav321、AVBase、JavBus、JavDB、MGStage、FC2PPVDB、Madou 与 Gfriends 高清女优头像**，按类型路由并本地 SQLite 缓存。
3. **AI 中文翻译**
   - 支持 **Google Gemini API**（默认 `gemini-4-hydrogen`，亦可选 `gemini-3.5-flash-lite`）、OpenAI、DeepSeek 及自定义兼容接口，支持独立切换简介翻译模式；未填 Key 自动降级免费翻译。
4. **高清封面裁切与多字体角标水印**
   - 智能右半侧裁切竖版 Poster，跳过 `ps.jpg` 与 `NOW PRINTING` 占位图；支持多种角标风格、四角位置、内置/自定义字体（`/config/plugins/JavOrganizer/fonts/`）、表单实时预览及「区分破解模型角标（如 `LTX`）或统一显示 `破解`」。
5. **4 级中文字幕同步 & OneSTRM / Emby 联动**
   - `本地同级字幕 → 本地字幕库 → 迅雷 CID/番号 → SubtitleCat`，统一转码 UTF-8 同步上传 115 并镜像本地 `/媒体库/...`。
   - 原生兼容 MoviePilot `TransferComplete` 格式的 OneSTRM Webhook 补发（秒触发 `.strm`），并支持延迟刷新 Emby 写入中文标题/简介与高清女优头像。
6. **（可选，默认关闭）M-Team LTX 批量推种与安全自动删种**
   - 搜索馒头免费 LTX 种子推送 qB（自动打上 `MOVIEPILOT` 标签与分类），内置剩余空间/活跃任务数限制与整理后延迟自动删种。

---

## 三、环境前置要求

| 组件 | 要求与说明 |
| :--- | :--- |
| **MoviePilot** | 必须为 **MoviePilot v3**（插件目录规范为 `plugins.v3`） |
| **115 网盘存储** | 需已在 MoviePilot「设定 → 存储」中配置好 `u115` 存储并保持登录有效 |
| **下载器（可选）** | 如需使用 qB 入口自动整理，需在 MP 中配置好 qBittorrent |
| **网络代理（可选）** | 如 NAS 无法直连 DMM / JavBus / JavDB / XCity / Gemini / GitHub，建议准备 HTTP/SOCKS5 代理 |
| **OneSTRM / Emby（可选）** | 如使用 302 `.strm` 播放，需提前部署 OneSTRM 与 Emby |

---

## 四、全新安装与从 V1.0.0 无损升级

### 方式 A：本地目录安装 / 升级（推荐，配置无损保留）

1. 将安装包解压覆盖到 MoviePilot 配置目录 `/config/local_plugins/JavOrganizer`（以下以群晖/Linux 宿主机映射路径 `/volume1/docker/mp/config` 为例，请替换为你的实际路径）：

   ```bash
   mkdir -p /volume1/docker/mp/config/local_plugins/JavOrganizer
   unzip -qo JavOrganizer-V1.0.1.zip -d /volume1/docker/mp/config/local_plugins/JavOrganizer
   # 或者使用 tar.gz 解压：
   # tar -xzf JavOrganizer-V1.0.1.tar.gz -C /volume1/docker/mp/config/local_plugins/JavOrganizer
   ```

   *(如果直接解压多了一层 `JavOrganizer-V1.0.1/`，请把里面所有文件移到 `.../local_plugins/JavOrganizer/` 下，确保 `package.v3.json` 直接位于该层目录。)*

2. **热安装 / 无损升级（不会覆盖你原本保存的 API Key、Cookie 等配置）**：
   - 登录 MoviePilot v3 Web，通过已认证请求调用安装接口（把 `<MP_URL>` 和 `<TOKEN>` 替换为你的地址与 JWT）：

     ```bash
     curl -G "<MP_URL>/api/v1/plugin/install/JavOrganizer" \
       -H "Authorization: Bearer <TOKEN>" \
       --data-urlencode "repo_url=local://JavOrganizer?path=/config/local_plugins/JavOrganizer&version=v3" \
       --data-urlencode "force=true"
     ```
   - 如使用插件市场本地仓库，在添加 `local://JavOrganizer?path=/config/local_plugins/JavOrganizer&version=v3` 后搜索「**JavOrganizer**」点击安装/更新即可。

3. **验证全部 25 项单元测试**：
   ```bash
   docker exec <MP_CONTAINER> python3 -m unittest discover -s /config/local_plugins/JavOrganizer/tests -v
   ```
   全部 `25` 项显示 `OK` 即表示升级/安装成功。

### 方式 B：推送到 GitHub 仓库安装

将 `JavOrganizer-V1.0.1/` 内所有文件推到你自己的 GitHub 仓库根目录后，在 MoviePilot v3「插件 → 插件仓库」中添加仓库地址并安装/更新即可。
