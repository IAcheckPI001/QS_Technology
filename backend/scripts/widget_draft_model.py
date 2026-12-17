"""Provider chỉ cho widget_lab --drafts, khóa loopback, không cần API trả phí."""
import json

import httpx


class LocalEditor:
    def __init__(self, port=11434, model="qwen3:4b"):
        self.url = f"http://127.0.0.1:{int(port)}/api/chat"
        self.model = model

    async def chat_complete_json(self, messages, response_format):
        async with httpx.AsyncClient(timeout=90, trust_env=False) as client:
            response = await client.post(self.url, json={
                "model": self.model, "messages": messages, "stream": False, "think": False,
                "format": response_format["json_schema"]["schema"],
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1600},
            })
            response.raise_for_status()
            data = response.json()
            if data.get("prompt_eval_count", 0) >= 7700 or data.get("done_reason") == "length":
                raise ValueError("Draft exceeded context")
            return json.loads(data["message"]["content"])
