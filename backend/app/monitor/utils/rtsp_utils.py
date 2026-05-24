from __future__ import annotations

import html
from datetime import datetime
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse, quote


def inject_rtsp_credentials(rtsp_url: str, username: str, password: str) -> str:
    """
    向 RTSP URL 注入用户名和密码
    
    参数:
        rtsp_url: 原始 RTSP URL
        username: 用户名
        password: 密码
    返回:
        带认证信息的 RTSP URL
    """
    parsed = urlparse(rtsp_url)
    
    safe_username = quote(username, safe="")
    safe_password = quote(password, safe="")
    
    new_netloc = f"{safe_username}:{safe_password}@{parsed.hostname}"
    if parsed.port:
        new_netloc += f":{parsed.port}"
    
    authenticated = parsed._replace(netloc=new_netloc)
    return urlunparse(authenticated)


def extract_query_params(rtsp_url: str) -> dict[str, str]:
    """
    从 RTSP URL 中提取查询参数
    
    返回参数字典
    """
    parsed = urlparse(rtsp_url)
    params = parse_qs(parsed.query)
    return {k: v[0] for k, v in params.items()}


def unescape_playback_uri(uri: str) -> str:
    """
    对 playbackURI 做 HTML 实体解码
    
    处理 &amp; -> & 等情况
    """
    return html.unescape(uri)


def sanitize_filename(filename: str) -> str:
    """
    清理文件名，移除不安全字符
    """
    unsafe = r'<>:"/\|?*'
    for char in unsafe:
        filename = filename.replace(char, "_")
    filename = filename.strip(". ")
    if not filename:
        filename = "untitled"
    return filename


def to_compact_utc_timestamp(value: datetime | str) -> str:
    """将 UTC 时间转换为海康 playbackURI 需要的紧凑格式。"""
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return dt.strftime("%Y%m%dT%H%M%SZ")


def rewrite_playback_uri_time_range(playback_uri: str, start_time: datetime | str, end_time: datetime | str) -> str:
    """基于命中的 playbackURI 重写开始/结束时间，只下载目标时间段。"""
    parsed = urlparse(unescape_playback_uri(playback_uri))
    params = parse_qs(parsed.query, keep_blank_values=True)
    params["starttime"] = [to_compact_utc_timestamp(start_time)]
    params["endtime"] = [to_compact_utc_timestamp(end_time)]
    rewritten = parsed._replace(query=urlencode(params, doseq=True))
    return urlunparse(rewritten)
