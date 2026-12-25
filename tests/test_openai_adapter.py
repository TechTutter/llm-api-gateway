from gateway.chat.models import ChatRequest, FinishReason, Message, Role
from gateway.provider.openai import (
    OpenaiProviderAdapter,
    UpstreamChunk,
    to_domain_chunk,
)

ADAPTER = OpenaiProviderAdapter(
    base_url="https://api.groq.com/openai/v1/",
    api_key="sk-test",
    model="llama-3.3-70b-versatile",
)

REQUEST = ChatRequest(
    model="llama-3.3-70b",
    max_tokens=64,
    temperature=0.3,
    messages=[Message(role=Role.USER, content="hi")],
)


# -- Outgoing ---------------------------------------------------------------


def test_the_upstream_id_replaces_the_public_name() -> None:
    # The client asks for "llama-3.3-70b"; Groq only knows the -versatile id.
    # Sending the public name through is the bug this pins down.
    assert ADAPTER.to_upstream(REQUEST).model == "llama-3.3-70b-versatile"


def test_generation_parameters_are_carried_through() -> None:
    upstream = ADAPTER.to_upstream(REQUEST)

    assert upstream.max_tokens == 64
    assert upstream.temperature == 0.3
    assert [m.content for m in upstream.messages] == ["hi"]


def test_upstream_is_always_streamed() -> None:
    # Even when the client asked for stream=false: the gateway accumulates, so
    # it can count tokens as they arrive and notice a disconnect.
    non_streaming = REQUEST.model_copy(update={"stream": False})

    assert ADAPTER.to_upstream(non_streaming).stream is True


def test_trailing_slash_in_base_url_does_not_double_up() -> None:
    assert ADAPTER.base_url == "https://api.groq.com/openai/v1"


# -- Incoming ---------------------------------------------------------------


def parse(payload: str) -> UpstreamChunk:
    return UpstreamChunk.model_validate_json(payload)


def test_a_content_event_becomes_a_chunk() -> None:
    chunk = to_domain_chunk(parse('{"choices":[{"delta":{"content":"Hi"}}]}'))

    assert chunk is not None
    assert chunk.text == "Hi"
    assert chunk.finish_reason is None


def test_the_role_only_event_is_dropped() -> None:
    # The first upstream event announces the role and carries no text. Passing
    # it on would emit an empty chunk the client has to filter itself.
    assert (
        to_domain_chunk(parse('{"choices":[{"delta":{"role":"assistant"}}]}')) is None
    )


def test_the_final_event_keeps_the_finish_reason() -> None:
    chunk = to_domain_chunk(
        parse('{"choices":[{"delta":{},"finish_reason":"length"}]}')
    )

    assert chunk is not None
    assert chunk.text == ""
    assert chunk.finish_reason is FinishReason.LENGTH


def test_usage_is_translated_into_domain_names() -> None:
    chunk = to_domain_chunk(
        parse('{"choices":[],"usage":{"prompt_tokens":7,"completion_tokens":3}}')
    )

    assert chunk is not None
    assert chunk.usage is not None
    assert chunk.usage.input_tokens == 7
    assert chunk.usage.output_tokens == 3


def test_unknown_upstream_fields_are_ignored() -> None:
    # Providers add their own fields; a new one must not take the gateway down.
    chunk = to_domain_chunk(
        parse(
            '{"id":"x","system_fingerprint":"fp","choices":[{"delta":{"content":"a"},"logprobs":null}]}'
        )
    )

    assert chunk is not None
    assert chunk.text == "a"
