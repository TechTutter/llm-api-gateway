import asyncio
import time

import pytest

from gateway.chat.models import ChatRequest, FinishReason, Message, Role
from gateway.provider.base import Provider
from gateway.provider.mock import MockProvider


def make_request(max_tokens: int = 100) -> ChatRequest:
    return ChatRequest(
        model="mock",
        max_tokens=max_tokens,
        messages=[Message(role=Role.USER, content="two words")],
    )


def test_mock_provider_satisfies_the_protocol() -> None:
    # Nothing runs here: the assignment is the assertion, checked by mypy.
    provider: Provider = MockProvider("text")
    assert provider is not None


async def test_streams_the_text_in_order() -> None:
    provider = MockProvider("abcdefg", chunk_size=3)

    chunks = [chunk async for chunk in provider.stream(make_request())]

    assert "".join(chunk.text for chunk in chunks) == "abcdefg"
    assert [chunk.text for chunk in chunks] == ["abc", "def", "g"]


async def test_only_the_last_chunk_carries_finish_reason_and_usage() -> None:
    provider = MockProvider("abcdefg", chunk_size=3)

    chunks = [chunk async for chunk in provider.stream(make_request())]

    assert all(c.finish_reason is None and c.usage is None for c in chunks[:-1])
    assert chunks[-1].finish_reason is FinishReason.STOP
    assert chunks[-1].usage is not None
    assert chunks[-1].usage.output_tokens == len(chunks)
    assert chunks[-1].usage.input_tokens == 2


async def test_truncates_at_max_tokens_and_reports_length() -> None:
    provider = MockProvider("abcdefghij", chunk_size=1)

    chunks = [chunk async for chunk in provider.stream(make_request(max_tokens=3))]

    assert [c.text for c in chunks] == ["a", "b", "c"]
    assert chunks[-1].finish_reason is FinishReason.LENGTH


async def test_does_not_block_the_event_loop_while_delaying() -> None:
    # If the mock used time.sleep, the concurrent task below could not run and
    # the elapsed time would be the sum of the delays instead of the max.
    provider = MockProvider("ab", chunk_size=1, first_chunk_delay=0.05)
    ticks = 0

    async def tick() -> None:
        nonlocal ticks
        for _ in range(5):
            await asyncio.sleep(0.01)
            ticks += 1

    async def first_chunk() -> None:
        await anext(provider.stream(make_request()))

    started = time.perf_counter()
    async with asyncio.TaskGroup() as group:
        group.create_task(tick())
        group.create_task(first_chunk())
    elapsed = time.perf_counter() - started

    assert ticks == 5
    assert elapsed < 0.15


async def test_cancelling_mid_stream_stops_the_provider() -> None:
    provider = MockProvider("abcdefghij", chunk_size=1, chunk_latency=0.05)
    stream = provider.stream(make_request())

    first = await anext(stream)
    assert first.text == "a"

    # Closing the generator raises GeneratorExit inside it at the await point;
    # a leaked task or an unclosed upstream would show up here.
    await stream.aclose()

    with pytest.raises(StopAsyncIteration):
        await anext(stream)
