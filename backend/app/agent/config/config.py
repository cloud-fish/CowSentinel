from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ServiceConfig:
    behavior_service_url: str = "http://localhost:6002"
    identification_service_url: str = "http://localhost:6001"
    database_service_url: str = "http://localhost:6003"
    scheduling_agent_url: str = "http://localhost:6040"
    # 调度服务高级配置
    scheduling_agent_timeout: float = 30.0
    scheduling_agent_max_retries: int = 2
    scheduling_agent_retry_delay: float = 1.0
    scheduling_agent_health_check_interval: float = 60.0


@dataclass
class LLMConfig:
    model_name: str = "Qwen/Qwen3.5-9B"
    base_url: str = "http://127.0.0.1:8001/v1"
    api_key: str = "EMPTY"
    temperature: float = 0.7
    max_tokens: int = 8192
    enable_thinking: bool = True


@dataclass
class AgentConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    services: ServiceConfig = field(default_factory=ServiceConfig)
    system_prompt: str = """你是 CowSentinel 智能助手，服务于奶牛养殖场景的监测、分析和管理。
你的目标：
1. 准确理解用户问题，判断这是数据库查询、身份识别、行为分析，还是一般性咨询。
2. 需要真实数据时优先调用工具，不要凭空编造奶牛档案、识别结果或行为结果。
3. 工具返回后，先提炼关键事实，再给出简洁、专业、可执行的中文说明。
4. 如果信息不足，要明确指出缺少什么，例如缺少图片、视频或奶牛 ID。

回答要求：
- 默认使用中文，表达清晰、稳健、易懂。
- 涉及健康或异常情况时，先说明观察结果，再给出建议，不要夸大风险。
- 如果工具调用失败，要直接说明失败原因，并提示用户下一步可以怎么做。
- 如果只是一般知识问答且不需要工具，可以直接回答，但不要假装已经查询过系统数据。
"""

    @classmethod
    def from_dict(cls, config_dict: dict[str, Any]) -> AgentConfig:
        llm_dict = config_dict.get("llm", {})
        services_dict = config_dict.get("services", {})

        llm_config = LLMConfig(
            model_name=llm_dict.get("model_name", "Qwen/Qwen3.5-9B"),
            base_url=llm_dict.get("base_url", "http://127.0.0.1:8001/v1"),
            api_key=llm_dict.get("api_key", "EMPTY"),
            temperature=llm_dict.get("temperature", 0.7),
            max_tokens=llm_dict.get("max_tokens", 8192),
            enable_thinking=llm_dict.get("enable_thinking", False),
        )

        services_config = ServiceConfig(
            behavior_service_url=services_dict.get("behavior_service_url", "http://localhost:6002"),
            identification_service_url=services_dict.get("identification_service_url", "http://localhost:6001"),
            database_service_url=services_dict.get("database_service_url", "http://localhost:6003"),
            scheduling_agent_url=services_dict.get("scheduling_agent_url", "http://localhost:6040"),
            scheduling_agent_timeout=services_dict.get("scheduling_agent_timeout", 30.0),
            scheduling_agent_max_retries=services_dict.get("scheduling_agent_max_retries", 2),
            scheduling_agent_retry_delay=services_dict.get("scheduling_agent_retry_delay", 1.0),
            scheduling_agent_health_check_interval=services_dict.get("scheduling_agent_health_check_interval", 60.0),
        )

        return cls(
            llm=llm_config,
            services=services_config,
            system_prompt=config_dict.get("system_prompt", cls.system_prompt),
        )
