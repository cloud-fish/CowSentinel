from __future__ import annotations

import uuid
from typing import Any

import requests
from requests.auth import HTTPDigestAuth

from ..config import config
from ..schemas.hikvision import HikvisionPlaybackItem, HikvisionSearchResponse
from ..utils.time_utils import date_to_utc_range
from ..utils.xml_utils import parse_search_xml


class HikvisionService:
    """海康NVR录像搜索服务"""

    def __init__(self):
        self.timeout = (config.REQUEST_CONNECT_TIMEOUT, config.REQUEST_READ_TIMEOUT)

    def build_search_xml(
        self,
        search_id: str,
        track_id: str,
        start_time: str,
        end_time: str,
        max_results: int = 200,
    ) -> str:
        """
        构建海康搜索请求XML
        
        参数:
            search_id: 唯一搜索ID（UUID）
            track_id: 通道ID
            start_time: 开始时间 ISO格式
            end_time: 结束时间 ISO格式
            max_results: 最大返回结果数
        返回:
            XML字符串
        """
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<CMSearchDescription version="1.0" xmlns="urn:psialliance-org">
  <searchID>{search_id}</searchID>
  <trackList>
    <trackID>{track_id}</trackID>
  </trackList>
  <timeSpanList>
    <timeSpan>
      <startTime>{start_time}</startTime>
      <endTime>{end_time}</endTime>
    </timeSpan>
  </timeSpanList>
  <contentTypeList>
    <contentType>video</contentType>
  </contentTypeList>
  <maxResults>{max_results}</maxResults>
  <searchResultsPosition>0</searchResultsPosition>
</CMSearchDescription>"""

    def search_recordings(
        self,
        device_ip: str,
        username: str,
        password: str,
        track_id: str = "101",
        date_str: str = "",
    ) -> HikvisionSearchResponse:
        """
        搜索指定日期的录像列表
        
        参数:
            device_ip: 设备IP地址
            username: 登录用户名
            password: 登录密码
            track_id: 通道ID，默认101
            date_str: 查询日期 YYYY-MM-DD
        返回:
            搜索结果响应对象
        """
        search_id = str(uuid.uuid4())
        start_time, end_time = date_to_utc_range(date_str)
        
        xml_body = self.build_search_xml(search_id, track_id, start_time, end_time)
        
        url = f"http://{device_ip}/ISAPI/ContentMgmt/search/"
        
        try:
            response = requests.post(
                url,
                data=xml_body.encode("utf-8"),
                headers={"Content-Type": "application/xml; charset=UTF-8"},
                auth=HTTPDigestAuth(username, password),
                timeout=self.timeout,
            )
            
            if response.status_code == 401:
                raise ValueError("认证失败：用户名或密码错误")
            
            if response.status_code != 200:
                raise ValueError(f"设备返回错误状态码: {response.status_code}")
            
            content_type = response.headers.get("Content-Type", "")
            if "xml" not in content_type.lower() and not response.text.strip().startswith("<"):
                raise ValueError("设备响应格式异常：非XML格式")
            
            result = parse_search_xml(response.text)
            
            items = [
                HikvisionPlaybackItem(**item) for item in result["items"]
            ]
            
            return HikvisionSearchResponse(
                success=True,
                num_of_matches=result["num_of_matches"],
                items=items,
            )
        
        except requests.exceptions.ConnectionError:
            raise ValueError(f"无法连接设备 {device_ip}：网络不可达或设备未启动")
        except requests.exceptions.Timeout:
            raise ValueError(f"连接设备 {device_ip} 超时")
        except ValueError as e:
            raise e
        except Exception as e:
            raise ValueError(f"搜索录像时发生未知错误: {str(e)}")

    def find_matching_recording(
        self,
        search_result: HikvisionSearchResponse,
        target_start: str,
        target_end: str,
    ) -> HikvisionPlaybackItem | None:
        """
        在搜索结果中查找覆盖目标时间段的录像
        
        参数:
            search_result: 搜索结果
            target_start: 目标开始时间
            target_end: 目标结束时间
        返回:
            匹配的录像项，或 None
        """
        from ..utils.time_utils import parse_rtsp_time
        
        try:
            target_start_dt = parse_rtsp_time(target_start.replace("-", "").replace(":", ""))
            target_end_dt = parse_rtsp_time(target_end.replace("-", "").replace(":", ""))
        except (ValueError, AttributeError):
            return None
        
        for item in search_result.items:
            try:
                item_start = parse_rtsp_time(item.start_time.replace("-", "").replace(":", ""))
                item_end = parse_rtsp_time(item.end_time.replace("-", "").replace(":", ""))
                
                if item_start <= target_start_dt and item_end >= target_end_dt:
                    return item
            except (ValueError, AttributeError):
                continue
        
        return None
