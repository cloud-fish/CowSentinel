from fastapi import APIRouter, HTTPException, Path as FastAPIPath, Response
import asyncio

from ..schemas.hikvision import (
    CameraListResponse,
    CameraRouteResponse,
    LayoutResponse,
)
from ..services.camera_service import camera_service
from ..services.ffmpeg_service import ffmpeg_service
from .hikvision import hikvision_service
from ..services.download_task_service import download_task_service
from ..utils.rtsp_utils import rewrite_playback_uri_time_range
from ..schemas.hikvision import (
    HikvisionSearchResponse,
    HikvisionDownloadResponse,
    CameraSearchRequest,
    CameraDownloadClipRequest,
)

router = APIRouter(prefix="/api/monitor", tags=["monitor"])

# 抓拍并发控制：最多同时 2 路（避免带宽不足）
_capture_semaphore = asyncio.Semaphore(2)


@router.get("/cameras", response_model=CameraListResponse)
async def get_cameras() -> CameraListResponse:
    """
    获取所有摄像头列表
    
    按 slot_no 排序返回 7 路摄像头信息，
    前端按此数据渲染固定监控墙布局。
    
    返回字段：
    - camera_code: 稳定主键，用于后续接口调用
    - slot_no: 前端画面位（1-7）
    - live_url: HLS 实时流地址
    - status: 在线/离线状态
    """
    try:
        items = camera_service.get_all_cameras()
        return CameraListResponse(success=True, items=items)
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=f"摄像头配置加载失败: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取摄像头列表失败: {str(e)}")


@router.get("/cameras/{camera_code}/route", response_model=CameraRouteResponse)
async def get_camera_route(
    camera_code: str = FastAPIPath(..., description="摄像头编码"),
) -> CameraRouteResponse:
    """
    获取单路摄像头的播放路由
    
    用于点击卡片时刷新主预览或单独重连某一路流。
    
    返回：
    - live_url: 实际可播放的 HLS 地址
    - status: 当前状态
    """
    route = camera_service.get_camera_route(camera_code)
    
    if route is None:
        raise HTTPException(
            status_code=404,
            detail=f"未找到摄像头: {camera_code}",
        )
    
    return route


@router.get("/layout", response_model=LayoutResponse)
async def get_layout() -> LayoutResponse:
    """
    获取固定布局配置
    
    返回所有槽位与摄像头的绑定关系。
    前端可根据此接口动态调整布局。
    """
    return camera_service.get_layout()


@router.get("/cameras/{camera_code}/snapshot")
async def get_camera_snapshot(
    camera_code: str = FastAPIPath(..., description="摄像头编码"),
) -> Response:
    """
    获取摄像头实时抓拍图片
    
    通过 ffmpeg 从 RTSP 流抓取一帧返回给前端，
    作为监控卡片的缩略图。
    
    使用信号量限制并发数量（最多2路同时抓拍），
    避免带宽不足时全部失败。
    失败时返回占位图，保证页面正常显示。
    
    参数：
    - camera_code: 摄像头编码，如 cam-barn-01
    
    返回：
    - JPEG 格式图片
    - 失败时返回占位图
     """
    rtsp_url = camera_service.get_rtsp_url(camera_code)
    
    if rtsp_url is None:
        return Response(
            content=b"",
            status_code=404,
            media_type="image/jpeg",
        )
    
    # 信号量：限制最多 2 路同时抓拍
    async with _capture_semaphore:
        frame_data = ffmpeg_service.capture_frame(rtsp_url, timeout=15)
    
    if frame_data is None:
        return Response(
            content=b"",
            status_code=503,
            media_type="image/jpeg",
        )
    
    return Response(
        content=frame_data,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "public, max-age=10",
        },
    )


@router.post("/cameras/{camera_code}/search", response_model=HikvisionSearchResponse)
async def search_by_camera_code(
    request: CameraSearchRequest,
    camera_code: str = FastAPIPath(..., description="摄像头编码"),
) -> HikvisionSearchResponse:
    """
    根据摄像头编码查询历史录像
    
    前端只需传 camera_code 和日期，
    后端自动解析设备IP、通道号和认证信息。
    
    参数：
    - camera_code: 摄像头编码，如 cam-barn-01
    - date: 查询日期 YYYY-MM-DD
    """
    try:
        params = camera_service.resolve_device_params(camera_code)
        
        result = hikvision_service.search_recordings(
            device_ip=params["device_ip"],
            username=params["username"],
            password=params["password"],
            track_id=params["track_id"],
            date_str=request.date,
        )
        return result
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询录像失败: {str(e)}")


@router.post("/cameras/{camera_code}/download_clip", response_model=HikvisionDownloadResponse)
async def download_clip_by_camera_code(
    request: CameraDownloadClipRequest,
    camera_code: str = FastAPIPath(..., description="摄像头编码"),
) -> HikvisionDownloadResponse:
    """
    根据摄像头编码下载历史录像片段
    
    自动根据 camera_code 解析设备参数，
    先搜索覆盖目标时间段的录像，再启动下载任务。
    
    参数：
    - camera_code: 摄像头编码
    - start_time: 开始时间 ISO格式
    - duration_seconds: 时长（秒）
    - output_filename: 输出文件名（可选）
    """
    from datetime import datetime, timedelta
    
    try:
        params = camera_service.resolve_device_params(camera_code)
        
        start_dt = datetime.strptime(request.start_time, "%Y-%m-%dT%H:%M:%SZ")
        end_dt = start_dt + timedelta(seconds=request.duration_seconds)
        
        date_str = start_dt.strftime("%Y-%m-%d")
        start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        
        search_result = hikvision_service.search_recordings(
            device_ip=params["device_ip"],
            username=params["username"],
            password=params["password"],
            track_id=params["track_id"],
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
            username=params["username"],
            password=params["password"],
            playback_uri=clipped_playback_uri,
            output_filename=request.output_filename,
        )
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"下载片段失败: {str(e)}")
