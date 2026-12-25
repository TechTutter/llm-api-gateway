from collections.abc import AsyncIterator
from time import time
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from gateway.chat import sse
from gateway.chat.models import ChatRequest, FinishReason, Role, Usage
from gateway.chat.openai_schema import (
    ChatCompletion,
    ChatCompletionChunk,
    Choice,
    ChunkChoice,
    Delta,
    Message,
)
from gateway.chat.openai_schema import Usage as OpenaiUsage
from gateway.dependencies import get_registry
from gateway.provider.base import Provider
from gateway.provider.registry import Registry

router = APIRouter(prefix="/v1/chat")

# -- Routes ------


# response_model=None: the return type is a union with a raw Response, which
# FastAPI cannot turn into a schema. `responses` keeps /docs accurate anyway.
@router.post(
    "/completions",
    response_model=None,
    responses={200: {"model": ChatCompletion}},
)
async def completions(
    body: ChatRequest, registry: Annotated[Registry, Depends(get_registry)]
) -> ChatCompletion | StreamingResponse:
    provider = registry.resolve(body.model)

    if body.stream:
        return StreamingResponse(
            stream_completions(body, provider),
            media_type=sse.MEDIA_TYPE,
            headers=sse.HEADERS,
        )

    return await collect_completion(body, provider)


# -- Helpers ------


def completion_id() -> str:
    return f"chatcmpl-{uuid4()}"


async def collect_completion(body: ChatRequest, provider: Provider) -> ChatCompletion:
    """Consume the whole stream, then answer once."""
    text_parts: list[str] = []
    finish_reason: FinishReason | None = None
    usage: Usage | None = None

    async for chunk in provider.stream(body):
        text_parts.append(chunk.text)
        finish_reason = chunk.finish_reason
        usage = chunk.usage

    message = Message(role=Role.ASSISTANT, content="".join(text_parts))
    choice = Choice(message=message, finish_reason=finish_reason)

    return ChatCompletion(
        id=completion_id(),
        created=int(time()),
        model=body.model,
        choices=[choice],
        usage=get_openai_usage(usage),
    )


def get_openai_usage(usage: Usage | None) -> OpenaiUsage | None:
    if usage is None:
        return None

    return OpenaiUsage(
        prompt_tokens=usage.input_tokens,
        completion_tokens=usage.output_tokens,
        total_tokens=usage.input_tokens + usage.output_tokens,
    )


async def stream_completions(
    body: ChatRequest, provider: Provider
) -> AsyncIterator[str]:
    """
    Emit one SSE event per chunk, as each chunk arrives.
    Every event carry only the new fragment (delta).
    """

    # Shared by every event: they are one response, not many.
    stream_id = completion_id()
    created = int(time())

    def frame(delta: Delta, finish_reason: FinishReason | None = None) -> str:
        return sse.event(
            ChatCompletionChunk(
                id=stream_id,
                created=created,
                model=body.model,
                choices=[ChunkChoice(delta=delta, finish_reason=finish_reason)],
            )
        )

    # Clients expect the role once, up front, before any content.
    yield frame(Delta(role=Role.ASSISTANT, content=""))

    finish_reason: FinishReason | None = None
    async for chunk in provider.stream(body):
        finish_reason = chunk.finish_reason
        if chunk.text:
            yield frame(Delta(content=chunk.text))

    # The closing event carries no content, only why the stream ended.
    yield frame(Delta(), finish_reason=finish_reason)
    yield sse.DONE
