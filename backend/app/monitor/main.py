from __future__ import annotations

import argparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import config
from .api.hikvision import router as hikvision_router
from .api.camera import router as camera_router

app = FastAPI(
    title="CowSentinel Monitor API",
    description="海康NVR历史录像查询与下载服务",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(hikvision_router)
app.include_router(camera_router)


@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    config.ensure_download_dir()
    
    from .services.camera_service import camera_service
    
    print("CowSentinel Monitor 服务启动中...")
    print(f"下载目录: {config.DOWNLOAD_DIR}")
    print(f"已加载 {len(camera_service.cameras)} 个摄像头配置")


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description="CowSentinel Monitor API")
    parser.add_argument("--host", type=str, default=config.APP_HOST, help="监听地址")
    parser.add_argument("--port", type=int, default=config.APP_PORT, help="监听端口")
    return parser.parse_args()


if __name__ == "__main__":
    import uvicorn
    
    args = parse_args()
    
    print(f"启动 CowSentinel Monitor API 服务")
    print(f"监听地址: http://{args.host}:{args.port}")
    print("\n可用接口:")
    print("\n  === 摄像头管理接口（推荐使用）===")
    print("  GET  /api/monitor/cameras                    - 获取摄像头列表")
    print("  GET  /api/monitor/cameras/{code}/route        - 获取单路播放路由")
    print("  GET  /api/monitor/layout                     - 获取固定布局")
    print("  POST /api/monitor/cameras/{code}/search       - 按摄像头查询录像")
    print("  POST /api/monitor/cameras/{code}/download_clip - 按摄像头下载片段")
    print("\n  === 海康设备直连接口（原始方式）===")
    print("  POST /api/hikvision/search       - 查询录像列表")
    print("  POST /api/hikvision/download      - 创建下载任务")
    print("  GET  /api/hikvision/download/{id} - 查询任务状态")
    print("  POST /api/hikvision/download_clip - 下载时间片段")
    print("  GET  /api/hikvision/health        - 健康检查")
    
    uvicorn.run(
        "monitor.main:app",
        host=args.host,
        port=args.port,
        reload=False,
    )
