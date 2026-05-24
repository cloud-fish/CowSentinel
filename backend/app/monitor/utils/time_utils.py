from __future__ import annotations

import re
from datetime import datetime


def date_to_utc_range(date_str: str) -> tuple[str, str]:
    """
    将日期字符串转换为UTC时间范围
    
    参数:
        date_str: 日期字符串，格式 YYYY-MM-DD
    返回:
        (start_time, end_time) 元组，格式为 ISO UTC
    """
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    start = dt.replace(hour=0, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = dt.replace(hour=23, minute=59, second=59).strftime("%Y-%m-%dT%H:%M:%SZ")
    return start, end


def parse_rtsp_time(time_str: str) -> datetime:
    """
    解析RTSP时间参数，例如 20260421T165539Z
    
    返回 datetime 对象
    """
    return datetime.strptime(time_str, "%Y%m%dT%H%M%SZ")


def seconds_to_hms(seconds: float) -> str:
    """
    将秒数转换为 HH:MM:SS 格式字符串
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def calculate_progress_percent(downloaded_us: int, total_seconds: float) -> float:
    """
    计算下载进度百分比
    
    参数:
        downloaded_us: 已下载时间（微秒）
        total_seconds: 总时长（秒）
    返回:
        进度百分比（0-100）
    """
    if total_seconds <= 0:
        return 0.0
    downloaded_sec = downloaded_us / 1_000_000
    percent = (downloaded_sec / total_seconds) * 100
    return round(min(percent, 100.0), 1)


def generate_output_filename(start_time_str: str, end_time_str: str | None = None) -> str:
    """
    根据时间生成默认输出文件名
    
    格式：hikvision_YYYYMMDD_HHMMSS[_HHMMSS].mp4
    """
    start = parse_rtsp_time(start_time_str)
    base = start.strftime("%Y%m%d_%H%M%S")
    if end_time_str:
        try:
            end = parse_rtsp_time(end_time_str)
            base += f"_{end.strftime('%H%M%S')}"
        except ValueError:
            pass
    return f"hikvision_{base}.mp4"
