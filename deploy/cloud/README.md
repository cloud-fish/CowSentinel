# Cloud Deployment

云服务器只承担两件事：

- 提供 `frontend/dist` 静态页面
- 将 `CowSentinel` 的 `/api/...` 请求转发到实验室服务器的统一网关

## 云服务器上需要的文件

最小部署集：

- 前端打包产物 `dist/`
- Nginx 配置 `nginx.conf.example`

云服务器不需要部署这些目录：

- `backend/`
- `backend/app/agent`
- `backend/app/db`
- `backend/app/yolox_service`
- `backend/app/reid_service`
- `backend/app/c3d_service`
- `backend/app/monitor`
- 模型权重
- 本地数据库脚本

## 构建前端

```bash
cd frontend
pnpm install
pnpm build
```

## Nginx

示例配置见 `nginx.conf.example`。

说明：

- 保留 `/api/` 给平台自身后端或统一入口
- 将 `/api/detection`、`/api/identifi`、`/api/behavior`、`/api/cows`、`/api/agent`、`/api/camera-*` 转发到实验室服务器
- 这些规则要写在通用 `/api/` 之前
