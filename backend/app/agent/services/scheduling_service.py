"""
Scheduling Agent 服务封装
提供健康检查、代理发现、查询调度等功能，支持与 intelligence/scheduling_agent 交互。
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class AgentCapability:
    """单个代理的能力描述"""
    id: str
    role: str
    description: str
    available: bool = True


@dataclass
class SchedulingServiceConfig:
    """调度服务配置"""
    base_url: str = "http://localhost:6040"
    timeout_seconds: float = 30.0
    max_retries: int = 2
    retry_delay_seconds: float = 1.0
    health_check_interval_seconds: float = 60.0


@dataclass
class SchedulingServiceState:
    """调度服务运行时状态"""
    is_healthy: bool = False
    last_health_check_time: float = 0.0
    available_agents: list[AgentCapability] = field(default_factory=list)
    error_message: str | None = None


class SchedulingService:
    """
    调度代理服务
    负责与 scheduling_agent 通信，提供健康检查、代理发现和查询调度能力。
    """

    def __init__(self, config: SchedulingServiceConfig | None = None):
        self.config = config or SchedulingServiceConfig()
        self.state = SchedulingServiceState()

    def check_health(self) -> bool:
        """
        检查 scheduling_agent 服务是否可用
        返回: True 表示服务可用，False 表示不可用
        """
        try:
            url = f"{self.config.base_url.rstrip('/')}/health"
            with httpx.Client(timeout=5.0) as client:
                response = client.get(url)
                response.raise_for_status()
                data = response.json()

            self.state.is_healthy = True
            self.state.last_health_check_time = time.time()
            self.state.error_message = None
            logger.info("scheduling_agent 健康检查通过: %s", data)
            return True

        except Exception as exc:
            self.state.is_healthy = False
            self.state.last_health_check_time = time.time()
            self.state.error_message = str(exc)
            logger.warning("scheduling_agent 健康检查失败: %s", exc)
            return False

    def should_check_health(self) -> bool:
        """判断是否需要执行健康检查（避免频繁检查）"""
        now = time.time()
        elapsed = now - self.state.last_health_check_time
        return elapsed >= self.config.health_check_interval_seconds

    def ensure_healthy(self) -> bool:
        """
        确保服务健康
        如果距离上次检查超过间隔，则执行健康检查
        返回: True 表示服务可用
        """
        if self.should_check_health():
            return self.check_health()
        return self.state.is_healthy

    def discover_agents(self) -> list[AgentCapability]:
        """
        从 scheduling_agent 获取可用代理列表
        如果接口不可用或未实现，返回空列表（不影响主流程）
        """
        try:
            url = f"{self.config.base_url.rstrip('/')}/api/scheduling/agents"
            with httpx.Client(timeout=5.0) as client:
                response = client.get(url)
                response.raise_for_status()
                data = response.json()

            agents = []
            for item in data.get("agents", []):
                agents.append(AgentCapability(
                    id=item.get("id", ""),
                    role=item.get("role", ""),
                    description=item.get("description", ""),
                    available=item.get("available", True),
                ))

            self.state.available_agents = agents
            logger.info("发现 %d 个可用代理: %s", len(agents), [a.id for a in agents])
            return agents

        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                logger.debug("scheduling_agent 未实现代理发现接口 (/api/scheduling/agents)，使用默认配置")
            else:
                logger.warning("代理发现接口返回错误: %s", exc)
            return []
        except Exception as exc:
            logger.debug("代理发现失败（接口可能未实现）: %s", exc)
            return []

    def query(
        self,
        message: str,
        digital_employee: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """
        向 scheduling_agent 发送查询请求
        包含重试机制和错误处理

        参数:
            message: 用户查询内容
            digital_employee: 目标代理 ID
            context: 上下文信息（农场ID、摄像头ID等）

        返回:
            查询结果字典，包含 success、response、intermediate_steps 等字段
            如果查询失败返回 None
        """
        context = context or {}
        payload = self._build_payload(message, digital_employee, context)

        for attempt in range(1, self.config.max_retries + 1):
            try:
                logger.info(
                    "调用 scheduling_agent [尝试 %d/%d]: agent=%s, query=%s",
                    attempt,
                    self.config.max_retries,
                    digital_employee,
                    message[:50],
                )

                url = f"{self.config.base_url.rstrip('/')}/api/scheduling/query"
                with httpx.Client(timeout=self.config.timeout_seconds) as client:
                    response = client.post(url, json=payload)
                    response.raise_for_status()
                    result = response.json()

                logger.info("scheduling_agent 调用成功: agent=%s", digital_employee)
                return self._parse_result(result, digital_employee, payload)

            except httpx.TimeoutException as exc:
                logger.warning("scheduling_agent 调用超时 [尝试 %d/%d]: %s", attempt, self.config.max_retries, exc)
            except httpx.HTTPStatusError as exc:
                logger.error("scheduling_agent 返回错误状态码 [尝试 %d/%d]: %s", attempt, self.config.max_retries, exc)
                return self._build_error_result(f"调度服务返回错误: {exc.response.status_code}", digital_employee, payload)
            except Exception as exc:
                logger.warning("scheduling_agent 调用异常 [尝试 %d/%d]: %s", attempt, self.config.max_retries, exc)

            if attempt < self.config.max_retries:
                time.sleep(self.config.retry_delay_seconds)

        logger.error("scheduling_agent 调用失败，已达最大重试次数: agent=%s", digital_employee)
        return None

    def _build_payload(
        self,
        message: str,
        digital_employee: str,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """构建调度请求载荷"""
        metadata = dict(context.get("metadata") or {})
        metadata["digital_employee"] = digital_employee

        monitoring_fields = (
            context.get("monitoringFields")
            or context.get("monitoring_fields")
            or []
        )
        if digital_employee == "monitoring_agent":
            metadata["use_monitoring"] = True

        return {
            "query": message,
            "farm_id": context.get("farmId") or context.get("farm_id"),
            "camera_id": context.get("cameraId") or context.get("camera_id"),
            "video_path": context.get("videoPath") or context.get("video_path"),
            "image_path": context.get("imagePath") or context.get("image_path"),
            "cow_id_hint": context.get("cowIdHint") or context.get("cow_id_hint"),
            "monitoringFields": monitoring_fields,
            "metadata": metadata,
        }

    def _parse_result(
        self,
        result: dict[str, Any],
        digital_employee: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """解析调度服务返回结果"""
        return {
            "success": bool(result.get("success", False)),
            "response": str(result.get("final_answer") or "任务已完成，但未返回可展示的回复。"),
            "intermediate_steps": [
                {
                    "tool": digital_employee,
                    "tool_input": payload,
                    "observation": str(result.get("results", {}))[:500],
                }
            ],
            "raw_result": result,
        }

    def _build_error_result(
        self,
        error_message: str,
        digital_employee: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """构建错误结果"""
        return {
            "success": False,
            "response": f"调度服务调用失败：{error_message}",
            "intermediate_steps": [
                {
                    "tool": digital_employee,
                    "tool_input": payload,
                    "observation": f"错误: {error_message}",
                }
            ],
        }

    def get_status(self) -> dict[str, Any]:
        """获取服务状态信息，用于调试和监控"""
        return {
            "is_healthy": self.state.is_healthy,
            "base_url": self.config.base_url,
            "last_health_check": self.state.last_health_check_time,
            "error_message": self.state.error_message,
            "available_agents": [
                {"id": a.id, "role": a.role, "available": a.available}
                for a in self.state.available_agents
            ],
        }
