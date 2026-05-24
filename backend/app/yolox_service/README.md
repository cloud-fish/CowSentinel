# YOLOX Object Detection Service

这是 `CowSentinel` 项目的**核心目标检测推理服务**。它基于 YOLOX 算法（通过 MMDetection 框架实现），专门用于实时检测视频流或图片中的奶牛个体，为后续的身份识别和行为分析提供精确的边界框。

## 核心特性

- **高性能检测**：采用 YOLOX 架构，平衡了检测速度与精度，适用于边缘计算和实时监控场景
- **工业级框架**：深度集成 MMDetection 和 MMEngine，支持灵活的模型配置和高效的推理管线
- **动态类适配**：支持通过环境变量动态配置检测类别（默认为 `Cow`）
- **健壮的回退机制**：优先使用 GPU 加速，若 CUDA 环境异常可自动平滑回退至 CPU 推理
- **标准化接口**：提供完善的 RESTful API，支持图片上传、异步检测和一键预测

## 项目结构

```text
yolox_service/
├── api/                # FastAPI 服务入口
│   └── detection_api.py
├── mmdet/              # MMDetection 核心库
├── deploy/             # 部署配置文件
│   └── docker-compose.yml
├── workdir/            # 运行时资产和结果
│   └── YOLOx_latest1/  # 模型权重 (.pth) 和配置 (.py)
├── Dockerfile          # 容器化规范
└── README.md           # 项目文档
```

## 技术栈

- **推理引擎**：PyTorch 1.12.0+
- **深度学习框架**：MMDetection, MMEngine, MMCV
- **Web 框架**：FastAPI
- **模型架构**：YOLOX-S

## 配置说明

服务可以通过以下环境变量进行调整：

| 变量名 | 描述 | 默认值 |
| :--- | :--- | :--- |
| `DETECTION_CONFIG` | MMDetection 配置文件路径 | `workdir/YOLOx_latest1/yolox_s_8xb8-300e_coco.py` |
| `DETECTION_CHECKPOINT` | 模型权重文件 (.pth) 路径 | `workdir/YOLOx_latest1/epoch_300.pth` |
| `DETECTION_CLASSES` | 检测类别列表 (逗号分隔) | `Cow` |
| `DETECTION_DEVICE` | 推理设备 (如 `cpu`, `cuda:0`) | 自动选择 (优先 GPU) |
| `DETECTION_PORT` | 服务监听端口 | `6000` |
| `DETECTION_CUDA_FALLBACK_TO_CPU` | CUDA 失败时是否回退到 CPU | `true` |

## 快速上手

### 环境准备

- Python 3.8+
- MMCV 和 MMDetection 已安装（见 `requirements.txt`）

### 本地启动

1. **安装依赖**：
   ```bash
   pip install -r requirements.txt
   ```

2. **运行服务**：
   ```bash
   cd backend/app/yolox_service
   python api/detection_api.py --host 0.0.0.0 --port 6000
   ```

### Docker 部署

1. **构建镜像**：
   ```bash
   docker build -t yolox-service .
   ```

2. **运行容器**：
   ```bash
   docker run -d -p 6000:6000 --gpus all --name yolox-inference yolox-service
   ```

### Docker Compose

```bash
cd backend/app/yolox_service/deploy
docker compose up -d --build
docker compose logs -f yolox-detection
```

## API 接口

### 1. 健康检查
`GET /health`

返回模型加载状态、设备信息和配置详情。

### 2. 图像上传
`POST /api/detection/images/upload`

上传图片用于后续检测。
- **Payload**: `multipart/form-data` 格式，包含 `image` 文件。

### 3. 执行检测
`POST /api/detection/images/detect`

对已上传的图片执行检测。
- **Query Params**: `score_thr=0.3` (置信度阈值)。

### 4. 一键预测 (推荐)
`POST /api/detection/images/predict`

单次请求完成图片上传并返回检测结果（坐标、类别、置信度）。

## 推荐部署

为确保推理性能并简化公网访问：

1. **实验室/计算服务器**：运行 YOLOX 服务（Docker 容器，映射到 6000）
2. **边缘网关**：Nginx 监听 6006，转发到 6000
3. **云端前端**：Nginx 将 `/api/detection/` 请求代理到实验室网关
