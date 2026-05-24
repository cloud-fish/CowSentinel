from pydantic import BaseModel, ConfigDict, Field
from typing import Any, Optional

class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message: str
    chat_history: Optional[list[ChatMessage]] = None
    stream: bool = False
    digital_employee: Optional[str] = Field(default=None, alias="digitalEmployee")
    context: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    success: bool
    response: str
    intermediate_steps: Optional[list[dict[str, Any]]] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    agent_loaded: bool
    tools_count: int
