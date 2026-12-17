"""Widget localhost. Mặc định dùng Docker. --supabase dùng AI thật và schema thử riêng."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import subprocess
import zlib

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--drafts", action="store_true", help="PostgreSQL tạm, soạn nháp bằng Qwen cục bộ")
    mode.add_argument("--drafts-openai", action="store_true",
                      help="PostgreSQL tạm, dùng OpenAI của backend cho chat, embedding và nháp (có phí)")
    parser.add_argument("--source-probe", action="store_true",
                        help="Đọc nguyên văn nguồn F86 để kiểm xuất bản. Nháp và embedding dùng OpenAI")
    parser.add_argument("--ollama-port", type=int, default=11434)
    mode.add_argument("--model", action="store_true", help="Dùng OpenAI cho dữ liệu thử, có tính phí")
    mode.add_argument("--supabase", action="store_true", help="AI thật, kho thử riêng trên Supabase, có tính phí")
    args = parser.parse_args()
    if args.source_probe and not args.drafts_openai:
        parser.error("--source-probe requires --drafts-openai")
    if not args.supabase:
        os.environ.update(DATABASE_URL="postgresql+asyncpg://disabled@127.0.0.1:1/disabled")
        if not args.drafts_openai:
            os.environ["APP_ENV_FILE"] = ""
    os.environ.update(CRM_REVIEW_ENABLED="true", CRM_CHAT_FLOW="pipeline", DATABASE_ECHO="false",
                      CRM_REVIEW_DRAFTS_ENABLED=str(args.drafts or args.drafts_openai))

import uvicorn

from app.core.config import settings
from app.modules.chatbot import dependencies as deps
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.services import ServiceAuthService
from app.modules.chatbot.services.crm_widget import WIDGET_INTEGRATION
from app.modules.learning_ai.privacy.pipeline import PrivacyPipeline
from app.modules.learning_ai.privacy.sensitivity_checker import CheckOutcome
from scripts.review_lab import create_lab, seed_catalog, tenant
from scripts.review_lab_db import postgres
from scripts.widget_supabase import TENANT, supabase_factory
from tests.chatbot.agent_fakes import ScriptedToolProvider, analysis_output, sub_query
from tests.chatbot.test_chat_routes import FakeServiceKeyStore


class LabRulesOnly:
    """Chỉ bỏ bước kiểm tra bằng model trong widget lab. Pipeline vẫn chạy regex và che dữ liệu."""
    model = "lab-regex-only"

    async def check(self, document) -> CheckOutcome:
        return CheckOutcome()


class SampleProvider(ScriptedToolProvider):
    """Đọc nguồn F86 thực sự có trong prompt. Không gọi nhà cung cấp AI."""
    def __init__(self):
        super().__init__(analyze=lambda q: analysis_output(sub_query(q, "lookup.product_info", ["F86"])))

    async def embed(self, texts):
        # Nguồn mẫu gần mọi câu hỏi, các câu khác nhau không tự gộp vào bản đã duyệt.
        vectors = []
        for text in texts:
            vector = [0.65] + [0.0] * 1535
            if not text.startswith("Dữ liệu mẫu để kiểm thử."):
                vector[1 + zlib.crc32(text.encode()) % 1535] = 0.76
            vectors.append(vector)
        return vectors

    async def stream_chat(self, messages):
        prompt = messages[-1]["content"]
        if "<sources>" not in prompt:
            yield "Chưa có dữ liệu mẫu."
            return
        groups = json.JSONDecoder().raw_decode(prompt.split("<sources>", 1)[1])[0]
        answer = next((item["content"] for group in groups for item in group["sources"]), None)
        yield answer or "Chưa có dữ liệu mẫu."


def widget_app(factory, provider, *, supabase=False):
    app = create_lab(factory, provider, PrivacyPipeline(LabRulesOnly()))
    keys = FakeServiceKeyStore()
    key = keys.issue(integration_id=WIDGET_INTEGRATION,
                     tenant_id=TENANT if supabase else "qs_technology")
    del app.dependency_overrides[deps.get_crm_principal]
    del app.dependency_overrides[deps.get_review_callback_principal]
    app.dependency_overrides[deps.get_service_auth_service] = lambda: ServiceAuthService(keys)
    # Vô hiệu các endpoint /lab của trang thử Workspace.
    app.dependency_overrides[tenant] = app.dependency_overrides[deps.get_website_principal]
    return app, key


async def run(use_model=False, *, supabase=False, drafts=False, ollama_port=11434, source_probe=False):
    if drafts and supabase:
        raise ValueError("Lab nháp chỉ dùng PostgreSQL tạm")
    settings.crm_review_experts = {"qs_technology": frozenset({"00000000-0000-4000-8000-000000000002"})}
    async with AsyncExitStack() as stack:
        if use_model or supabase:
            if not settings.openai_api_key or settings.embedding_dimensions != 1536:
                raise SystemExit("Cần OPENAI_API_KEY từ môi trường tiến trình và embedding 1536 chiều")
            provider = OpenAIProvider(settings.openai_api_key, settings.openai_model, settings.embedding_model,
                                      reasoning_effort=settings.openai_reasoning_effort or None,
                                      chat_api=settings.openai_api, tool_api=settings.openai_api)
            stack.push_async_callback(provider.close)
        else:
            provider = SampleProvider()
        editor = provider
        if source_probe:
            provider = SampleProvider()
            provider.embed = editor.embed
        if supabase:
            factory = await supabase_factory(stack)
            settings.crm_review_experts = {TENANT: settings.crm_review_experts["qs_technology"]}
        else:
            factory = await stack.enter_async_context(postgres())
            await seed_catalog(factory, provider)
        app, key = widget_app(factory, provider, supabase=supabase)
        if drafts and use_model:
            app.state.review_editor = editor
        elif drafts:
            from scripts.widget_draft_model import LocalEditor
            app.state.review_editor = LocalEditor(ollama_port)
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8892 if drafts else 8792, proxy_headers=False))
        task = asyncio.create_task(server.serve())
        while not server.started:
            if task.done():
                return await task
            await asyncio.sleep(.1)
        node_env = {k: v for k, v in os.environ.items() if k.upper() in {"PATH", "SYSTEMROOT", "QS_LAB_PARENTS"}}
        child = subprocess.Popen(["node", "lab.js"], cwd=Path(__file__).resolve().parents[2] / "widget-backend",
                                 env={**node_env, "QS_LAB_KEY": key, "QS_LAB_MODEL": str(int(use_model)),
                                      "QS_LAB_DRAFTS": str(int(drafts)), "QS_LAB_SOURCE_PROBE": str(int(source_probe)),
                                      "QS_LAB_SUPABASE": str(int(supabase))})
        try:
            while child.poll() is None and not task.done():
                await asyncio.sleep(.3)
        finally:
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=5)
            server.should_exit = True
            await task


if __name__ == "__main__":
    try:
        if os.name == "nt" and args.supabase:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(run(args.model or args.drafts_openai, supabase=args.supabase, drafts=args.drafts or args.drafts_openai,
                        ollama_port=args.ollama_port, source_probe=args.source_probe))
    except KeyboardInterrupt:
        pass
