# CowSentinel Monitor

海康 NVR 历史录像查询与下载服务

## 功能特性

- 通过 ISAPI 接口查询指定日期的录像列表
- 使用 ffmpeg 下载 RTSP 历史录像为 MP4
- 支持下载任务进度实时查询
- 支持按时间段自动匹配并下载录像片段
- 默认保留音频，兼容 pcm_alaw 编码

## 环境要求

- Python 3.10+
- ffmpeg（需添加到系统 PATH）

## 安装与启动

### 1. 安装依赖

```bash
cd backend/app/monitor
python -m venv .venv

# Linux/Mac
source .venv/bin/activate

# Windows
.venv\Scripts\activate

pip install -r requirements.txt
```

### 2. 启动服务

```bash
python main.py --host 0.0.0.0 --port 6200
```

或使用包方式：

```bash
python -m monitor.main --host 0.0.0.0 --port 6200
```

## 配置说明

可通过环境变量覆盖默认配置：

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| APP_HOST | 监听地址 | 0.0.0.0 |
| APP_PORT | 监听端口 | 6200 |
| DOWNLOAD_DIR | 下载目录 | ./downloads |
| FFMPEG_BIN | ffmpeg 可执行文件路径 | ffmpeg |
| REQUEST_CONNECT_TIMEOUT | 连接超时（秒） | 5.0 |
| REQUEST_READ_TIMEOUT | 读取超时（秒） | 30.0 |
| MAX_SEARCH_RESULTS | 最大搜索结果数 | 200 |

## API 接口

### 健康检查

```bash
curl http://127.0.0.1:6200/api/hikvision/health
```

### 查询某天录像

```bash
curl -X POST "http://127.0.0.1:6200/api/hikvision/search" \
  -H "Content-Type: application/json" \
  -d '{
    "device_ip": "192.168.1.168",
    "username": "admin",
    "password": "Nwafu_102",
    "track_id": "101",
    "date": "2026-04-21"
  }'
```

### 发起下载任务

```bash
curl -X POST "http://127.0.0.1:6200/api/hikvision/download" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "Nwafu_102",
    "playback_uri": "rtsp://192.168.1.168/Streaming/tracks/101/?starttime=20260421T165539Z&endtime=20260421T214504Z&name=00000000182000000&size=930895712",
    "output_filename": "test.mp4"
  }'
```

### 查询任务状态

```bash
curl http://127.0.0.1:6200/api/hikvision/download/a1b2c3d4
```

**任务状态枚举：**
- `queued` - 排队中
- `downloading` - 下载中
- `completed` - 已完成
- `failed` - 失败
- `cancelled` - 已取消

### 下载固定时长片段

```bash
curl -X POST "http://127.0.0.1:6200/api/hikvision/download_clip" \
  -H "Content-Type: application/json" \
  -d '{
    "device_ip": "192.168.1.168",
    "username": "admin",
    "password": "Nwafu_102",
    "track_id": "101",
    "start_time": "2026-04-21T16:55:39Z",
    "duration_seconds": 300,
    "output_filename": "clip_20260421_165539.mp4"
  }'
```

## 目录结构

```text
monitor/
├── main.py                 # FastAPI 启动入口
├── config.py               # 配置管理
├── requirements.txt        # 依赖列表
├── camera_registry.yaml    # 摄像头注册表
├── api/
│   ├── camera.py           # 摄像头管理路由
│   └── hikvision.py        # 海康 API 路由
├── schemas/
│   └── hikvision.py        # Pydantic 数据模型
├── services/
│   ├── camera_service.py      # 摄像头管理服务
│   ├── hikvision_service.py   # 海康搜索服务
│   ├── ffmpeg_service.py      # FFmpeg 下载服务
│   └── download_task_service.py  # 任务管理服务
├── utils/
│   ├── xml_utils.py       # XML 解析工具
│   ├── time_utils.py      # 时间处理工具
│   └── rtsp_utils.py      # RTSP URL 处理工具
├── deploy/
│   ├── .env.example       # 环境变量示例
│   └── docker-compose.yml # Docker Compose 配置
└── downloads/             # 下载文件目录（运行时自动创建）
```

## Docker Compose 部署

```bash
cd backend/app/monitor/deploy
cp .env.example .env
docker compose up -d --build
docker compose logs -f monitor
```

## 注意事项

1. **任务状态存储**：当前版本使用内存字典存储任务状态，进程重启后任务状态会丢失。
2. **ffmpeg 要求**：确保已安装 ffmpeg 并可从命令行直接调用。
3. **网络访问**：运行服务的机器需要能访问海康 NVR 设备的网络。
4. **认证信息**：RTSP URL 会自动注入用户名密码，请确保凭证安全。

## 技术细节

- 使用 HTTPDigestAuth 认证调用海康 ISAPI 接口
- XML namespace: `urn:psialliance-org`
- ffmpeg 参数：`-c:v copy -c:a aac -b:a 64k -movflags +faststart`
- 进度解析：通过 `-progress pipe:1` 获取实时进度
