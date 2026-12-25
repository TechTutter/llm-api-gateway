import json
import time
from collections.abc import AsyncIterator
from http import HTTPStatus
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from gateway.chat.models import ChatRequest, Chunk, FinishReason, Usage
from gateway.chat.router import stream_completions
from gateway.dependencies import get_registry
from gateway.main import app
from gateway.provider.mock import MockProvider
from gateway.provider.models import Model, ModelsConfigFile, ModelType
from gateway.provider.registry import Registry

ENDPOINT = "/v1/chat/completions"

MOCK_MODELS = ModelsConfigFile(
    models=[Model(name="mock", model="mock", type=ModelType.MOCK)]
)


def body(model: str = "mock", max_tokens: int = 100) -> dict[str, Any]:
    return {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": "two words"}],
    }


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Client with a registry injected, so no YAML and no lifespan is needed."""
    app.dependency_overrides[get_registry] = lambda: Registry(MOCK_MODELS)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def test_returns_the_openai_envelope(client: AsyncClient) -> None:
    response = await client.post(ENDPOINT, json=body())

    assert response.status_code == HTTPStatus.OK
    payload = response.json()
    assert payload["object"] == "chat.completion"
    assert payload["id"].startswith("chatcmpl-")
    assert payload["model"] == "mock"
    assert isinstance(payload["created"], int)


async def test_assembles_every_chunk_into_one_message(client: AsyncClient) -> None:
    # The provider streams in pieces; a non-streaming response must join them.
    response = await client.post(ENDPOINT, json=body())

    choices = response.json()["choices"]
    assert len(choices) == 1
    assert choices[0]["index"] == 0
    assert choices[0]["message"]["role"] == "assistant"
    assert (
        choices[0]["message"]["content"]
        == "The quick brown fox jumps over the lazy dog."
    )
    assert choices[0]["finish_reason"] == "stop"


async def test_usage_is_translated_to_the_openai_names(client: AsyncClient) -> None:
    # The domain counts input/output tokens; the wire says prompt/completion.
    response = await client.post(ENDPOINT, json=body())

    usage = response.json()["usage"]
    assert set(usage) == {"prompt_tokens", "completion_tokens", "total_tokens"}
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


async def test_truncated_stream_is_reported_as_length(client: AsyncClient) -> None:
    response = await client.post(ENDPOINT, json=body(max_tokens=1))

    choices = response.json()["choices"]
    assert choices[0]["finish_reason"] == "length"
    assert choices[0]["message"]["content"] == "The q"


async def test_unknown_model_is_404_in_the_openai_error_shape(
    client: AsyncClient,
) -> None:
    # SDKs read this envelope to raise a typed error; a bespoke shape breaks them.
    response = await client.post(ENDPOINT, json=body(model="nope"))

    assert response.status_code == HTTPStatus.NOT_FOUND
    error = response.json()["error"]
    assert "nope" in error["message"]
    assert error["type"] == "invalid_request_error"
    assert error["code"] == "model_not_found"


async def test_invalid_body_is_rejected_before_any_provider_runs(
    client: AsyncClient,
) -> None:
    response = await client.post(ENDPOINT, json={"model": "mock"})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


async def test_missing_usage_leaves_the_field_null(client: AsyncClient) -> None:
    # A provider is not required to report usage; the field is optional, and the
    # gateway must not invent numbers. M3 revisits this: then it is money.
    class SilentProvider:
        async def stream(self, request: ChatRequest) -> AsyncIterator[Chunk]:
            yield Chunk(text="hi", finish_reason=FinishReason.STOP)

    registry = Registry(MOCK_MODELS)
    registry.name_to_provider["mock"] = SilentProvider()
    app.dependency_overrides[get_registry] = lambda: registry

    response = await client.post(ENDPOINT, json=body())

    assert response.json()["usage"] is None


def test_domain_usage_and_wire_usage_stay_distinct() -> None:
    # Guards the boundary: if the domain ever adopts OpenAI's names, this fails
    # and the decision gets made deliberately rather than by drift.
    assert set(Usage.model_fields) == {"input_tokens", "output_tokens"}


# -- Streaming ------


def parse_events(text: str) -> list[str]:
    """Split an SSE body into payloads, dropping the blank-line separators."""
    return [
        line.removeprefix("data: ")
        for line in text.split("\n\n")
        if line.startswith("data: ")
    ]


async def stream_body(client: AsyncClient, **kwargs: Any) -> str:
    payload = body(**kwargs) | {"stream": True}
    response = await client.post(ENDPOINT, json=payload)
    assert response.status_code == HTTPStatus.OK
    return response.text


async def test_streaming_declares_sse_and_disables_proxy_buffering(
    client: AsyncClient,
) -> None:
    # Without x-accel-buffering a proxy may hold the whole body, silently
    # undoing the streaming and making TTFT equal total latency.
    response = await client.post(ENDPOINT, json=body() | {"stream": True})

    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers["cache-control"] == "no-cache"


async def test_stream_ends_with_the_done_sentinel(client: AsyncClient) -> None:
    events = parse_events(await stream_body(client))

    assert events[-1] == "[DONE]"
    # Everything before it is JSON; [DONE] is the one event that is not.
    assert all(event.startswith("{") for event in events[:-1])


async def test_first_event_carries_the_role_and_no_content(
    client: AsyncClient,
) -> None:
    events = parse_events(await stream_body(client))

    first = json.loads(events[0])
    assert first["object"] == "chat.completion.chunk"
    assert first["choices"][0]["delta"]["role"] == "assistant"
    assert not first["choices"][0]["delta"]["content"]
    assert first["choices"][0]["finish_reason"] is None


async def test_deltas_are_fragments_that_rebuild_the_whole_text(
    client: AsyncClient,
) -> None:
    # The point of `delta`: each event carries only what is new. If the handler
    # accumulated instead, this concatenation would repeat the prefix.
    events = parse_events(await stream_body(client))
    chunks = [json.loads(event) for event in events[:-1]]

    text = "".join(c["choices"][0]["delta"]["content"] or "" for c in chunks)
    assert text == "The quick brown fox jumps over the lazy dog."


async def test_every_event_shares_one_id(client: AsyncClient) -> None:
    # A client uses the id to know these events are one response, not many.
    events = parse_events(await stream_body(client))
    ids = {json.loads(event)["id"] for event in events[:-1]}

    assert len(ids) == 1
    assert ids.pop().startswith("chatcmpl-")


async def test_final_event_has_the_finish_reason_and_empty_delta(
    client: AsyncClient,
) -> None:
    events = parse_events(await stream_body(client, max_tokens=1))
    last = json.loads(events[-2])

    assert last["choices"][0]["finish_reason"] == "length"
    assert not last["choices"][0]["delta"]["content"]


async def test_unknown_model_is_404_even_when_streaming(client: AsyncClient) -> None:
    # Resolution happens before StreamingResponse starts writing. If it moved
    # into the generator, this would be a 200 with an empty body instead.
    response = await client.post(ENDPOINT, json=body(model="nope") | {"stream": True})

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["error"]["code"] == "model_not_found"


async def test_the_generator_yields_as_chunks_arrive() -> None:
    # The test that makes "streaming" mean something. It bypasses the HTTP
    # client on purpose: httpx's ASGITransport collects the whole body before
    # returning it, so timing has to be measured below the transport. With a
    # slow provider the first event must land long before the last; a buffered
    # implementation passes every other test in this file and fails this one.
    provider = MockProvider("abcde", chunk_size=1, chunk_latency=0.05)
    request = ChatRequest.model_validate(body() | {"stream": True})

    started = time.perf_counter()
    arrivals = [
        time.perf_counter() - started
        async for _ in stream_completions(request, provider)
    ]

    assert len(arrivals) > 2
    assert arrivals[0] < arrivals[-1] / 2
