from __future__ import annotations

import os
from pathlib import Path


class Config:
    """应用配置，优先读取环境变量，使用默认值兜底"""

    APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT: int = int(os.getenv("APP_PORT", "6005"))
    
    DOWNLOAD_DIR: str = os.getenv("DOWNLOAD_DIR", str(Path(__file__).parent / "downloads"))
    
    FFMPEG_BIN: str = os.getenv("FFMPEG_BIN", "ffmpeg")
    
    REQUEST_CONNECT_TIMEOUT: float = float(os.getenv("REQUEST_CONNECT_TIMEOUT", "5.0"))
    REQUEST_READ_TIMEOUT: float = float(os.getenv("REQUEST_READ_TIMEOUT", "30.0"))
    
    MAX_SEARCH_RESULTS: int = int(os.getenv("MAX_SEARCH_RESULTS", "200"))
    
    TASK_CLEANUP_SECONDS: int = int(os.getenv("TASK_CLEANUP_SECONDS", "3600"))

    @classmethod
    def ensure_download_dir(cls) -> Path:
        """确保下载目录存在"""
        path = Path(cls.DOWNLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path


config = Config()
