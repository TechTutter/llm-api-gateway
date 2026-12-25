"""Adapter for any OpenAI-compatible upstream: OpenAI, Groq, Together, vLLM.

Only the base_url changes between them, which is the whole argument for having
one adapter rather than four.
"""

from collections.abc import AsyncIterator
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from gateway.chat.models import MAX_TOKENS, ChatRequest, Chunk, FinishReason, Message
from gateway.chat.models import Usage as DomainUsage
from gateway.provider.base import UpstreamError

COMPLETIONS_PATH = "/chat/completions"
DATA_PREFIX = "data: "
DONE = "[DONE]"

# Split on purpose: a slow model is normal and must not be cut off, while a
# server that will not open a connection should fail fast.
TIMEOUT = httpx.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)


class OpenaiUpstreamRequest(BaseModel):
    """What we send upstream. Not the domain model, and not the edge schema."""

    model: str = Field(min_length=1)
    max_tokens: int = Field(gt=0, le=MAX_TOKENS)
    stream: Literal[True] = True
    messages: list[Message] = Field(min_length=1)
    temperature: float = Field(default=1.0, ge=0, le=2)


# -- What the upstream sends back -------------------------------------------


class UpstreamDelta(BaseModel):
    content: str | None = None


class UpstreamChoice(BaseModel):
    delta: UpstreamDelta = UpstreamDelta()
    finish_reason: FinishReason | None = None


class UpstreamUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class UpstreamChunk(BaseModel):
    """One SSE event from upstream. Unknown fields are ignored, not rejected:
    providers add their own, and a new one must not break the gateway."""

    choices: list[UpstreamChoice] = []
    usage: UpstreamUsage | None = None


def to_domain_chunk(upstream: UpstreamChunk) -> Chunk | None:
    """Translate one upstream event, or None when it carries nothing useful."""
    choice = upstream.choices[0] if upstream.choices else None
    text = choice.delta.content if choice else None
    finish_reason = choice.finish_reason if choice else None

    usage = (
        DomainUsage(
            input_tokens=upstream.usage.prompt_tokens,
            output_tokens=upstream.usage.completion_tokens,
        )
        if upstream.usage
        else None
    )

    if not text and finish_reason is None and usage is None:
        return None

    return Chunk(text=text or "", finish_reason=finish_reason, usage=usage)


class OpenaiProviderAdapter:
    """Satisfies the Provider Protocol without inheriting from it."""

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def to_upstream(self, request: ChatRequest) -> OpenaiUpstreamRequest:
        """`model` becomes the upstream id, never the public name the client
        asked for. Always stream: the gateway buffers, not the connection."""
        return OpenaiUpstreamRequest(
            model=self.model,
            max_tokens=request.max_tokens,
            messages=list(request.messages),
            temperature=request.temperature,
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[Chunk]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = self.to_upstream(request).model_dump()

        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}{COMPLETIONS_PATH}",
                headers=headers,
                json=payload,
            ) as response:
                # The status is known before the body is read: the only moment
                # a failure can still be reported as a failure.
                if response.status_code >= httpx.codes.BAD_REQUEST:
                    body = await response.aread()
                    raise UpstreamError(response.status_code, body.decode()[:500])

                async for line in response.aiter_lines():
                    if not line.startswith(DATA_PREFIX):
                        continue  # blank separators and comment lines

                    payload_text = line.removeprefix(DATA_PREFIX)
                    if payload_text == DONE:
                        return

                    chunk = to_domain_chunk(
                        UpstreamChunk.model_validate_json(payload_text)
                    )
                    if chunk is not None:
                        yield chunk
