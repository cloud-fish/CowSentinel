from __future__ import annotations

from pathlib import Path

import httpx
from langchain_core.tools import tool


class IdentificationToolConfig:
    base_url: str = "http://localhost:6001"

    @classmethod
    def set_base_url(cls, url: str) -> None:
        cls.base_url = url


@tool
def identify_cow(topk: int = 5) -> str:
    """
    根据最近上传的奶牛图像进行个体身份识别。

    适用场景：
    - 用户上传了奶牛照片后，希望确认是哪一头牛
    - 用户希望返回 Top-K 匹配结果
    """
    url = f"{IdentificationToolConfig.base_url}/api/identifi/detect"

    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(url, params={"topk": topk})

        if response.status_code != 200:
            return f"身份识别服务请求失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"身份识别失败：{data.get('message', '未知错误')}"

        results = data.get("results", [])
        if not results:
            return "未找到匹配的奶牛身份结果。"

        result_lines = ["奶牛身份识别结果："]
        for index, result in enumerate(results, 1):
            result_lines.append(f"\n匹配 {index}：")
            result_lines.append(f"  - 奶牛 ID：{result.get('id', '未知')}")
            result_lines.append(f"  - 名称：{result.get('name', '未知')}")
            result_lines.append(f"  - 置信度：{result.get('confidence', 0)}%")
            result_lines.append(f"  - 年龄：{result.get('age', '未知')} 岁")
            result_lines.append(f"  - 品种：{result.get('breed', '未知')}")
            result_lines.append(f"  - 产奶量：{result.get('milkProduction', 0)} kg/天")
            result_lines.append(f"  - 健康状态：{result.get('healthStatus', '未知')}")

        return "\n".join(result_lines)
    except httpx.ConnectError:
        return "无法连接身份识别服务，请确认识别服务已经启动。"
    except httpx.TimeoutException:
        return "身份识别服务请求超时，请稍后重试。"
    except Exception as exc:
        return f"执行身份识别时发生错误：{exc}"


@tool
def upload_cow_image(image_file_path: str) -> str:
    """
    上传奶牛图片，供后续身份识别使用。
    """
    url = f"{IdentificationToolConfig.base_url}/api/identifi/images/upload"

    file_path = Path(image_file_path)
    if not file_path.exists():
        return f"图像文件不存在：{image_file_path}"

    try:
        with open(file_path, "rb") as file_obj:
            files = {"file": (file_path.name, file_obj, "image/jpeg")}
            with httpx.Client(timeout=60.0) as client:
                response = client.post(url, files=files)

        if response.status_code != 200:
            return f"上传图像失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"图像上传失败：{data.get('message', '未知错误')}"

        return f"图像上传成功：{data.get('save_path', '服务端已保存')}"
    except httpx.ConnectError:
        return "无法连接身份识别服务，请确认识别服务已经启动。"
    except Exception as exc:
        return f"上传奶牛图像时发生错误：{exc}"



def get_identification_tools():
    return [identify_cow, upload_cow_image]
