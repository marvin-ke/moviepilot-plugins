# MoviePilot-Plugins — JavOrganizer (V1.0.6)

专为 **MoviePilot v3** 打造的成人电影（JAV / 素人 / 无码 / FC2 / 国产传媒）全自动识别、多源聚合刮削、AI 中文翻译、封面裁切角标、字幕同步、115 分流上传与 Emby / OneSTRM 联动插件。

> 详细配置表格与常见问题排查请查看仓库根目录的 [**安装与配置说明.md**](./安装与配置说明.md)。  
> 本仓库已完成隐私与环境信息脱敏（无任何个人 Cookie、API Key、内网 IP 或账号密码），所有个人配置均在 MoviePilot 插件界面中填写并独立保存在本地数据库中。

---

## 一、一键订阅到 MoviePilot v3 插件市场（推荐）

在 **MoviePilot v3 → 插件 → 右上角设定 / 插件仓库（`PLUGIN_MARKET`）** 中添加本仓库地址：

```text
https://github.com/wei9527633/MoviePilot-Plugins/
```

*(若原本已填有官方或其他第三方仓库地址，用英文逗号 `,` 分隔追加在末尾即可。)*

添加后：
1. 打开插件市场搜索 **`JavOrganizer`** 点击安装。
2. 后续每次发布新版本时，直接在插件市场点击 **更新** 即可无损升级，原有配置会自动保留。

---

## 二、版本更新日志

### V1.0.6（当前版本）
- **增强 `AVBase` 完整元数据解析**：深度解析 `__NEXT_DATA__` 结构化 JSON，支持抓取官方高清无水印封面、真实女优名、完整剧情简介、厂牌/系列、发售日与剧照。
- **素人番号防失联多源兜底**：将 `AVBase` 加入 `amateur`（如 `550ENE`、`390JAC` 等）优先刮削链路（`MGStage → AVBase → JavDB`），在 MGStage 地区锁且 JavDB 触发 403 限流时仍能完整刮削入库。

### V1.0.5
- **加速素人番号刮削与早停**：调整 `amateur` 分类刮削优先级为 `MGStage → JavDB → JavBus → DMM → R18.dev`，`MGStage` 或 `JavDB` 命中标题后即提前结束冗余请求（同时保留 DMM 官方无水印高清封面探测），避免陷入 404 长超时；移除 `DMM`/`R18.dev` 冗余去前缀重试与重复 `dvd_id` 请求。
- **自动接管与补救整理串行化**：为本地接管/`rescue_local` 增加执行互斥锁，防止并发共享 `HttpClient` 会话触发站点限流或竞态丢包，并在元数据缺失或上传异常时输出明确告警日志。

### V1.0.4
- **兼容素人数字前缀厂牌回退刮削**：修复 `390JAC-095`、`550ENE-001` 等 MGStage 3-4 位数字前缀番号在直连受限后回退 `JavDB` / `JavBus` / `R18.dev` / `DMM` 时的匹配失败问题，支持自动剥离前缀匹配（如 `390JAC-095` → `JAC-095`）并保留原标准番号命名入库。
- **修复中文括号包裹番号解析**：调整标准番号识别规则（支持 `【DPMI-080】...` 等被中文标点紧贴包裹的文件名正确提取番号并自动触发整理与补救）。

### V1.0.2
- **插件更名**：插件市场及已安装列表中显示名称统一改为英文 **`JavOrganizer`**。
- **文档同步**：精简并更新 GitHub 仓库主页说明与配置指南，优先引导插件市场一键订阅安装。

### V1.0.1
- **拦截 DMM `NOW PRINTING` / `noimage` 占位封面**：自动检测并跳过已下架或版权变更影片的灰底 `NOW PRINTING` 占位图，自动回退到 `JavDB` 等高清封面源。
- **新增 `XCity` 日文简介兜底**：针对 Prestige（`ABW`/`ABF` 等）等退出 FANZA 的影片，在 `R18.dev` / `FANZA GraphQL` / `Jav321` 无简介时自动抓取 `XCity` 简介并参与 AI 中文翻译。
- **精准过滤男优与增强女优头像匹配**：
  - 修复 `JavDB` 未登录时将无 `actor-male` 标记的男优混入演员表导致头像缺失的问题，聚合时优先采用无男优主源。
  - 增强 `Gfriends` 别名查重与头像匹配，支持剥离日/中文空格与拆解中英文括号内的多个别名。

### V1.0.0
- 双入口自动化整理（qB → MoviePilot 原生整理链 & `TransferFailed` 自动接管 + 115 转存生活事件/增量双引擎）。
- 全局 115 单并发串行锁、接口节流与 10 分钟目录缓存防风控机制。
- 多源聚合刮削（R18.dev / DMM / FANZA GraphQL / JavBus / JavDB / MGStage / AVBase / FC2 / Madou / Gfriends）。
- AI 标题与简介中文翻译（Gemini / OpenAI / DeepSeek，支持简介翻译策略开关）。
- 智能右半侧竖版裁切、多风格多字体实时预览角标及破解模型角标开关。
- 4 级中文字幕自动同步、OneSTRM 原生兼容 `TransferComplete` Webhook 补发、Emby 延迟刷新及高清女优头像同步。
- （可选，默认关闭）M-Team LTX 批量推种与整理完成后安全延迟删种。

---

## 三、核心配置速览

| 模块 | 关键配置项 | 说明 |
| :--- | :--- | :--- |
| **基础与目录** | `u115` 存储 / `qB 成人下载目录` / `默认 115 分流根目录` | 需先在 MP「设定 → 存储」绑定 `u115`；支持按规则自动分流到不同 115 目录 |
| **网络与翻译** | `网络代理` / `AI API Key` / `简介翻译选项` | 默认复用 MP 系统代理；未填 AI Key 时自动降级免费翻译 |
| **角标与字幕** | `角标风格/字体/位置` / `破解模型角标` / `4级字幕` | 表单支持实时预览角标效果；自定义字体放 `/config/plugins/JavOrganizer/fonts/` |
| **115 转存防风控** | `115 Cookie` | 按 `CID=xxx; KID=xxx; SEID=xxx; UID=xxx` 填写，开启生活事件驱动大幅降低风控概率 |
| **媒体库联动** | `OneSTRM Webhook` / `自动刷新 Emby` | 填入 OneSTRM `/update_db/moviepilot` 地址可秒触发 `.strm`，并同步中文标题/简介与女优头像 |
| **M-Team（可选）** | `馒头 LTX 批量下载` | **默认关闭**，开启前请确认已配好站点并保留 Free 过滤与磁盘保护阈值 |

---

## 四、目录结构

```text
MoviePilot-Plugins/
├── package.v3.json          # MoviePilot v3 插件清单描述文件（1.0.6）
├── README.md                # 本仓库说明
├── 安装与配置说明.md          # 完整安装、配置与排错指南
├── plugins.v3/
│   └── javorganizer/        # JavOrganizer 主源码、内置字体与刮削器
└── tests/
    └── test_core.py         # 28 项核心单元测试
```
