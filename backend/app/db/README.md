# Cow Database Service

这是 `CowSentinel` 的奶牛档案数据库服务，对外提供奶牛基础信息的增删改查接口。

## 目录说明

```text
db/
├─ database_api.py
├─ Dockerfile
├─ deploy/
│  └─ compose.yml
└─ __pycache__/                # 运行后生成
```

## 当前接口

`database_api.py` 默认启动 FastAPI 服务，端口为 `6003`。

已实现接口：

- `GET /api/cows`
- `GET /api/cows/{cow_id}`
- `POST /api/cows`
- `PUT /api/cows/{cow_id}`
- `DELETE /api/cows/{cow_id}`

## 本地启动

```bash
cd backend/app/db
python database_api.py --host 0.0.0.0 --port 6003 --db-host 127.0.0.1 --db-port 3306 --db-user wyf --db-password 123456 --db-name cow_information
```

## Docker 运行

`deploy/` 目录已提供 `compose.yml` 和 `.env.example`，推荐使用 Docker Compose 部署。

### Docker Compose 启动

```bash
cd backend/app/db/deploy
cp ../.env.example .env
```

根据 lab 服务器 MySQL 配置修改 `.env`：

```env
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=wyf
DB_PASSWORD=123456
DB_NAME=cow_information
```

启动服务：

```bash
docker compose up -d --build
docker compose logs -f database
```

查看状态或停止：

```bash
docker compose ps
docker compose down
```

说明：

- Compose 使用 `network_mode: host`，适合实验室 Linux 服务器部署。
- 如果 MySQL 运行在同一台 lab 服务器，`DB_HOST` 使用 `127.0.0.1`。
- 如果 MySQL 运行在其他机器，改为对应 MySQL 服务器 IP。

## 部署说明

推荐链路：

- 浏览器请求云服务器 `/api/cows`
- 云服务器转发到实验室服务器 `6006`
- 实验室服务器网关转发到本机 `6003`
