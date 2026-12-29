"""bench/client.py must not count a stream that was cut off or reported an error as a success."""

from __future__ import annotations

import json

import httpx
import pytest

from bench.client import build_messages, stream_chat_completion

TEXT = {"choices": [{"index": 0, "delta": {"content": "partial"}}]}
FINISH = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
USAGE = {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2}}


async def _run(*events, engine_label: str = "via-gateway"):
    body = "".join(
        f"data: {event if isinstance(event, str) else json.dumps(event)}\n\n" for event in events
    )
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=body.encode()))
    async with httpx.AsyncClient(transport=transport) as client:
        return await stream_chat_completion(
            client,
            "http://backend.test/v1",
            "model",
            build_messages("system", "hi"),
            engine_label=engine_label,
        )


async def test_stream_ending_without_any_completion_signal_is_a_failure():
    result = await _run(TEXT)

    assert result.success is False
    assert result.error == "stream ended without completion signal"


@pytest.mark.parametrize(
    "invalid",
    [
        {"usage": {"completion_tokens": False}},
        {"usage": {"completion_tokens": -1}},
        {"usage": {"completion_tokens": "2"}},
        {"choices": [{"finish_reason": True}]},
        {"choices": [{"finish_reason": "  "}]},
    ],
)
async def test_malformed_metadata_is_not_a_completion_signal(invalid):
    result = await _run(TEXT, invalid)
    assert result.success is False
    assert result.error == "stream ended without completion signal"


async def test_running_token_count_does_not_confirm_a_partial_response():
    result = await _run({**TEXT, "usage": {"completion_tokens": 1}})
    assert result.success is False
    assert result.error == "stream ended without completion signal"


@pytest.mark.parametrize("signal", [FINISH, USAGE, "[DONE]"], ids=["finish", "usage", "done"])
async def test_any_single_completion_signal_is_enough(signal):
    result = await _run(TEXT, signal)

    assert result.success is True
    assert result.response_text == "partial"
    assert result.saw_done is (signal == "[DONE]")


async def test_error_event_after_partial_text_is_a_failure():
    result = await _run(TEXT, {"error": {"message": "slot lost"}}, "[DONE]")

    assert result.success is False
    assert result.error.startswith("stream error event:")
    assert "slot lost" in result.error


async def test_lmstudio_direct_stream_without_signals_stays_successful_but_is_flagged():
    """LM Studio drops finish_reason and usage under high concurrency; whether it still sends
    [DONE] then is unmeasured, so the row is kept and saw_done records what was seen."""
    result = await _run(TEXT, TEXT, engine_label="lmstudio")

    assert result.success is True
    assert result.completion_tokens == 2
    assert result.completion_tokens_source == "chunk_count"
    assert result.saw_done is False
