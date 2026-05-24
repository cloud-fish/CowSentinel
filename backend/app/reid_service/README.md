# Cow ReID 奶牛身份识别服务

这是 `CowSentinel` 项目的**奶牛身份识别 (Re-Identification) 推理服务**。它通过提取奶牛的侧身/花纹特征，将输入的图片与已知档案库（Gallery）进行比对，从而实现奶牛个体的精准身份识别。

## 核心特性

- **高精度识别**：基于 `lightreid` 深度学习框架，针对奶牛花纹特征进行了优化
- **特征检索**：支持大规模特征库检索，提供 Top-K 匹配结果
- **自动缓存**：首次加载 Gallery 时自动提取并缓存特征（`.npz`），加速后续启动
- **灵活适配**：支持 GPU 加速推理，并在 CUDA 不可用时自动降级至 CPU
- **RESTful API**：标准的 FastAPI 接口，易于集成到后端业务系统

## 项目结构

```text
reid_service/
├── api/                # FastAPI 服务入口
│   └── identification_api.py
├── configs/            # 训练与推理配置文件 (YAML)
├── deploy/             # 部署脚本与配置
├── lightreid/          # 核心算法库 (模型架构、特征提取逻辑)
├── results/            # 模型权重、缓存特征及上传图片保存路径
├── cache/              # 特征缓存目录 (自动生成)
├── Dockerfile          # 容器构建规范
└── README.md           # 项目文档
```

## 技术栈

- **推理引擎**：PyTorch
- **Web 框架**：FastAPI
- **特征比对**：Scikit-learn (Cosine/Euclidean distance)
- **图像处理**：Pillow, torchvision
- **核心算法**：LightReID

## 配置说明

服务可以通过以下环境变量或配置文件进行调整：

| 变量名 | 描述 | 默认值 |
| :--- | :--- | :--- |
| `REID_CONFIG_FILE` | 配置文件路径 | `configs/base_config_mycow.yaml` |
| `REID_MODEL_PATH` | 预训练模型权重路径 | `results/my_cow/latest/model_50.pth` |
| `REID_DATASET_ROOT` | 数据集根目录 (用于初始化 Gallery) | (由配置定义) |
| `USE_GPU` | 是否强制使用 GPU | `true` (若不可用则按回退策略执行) |
| `REID_CUDA_FALLBACK_TO_CPU` | CUDA 失败时是否回退到 CPU | `true` |

## 快速上手

### 环境准备

- Python 3.8+
- 已安装相应的 CUDA 驱动 (可选，用于 GPU 加速)

### 本地启动

1. **安装依赖**：
   ```bash
   pip install -r requirements
   ```

2. **运行服务**：
   ```bash
   cd backend/app/reid_service
   python api/identification_api.py --host 0.0.0.0 --port 6001
   ```

### Docker 部署

1. **构建镜像**：
   ```bash
   docker build -t reid-service .
   ```

2. **运行容器** (支持 GPU)：
   ```bash
   docker run -d -p 6001:6001 --gpus all --name reid-inference reid-service
   ```

### Docker Compose

```bash
cd backend/app/reid_service/deploy
docker compose up -d --build
docker compose logs -f reid-service
```

## API 接口文档

### 1. 健康检查
`GET /api/health`

返回服务状态、Gallery 大小以及 GPU 使用情况。

### 2. 图像上传
`POST /api/identifi/images/upload`

上传需要识别的奶牛图片。
- **Payload**: `multipart/form-data` 格式，包含 `file` 图片文件。
- **限制**: 最大 16MB，支持 PNG, JPG, JPEG, GIF。

### 3. 身份识别
`POST /api/identifi/detect`

对已上传的图片进行识别比对。
- **Query Params**: `topk=1` (返回前 K 个最相似的结果)。
- **返回示例**:
  ```json
  {
    "success": true,
    "topk": 1,
    "identificationResult": {
      "id": "COW-2023-001",
      "name": "cow-1",
      "confidence": 95,
      "breed": "Holstein"
    }
  }
  ```

## 注意事项

- **Gallery 初始化**：服务启动时会扫描配置文件中指定的 Gallery 数据集。如果图片较多，首次启动可能耗时较长（后续将读取 `cache/` 下的缓存）。
- **模型权重**：请确保 `results/` 目录下存放了正确的 `.pth` 权重文件。
- **识别区域**：为获得最佳效果，建议上传奶牛的侧身全身图或清晰的花纹局部图。
