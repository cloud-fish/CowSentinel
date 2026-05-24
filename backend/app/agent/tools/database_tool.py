from __future__ import annotations

from typing import Optional

import httpx
from langchain_core.tools import tool


class DatabaseToolConfig:
    base_url: str = "http://localhost:6003"

    @classmethod
    def set_base_url(cls, url: str) -> None:
        cls.base_url = url


@tool
def query_all_cows() -> str:
    """
    查询数据库中的奶牛档案列表。

    适用场景：
    - 用户想查看全部奶牛信息
    - 用户想统计当前牛群规模
    - 用户想快速浏览档案数据
    """
    url = f"{DatabaseToolConfig.base_url}/api/cows"

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

        if response.status_code != 200:
            return f"数据库服务请求失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"查询失败：{data.get('message', '未知错误')}"

        cows = data.get("cows", [])
        if not cows:
            return "数据库中暂无奶牛档案记录。"

        result_lines = [f"当前共有 {len(cows)} 头奶牛。", ""]
        for cow in cows[:10]:
            result_lines.append(
                f"- ID：{cow.get('id')}，名称：{cow.get('name')}，年龄：{cow.get('age')} 岁"
            )
            result_lines.append(
                f"  品种：{cow.get('breed')}，产奶量：{cow.get('milk_production')} kg/天"
            )
            result_lines.append(
                f"  健康状态：{cow.get('health_status')}，最近检查：{cow.get('last_check')}"
            )
            result_lines.append("")

        if len(cows) > 10:
            result_lines.append(f"其余 {len(cows) - 10} 头奶牛未展开显示。")

        return "\n".join(result_lines).strip()
    except httpx.ConnectError:
        return "无法连接数据库服务，请确认数据库接口已经启动。"
    except httpx.TimeoutException:
        return "数据库服务请求超时，请稍后重试。"
    except Exception as exc:
        return f"查询奶牛列表时发生错误：{exc}"


@tool
def query_cow_by_id(cow_id: str) -> str:
    """
    根据奶牛 ID 查询单头奶牛的详细档案信息。

    适用场景：
    - 用户给出具体奶牛编号
    - 用户要查看健康状态、品种、备注等详细信息
    """
    url = f"{DatabaseToolConfig.base_url}/api/cows/{cow_id}"

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

        if response.status_code == 404:
            return f"未找到 ID 为 {cow_id} 的奶牛。"
        if response.status_code != 200:
            return f"数据库服务请求失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"查询失败：{data.get('message', '未知错误')}"

        cow = data.get("cow", {})
        result_lines = [f"奶牛 {cow_id} 的档案信息如下："]
        result_lines.append(f"- 名称：{cow.get('name')}")
        result_lines.append(f"- 年龄：{cow.get('age')} 岁")
        result_lines.append(f"- 品种：{cow.get('breed')}")
        result_lines.append(f"- 产奶量：{cow.get('milk_production')} kg/天")
        result_lines.append(f"- 健康状态：{cow.get('health_status')}")
        result_lines.append(f"- 最近检查：{cow.get('last_check')}")
        result_lines.append(f"- 备注：{cow.get('notes') or '无'}")
        return "\n".join(result_lines)
    except httpx.ConnectError:
        return "无法连接数据库服务，请确认数据库接口已经启动。"
    except httpx.TimeoutException:
        return "数据库服务请求超时，请稍后重试。"
    except Exception as exc:
        return f"查询奶牛档案时发生错误：{exc}"


@tool
def search_cows_by_health_status(health_status: str) -> str:
    """
    按健康状态筛选奶牛。

    示例状态：
    - 健康
    - 需要观察
    - 异常
    """
    url = f"{DatabaseToolConfig.base_url}/api/cows"

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

        if response.status_code != 200:
            return f"数据库服务请求失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"查询失败：{data.get('message', '未知错误')}"

        cows = data.get("cows", [])
        filtered_cows = [cow for cow in cows if cow.get("health_status") == health_status]

        if not filtered_cows:
            return f"没有找到健康状态为“{health_status}”的奶牛。"

        result_lines = [f"健康状态为“{health_status}”的奶牛共有 {len(filtered_cows)} 头。", ""]
        for cow in filtered_cows:
            result_lines.append(f"- ID：{cow.get('id')}，名称：{cow.get('name')}")
            result_lines.append(
                f"  最近检查：{cow.get('last_check')}，备注：{cow.get('notes') or '无'}"
            )
            result_lines.append("")

        return "\n".join(result_lines).strip()
    except httpx.ConnectError:
        return "无法连接数据库服务，请确认数据库接口已经启动。"
    except httpx.TimeoutException:
        return "数据库服务请求超时，请稍后重试。"
    except Exception as exc:
        return f"按健康状态筛选奶牛时发生错误：{exc}"


@tool
def update_cow_health_status(cow_id: str, new_status: str, notes: Optional[str] = None) -> str:
    """
    更新指定奶牛的健康状态，并可附带备注。
    """
    url = f"{DatabaseToolConfig.base_url}/api/cows/{cow_id}"

    payload = {"health_status": new_status}
    if notes:
        payload["notes"] = notes

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.put(url, json=payload)

        if response.status_code == 404:
            return f"未找到 ID 为 {cow_id} 的奶牛。"
        if response.status_code != 200:
            return f"数据库服务请求失败，状态码：{response.status_code}"

        data = response.json()
        if not data.get("success"):
            return f"更新失败：{data.get('message', '未知错误')}"

        return f"奶牛 {cow_id} 的健康状态已更新为“{new_status}”。"
    except httpx.ConnectError:
        return "无法连接数据库服务，请确认数据库接口已经启动。"
    except httpx.TimeoutException:
        return "数据库服务请求超时，请稍后重试。"
    except Exception as exc:
        return f"更新奶牛健康状态时发生错误：{exc}"



def get_database_tools():
    return [query_all_cows, query_cow_by_id, search_cows_by_health_status, update_cow_health_status]
