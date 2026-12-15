# 115同步助手（飞牛NAS 独立版 · 内置 115 登录与秒传）

完全脱离 CloudDrive2，内置 **115 App 扫码登录 / Cookie 登录**、**115 秒传 + OSS 直传**、**115 目录浏览** 与 **本地 ↔ 115 双向增量同步**。

## 飞牛NAS 部署

1. 在飞牛NAS **Docker → Compose → 新增项目**，项目名填 `115-sync`，粘贴 [docker-compose.yml](docker-compose.yml) 并启动。
2. 浏览器打开 `http://你的飞牛NAS_IP:18115`：
   - 点击 **「115 扫码登录」**（或粘贴 Cookie），用手机 115 App 扫码即可完成登录并自动保存凭证；
   - 可直接在页面下方浏览 115 网盘目录；
   - 填写同步规则（如 `/local/downloads/LTX => /LTX`），点 **保存配置 → 立即同步** 即可。
