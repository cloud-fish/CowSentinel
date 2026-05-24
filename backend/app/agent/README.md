# CowSentinel Agent

CowSentinel Agent 是奶牛养殖监测场景中的智能体服务，基于 LangChain 构建，对外提供问答、工具编排和配置更新接口。

## 目录结构

```text
agent/
├─ api/
│  └─ agent_api.py
├─ config/
│  ├─ config.py
│  └─ config_loader.py
├─ core/
│  └─ agent.py
├─ deploy/
│  └─ compose.yml
├─ schemas/
│  └─ agent_schema.py
├─ tools/
├─ .env.example
├─ Dockerfile
├─ README.md
└─ requirements.txt
```

## 接口

- `GET /api/agent/health`
- `POST /api/agent/chat`
- `GET /api/agent/tools`
- `POST /api/agent/config`

## 配置

项目统一使用 `agent/.env.example` 作为环境变量模板。本地运行和 Docker Compose 都从同一份 `.env` 读取配置，避免部署目录里再维护一套重复配置。

```bash
cp .env.example .env
```

常用变量：

- `LLM_MODEL_NAME`
- `LLM_BASE_URL`
- `LLM_API_KEY`
- `LLM_TEMPERATURE`
- `LLM_MAX_TOKENS`
- `BEHAVIOR_SERVICE_URL`
- `IDENTIFICATION_SERVICE_URL`
- `DATABASE_SERVICE_URL`

配置加载逻辑只读取 `.env` 和当前进程环境变量。

## 本地启动

```bash
cd backend/app/agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m agent.api.agent_api --host 0.0.0.0 --port 6004
```

## Docker Compose

Compose 文件只保留在 `deploy/compose.yml`，并读取上层 `agent/.env`。

```bash
cd backend/app/agent
cp .env.example .env
cd deploy
docker compose up -d
docker compose logs -f agent
```

服务默认使用 `network_mode: host`，所以 `.env` 中的 `127.0.0.1` 指向宿主机网络。

## Docker Run

```bash
docker build -t cowsentinel-agent .
docker run -d \
  --name cowsentinel-agent \
  --restart unless-stopped \
  --network host \
  --env-file .env \
  cowsentinel-agent:latest
```

## 依赖服务

默认假设以下服务已经在同一台机器上运行：

- 行为识别服务：`http://127.0.0.1:6002`
- 身份识别服务：`http://127.0.0.1:6001`
- 数据库服务：`http://127.0.0.1:6003`
- OpenAI 兼容 LLM 接口：`http://127.0.0.1:8000/v1`

## 验证

```bash
curl http://localhost:6004/api/agent/health
curl -X POST http://localhost:6004/api/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "介绍一下你自己", "stream": false}'
```
