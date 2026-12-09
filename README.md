# moviepilot-plugins

MoviePilot v3 第三方插件仓库，包含 `JavOrganizer` 与 `下载器助手 (DownloaderHelper)`。

> 详细配置、使用说明与完整更新日志请查看 [**安装与配置说明.md**](./安装与配置说明.md)。  
> 本仓库已完成隐私与环境信息脱敏（无任何个人 Cookie、API Key、内网 IP 或账号密码），所有个人配置均在 MoviePilot 插件界面中填写并独立保存在本地数据库中。

---

## 插件列表

| 序号 | 名称 | 版本 |
|---|---|---|
| 1 | [JavOrganizer](plugins.v3/javorganizer) | 1.0.0 |
| 2 | [下载器助手 (DownloaderHelper)](plugins.v3/downloaderhelper) | 1.0.0 |

---

## 一、一键订阅到 MoviePilot v3 插件市场（推荐）

在 **MoviePilot v3 → 插件 → 右上角设定 / 插件仓库（`PLUGIN_MARKET`）** 中添加本仓库地址：

```text
https://github.com/marvin-ke/moviepilot-plugins/
```

*(若原本已填有官方或其他第三方仓库地址，用英文逗号 `,` 分隔追加在末尾即可。)*

添加后即可在插件市场中搜索安装 **`JavOrganizer`** 与 **`下载器助手`**，后续发布新版本时直接在插件市场点击 **更新** 即可无损升级。

---

## 二、插件简介

### 1. JavOrganizer（v1.0.0）
专为 **MoviePilot v3** 打造的成人电影（JAV / 素人 / 无码 / FC2 / 国产传媒）全自动识别、多源聚合刮削、AI 中文翻译、封面裁切角标、字幕同步、**本地 / 115 双存储分流整理**与 Emby / OneSTRM 联动插件。
- **双入口自动化**：支持 qB 下载、本地目录扫描与 115 云转存全入口整理。
- **多源刮削与翻译**：聚合 R18.dev / DMM / FANZA / JavBus / JavDB / MGStage / AVBase / FC2 / Madou / Gfriends，支持 Gemini / OpenAI / DeepSeek 翻译。
- **媒体库增强**：支持自定义输出命名、2:3 封面裁切与多字体角标水印、4 级中文字幕同步、OneSTRM Webhook 补发与 Emby 自动刷新。

### 2. 下载器助手 DownloaderHelper（v1.0.0）
面向 **MoviePilot v3** 的下载器自动化管理插件（支持 qBittorrent 与 Transmission），适配来自 `MoviePilot-Plugins-Third`（原作者 hotlcc）并统一整理为 V3 规范。
- **自动标签**：按站点、Tracker 域名、BT/PT 类型以及未全选文件自动打标，支持定时扫描与监听下载添加事件触发。
- **自动做种**：定时扫描“已完成但未做种”的种子（如 IYUU 辅种校验完成后）并自动恢复做种。
- **自动删种**：定时清理丢失文件的错误种子，或监听源文件删除事件自动匹配删除对应种子。
- **仪表板组件**：提供活动种子列表与下载器实时速率监控卡片。

---

## 三、目录结构

```text
moviepilot-plugins/
├── package.v3.json              # MoviePilot v3 插件清单描述文件
├── README.md                    # 本仓库说明
├── 安装与配置说明.md              # 安装、配置与版本更新日志
├── icons/
│   ├── javorganizer.png         # JavOrganizer 插件图标
│   └── DownloaderHelper.png     # 下载器助手插件图标
├── plugins.v3/
│   ├── javorganizer/            # JavOrganizer 插件源码
│   └── downloaderhelper/        # 下载器助手 (DownloaderHelper) 插件源码
└── tests/
    └── test_core.py             # 核心单元测试
```
