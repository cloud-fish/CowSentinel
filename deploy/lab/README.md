# Lab Deployment

实验室服务器承载 `CowSentinel` 的所有业务能力和模型服务。

## 实验室服务器上需要的文件

- `backend/app/agent`
- `backend/app/db`
- `backend/app/yolox_service`
- `backend/app/reid_service`
- `backend/app/c3d_service`
- `backend/app/monitor`
- vLLM 模型与启动脚本
- `nginx.conf.example`

## 服务职责

- `6000`：目标检测
- `6001`：身份识别
- `6002`：行为识别
- `6003`：数据库服务
- `6004`：Agent API
- `6200`：监控服务
- `8000`：vLLM
- `6006`：统一网关
- `8888`：视频流服务
- `8889`：WebRTC 服务

## Agent 默认上游

- LLM：`http://localhost:8000/v1`
- ReID：`http://localhost:6001`
- Behavior：`http://localhost:6002`
- Database：`http://localhost:6003`

## Nginx

示例配置见 `nginx.conf.example`。

说明：

- 使用不带尾斜杠的 `location`
- `proxy_pass` 只写主机和端口，不手动拼接 `/api/...`
- 这样可以避免 `/api/cows` 这类接口出现 307 重定向循环
