"""Giao diện tối thiểu dùng chung cho các bước nhận JSON có schema."""
from typing import Any, Protocol


class JsonCompletionProvider(Protocol):
    async def chat_complete_json(self, messages: list[dict[str, str]],
                                 response_format: dict[str, Any]) -> dict[str, Any]: ...
