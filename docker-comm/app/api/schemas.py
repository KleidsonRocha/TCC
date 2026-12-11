from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.domain.models import HandoffInfo
from app.core.domain.response_stage import ConversationStage


class TestSendRequest(BaseModel):
    __test__ = False
    source: str | None = None
    conversation_id: str | None = None
    text: str | None = None
    trace_id: str | None = None
    branch_id: int | None = None
    message_id: str | None = Field(default=None, max_length=128)
    message_sequence: int | None = Field(default=None, ge=0)

    @field_validator("message_id")
    @classmethod
    def nonblank_message_id(cls, value):
        if value is not None and not value.strip():
            raise ValueError("message_id deve identificar a mensagem de origem")
        return value.strip() if value is not None else None

    @model_validator(mode="after")
    def validate_identity(self):
        if not self.trace_id and self.message_id and not (self.conversation_id or "").strip():
            raise ValueError("conversation_id e obrigatorio com message_id")
        if self.message_sequence is not None and not self.message_id:
            raise ValueError("message_sequence exige message_id")
        return self


class TestSendResponse(BaseModel):
    __test__ = False
    conversation_id: str
    trace_id: str
    message_id: str | None = None
    status: Literal["processing", "completed"] = "completed"
    stage: ConversationStage | None = None
    reply: str
    actions: list[dict[str, Any]] = Field(default_factory=list)
    items: list[dict[str, Any]] = Field(default_factory=list)
    items_text: str = ""
    handoff: HandoffInfo = Field(default_factory=HandoffInfo)
    confidence: float = 0.0
