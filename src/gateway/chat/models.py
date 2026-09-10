from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

# -- Params

MAX_TOKENS = 1_000_000

# -- Enums -----


class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class FinishReason(StrEnum):
    STOP = "stop"
    LENGTH = "length"
    CONTENT_FILTER = "content_filter"


# -- Models -----


class Message(BaseModel):
    role: Role
    content: str


class ChatRequest(BaseModel):
    """Input for a stream request"""

    model_config = ConfigDict(frozen=True, extra="ignore")

    model: str = Field(min_length=1)
    max_tokens: int = Field(gt=0, le=MAX_TOKENS)
    stream: bool = False
    messages: list[Message] = Field(min_length=1)
    temperature: float = Field(
        default=1.0,
        ge=0,
        le=2,
    )


class Usage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    text: str
    finish_reason: FinishReason | None = None
    usage: Usage | None = None
