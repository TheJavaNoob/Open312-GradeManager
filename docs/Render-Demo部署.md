# Render 独立 Demo 部署

当前阶段仅搭建独立服务，首页显示英文筹备说明。原成绩系统仍在进程内正常初始化，但访客登录、管理、上传、导出等路由暂时返回 503；不把现有中文登录页面当作 Demo。

## 隔离边界

- 源码分支：`codex/render-demo`，不推送 `main`。
- Render 服务：`open312-demo`，仅使用新的 `onrender.com` 地址。
- Python 版本：`.python-version` 指定 3.12。
- 启动命令：`uvicorn demo_app:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log`。
- 健康检查：`/health`。
- 数据目录：`OPEN312_DEMO_DATA_DIR=/tmp/open312-demo`，不读取仓库附带数据库，也不连接 Azure 数据目录。
- 入口模块仅覆盖当前 Demo 进程的路径配置，原 `main:app` 的部署行为不变。
- 不修改个人网站仓库、Azure 配置、域名或现有 `/open312/`。
- 关闭自动部署，后续更新显式触发。`render.yaml` 记录同一套配置，使用表单创建时需手工填写。

## 当前免费实例的限制

仅用于验证部署链路。闲置会休眠，重启、重新部署或休眠后，本地数据可能丢失。此阶段不要导入实际学生数据。

正式展示前，配置付费常驻实例和独立持久磁盘，例如挂载 `/var/data`，再将 `OPEN312_DEMO_DATA_DIR` 改为 `/var/data/open312-demo`。切换目录不会自动迁移旧数据。费用需单独确认。

## 后续 Demo 开放条件

准备英文体验入口、虚构样例和访客只读权限后，再替换 `demo_setup_gate`。在开放登录前必须替换默认管理员密码；目前入口门禁阻止所有登录和写入请求。

## 验收

1. 首页返回 200，显示 Open312 Demo 英文说明。
2. `/health` 返回 200 和健康状态。
3. `/login`、`/docs`、`POST /api/auth/login` 均返回 503。
4. 空白 Demo 数据目录内产生独立 `data/users.sqlite`。
5. 原工作区、个人网站仓库及 `main` 分支保持不变。
