from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from ..config import config
from ..schemas.hikvision import (
    HikvisionDownloadResponse,
    HikvisionDownloadStatusResponse,
)
from ..utils.rtsp_utils import unescape_playback_uri, sanitize_filename, extract_query_params
from ..utils.time_utils import generate_output_filename
from .ffmpeg_service import FFmpegService


class DownloadTaskStatus:
    """下载任务状态数据类"""

    def __init__(self, task_id: str):
        self.task_id = task_id
        self.status: str = "queued"
        self.progress_percent: Optional[float] = None
        self.downloaded_duration: Optional[str] = None
        self.total_duration: Optional[str] = None
        self.speed: Optional[str] = None
        self.total_size_bytes: Optional[int] = None
        self.file_path: Optional[str] = None
        self.created_at: datetime = datetime.now()
        self.updated_at: datetime = datetime.now()
        self.error_message: Optional[str] = None


class DownloadTaskService:
    """下载任务管理服务，使用内存字典存储任务状态"""

    def __init__(self):
        self.tasks: dict[str, DownloadTaskStatus] = {}
        self.ffmpeg_service = FFmpegService()

    def _update_task(self, task_id: str, progress_data: dict[str, Any]) -> None:
        """更新任务状态"""
        task = self.tasks.get(task_id)
        if task is None:
            return
        
        task.status = progress_data.get("status", task.status)
        task.progress_percent = progress_data.get("progress_percent")
        task.downloaded_duration = progress_data.get("downloaded_duration")
        task.total_duration = progress_data.get("total_duration")
        task.speed = progress_data.get("speed")
        task.total_size_bytes = progress_data.get("total_size_bytes")
        task.error_message = progress_data.get("error_message")
        task.updated_at = datetime.now()

    async def create_download_task(
        self,
        username: str,
        password: str,
        playback_uri: str,
        output_filename: Optional[str] = None,
    ) -> HikvisionDownloadResponse:
        """
        创建并启动下载任务
        
        参数:
            username: RTSP 用户名
            password: RTSP 密码
            playback_uri: 完整的 playbackURI
            output_filename: 输出文件名（可选）
        返回:
            任务创建响应
        """
        task_id = str(uuid.uuid4())[:8]
        
        clean_uri = unescape_playback_uri(playback_uri)
        
        download_dir = config.ensure_download_dir()
        
        if output_filename:
            safe_name = sanitize_filename(output_filename)
        else:
            params = extract_query_params(clean_uri)
            start_time = params.get("starttime", "")
            end_time = params.get("endtime", "")
            safe_name = generate_output_filename(start_time, end_time)
        
        if not safe_name.endswith(".mp4"):
            safe_name += ".mp4"
        
        file_path = download_dir / safe_name
        
        task = DownloadTaskStatus(task_id)
        task.file_path = str(file_path)
        task.status = "queued"
        self.tasks[task_id] = task
        
        asyncio = __import__("asyncio")
        
        asyncio.create_task(self._run_download(task_id, clean_uri, username, password, file_path))
        
        return HikvisionDownloadResponse(
            success=True,
            task_id=task_id,
            status="queued",
            file_path=str(file_path),
        )

    async def _run_download(
        self,
        task_id: str,
        playback_uri: str,
        username: str,
        password: str,
        file_path: Path,
    ) -> None:
        """后台执行下载任务"""

        def on_progress(progress_data: dict[str, Any]) -> None:
            self._update_task(task_id, progress_data)

        try:
            final_status = await self.ffmpeg_service.run_download(
                playback_uri=playback_uri,
                username=username,
                password=password,
                output_path=file_path,
                progress_callback=on_progress,
            )
            
            self._update_task(task_id, final_status)
        
        except Exception as e:
            self._update_task(task_id, {
                "status": "failed",
                "error_message": f"下载异常: {str(e)}",
            })

    def get_task_status(self, task_id: str) -> HikvisionDownloadStatusResponse | None:
        """
        查询任务状态
        
        参数:
            task_id: 任务ID
        返回:
            任务状态响应，或 None（如果任务不存在）
        """
        task = self.tasks.get(task_id)
        if task is None:
            return None
        
        download_url = None
        if task.status == "completed" and task.file_path:
            download_url = f"/api/hikvision/download/{task_id}/file"
        
        return HikvisionDownloadStatusResponse(
            success=True,
            task_id=task.task_id,
            status=task.status,
            progress_percent=task.progress_percent,
            downloaded_duration=task.downloaded_duration,
            total_duration=task.total_duration,
            speed=task.speed,
            total_size_bytes=task.total_size_bytes,
            file_path=task.file_path,
            download_url=download_url,
            error_message=task.error_message,
        )


download_task_service = DownloadTaskService()
