from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class HikvisionSearchRequest(BaseModel):
    """海康录像搜索请求"""

    device_ip: str = Field(..., description="设备IP地址")
    username: str = Field(..., description="登录用户名")
    password: str = Field(..., description="登录密码")
    track_id: str = Field(default="101", description="通道ID，默认101")
    date: str = Field(..., description="查询日期，格式 YYYY-MM-DD")

    @field_validator("date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        """校验日期格式"""
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class HikvisionPlaybackItem(BaseModel):
    """单条录像信息"""

    index: int = Field(..., description="序号")
    track_id: str = Field(..., description="通道ID")
    start_time: str = Field(..., description="开始时间，ISO格式")
    end_time: str = Field(..., description="结束时间，ISO格式")
    playback_uri: str = Field(..., description="完整播放URI")


class HikvisionSearchResponse(BaseModel):
    """海康录像搜索响应"""

    success: bool = Field(True, description="是否成功")
    num_of_matches: int = Field(0, description="匹配总数")
    items: list[HikvisionPlaybackItem] = Field(default_factory=list, description="录像列表")


class HikvisionDownloadRequest(BaseModel):
    """下载请求"""

    username: str = Field(..., description="RTSP用户名")
    password: str = Field(..., description="RTSP密码")
    playback_uri: str = Field(..., description="完整playbackURI")
    output_filename: Optional[str] = Field(None, description="输出文件名")

    @field_validator("output_filename")
    @classmethod
    def validate_filename(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("文件名不能包含路径分隔符或 ..")
        return v


class HikvisionDownloadResponse(BaseModel):
    """下载任务创建响应"""

    success: bool = Field(True, description="是否成功")
    task_id: str = Field(..., description="任务ID")
    status: str = Field(default="queued", description="任务状态")
    file_path: str = Field(..., description="文件保存路径")


class HikvisionDownloadStatusResponse(BaseModel):
    """下载任务状态响应"""

    success: bool = Field(True, description="是否成功")
    task_id: str = Field(..., description="任务ID")
    status: str = Field(..., description="任务状态")
    progress_percent: Optional[float] = Field(None, description="进度百分比")
    downloaded_duration: Optional[str] = Field(None, description="已下载时长 HH:MM:SS")
    total_duration: Optional[str] = Field(None, description="总时长 HH:MM:SS")
    speed: Optional[str] = Field(None, description="下载速度")
    total_size_bytes: Optional[int] = Field(None, description="已下载字节数")
    file_path: Optional[str] = Field(None, description="文件路径")
    download_url: Optional[str] = Field(None, description="文件下载地址")
    error_message: Optional[str] = Field(None, description="错误信息")


class HikvisionDownloadClipRequest(BaseModel):
    """按时间段下载片段请求"""

    device_ip: str = Field(..., description="设备IP地址")
    username: str = Field(..., description="登录用户名")
    password: str = Field(..., description="登录密码")
    track_id: str = Field(default="101", description="通道ID")
    start_time: str = Field(..., description="开始时间 ISO格式")
    duration_seconds: int = Field(..., gt=0, description="持续时长（秒）")
    output_filename: Optional[str] = Field(None, description="输出文件名")

    @field_validator("output_filename")
    @classmethod
    def validate_filename(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("文件名不能包含路径分隔符或 ..")
        return v


class ErrorResponse(BaseModel):
    """统一错误响应"""

    success: bool = Field(False, description="始终为False")
    error: str = Field(..., description="错误信息")
    detail: Optional[str] = Field(None, description="详细错误")


class CameraItem(BaseModel):
    """摄像头列表项"""

    camera_code: str = Field(..., description="摄像头编码，稳定主键")
    slot_no: int = Field(..., description="前端固定画面位 1-7")
    barn_id: str = Field(..., description="牛舍ID")
    barn_name: str = Field(..., description="牛舍名称")
    camera_name: str = Field(..., description="摄像头名称")
    status: str = Field(default="online", description="状态：online/offline")
    status_text: str = Field(default="在线", description="状态文本")
    player: str = Field(default="hls", description="播放器类型")
    live_url: Optional[str] = Field(None, description="实时流地址（HLS）")
    snapshot_url: Optional[str] = Field(None, description="截图地址")
    resolution: Optional[str] = Field(None, description="分辨率")
    fps: Optional[int] = Field(None, description="帧率")
    bitrate_kbps: Optional[int] = Field(None, description="码率 kbps")
    latency_ms: Optional[int] = Field(None, description="延迟 ms")
    playback_supported: bool = Field(True, description="是否支持历史回放")


class CameraListResponse(BaseModel):
    """摄像头列表响应"""

    success: bool = Field(True, description="是否成功")
    items: list[CameraItem] = Field(default_factory=list, description="摄像头列表")


class CameraRouteResponse(BaseModel):
    """单路摄像头播放路由响应"""

    success: bool = Field(True, description="是否成功")
    camera_code: str = Field(..., description="摄像头编码")
    slot_no: int = Field(..., description="画面位")
    player: str = Field(..., description="播放器类型")
    live_url: Optional[str] = Field(None, description="实时流地址")
    status: str = Field(..., description="状态")
    status_text: str = Field(..., description="状态文本")


class LayoutSlot(BaseModel):
    """布局槽位"""

    slot_no: int = Field(..., description="画面位")
    camera_code: str = Field(..., description="摄像头编码")


class LayoutResponse(BaseModel):
    """布局响应"""

    success: bool = Field(True, description="是否成功")
    layout: list[LayoutSlot] = Field(default_factory=list, description="布局列表")


class CameraSearchRequest(BaseModel):
    """支持 camera_code 的录像搜索请求"""

    camera_code: str = Field(..., description="摄像头编码")
    date: str = Field(..., description="查询日期，格式 YYYY-MM-DD")

    @field_validator("date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        """校验日期格式"""
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class CameraDownloadClipRequest(BaseModel):
    """支持 camera_code 的下载片段请求"""

    camera_code: str = Field(..., description="摄像头编码")
    start_time: str = Field(..., description="开始时间 ISO格式")
    duration_seconds: int = Field(..., gt=0, description="持续时长（秒）")
    output_filename: Optional[str] = Field(None, description="输出文件名")

    @field_validator("output_filename")
    @classmethod
    def validate_filename(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("文件名不能包含路径分隔符或 ..")
        return v
