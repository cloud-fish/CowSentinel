# CowSentinel

CowSentinel 是奶牛智能监测系统，包含前端页面、Agent 服务、数据库服务、算法服务以及部署示例。

## 相关链接

- CSDN 博客：https://blog.csdn.net/qq_41983702/article/details/161288999
- B站视频：[农业工程博士用vibe coding做的奶牛AI监控系统](https://www.bilibili.com/video/BV1pZ5M6iEQk/)

## 模块结构

```text
CowSentinel/
├─ frontend/                 # Vue 3 + Vite 前端
├─ backend/
│  └─ app/
│     ├─ agent/              # 智能问答与工具编排
│     ├─ db/                 # 奶牛档案数据库服务
│     ├─ yolox_service/      # 目标检测服务
│     ├─ reid_service/       # 身份识别服务
│     ├─ c3d_service/        # 行为识别服务
│     └─ monitor/            # 摄像头监控服务
└─ deploy/                   # 云端 / 实验室部署示例
```

## 当前前端路由

- `/`：首页
- `/detection`：目标检测
- `/identification`：身份识别
- `/behavior`：行为识别
- `/llm`：问答助手
- `/database`：数据库查询
- `/visualization`：数据可视化

## 当前接口约定

前端生产环境统一通过相对路径访问后端：

- `/api/detection/...`：目标检测
- `/api/identifi/...`：身份识别
- `/api/behavior/...`：行为识别
- `/api/cows/...`：数据库服务
- `/api/agent/...`：Agent 服务
- `/api/camera-preview/...`：摄像头预览
- `/api/camera-stream/...`：摄像头视频流
- `/api/camera-sync/...`：摄像头同步

说明：

- 前端不再直连实验室服务端口
- 前端通过云服务器 Nginx 反代访问实验室统一网关

## 服务端口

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

## 部署角色

- 云服务器：部署 `frontend/dist` 与云端 Nginx
- 实验室 / 本地服务器：部署 `backend/app/` 下的所有服务及算法模型

## 参考文档

- `deploy/README.md`
- `deploy/cloud/README.md`
- `deploy/lab/README.md`
- `frontend/README.md`

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
