from __future__ import annotations

from pathlib import Path
from typing import Optional

import httpx
from langchain_core.tools import tool


class BehaviorToolConfig:
    base_url: str = "http://localhost:6002"

    @classmethod
    def set_base_url(cls, url: str) -> None:
        cls.base_url = url


@tool
def detect_behavior(video_path: Optional[str] = None) -> str:
    """
    分析奶牛视频中的主要行为。

    支持识别的典型行为包括：
    - diet
    - drinkwater
    - lying
    - standing
    - walking

    如果不传 `video_path`，服务会尝试使用最近一次上传的视频。
    """
    url = f"{BehaviorToolConfig.base_url}/api/behavior/detect"

    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(url, json={"video_path": video_path} if video_path else {})

        if response.status_code != 200:
            return f"行为识别服务请求失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"行为识别失败：{data.get('message', '未知错误')}"

        detection = data.get("detection", {})
        behavior = detection.get("behavior", "未知")
        confidence = detection.get("confidence", 0)
        probabilities = detection.get("probabilities", {})

        if probabilities:
            prob_str = "，".join(f"{name}: {value:.2%}" for name, value in probabilities.items())
        else:
            prob_str = "未返回各类别概率。"

        return (
            "行为识别结果：\n"
            f"- 主要行为：{behavior}\n"
            f"- 置信度：{confidence:.2%}\n"
            f"- 各行为概率：{prob_str}"
        )
    except httpx.ConnectError:
        return "无法连接行为识别服务，请确认行为服务已经启动。"
    except httpx.TimeoutException:
        return "行为识别服务请求超时，请稍后重试。"
    except Exception as exc:
        return f"分析行为时发生错误：{exc}"


@tool
def upload_behavior_video(video_file_path: str) -> str:
    """
    上传行为识别所需的视频文件。
    """
    url = f"{BehaviorToolConfig.base_url}/api/behavior/video/upload"

    file_path = Path(video_file_path)
    if not file_path.exists():
        return f"视频文件不存在：{video_file_path}"

    try:
        with open(file_path, "rb") as file_obj:
            files = {"video": (file_path.name, file_obj, "video/mp4")}
            with httpx.Client(timeout=120.0) as client:
                response = client.post(url, files=files)

        if response.status_code != 200:
            return f"上传视频失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"视频上传失败：{data.get('message', '未知错误')}"

        return f"视频上传成功：{data.get('stored_path', '服务端已保存')}"
    except httpx.ConnectError:
        return "无法连接行为识别服务，请确认行为服务已经启动。"
    except Exception as exc:
        return f"上传行为视频时发生错误：{exc}"



def get_behavior_tools():
    return [detect_behavior, upload_behavior_video]
