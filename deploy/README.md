# CowSentinel Deploy

`deploy/` 目录按部署角色划分，而不是按源码模块划分。

当前推荐链路：

```text
浏览器
  -> 云服务器 Nginx + cowsentinel frontend
  -> /api/detection /api/identifi /api/behavior /api/cows /api/agent /api/camera-*
  -> 实验室 / 本地服务器 6006 统一网关
  -> Agent / 数据库 / 算法服务 / 监控服务
```

## 目录说明

```text
deploy/
├─ cloud/                      # 云服务器部署资料
│  ├─ README.md
│  └─ nginx.conf.example
└─ lab/                        # 本地服务器 / 实验室服务器部署资料
   ├─ README.md
   └─ nginx.conf.example
```

## 最小部署原则

云服务器只需要：

- `frontend/dist/`
- 云服务器自己的 Nginx 配置

实验室 / 本地服务器需要：

- `backend/app/agent`
- `backend/app/db`
- `backend/app/yolox_service`
- `backend/app/reid_service`
- `backend/app/c3d_service`
- `backend/app/monitor`
- 本机 vLLM 服务
- 本地服务器自己的 Nginx / 网关配置

## 当前默认端口

- `6000`：目标检测
- `6001`：身份识别
- `6002`：行为识别
- `6003`：数据库服务
- `6004`：Agent API
- `6006`：本地服务器统一网关
- `6200`：监控服务
- `8000`：vLLM OpenAI 兼容接口
- `8888`：视频流服务
- `8889`：WebRTC 服务

## 前端环境变量

```env
VITE_PUBLIC_BASE=/app/cowsentinel/
VITE_API_BASE=
VITE_API_PROXY_TARGET=http://localhost:6006
```

## 相关文件

- 云服务器示例：`deploy/cloud/`
- 本地服务器示例：`deploy/lab/`
