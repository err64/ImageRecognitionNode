# Feishu Bitable 识图与生图文案服务

一个 Docker 化的 FastAPI 服务：每 2 分钟扫描飞书多维表主表，处理 `原图` 非空且 `状态=待处理` 的记录，调用 Ark 模型生成 `识图报告` 和 `生图文案` 并写回表格。

## 快速启动

1. 在本地 `.env` 中补齐：

   ```env
   ARK_API_KEY=你的火山方舟 API Key
   CONFIG_ADMIN_PASSWORD=保存配置时输入的密码
   ```

2. 启动服务：

   ```powershell
   docker compose up -d --build
   ```

3. 打开 Web 配置页：

   ```text
   http://127.0.0.1:8080
   ```

## 运行逻辑

- 轮询间隔默认 `120` 秒，可在 Web 页面或 `.env` 中调整。
- 每轮扫描主表所有记录，只处理 `状态=待处理`、`原图` 附件数组非空，且 `识图报告` 或 `生图文案` 为空的行。
- 服务只读取 `状态` 作为筛选条件，不写回或修改 `状态` 字段。
- 识图成功、生图文案成功：写 `识图报告`、`生图文案`、`网关日志`。
- 识图失败：只写 `网关日志`。
- 识图成功但生图文案失败：保留 `识图报告`，写 `网关日志`。
- 不修改 `AI/人工质检` 字段。

## Web/API

- `GET /`：Prompt 与运行参数配置页。
- `GET /api/config`：读取配置。
- `PUT /api/config`：保存配置。
- `POST /api/run-once`：手动触发一次扫描。
- `GET /api/status`：查看 worker 状态。
- `GET /healthz`：健康检查。

配置会保存到 `data/config.json`，Docker Compose 已将 `./data` 挂载到容器内。
保存配置需要在页面输入 `.env` 中的 `CONFIG_ADMIN_PASSWORD`；该密码只用于保存配置，不影响手动运行或后台轮询。

## 本地验证

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
docker compose config
docker compose build
```
