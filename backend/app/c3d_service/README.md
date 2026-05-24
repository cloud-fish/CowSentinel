# C3D 行为识别推理服务

这是 `CowSentinel` 项目的**奶牛行为识别推理服务**。它提供了一套 RESTful API，利用基于 **MobileNext + ECA** 的 3D 卷积神经网络，从视频流或上传的文件中检测并分类奶牛的行为（如采食、饮水、卧息等）。

## 核心特性

- **实时推理**：优化的 3D CNN 架构，确保高效的行为识别
- **灵活部署**：支持本地 Python 运行和 Docker 容器化部署
- **易用的 API**：提供简单的端点用于视频上传和行为检测
- **高度可配置**：可通过环境变量微调采样率、输入尺寸和模型路径
- **健康监测**：内置健康检查接口，实时监控服务状态和配置信息

## 项目结构

```text
c3d_service/
├── api/                # FastAPI 服务入口和路由定义
│   └── action_api.py   # 主程序入口
├── assets/             # 静态资源
│   └── labels/         # 行为类别标签 (cows5actions.pkl)
├── deploy/             # 部署配置文件
│   └── docker-compose.yml
├── lib/                # 模型架构和核心逻辑
│   └── networks/       # MobileNext + ECA 模型定义
├── Dockerfile          # 容器构建规范
└── README.md           # 项目文档
```

## 技术栈

- **推理引擎**：PyTorch 1.12.0
- **Web 框架**：FastAPI
- **图像处理**：OpenCV
- **深度学习模型**：MobileNext with Efficient Channel Attention (ECA)

## 配置说明

服务可以通过以下环境变量进行配置：

| 变量名 | 描述 | 默认值 |
| :--- | :--- | :--- |
| `C3D_MODEL_PATH` | 模型权重文件路径 | `weights/3dcnn_epoch99.pth` |
| `C3D_NUM_CLASSES` | 行为类别数量 | `5` |
| `C3D_IMG_SIZE` | 输入图像分辨率 (H x W) | `224` |
| `C3D_BEGIN_FRAME` | 采样起始帧 | `1` |
| `C3D_END_FRAME` | 采样结束帧 | `48` |
| `C3D_SKIP_FRAME` | 帧采样间隔 | `3` |
| `C3D_UPLOAD_VIDEO_NAME` | 上传视频的保存名称 | `latest_upload.mp4` |

## 快速上手

### 环境准备

- Python 3.8+
- PyTorch (建议与您的 CUDA 版本匹配)
- OpenCV

### 本地启动

1. **安装依赖**：
   ```bash
   pip install fastapi uvicorn opencv-python python-multipart torch torchvision
   ```

2. **运行服务**：
   ```bash
   cd backend/app/c3d_service
   python api/action_api.py --host 0.0.0.0 --port 6002
   ```

### Docker 部署

1. **构建镜像**：
   ```bash
   docker build -t c3d-service .
   ```

2. **运行容器**：
   ```bash
   docker run -d -p 6002:6002 --gpus all --name c3d-inference c3d-service
   ```

### Docker Compose

```bash
cd backend/app/c3d_service/deploy
docker compose up -d --build
docker compose logs -f c3d-service
```

## API 接口文档

### 1. 健康检查
`GET /api/health`

返回服务的当前状态、版本信息及配置详情。

### 2. 视频上传
`POST /api/behavior/video/upload`

上传视频文件到服务器以供后续分析。
- **Payload**: `multipart/form-data` 格式，包含 `video` 文件。

### 3. 行为检测 (基于已存视频)
`POST /api/behavior/detect`

对最近上传的视频或指定的路径进行行为检测。
- **Payload**:
  ```json
  {
    "video_path": "string (可选)"
  }
  ```

### 4. 行为预测 (一步完成)
`POST /api/behavior/predict`

单次请求完成视频上传并返回行为检测结果。
- **Payload**: `multipart/form-data` 格式，包含 `video` 文件。

## 模型详情

本服务目前支持识别 **5 种核心奶牛行为**：
1. 采食 (Diet)
2. 饮水 (Drink Water)
3. 卧息 (Lying)
4. 行走 (Walking)
5. 站立 (Standing)

模型采用时空采样策略，在 `BEGIN_FRAME` 到 `END_FRAME` 之间按照 `SKIP_FRAME` 间隔提取帧，以有效捕捉动作模式。

## 注意事项

- 本服务主要针对具备 GPU 加速的实验室服务器环境设计，以获得最佳性能。
- 启动服务前，请确保 `weights/` 目录下存在相应的 `.pth` 模型文件。
