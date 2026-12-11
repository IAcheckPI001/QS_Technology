"""`CrmReportClient` dùng chung một `httpx.AsyncClient`: token theo từng request, không giữ cookie."""

import asyncio

import httpx

from app.modules.chatbot.providers.crm_api import CrmReportClient

BASE_URL = "https://crm.test"


def test_shared_client_sends_each_token_and_never_replays_cookies():
    seen: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.headers["authorization"], request.headers.get("cookie")))
        return httpx.Response(
            200, json={"rows": [{"n": 1}]},
            headers={"set-cookie": "crm_session=secret-of-first-user; Path=/"},
        )

    client = CrmReportClient(BASE_URL, timeout_s=5, transport=httpx.MockTransport(handler))

    async def scenario() -> None:
        await client.query({"dataset": "customers"}, "token-a")
        first = client._client()
        await client.query({"dataset": "customers"}, "token-b")
        assert client._client() is first           # không tạo client mới cho mỗi lần gọi
        await client.aclose()

    asyncio.run(scenario())

    assert seen == [("Bearer token-a", None), ("Bearer token-b", None)]
