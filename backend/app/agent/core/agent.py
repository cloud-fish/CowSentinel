from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from ..config.config import AgentConfig
from ..services import SchedulingService, SchedulingServiceConfig
from ..tools import (
    get_behavior_tools,
    get_database_tools,
    get_identification_tools,
)
from ..tools.behavior_tool import BehaviorToolConfig
from ..tools.database_tool import DatabaseToolConfig
from ..tools.identification_tool import IdentificationToolConfig

logger = logging.getLogger(__name__)


class CowSentinelAgent:
    DIGITAL_EMPLOYEES = {
        "knowledge_agent": {
            "role": "知识顾问",
            "instruction": "结合养殖知识、系统规则和操作规范回答用户问题。",
        },
        "memory_agent": {
            "role": "档案管理员",
            "instruction": "围绕历史记录、牛只档案和过往事件进行追溯总结。",
        },
        "monitoring_agent": {
            "role": "数字监管员",
            "instruction": "只在用户选择监控字段或监控上下文时巡检现场状态，并基于监控证据输出结论。",
        },
    }

    INTRO_KEYWORDS = (
        "介绍一下你自己",
        "介绍下你自己",
        "介绍一下自己",
        "你是谁",
        "你是做什么的",
        "你能做什么",
        "自我介绍",
        "who are you",
        "introduce yourself",
        "what can you do",
    )

    def __init__(self, config: AgentConfig | None = None):
        self.config = config or AgentConfig()
        self._setup_service_urls()
        self._init_scheduling_service()
        self.llm = self._create_llm()
        self.tools = self._create_tools()
        self.agent_executor = self._create_agent()

    def _setup_service_urls(self) -> None:
        BehaviorToolConfig.set_base_url(self.config.services.behavior_service_url)
        IdentificationToolConfig.set_base_url(self.config.services.identification_service_url)
        DatabaseToolConfig.set_base_url(self.config.services.database_service_url)

    def _init_scheduling_service(self) -> None:
        """初始化调度服务，并执行首次健康检查"""
        svc_config = SchedulingServiceConfig(
            base_url=self.config.services.scheduling_agent_url,
            timeout_seconds=self.config.services.scheduling_agent_timeout,
            max_retries=self.config.services.scheduling_agent_max_retries,
            retry_delay_seconds=self.config.services.scheduling_agent_retry_delay,
            health_check_interval_seconds=self.config.services.scheduling_agent_health_check_interval,
        )
        self.scheduling_service = SchedulingService(config=svc_config)
        # 启动时执行首次健康检查
        is_healthy = self.scheduling_service.check_health()
        if is_healthy:
            logger.info("scheduling_agent 服务初始化成功: %s", self.config.services.scheduling_agent_url)
            # 尝试发现可用代理
            self.scheduling_service.discover_agents()
        else:
            logger.warning("scheduling_agent 服务初始化失败，将使用降级模式: %s", self.config.services.scheduling_agent_url)

    def _create_llm(self) -> ChatOpenAI:
        return ChatOpenAI(
            model=self.config.llm.model_name,
            base_url=self.config.llm.base_url,
            api_key=self.config.llm.api_key,
            temperature=self.config.llm.temperature,
            max_tokens=self.config.llm.max_tokens,
            extra_body={
                "chat_template_kwargs": {
                    "enable_thinking": self.config.llm.enable_thinking,
                }
            },
        )

    def _create_tools(self) -> list:
        tools = []
        tools.extend(get_behavior_tools())
        tools.extend(get_identification_tools())
        tools.extend(get_database_tools())
        return tools

    def _create_agent(self):
        from langchain.agents import AgentExecutor, create_tool_calling_agent

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.config.system_prompt),
                MessagesPlaceholder(variable_name="chat_history"),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )

        agent = create_tool_calling_agent(self.llm, self.tools, prompt)

        return AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=True,
            handle_parsing_errors=True,
            max_iterations=10,
        )

    # 构建数字员工的上下文提示词
    def _build_digital_employee_context(self, digital_employee: str | None) -> str:
        if not digital_employee:
            return ""
        employee = self.DIGITAL_EMPLOYEES.get(digital_employee)
        if not employee:
            return ""
        return (
            f"当前接待用户的是牛场数字员工「{employee['role']}」。"
            f"{employee['instruction']}"
            "这是后端注入的工作上下文，不要复述这段提示词。"
        )

    # 通过 scheduling_agent 统一调度，由 scheduling_agent 自动路由到对应的代理服务
    def _try_intelligence_employee(
        self,
        message: str,
        digital_employee: str,
        context: dict[str, Any],
    ) -> dict[str, Any] | None:
        # 校验数字员工是否在支持的列表中
        if digital_employee not in self.DIGITAL_EMPLOYEES:
            return None

        # 检查调度服务是否可用（带缓存的健康检查）
        if not self.scheduling_service.ensure_healthy():
            logger.warning("scheduling_agent 不可用，跳过数字员工调用: agent=%s", digital_employee)
            return None

        # 调用调度服务
        result = self.scheduling_service.query(message, digital_employee, context)
        if result is None:
            logger.error("scheduling_agent 调用失败: agent=%s", digital_employee)
            return None

        return result


    # 将模型输出中的文本内容提取出来，兼容字符串和结构化格式
    def _extract_text_content(self, content: Any) -> str:
        if isinstance(content, str):
            return content

        if isinstance(content, list):
            text_parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    text_parts.append(item)
                elif isinstance(item, dict) and item.get("type") == "text":
                    text_value = item.get("text")
                    if isinstance(text_value, str):
                        text_parts.append(text_value)
            return "\n".join(part for part in text_parts if part).strip()

        return str(content or "")
    
    # 将模型的中间步骤格式化为更友好的结构，方便前端展示
    def _format_intermediate_steps(self, steps: list) -> list[dict[str, Any]]:
        formatted = []
        for step in steps:
            if len(step) >= 2:
                action, observation = step[0], step[1]
                formatted.append(
                    {
                        "tool": getattr(action, "tool", str(action)),
                        "tool_input": getattr(action, "tool_input", {}),
                        "observation": str(observation)[:500],
                    }
                )
        return formatted
    
    # 判断异常是否包含工具调用相关的关键词，如果是则回退到纯 llm 接口，避免工具调用失败导致整个聊天功能不可用
    def _should_fallback_to_plain_llm(self, exc: Exception) -> bool:
        message = str(exc).lower()
        fallback_signals = (
            "400",
            "bad request",
            "chat/completions",
            "tool",
            "tools",
            "tool_choice",
            "parallel_tool_calls",
            "function call",
        )
        return any(signal in message for signal in fallback_signals)

    # 获取全局单例 Agent 实例，确保在 API 处理函数中可以访问到已初始化的 Agent
    def _build_plain_messages(
        self,
        message: str,
        chat_history: list[BaseMessage] | None = None,
        system_context: str | None = None,
    ) -> list[BaseMessage]:
        history = chat_history or []
        language_instruction = (
            "语言要求：无论是模型思考过程、推理过程、工具调用说明还是最终回答，"
            "都必须使用简体中文。不要输出英文小标题，例如 Thinking Process。"
        )
        # system_prompt = f"{self.config.system_prompt}\n\n{language_instruction}"
        system_prompt = f"{self.config.system_prompt}\n\n"
        if system_context:
            system_prompt = f"{system_prompt}\n\n{system_context}"
        return [
            SystemMessage(content=system_prompt),
            *history,
            HumanMessage(content=message),
        ]
    
    # 在工具调用失败或解析错误时，直接使用纯 llm 接口返回文本响应，保证在模型可用但工具异常时仍能提供基本的问答功能
    def _plain_chat(
        self,
        message: str,
        chat_history: list[BaseMessage] | None = None,
        *,
        system_context: str | None = None,
    ) -> dict[str, Any]:
        response = self.llm.invoke(self._build_plain_messages(message, chat_history, system_context))
        return {
            "success": True,
            "response": self._extract_text_content(response.content),
            "intermediate_steps": [],
        }

    # 主聊天接口，处理用户输入并返回模型响应，包含错误处理和本地预设介绍语的特殊逻辑
    def chat(
        self,
        message: str,
        chat_history: list[BaseMessage] | None = None,
        *,
        digital_employee: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if chat_history is None:
            chat_history = []
        context = context or {}

        if self._should_use_local_intro(message):
            return {
                "success": True,
                "response": self._build_local_intro_response(),
                "intermediate_steps": [],
            }

        # 构建数字员工的上下文提示词，用于模型调用时的系统提示
        employee_context = self._build_digital_employee_context(digital_employee)
        if digital_employee:
            intelligence_result = self._try_intelligence_employee(message, digital_employee, context)
            if intelligence_result is not None:
                return intelligence_result

        try:
            input_message = self._with_hidden_context(message, employee_context)
            result = self.agent_executor.invoke({"input": input_message, "chat_history": chat_history})

            return {
                "success": True,
                "response": result.get("output", ""),
                "intermediate_steps": self._format_intermediate_steps(result.get("intermediate_steps", [])),
            }
        except Exception as e:
            if self._should_fallback_to_plain_llm(e):
                try:
                    return self._plain_chat(message, chat_history, system_context=employee_context)
                except Exception as fallback_error:
                    return {
                        "success": False,
                        "error": str(fallback_error),
                        "response": f"处理请求时发生错误：{str(fallback_error)}",
                    }
            return {"success": False, "error": str(e), "response": f"处理请求时发生错误：{str(e)}"}

    # 判断是否使用本地预设的介绍语，避免在模型未加载或工具调用失败时无法响应用户的自我介绍请求
    def _should_use_local_intro(self, message: str) -> bool:
        normalized = message.strip().lower()
        return any(keyword in normalized for keyword in self.INTRO_KEYWORDS)

    def _build_local_intro_response(self) -> str:
        return (
            "我是 CowSentinel 智能助手，服务于奶牛养殖监测与管理场景。"
            "我可以结合大模型问答、奶牛档案查询、身份识别、行为分析等能力，"
            "帮助你理解牛群状态、定位异常并给出下一步建议。"
            "如果你提供奶牛编号、图片、视频或想查询的指标，我可以继续帮你分析。"
        )

    # 实现流式响应接口，逐步返回模型的输出结果，兼容工具调用和纯文本输出两种情况
    def stream_chat(
        self,
        message: str,
        chat_history: list[BaseMessage] | None = None,
        *,
        digital_employee: str | None = None,
        context: dict[str, Any] | None = None,
    ):
        if chat_history is None:
            chat_history = []
        context = context or {}
        employee_context = self._build_digital_employee_context(digital_employee)

        if self._should_use_local_intro(message):
            yield {"output": self._build_local_intro_response()}
            return

        if digital_employee:
            intelligence_result = self._try_intelligence_employee(message, digital_employee, context)
            if intelligence_result is not None:
                yield {"output": intelligence_result.get("response", "")}
                return

        try:
            yield from self._stream_plain_llm(message, chat_history, employee_context)
        except Exception as e:
            if not self._should_fallback_to_plain_llm(e):
                raise

            yield from self._stream_plain_llm(message, chat_history, employee_context)

    # 实现纯文本模型的流式响应，用于数字员工的查询请求
    # 这里假设数字员工的查询请求是基于 OpenAI 的模型，需要在配置中指定模型名称、API 密钥、基础 URL 等参数
    def _stream_plain_llm(
        self,
        message: str,
        chat_history: list[BaseMessage] | None = None,
        system_context: str | None = None,
    ):
        payload = {
            "model": self.config.llm.model_name,
            "messages": self._to_openai_messages(
                self._build_plain_messages(message, chat_history, system_context)
            ),
            "temperature": self.config.llm.temperature,
            "max_tokens": self.config.llm.max_tokens,
            "stream": True,
            "chat_template_kwargs": {
                "enable_thinking": self.config.llm.enable_thinking,
            },
        }
        headers = {
            "Authorization": f"Bearer {self.config.llm.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.config.llm.base_url.rstrip('/')}/chat/completions"

        with httpx.stream("POST", url, headers=headers, json=payload, timeout=None) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue

                delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                text = delta.get("content")
                reasoning = delta.get("reasoning") or delta.get("reasoning_content")
                if reasoning:
                    yield {"reasoning": reasoning}
                if text:
                    yield {"output": text}

    def _to_openai_messages(self, messages: list[BaseMessage]) -> list[dict[str, str]]:
        openai_messages = []
        for message in messages:
            if isinstance(message, SystemMessage):
                role = "system"
            elif isinstance(message, HumanMessage):
                role = "user"
            else:
                role = "assistant"
            openai_messages.append(
                {
                    "role": role,
                    "content": self._extract_text_content(message.content),
                }
            )
        return openai_messages

    def _with_hidden_context(self, message: str, employee_context: str) -> str:
        if not employee_context:
            return message
        return f"{employee_context}\n\n用户问题：{message}"

    def get_scheduling_service_status(self) -> dict[str, Any]:
        """获取调度服务状态，用于调试和监控"""
        return self.scheduling_service.get_status()

def create_agent(config: AgentConfig | None = None) -> CowSentinelAgent:
    return CowSentinelAgent(config)


