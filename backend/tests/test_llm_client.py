import logging
from types import SimpleNamespace
from unittest.mock import patch
import httpx
from langchain_core.messages import AIMessage
import openai
from pydantic import BaseModel
import pytest

from app.core.config import Settings
from app.services.llm import _UNSUPPORTED_REASONING_MODELS, LlmClient, LlmError


class _DummySchema(BaseModel):
    city: str


def _settings(**overrides) -> Settings:
    defaults = {
        "openai_api_key": "sk-test-secret",
        "openai_model": "gpt-6-luna",
        "openai_reasoning_effort": "low",
        "ai_max_llm_calls_per_plan": 2,
    }
    defaults.update(overrides)
    return Settings(**defaults)


class _FakeRunnable:
    def __init__(self, behavior):
        self._behavior = behavior

    async def ainvoke(self, messages):
        if callable(self._behavior):
            return self._behavior(messages)
        if isinstance(self._behavior, Exception):
            raise self._behavior
        return self._behavior


def _fake_chat_factory(behaviors: list):
    idx = 0
    init_kwargs: list[dict] = []

    class _FakeChatOpenAI:
        def __init__(self, **kwargs):
            init_kwargs.append(kwargs)

        def with_structured_output(self, schema, **kwargs):
            nonlocal idx
            behavior = behaviors[min(idx, len(behaviors) - 1)]
            idx += 1
            return _FakeRunnable(behavior)

    return _FakeChatOpenAI, init_kwargs


async def test_llm_client_call_limit_and_token_logging(caplog):
    raw = AIMessage(
        content='{"city": "Goa"}',
        usage_metadata={"input_tokens": 120, "output_tokens": 35, "total_tokens": 155},
    )
    fake_cls, _ = _fake_chat_factory(
        [
            {"raw": raw, "parsed": _DummySchema(city="Goa"), "parsing_error": None},
            {"raw": raw, "parsed": _DummySchema(city="Jaipur"), "parsing_error": None},
        ]
    )

    client = LlmClient(_settings(ai_max_llm_calls_per_plan=2))
    caplog.set_level(logging.INFO, logger="app.services.llm")

    with patch("app.services.llm.ChatOpenAI", fake_cls):
        out1 = await client.structured("SYSTEM_SECRET", "SUPER_PRIVATE_USER_PROMPT", _DummySchema, purpose="understand")
        out2 = await client.structured("SYSTEM_SECRET", "ANOTHER_PRIVATE_PROMPT", _DummySchema, purpose="build_days")
        with pytest.raises(LlmError) as exc_info:
            await client.structured("SYSTEM", "USER", _DummySchema, purpose="repair")

    assert out1.city == "Goa"
    assert out2.city == "Jaipur"
    assert exc_info.value.code == "too_many_calls"
    assert client.total_input_tokens == 240
    assert client.total_output_tokens == 70
    assert "SUPER_PRIVATE_USER_PROMPT" not in caplog.text
    assert "ANOTHER_PRIVATE_PROMPT" not in caplog.text
    assert "input_tokens=120 output_tokens=35" in caplog.text


async def test_llm_client_maps_openai_errors():
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    resp_401 = httpx.Response(401, request=req)
    resp_429 = httpx.Response(429, request=req)

    cases = [
        (openai.AuthenticationError("bad key", response=resp_401, body=None), "auth"),
        (openai.RateLimitError("rate limited", response=resp_429, body=None), "rate_limited"),
        (openai.APITimeoutError(request=req), "timeout"),
        ({"raw": AIMessage(content="bad"), "parsed": None, "parsing_error": ValueError("bad json")}, "bad_output"),
    ]
    for err, expected_code in cases:
        fake_cls, _ = _fake_chat_factory([err])
        client = LlmClient(_settings())
        with patch("app.services.llm.ChatOpenAI", fake_cls):
            with pytest.raises(LlmError) as exc_info:
                await client.structured("SYS", "USR", _DummySchema, purpose="test")
        assert exc_info.value.code == expected_code


async def test_llm_client_disables_reasoning_effort_if_unsupported():
    _UNSUPPORTED_REASONING_MODELS.discard("non-reasoning-test-model")
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    bad_req = openai.BadRequestError(
        "Unsupported parameter: reasoning_effort",
        response=httpx.Response(400, request=req),
        body=None,
    )
    raw = AIMessage(content='{"city": "Mysuru"}', usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15})
    fake_cls, init_kwargs = _fake_chat_factory(
        [
            bad_req,
            {"raw": raw, "parsed": _DummySchema(city="Mysuru"), "parsing_error": None},
        ]
    )

    client = LlmClient(_settings(openai_model="non-reasoning-test-model"))
    with patch("app.services.llm.ChatOpenAI", fake_cls):
        out = await client.structured("SYS", "USR", _DummySchema, purpose="test")

    assert out.city == "Mysuru"
    assert init_kwargs[0]["reasoning_effort"] == "low"
    assert "reasoning_effort" not in init_kwargs[1]
    _UNSUPPORTED_REASONING_MODELS.discard("non-reasoning-test-model")
