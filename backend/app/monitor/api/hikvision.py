from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..schemas.hikvision import (
    HikvisionSearchRequest,
    HikvisionSearchResponse,
    HikvisionDownloadRequest,
    HikvisionDownloadResponse,
    HikvisionDownloadStatusResponse,
    HikvisionDownloadClipRequest,
    ErrorResponse,
)
from ..services.hikvision_service import HikvisionService
from ..services.download_task_service import download_task_service
from ..utils.time_utils import date_to_utc_range
from ..utils.rtsp_utils import rewrite_playback_uri_time_range

router = APIRouter(prefix="/api/hikvision", tags=["hikvision"])
hikvision_service = HikvisionService()


@router.post("/search", response_model=HikvisionSearchResponse)
async def search_recordings(request: HikvisionSearchRequest) -> HikvisionSearchResponse:
    """
    查询指定日期的录像列表
    
    - **device_ip**: 设备IP地址
    - **username**: 登录用户名
    - **password**: 登录密码
    - **track_id**: 通道ID，默认101
    - **date**: 查询日期，格式 YYYY-MM-DD
    """
    try:
        result = hikvision_service.search_recordings(
            device_ip=request.device_ip,
            username=request.username,
            password=request.password,
            track_id=request.track_id,
            date_str=request.date,
        )
        return result
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")


@router.post("/download", response_model=HikvisionDownloadResponse)
async def create_download_task(request: HikvisionDownloadRequest) -> HikvisionDownloadResponse:
    """
    启动录像下载任务
    
    - **username**: RTSP用户名
    - **password**: RTSP密码
    - **playback_uri**: 完整的playbackURI（从搜索接口获取）
    - **output_filename**: 输出文件名（可选）
    
    返回任务ID和状态，可通过 /download/{task_id} 查询进度
    """
    try:
        result = await download_task_service.create_download_task(
            username=request.username,
            password=request.password,
            playback_uri=request.playback_uri,
            output_filename=request.output_filename,
        )
        return result
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建下载任务失败: {str(e)}")


@router.get("/download/{task_id}", response_model=HikvisionDownloadStatusResponse)
async def get_download_status(task_id: str) -> HikvisionDownloadStatusResponse:
    """
    查询下载任务状态
    
    - **task_id**: 任务ID
    """
    status = download_task_service.get_task_status(task_id)
    
    if status is None:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")
    
    return status


@router.get("/download/{task_id}/file")
async def download_file(task_id: str):
    """
    下载录像文件
    
    - **task_id**: 任务ID
    """
    status = download_task_service.get_task_status(task_id)
    
    if status is None:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")
    
    if status.status != "completed":
        raise HTTPException(status_code=400, detail=f"任务未完成，当前状态: {status.status}")
    
    if not status.file_path:
        raise HTTPException(status_code=404, detail="文件路径不存在")
    
    file_path = Path(status.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"文件不存在: {status.file_path}")
    
    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type="video/mp4",
    )


@router.post("/download_clip", response_model=HikvisionDownloadResponse)
async def download_clip(request: HikvisionDownloadClipRequest) -> HikvisionDownloadResponse:
    """
    按时间段下载录像片段
    
    先搜索覆盖目标时间段的录像，再启动下载
    
    - **device_ip**: 设备IP地址
    - **username**: 登录用户名
    - **password**: 登录密码
    - **track_id**: 通道ID，默认101
    - **start_time**: 开始时间 ISO格式
    - **duration_seconds**: 持续时长（秒）
    - **output_filename**: 输出文件名（可选）
    """
    try:
        from datetime import datetime, timedelta
        
        start_dt = datetime.strptime(request.start_time, "%Y-%m-%dT%H:%M:%SZ")
        end_dt = start_dt + timedelta(seconds=request.duration_seconds)
        
        date_str = start_dt.strftime("%Y-%m-%d")
        start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        
        search_result = hikvision_service.search_recordings(
            device_ip=request.device_ip,
            username=request.username,
            password=request.password,
            track_id=request.track_id,
            date_str=date_str,
        )
        
        if search_result.num_of_matches == 0:
            raise ValueError(f"{date_str} 无录像数据")
        
        matching_item = hikvision_service.find_matching_recording(search_result, start_iso, end_iso)
        
        if matching_item is None:
            raise ValueError("未找到覆盖目标时间段的录像")
        
        clipped_playback_uri = rewrite_playback_uri_time_range(
            matching_item.playback_uri,
            start_dt,
            end_dt,
        )

        return await download_task_service.create_download_task(
            username=request.username,
            password=request.password,
            playback_uri=clipped_playback_uri,
            output_filename=request.output_filename,
        )
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"下载片段失败: {str(e)}")


@router.get("/health")
async def health_check() -> dict[str, str]:
    """健康检查接口"""
    return {
        "status": "ok",
        "service": "CowSentinel Monitor",
        "version": "1.0.0",
    }
