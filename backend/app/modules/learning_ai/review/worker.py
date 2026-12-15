"""Một đợt gửi CRM hoặc embedding ngoài đường chat. Chạy bằng scheduler sau khi cấu hình."""
import argparse
import asyncio

import httpx

from app.core.config import settings
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.retrieval.retriever import QueryEmbedder
from app.modules.chatbot.services.crm_widget import REVIEWER_ID
from app.util.embeddings import validate_vectors

from ..repositories.reviews import ReviewRepository
from ..schemas.feedback import CrmReviewMessage


async def deliver_one(factory, client: httpx.AsyncClient, url: str) -> bool:
    async with factory.begin() as db:
        claimed = await ReviewRepository(db).claim(widget_tenants=settings.crm_review_experts)
    if claimed is None:
        return False
    message = CrmReviewMessage(user_id=REVIEWER_ID, **claimed)
    # Cùng yêu cầu gửi lại với bản hiện hành mới là một tin khác; thử lại do lỗi mạng giữ nguyên khóa.
    response = await client.post(url, json=message.model_dump(mode="json"),
                                 headers={"Idempotency-Key": f"{message.request_id}:{message.current_version}"})
    response.raise_for_status()
    async with factory.begin() as db:
        await ReviewRepository(db).delivered(message.request_id)
    return True


async def embed_batch(factory, embedder: QueryEmbedder, model: str) -> int:
    async with factory.begin() as db:
        rows = await ReviewRepository(db).claim_embeddings()
    if not rows:
        return 0
    questions = list(dict.fromkeys(row["question"] for row in rows))
    vectors = await asyncio.wait_for(embedder.embed(questions), timeout=45)
    validate_vectors(vectors, len(questions), 1536)
    async with factory.begin() as db:
        await ReviewRepository(db).save_embeddings(rows, dict(zip(questions, vectors, strict=True)), model)
    return len(questions)


async def main(job: str) -> None:
    from app.db.session import AsyncSessionFactory

    if not settings.crm_review_enabled:
        raise SystemExit("CRM_REVIEW_ENABLED đang tắt")
    if job == "deliver":
        url = httpx.URL(settings.crm_review_url)
        token = settings.crm_review_token.get_secret_value()
        if url.scheme != "https" or not url.host or url.userinfo or url.query or not token:
            raise SystemExit("Cần CRM_REVIEW_URL HTTPS và CRM_REVIEW_TOKEN")
        async with httpx.AsyncClient(timeout=10, headers={"Authorization": f"Bearer {token}"}) as client:
            for _ in range(32):
                if not await deliver_one(AsyncSessionFactory, client, str(url)):
                    break
                client.cookies.clear()
    else:
        if not settings.openai_api_key or settings.embedding_dimensions != 1536:
            raise SystemExit("Cần cấu hình embedding 1536 chiều")
        provider = OpenAIProvider(settings.openai_api_key, settings.openai_model, settings.embedding_model)
        try:
            await embed_batch(AsyncSessionFactory, provider, settings.embedding_model)
        finally:
            await provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("job", choices=("deliver", "embed"))
    asyncio.run(main(parser.parse_args().job))
