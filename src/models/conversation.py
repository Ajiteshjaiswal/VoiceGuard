
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class Message(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    role: Literal["customer", "agent"]
    text: str = Field(min_length=1, max_length=5000)


class Conversation(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    call_id: str = Field(min_length=1, max_length=100)
    messages: list[Message] = Field(
        min_length=1,
        max_length=500
    )


class ConversationResponse(BaseModel):
    call_id: str
    total_messages: int
    customer_messages: int
    agent_messages: int
    status: str
