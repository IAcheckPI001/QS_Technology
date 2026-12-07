"""AnthropicProvider: dịch message, tham số thinking/effort/tool_choice, usage và lỗi (client giả, không gọi mạng)."""

import asyncio
import json
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.core.config import Settings
from app.core.pricing import cost_usd, price_for
from app.modules.chatbot.providers.anthropic import NOTE_PREFIX, AnthropicProvider, convert_messages
from app.modules.chatbot.providers.base import ProviderTransientError, ToolCallingProvider

_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


class _Block:
    def __init__(self, **fields) -> None:
        self.__dict__.update(fields)

    def model_dump(self, **_kwargs):
        return dict(self.__dict__)


def _response(content, stop_reason="end_turn", **usage):
    fields = {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": None,
              "cache_creation_input_tokens": None, **usage}
    return SimpleNamespace(content=content, stop_reason=stop_reason, usage=SimpleNamespace(**fields))


class _FakeMessages:
    def __init__(self, result) -> None:
        self.calls: list[dict] = []
        self.result = result

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


class _FakeClient:
    def __init__(self, result) -> None:
        self.messages = _FakeMessages(result)

    def with_options(self, **_options):
        return self


def _provider(result=None, effort=None):
    client = _FakeClient(result if result is not None else _response([_Block(type="text", text="xin chào")]))
    return AnthropicProvider(api_key="test", model="claude-sonnet-5-5", reasoning_effort=effort,
                             tool_call_timeout_s=19, client=client), client.messages


_TOOL = {"type": "function", "function": {
    "name": "crm_query", "description": "d", "parameters": {"type": "object", "properties": {}}}}


def test_provider_satisfies_agent_contract():
    provider, _ = _provider()
    assert isinstance(provider, ToolCallingProvider)
    caps = provider.capabilities
    assert caps.tool_calling and caps.tool_choice_none and caps.reasoning
    assert caps.schema_dialect == "json_schema_full"


def test_real_crm_query_schema_is_accepted_by_claude_dialect():
    """Lỗi khởi động 2026-12-05: `RawQuery.filters[].value` là union, dialect basic từ chối."""
    from app.modules.chatbot.schemas.system.raw_query import RawQuery
    from app.modules.chatbot.tools.schema import ToolSchemaError, to_provider_schema

    schema = to_provider_schema(RawQuery, "json_schema_full")
    value = schema["properties"]["filters"]["items"]["properties"]["value"]
    assert "anyOf" in value or isinstance(value.get("type"), list)
    with pytest.raises(ToolSchemaError, match="union types"):
        to_provider_schema(RawQuery, "json_schema_basic")


def test_convert_messages_maps_system_tools_and_notes():
    system, converted = convert_messages([
        {"role": "system", "content": "prompt"},
        {"role": "user", "content": "hỏi"},
        {"role": "assistant", "content": "nghĩ", "tool_calls": [
            {"id": "t1", "type": "function", "function": {"name": "a", "arguments": '{"x": 1}'}},
            {"id": "t2", "type": "function", "function": {"name": "b", "arguments": "không phải json"}},
        ]},
        {"role": "tool", "tool_call_id": "t1", "content": "r1"},
        {"role": "tool", "tool_call_id": "t2", "content": "r2"},
        {"role": "system", "content": "bước chốt"},
    ])
    assert system == "prompt"
    assert [m["role"] for m in converted] == ["user", "assistant", "user", "user"]
    assert converted[1]["content"] == [
        {"type": "text", "text": "nghĩ"},
        {"type": "tool_use", "id": "t1", "name": "a", "input": {"x": 1}},
        {"type": "tool_use", "id": "t2", "name": "b", "input": {}},
    ]
    assert converted[2]["content"] == [   # kết quả liền nhau gộp một message
        {"type": "tool_result", "tool_use_id": "t1", "content": "r1"},
        {"type": "tool_result", "tool_use_id": "t2", "content": "r2"},
    ]
    assert converted[3]["content"] == [{"type": "text", "text": NOTE_PREFIX + "bước chốt"}]


def test_convert_messages_replays_continuation_unchanged():
    thinking = [{"type": "thinking", "thinking": "", "signature": "sig"},
                {"type": "tool_use", "id": "t1", "name": "a", "input": {}}]
    _, converted = convert_messages([
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": None, "tool_calls": [], "provider_continuation": thinking},
    ])
    assert converted[1] == {"role": "assistant", "content": thinking}


def test_request_uses_adaptive_thinking_effort_and_cache():
    provider, messages = _provider(effort="minimal")
    asyncio.run(provider.chat_complete_tools(
        [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}], [_TOOL], max_tokens=4000,
    ))
    [call] = messages.calls
    assert call["thinking"] == {"type": "adaptive"} and "budget_tokens" not in json.dumps(call)
    assert call["output_config"] == {"effort": "low"}
    assert call["cache_control"] == {"type": "ephemeral"}
    assert call["max_tokens"] == 4000 and call["system"] == "s"
    assert call["tools"] == [{"name": "crm_query", "description": "d",
                              "input_schema": {"type": "object", "properties": {}}}]
    assert call["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": False}


def test_no_effort_leaves_model_default_and_required_degrades_to_auto():
    provider, messages = _provider()
    asyncio.run(provider.chat_complete_tools([{"role": "user", "content": "q"}], [_TOOL], tool_choice="required"))
    [call] = messages.calls
    assert "output_config" not in call
    assert call["tool_choice"]["type"] == "auto"   # `any` bị model đời mới từ chối bằng 400


def test_tool_choice_none_keeps_tools_so_history_stays_valid():
    provider, messages = _provider()
    asyncio.run(provider.chat_complete_tools([{"role": "user", "content": "q"}], [_TOOL], tool_choice="none"))
    assert messages.calls[0]["tool_choice"] == {"type": "none"} and messages.calls[0]["tools"]


def test_response_with_tool_use_keeps_arguments_usage_and_continuation():
    content = [
        _Block(type="thinking", thinking="", signature="sig"),
        _Block(type="tool_use", id="t1", name="crm_query", input={"q": "tiếng Việt"}),
    ]
    provider, _ = _provider(_response(
        content, stop_reason="tool_use", input_tokens=50, cache_read_input_tokens=900, cache_creation_input_tokens=10,
    ))
    turn = asyncio.run(provider.chat_complete_tools([{"role": "user", "content": "q"}], [_TOOL]))
    assert turn.finish_reason == "tool_calls" and turn.content is None
    [call] = turn.tool_calls
    assert call.id == "t1" and json.loads(call.arguments_raw) == {"q": "tiếng Việt"}
    assert (turn.usage.input_tokens, turn.usage.cached_input_tokens, turn.usage.output_tokens) == (960, 900, 20)
    assert [block["type"] for block in turn.continuation] == ["thinking", "tool_use"]


@pytest.mark.parametrize(("stop", "finish"), [("end_turn", "stop"), ("max_tokens", "length"), ("refusal", "refusal")])
def test_text_answer_finish_reasons(stop, finish):
    provider, _ = _provider(_response([_Block(type="text", text="a"), _Block(type="text", text="b")], stop))
    turn = asyncio.run(provider.chat_complete_tools([{"role": "user", "content": "q"}], []))
    assert turn.content == "ab" and turn.finish_reason == finish and turn.continuation is None


def test_errors_map_to_runner_contract():
    def failure(error):
        provider, _ = _provider(error)
        return asyncio.run(provider.chat_complete_tools([{"role": "user", "content": "q"}], []))

    with pytest.raises(TimeoutError):
        failure(anthropic.APITimeoutError(request=_REQUEST))
    with pytest.raises(ProviderTransientError, match="connection"):
        failure(anthropic.APIConnectionError(request=_REQUEST))
    for status in (429, 529):
        with pytest.raises(ProviderTransientError) as caught:
            failure(anthropic.APIStatusError("x", response=httpx2.Response(status, request=_REQUEST), body=None))
        assert caught.value.status_code == status
    with pytest.raises(anthropic.APIStatusError):   # 400: lỗi cấu hình, không thử lại
        failure(anthropic.APIStatusError("x", response=httpx2.Response(400, request=_REQUEST), body=None))


def test_claude_prices_and_cache_accounting():
    price = price_for("claude-sonnet-5-5")
    assert price is not None
    # 1000 token vào, trong đó 900 đọc từ cache: 100 × 2 + 900 × 0,1 + 20 × 10 (USD / triệu token)
    assert cost_usd(price, input_tokens=1000, cached_input_tokens=900, output_tokens=20) == pytest.approx(0.00049)


def test_settings_require_key_and_model_for_anthropic(monkeypatch):
    monkeypatch.setenv("AGENT_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("AGENT_MODEL", "claude-sonnet-5-5")
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        Settings()
    monkeypatch.setenv("ANTHROPIC_API_KEY", " key ")
    monkeypatch.setenv("AGENT_MODEL", "")
    with pytest.raises(ValueError, match="AGENT_MODEL"):
        Settings()
    monkeypatch.setenv("AGENT_MODEL", "claude-sonnet-5-5")
    settings = Settings()
    assert settings.agent_provider == "anthropic" and settings.anthropic_api_key == "key"
    assert settings.effective_agent_model == "claude-sonnet-5-5"
