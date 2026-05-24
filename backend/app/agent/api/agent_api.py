from __future__ import annotations

import argparse
import json
import os
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage

from ..core.agent import CowSentinelAgent, create_agent
from ..config.config import AgentConfig
from ..config.config_loader import load_config

from ..schemas.agent_schema import ChatMessage, ChatRequest, ChatResponse, HealthResponse

_agent: CowSentinelAgent | None = None


def get_agent() -> CowSentinelAgent:
    global _agent
    if _agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    return _agent

# 预留还未用到，将 ChatMessage 历史转换为 LangChain 消息格式
def convert_chat_history(messages: list[ChatMessage] | None) -> list:
    if not messages:
        return []

    history = []
    for msg in messages:
        if msg.role == "user":
            history.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            history.append(AIMessage(content=msg.content))
    return history


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _agent
    print("Initializing CowSentinel Agent...")
    config = load_config()
    print(f"Using LLM base URL: {config.llm.base_url}")
    print(f"Using behavior service URL: {config.services.behavior_service_url}")
    print(f"Using identification service URL: {config.services.identification_service_url}")
    print(f"Using database service URL: {config.services.database_service_url}")
    _agent = create_agent(config)
    print("CowSentinel Agent initialized successfully")
    yield
    print("Shutting down CowSentinel Agent...")


app = FastAPI(
    title="CowSentinel Agent API",
    description="奶牛养殖智能助手 API - 基于 LangChain 1.0",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/agent/health", response_model=HealthResponse)
async def health_check():
    agent = get_agent()
    return HealthResponse(
        status="ok",
        agent_loaded=True,
        tools_count=len(agent.tools),
    )


@app.post("/api/agent/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    agent = get_agent()
    chat_history = convert_chat_history(request.chat_history)

    if request.stream:
        return StreamingResponse(
            stream_response(agent, request, chat_history),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    result = agent.chat(
        request.message,
        chat_history,
        digital_employee=request.digital_employee,
        context=request.context,
    )

    return ChatResponse(
        success=result.get("success", False),
        response=result.get("response", ""),
        intermediate_steps=result.get("intermediate_steps"),
        error=result.get("error"),
    )


async def stream_response(agent: CowSentinelAgent, request: ChatRequest, chat_history: list):
    for chunk in agent.stream_chat(
        request.message,
        chat_history,
        digital_employee=request.digital_employee,
        context=request.context,
    ):
        if "actions" in chunk:
            for action in chunk["actions"]:
                yield f"data: {json.dumps({'type': 'action', 'content': str(action)})}\n\n"
        elif "steps" in chunk:
            for step in chunk["steps"]:
                yield f"data: {json.dumps({'type': 'observation', 'content': str(step.observation)[:200]})}\n\n"
        elif "output" in chunk:
            yield f"data: {json.dumps({'type': 'output', 'content': chunk['output']})}\n\n"
        elif "reasoning" in chunk:
            yield f"data: {json.dumps({'type': 'reasoning', 'content': chunk['reasoning']})}\n\n"

    yield "data: [DONE]\n\n"


@app.get("/api/agent/tools")
async def list_tools():
    agent = get_agent()
    tools_info = []
    for tool in agent.tools:
        tools_info.append(
            {
                "name": tool.name,
                "description": tool.description,
            }
        )
    return {"success": True, "tools": tools_info}


# @app.post("/api/agent/config")
# async def update_config(config: dict[str, Any]):
#     global _agent
#     try:
#         new_config = AgentConfig.from_dict(config)
#         _agent = create_agent(new_config)
#         return {"success": True, "message": "Configuration updated successfully"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))


def parse_args():
    parser = argparse.ArgumentParser(description="CowSentinel Agent API")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host address")
    parser.add_argument("--port", type=int, default=6004, help="Port number")
    parser.add_argument("--reload", action="store_true", help="Run with auto reload")

    parser.add_argument("--llm-model", type=str, default="Qwen/Qwen3.5-9B", help="LLM model name")
    parser.add_argument("--llm-base-url", type=str, default="http://127.0.0.1:8001/v1", help="LLM base URL")
    parser.add_argument("--llm-api-key", type=str, default="EMPTY", help="LLM API key")

    parser.add_argument("--behavior-service", type=str, default="http://localhost:6002", help="Behavior service URL")
    parser.add_argument("--identification-service", type=str, default="http://localhost:6001", help="Identification service URL")
    parser.add_argument("--database-service", type=str, default="http://localhost:6003", help="Database service URL")

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    os.environ["LLM_MODEL_NAME"] = args.llm_model
    os.environ["LLM_BASE_URL"] = args.llm_base_url
    os.environ["LLM_API_KEY"] = args.llm_api_key
    os.environ["BEHAVIOR_SERVICE_URL"] = args.behavior_service
    os.environ["IDENTIFICATION_SERVICE_URL"] = args.identification_service
    os.environ["DATABASE_SERVICE_URL"] = args.database_service

    print(f"Starting CowSentinel Agent API on {args.host}:{args.port}")
    print("API endpoints:")
    print("  GET  /api/agent/health - Health check")
    print("  POST /api/agent/chat - Chat with the agent")
    print("  GET  /api/agent/tools - List available tools")
    print("  POST /api/agent/config - Update agent configuration")

    uvicorn.run("agent.api.agent_api:app", host=args.host, port=args.port, reload=args.reload)


