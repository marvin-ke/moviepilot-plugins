# 115同步助手（飞牛NAS / Docker 独立版）

轻量级 Docker 容器，支持通过 **CloudDrive2 本地挂载** 或 **CD2 WebDAV** 实现本地目录与 115 网盘的双向增量同步，自带中文暗色 Web 管理界面（端口 `18115`）与 TG 机器人通知。

## 飞牛NAS 部署步骤

1. 在飞牛NAS「文件管理」中新建目录，例如 `/vol1/1000/docker/115-sync`。
2. 打开飞牛NAS **Docker → Compose → 新增项目**：
   - 项目名称填 `115-sync`
   - 粘贴 [docker-compose.yml](docker-compose.yml) 内容（按需修改 `/vol1/1000/downloads` 为你的本地目录；若用 WebDAV 模式无需挂载 CD2 目录）
   - 启动项目。
3. 浏览器打开 `http://你的飞牛NAS_IP:18115`：
   - 选连接方式（推荐 **CD2 WebDAV**：填 `http://飞牛IP:19798/dav` + CD2 账号密码，免挂载最省心）
   - 填同步映射（例如 `/local/downloads/LTX => /115/LTX`）
   - 点 **保存配置 → 立即同步** 即可。
