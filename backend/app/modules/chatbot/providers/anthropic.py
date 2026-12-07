"""Provider Claude (Anthropic Messages API) cho vòng lặp agent.

Chỉ làm tool calling (`ToolCallingProvider`); luồng website và stage phân tích của
`product_docs_ask` vẫn dùng OpenAI. Runner nói chuyện theo dạng message của OpenAI, nên file này
dịch hai chiều:

- `system` đầu danh sách → tham số `system`; `system` giữa chừng (ghi chú của runner: ép sửa
  argument, bước chốt…) → message `user` dạng văn bản, vì không phải model Claude nào cũng nhận
  role `system` giữa hội thoại.
- `tool_calls` ↔ block `tool_use`; message `tool` ↔ block `tool_result` (các kết quả liền nhau gộp
  vào một message `user`).
- Thinking: chỉ dùng `thinking: adaptive` + `output_config.effort`. Model Claude đời mới từ chối
  `budget_tokens`. Block thinking phải gửi lại nguyên vẹn khi model đang gọi tool giữa chừng, nên
  cả `response.content` được giữ trong `AssistantTurn.continuation`.
- `tool_choice="required"` thành `auto`: model đời mới trả 400 với `any`/`tool`. Runner luôn kèm
  một ghi chú ép gọi tool (`FORCE_TOOL_NOTE`, `REPAIR_NOTE`), nên hành vi chỉ yếu đi, không mất.

Hỗ trợ model Claude đời 4.6 trở lên. Haiku 4.5 và cũ hơn dùng `budget_tokens`, chưa hỗ trợ.
"""

import json
from typing import Any

import anthropic

from app.core.tracing import UsageEntry, current_span, record_usage
from app.modules.chatbot.providers.base import ProviderTransientError
from app.modules.chatbot.providers.openai import _timeout_phase
from app.modules.chatbot.schemas.system import (
    AssistantTurn,
    LLMCapabilities,
    ModelProvider,
    TokenUsage,
    ToolCallRequest,
    ToolChoice,
)

ANTHROPIC_CAPABILITIES = LLMCapabilities(
    tool_calling=True,
    parallel_tool_calls=True,
    tool_choice_none=True,
    schema_dialect="json_schema_full",   # tool không strict: nhận union (vd `RawQuery.filters[].value`)
    reasoning=True,   # thinking tính vào max_tokens: cần AGENT_MAX_COMPLETION_TOKENS khoảng 4000 trở lên
)

# AGENT_REASONING_EFFORT dùng chung bộ giá trị với OpenAI; Claude chỉ có low/medium/high trong phạm vi này.
_EFFORT = {"none": "low", "minimal": "low", "low": "low", "medium": "medium", "high": "high"}

_FINISH_REASONS = {"tool_use": "tool_calls", "end_turn": "stop", "max_tokens": "length"}

NOTE_PREFIX = "[Hướng dẫn của hệ thống]\n"


def _tool_definitions(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tool dạng OpenAI (`{"type": "function", "function": {...}}`) → tool của Anthropic."""
    return [
        {
            "name": tool["function"]["name"],
            "description": tool["function"].get("description", ""),
            "input_schema": tool["function"]["parameters"],
        }
        for tool in tools
    ]


def _tool_input(arguments_raw: str) -> dict[str, Any]:
    """Arguments của một call đã có trong lịch sử; JSON hỏng thì gửi {} (registry đã trả lỗi cho LLM)."""
    try:
        value = json.loads(arguments_raw) if arguments_raw else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _assistant_content(message: dict[str, Any]) -> list[dict[str, Any]]:
    if message.get("provider_continuation") is not None:
        return list(message["provider_continuation"])
    blocks: list[dict[str, Any]] = []
    if message.get("content"):
        blocks.append({"type": "text", "text": message["content"]})
    for call in message.get("tool_calls") or []:
        function = call["function"]
        blocks.append({
            "type": "tool_use", "id": call["id"], "name": function["name"],
            "input": _tool_input(function.get("arguments") or ""),
        })
    return blocks


def convert_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Message của runner → (system, messages) của Anthropic."""
    system_parts: list[str] = []
    converted: list[dict[str, Any]] = []
    leading = True
    for message in messages:
        role = message["role"]
        if role == "system":
            text = str(message["content"])
            if leading:
                system_parts.append(text)
            else:
                converted.append({"role": "user", "content": [{"type": "text", "text": NOTE_PREFIX + text}]})
            continue
        leading = False
        if role == "tool":
            block = {"type": "tool_result", "tool_use_id": message["tool_call_id"], "content": message["content"]}
            last = converted[-1] if converted else None
            if last and last["role"] == "user" and all(item["type"] == "tool_result" for item in last["content"]):
                last["content"].append(block)
            else:
                converted.append({"role": "user", "content": [block]})
        elif role == "assistant":
            blocks = _assistant_content(message)
            if blocks:
                converted.append({"role": "assistant", "content": blocks})
        else:
            converted.append({"role": role, "content": message["content"]})
    return "\n\n".join(system_parts), converted


def _usage(usage: Any) -> TokenUsage:
    """`input_tokens` của Anthropic không gồm phần đọc/ghi cache; cộng lại để trần token của lượt
    (`AGENT_TURN_INPUT_BUDGET`) và bảng giá hiểu như với OpenAI (cached là một phần của input)."""
    cache_read = getattr(usage, "cache_read_input_tokens", None) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", None) or 0
    return TokenUsage(
        input_tokens=(getattr(usage, "input_tokens", 0) or 0) + cache_read + cache_write,
        output_tokens=getattr(usage, "output_tokens", 0) or 0,
        cached_input_tokens=cache_read,
    )


def _turn(response: Any, usage: TokenUsage) -> AssistantTurn:
    text = "".join(block.text for block in response.content if block.type == "text")
    calls = [
        ToolCallRequest(
            id=block.id, name=block.name,
            arguments_raw=json.dumps(block.input, ensure_ascii=False),
        )
        for block in response.content if block.type == "tool_use"
    ]
    reason = response.stop_reason
    return AssistantTurn(
        content=text or None,
        tool_calls=calls,
        finish_reason=_FINISH_REASONS.get(reason, reason),
        usage=usage,
        # Giữ nguyên thứ tự thinking, text, tool_use để nối bước tool; chỉ truyền lại trong lượt.
        continuation=[block.model_dump(mode="json", exclude_none=True) for block in response.content] if calls else None,
    )


class AnthropicProvider:
    kind = ModelProvider.ANTHROPIC

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        reasoning_effort: str | None = None,
        tool_call_timeout_s: float | None = None,
        client: Any = None,
    ) -> None:
        """reasoning_effort: none/minimal/low/medium/high (none và minimal thành low); None = mặc định của model.

        tool_call_timeout_s: timeout mỗi request, không để SDK tự thử lại (runner thử lại). None = mặc định SDK.
        client: chỉ dùng trong test.
        """
        self._client = client or anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model
        self._effort = _EFFORT[reasoning_effort] if reasoning_effort else None
        self._tool_call_timeout_s = tool_call_timeout_s

    @property
    def model(self) -> str:
        return self._model

    @property
    def capabilities(self) -> LLMCapabilities:
        return ANTHROPIC_CAPABILITIES

    def _request(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: ToolChoice,
        parallel_tool_calls: bool,
        max_tokens: int,
    ) -> dict[str, Any]:
        system, converted = convert_messages(messages)
        request: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": converted,
            "thinking": {"type": "adaptive"},
            # Mỗi bước gửi lại cả lịch sử: cache tự động phần đầu, bước sau đọc lại với giá rẻ.
            "cache_control": {"type": "ephemeral"},
        }
        if system:
            request["system"] = system
        if self._effort:
            request["output_config"] = {"effort": self._effort}
        if tools:
            request["tools"] = _tool_definitions(tools)
            if tool_choice == "none":
                request["tool_choice"] = {"type": "none"}
            else:
                request["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": not parallel_tool_calls}
        return request

    async def chat_complete_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        tool_choice: ToolChoice = "auto",
        parallel_tool_calls: bool = True,
        max_tokens: int = 1200,
    ) -> AssistantTurn:
        """Một bước của vòng lặp agent; arguments giữ nguyên chuỗi JSON để registry validate."""
        client = (
            self._client.with_options(timeout=self._tool_call_timeout_s, max_retries=0)
            if self._tool_call_timeout_s else self._client
        )
        request = self._request(messages, tools, tool_choice, parallel_tool_calls, max_tokens)
        # Span `llm.chat_tools` do runner mở và đang là span hiện tại.
        target = current_span()
        target.set(api="anthropic_messages")
        if self._effort:
            target.set(reasoning_effort=self._effort)
        try:
            response = await client.messages.create(**request)
        except anthropic.APITimeoutError as error:
            target.set(timeout_phase=_timeout_phase(error))
            raise TimeoutError("Anthropic request timed out") from error
        except anthropic.APIStatusError as error:
            target.set(provider_request_id=error.request_id)
            # 429, 5xx và 529 (quá tải) gọi lại có thể thành công.
            if error.status_code == 429 or error.status_code >= 500:
                raise ProviderTransientError(f"http_{error.status_code}", status_code=error.status_code) from error
            raise
        except anthropic.APIConnectionError as error:
            raise ProviderTransientError("connection") from error
        usage = _usage(response.usage)
        target.set(
            input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
            cached_input_tokens=usage.cached_input_tokens,
        )
        record_usage(UsageEntry(
            kind="llm", model=self._model, input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens, cached_input_tokens=usage.cached_input_tokens or 0,
        ))
        return _turn(response, usage)

    async def close(self) -> None:
        await self._client.close()
