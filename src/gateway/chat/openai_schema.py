"""The wire format. OpenAI's shape lives here and nowhere else."""

from pydantic import BaseModel, Field

from gateway.chat.models import FinishReason, Role


class Message(BaseModel):
    role: Role
    content: str


class Choice(BaseModel):
    index: int = 0
    message: Message
    finish_reason: FinishReason | None


class Usage(BaseModel):
    """Same counts as the domain Usage, under the names clients expect."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatCompletion(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[Choice] = Field(min_length=1)
    usage: Usage | None = None


class Delta(BaseModel):
    """A streamed fragment. Role rides the first event, content the rest."""

    role: Role | None = None
    content: str | None = None


class ChunkChoice(BaseModel):
    index: int = 0
    delta: Delta
    finish_reason: FinishReason | None = None


class ChatCompletionChunk(BaseModel):
    """One SSE event. `id` and `created` are shared by every event in a stream."""

    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: list[ChunkChoice] = Field(min_length=1)


class ErrorBody(BaseModel):
    message: str
    type: str
    code: str | None = None


class ErrorResponse(BaseModel):
    """OpenAI puts failures in an `error` envelope; SDKs read it to raise."""

    error: ErrorBody
