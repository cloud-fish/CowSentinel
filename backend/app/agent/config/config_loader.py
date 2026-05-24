from __future__ import annotations

import os

from dotenv import load_dotenv

from .config import AgentConfig, LLMConfig, ServiceConfig


load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_config() -> AgentConfig:
    return AgentConfig(
        llm=LLMConfig(
            model_name=os.getenv("LLM_MODEL_NAME", "Qwen/Qwen3.5-9B"),
            base_url=os.getenv("LLM_BASE_URL", "http://127.0.0.1:8001/v1"),
            api_key=os.getenv("LLM_API_KEY", "EMPTY"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "8192")),
            enable_thinking=_env_bool("LLM_ENABLE_THINKING", True),
        ),
        services=ServiceConfig(
            behavior_service_url=os.getenv("BEHAVIOR_SERVICE_URL", "http://localhost:6002"),
            identification_service_url=os.getenv("IDENTIFICATION_SERVICE_URL", "http://localhost:6001"),
            database_service_url=os.getenv("DATABASE_SERVICE_URL", "http://localhost:6003"),
            scheduling_agent_url=os.getenv("SCHEDULING_AGENT_URL", "http://localhost:6040"),
        ),
        system_prompt=os.getenv(
            "AGENT_SYSTEM_PROMPT",
            AgentConfig.system_prompt,
        ),
    )
