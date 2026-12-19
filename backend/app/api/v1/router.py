from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.core.config import Settings, settings
from app.modules.chatbot.routers import router as chatbot_router
from app.modules.chatbot.routers.costs import router as cost_router
from app.modules.chatbot.routers.flow_tests import router as flow_test_router
from app.modules.chatbot.routers.workspace import conversation_router
from app.modules.documents.links import router as doc_links_router
from app.modules.documents.router import router as documents_router
from app.modules.learning_ai.router import router as learning_router
from app.modules.learning_ai.feedback_router import router as feedback_router


def build_api_router(config: Settings) -> APIRouter:
    router = APIRouter()
    router.include_router(health_router)
    router.include_router(chatbot_router)
    if config.crm_costs_api_enabled:
        router.include_router(cost_router)
    # Chưa có xác thực: chỉ public khi được bật rõ ràng.
    if config.learning_api_enabled:
        router.include_router(learning_router)
    if config.crm_review_enabled:
        router.include_router(feedback_router)
    if config.workspace_conversation_api_enabled:
        router.include_router(conversation_router)
    if config.workspace_documents_api_enabled:
        router.include_router(documents_router)
    # Mở tài liệu nguồn từ số trích dẫn của widget; cần bảng crm_documents đã đồng bộ.
    if config.chat_doc_links_enabled:
        router.include_router(doc_links_router)
    # D-016 Quản lý luồng: lượt thử chạy ChatbotService thật, tốn token và gọi CRM → chỉ môi trường kiểm thử.
    if config.flow_test_enabled:
        router.include_router(flow_test_router)
    return router


api_router = build_api_router(settings)
