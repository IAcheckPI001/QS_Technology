import asyncio
import json

import httpx
import pytest
from openai import AsyncOpenAI

from app.core.tracing import Trace, activate
from app.modules.chatbot.providers import openai as provider_module
from app.modules.chatbot.tools import ToolRegistry
from tests.chatbot.agent_fakes import ToolProbe, agent_runner, crm_state, echo_tool


REASONING = {"type": "reasoning", "id": "rs_test", "summary": [], "encrypted_content": "opaque-test-item"}
TOOL_CALL = {
    "type": "function_call", "id": "fc_test", "call_id": "call_test",
    "name": "echo", "arguments": '{"text":"dữ liệu"}', "status": "completed",
}
ANSWER = {
    "type": "message", "id": "msg_test", "role": "assistant", "status": "completed",
    "content": [{"type": "output_text", "text": "Kết quả tra cứu", "annotations": []}],
}


def response(*items, incomplete=False):
    return {
        "id": "resp_test", "object": "response", "created_at": 1, "model": "gpt-6-luna",
        "status": "incomplete" if incomplete else "completed", "output": list(items),
        "incomplete_details": {"reason": "max_output_tokens"} if incomplete else None,
        "usage": {
            "input_tokens": 30, "input_tokens_details": {"cached_tokens": 10},
            "output_tokens": 12, "output_tokens_details": {"reasoning_tokens": 8}, "total_tokens": 42,
        },
    }


def run_responses(monkeypatch, replies, effort):
    requests = []
    probe = ToolProbe()
    trace = Trace("responses-test")

    def handle(request):
        assert request.url.path == "/v1/responses"
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=replies[len(requests) - 1], headers={"x-request-id": "req_test"})

    async def run():
        transport = httpx.MockTransport(handle)
        async with AsyncOpenAI(api_key="test", http_client=httpx.AsyncClient(transport=transport)) as client:
            monkeypatch.setattr(provider_module, "AsyncOpenAI", lambda **_: client)
            provider = provider_module.OpenAIProvider(
                api_key="test", model="gpt-6-luna", reasoning_effort=effort,
                tool_api="responses", tool_call_timeout_s=3.0,
            )
            runner = agent_runner(
                provider, ToolRegistry([echo_tool(probe=probe)]), max_steps=1, max_answer_tokens=4000,
            )
            with activate(trace):
                return [chunk async for chunk in runner.run(crm_state())]

    return asyncio.run(run()), requests, probe, trace


@pytest.mark.parametrize("effort", ["low", "medium"])
def test_responses_replays_reasoning_and_tool_call_in_runner(monkeypatch, effort):
    chunks, requests, probe, trace = run_responses(
        monkeypatch, [response(REASONING, TOOL_CALL), response(ANSWER)], effort,
    )

    first, final = requests
    assert chunks == ["Kết quả tra cứu"] and probe.max_running == 1
    for sent in requests:
        assert sent["store"] is False and "previous_response_id" not in sent
        assert sent["reasoning"] == {"effort": effort}
        assert sent["include"] == ["reasoning.encrypted_content"]
        assert sent["max_output_tokens"] == 4000
        assert "max_completion_tokens" not in sent and "temperature" not in sent
        [tool] = sent["tools"]
        assert tool["type"] == "function" and tool["name"] == "echo" and tool["strict"] is True
        assert "function" not in tool
    assert first["tool_choice"] == "auto" and first["parallel_tool_calls"] is True
    assert final["tool_choice"] == "none"
    replayed = [item for item in final["input"] if item.get("type")]
    assert replayed[:2] == [REASONING, TOOL_CALL]
    assert replayed[2]["type"] == "function_call_output" and replayed[2]["call_id"] == "call_test"
    assert json.loads(replayed[2]["output"])["text"] == "dữ liệu"
    spans = [span.attributes for span in trace.spans if span.name == "llm.chat_tools"]
    assert [attrs["api"] for attrs in spans] == ["responses", "responses"]
    assert [attrs["reasoning_effort"] for attrs in spans] == [effort, effort]
    assert [attrs["reasoning_tokens"] for attrs in spans] == [8, 8]
    assert [attrs["provider_request_id"] for attrs in spans] == ["req_test", "req_test"]
    assert [(call.input_tokens, call.output_tokens, call.cached_input_tokens) for call in trace.usage] == [
        (30, 12, 10), (30, 12, 10),
    ]
    assert "opaque-test-item" not in repr(trace.spans)


def test_responses_incomplete_tool_call_is_not_executed_or_replayed(monkeypatch):
    partial = {**TOOL_CALL, "status": "incomplete", "arguments": '{"text":'}
    chunks, requests, probe, _ = run_responses(
        monkeypatch, [response(REASONING, partial, incomplete=True), response(ANSWER)], "medium",
    )

    assert chunks == ["Kết quả tra cứu"] and probe.max_running == 0
    assert requests[1]["tool_choice"] == "none"
    assert not any(item.get("type") for item in requests[1]["input"])
