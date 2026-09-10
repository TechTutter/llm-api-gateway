import asyncio
from collections.abc import AsyncIterator

from gateway.chat.models import ChatRequest, Chunk, FinishReason, Usage

DEFAULT_CHUNK_SIZE = 5


class MockProvider:
    """Provider that replays a fixed text, with controllable timing.

    Delays default to zero so tests stay fast; set them to measure TTFT or to
    keep a stream open long enough to cancel it.
    """

    def __init__(
        self,
        text: str,
        *,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        first_chunk_delay: float = 0.0,
        chunk_latency: float = 0.0,
    ) -> None:
        self.text = text
        self.chunk_size = chunk_size
        self.first_chunk_delay = first_chunk_delay
        self.chunk_latency = chunk_latency

    async def stream(self, request: ChatRequest) -> AsyncIterator[Chunk]:
        pieces = [
            self.text[i : i + self.chunk_size]
            for i in range(0, len(self.text), self.chunk_size)
        ]

        # One chunk counts as one token as an approximation.
        truncated = len(pieces) > request.max_tokens
        if truncated:
            pieces = pieces[: request.max_tokens]

        await asyncio.sleep(self.first_chunk_delay)

        for index, piece in enumerate(pieces):
            if index:
                await asyncio.sleep(self.chunk_latency)

            is_last = index == len(pieces) - 1
            if not is_last:
                yield Chunk(text=piece)
                continue

            yield Chunk(
                text=piece,
                finish_reason=(FinishReason.LENGTH if truncated else FinishReason.STOP),
                usage=Usage(
                    input_tokens=sum(len(m.content.split()) for m in request.messages),
                    output_tokens=len(pieces),
                ),
            )
