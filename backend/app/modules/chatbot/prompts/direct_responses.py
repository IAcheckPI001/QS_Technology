"""Fixed replies for turns that do not need the answer LLM."""

from typing import Final

from app.modules.chatbot.stages.security.policies.responses import (
    SUPPORTED_LOCALES,
    normalize_locale,
)

DIRECT_RESPONSES: Final = {
    "capabilities": {
        "vi": "Em là trợ lý AI của QS Technology. Em có thể giúp anh/chị so sánh bộ điều khiển CNC, "
              "tra thông số, tìm hướng dẫn cài đặt và kiểm tra mã lỗi. Anh/chị đang cần chọn máy "
              "hay cần hỗ trợ với thiết bị đang dùng ạ?",
        "en": "I can compare CNC controllers, look up specifications and help with setup or error codes.",
    },
    "identity": {
        "vi": "Em là trợ lý AI của QS Technology, chuyên hỗ trợ về bộ điều khiển CNC.",
        "en": "I’m QS Technology’s AI assistant for CNC controllers.",
    },
    "greeting": {
        "vi": "Chào anh/chị! Em có thể hỗ trợ gì cho anh/chị hôm nay ạ?",
        "en": "Hello! How can I help today?",
    },
    "thanks": {"vi": "Rất vui được hỗ trợ anh/chị ạ.", "en": "You're welcome."},
    "feedback": {
        "vi": "Cảm ơn anh/chị đã góp ý. Anh/chị cho em biết phần nào chưa đúng để em kiểm tra lại nhé?",
        "en": "Thanks for pointing that out. Which part should I check again?",
    },
    "chitchat": {
        "vi": "Dạ em chào anh/chị! Em là trợ lý hỗ trợ kỹ thuật CNC của QS Technology. Anh/chị cần hỗ trợ về bộ điều khiển, lắp đặt, vận hành hay xử lý lỗi ạ?",
        "en": "Hello! I'm the QS Technology CNC support assistant. How can I help with your controller, installation, operation or troubleshooting?",
    },
    "out_of_scope": {
        "vi": "Dạ nội dung này nằm ngoài phạm vi hỗ trợ của em. Em có thể hỗ trợ anh/chị về bộ điều khiển CNC, lắp đặt, vận hành, cấu hình và xử lý lỗi ạ.",
        "en": "That is outside what I can help with. I can support you with CNC controllers, installation, operation, configuration and troubleshooting.",
    },
    "handoff.pricing": {
        "vi": "Dạ về giá và báo giá, em sẽ chuyển anh/chị tới nhân viên kinh doanh để được tư vấn chính xác ạ.",
        "en": "For pricing and quotations, I will connect you with our sales team.",
    },
    "handoff.warranty": {
        "vi": "Dạ về chế độ bảo hành, em sẽ chuyển anh/chị tới nhân viên phụ trách để được hỗ trợ ạ.",
        "en": "For warranty questions, I will connect you with our support staff.",
    },
    "handoff.policy": {
        "vi": "Dạ về chính sách, em sẽ chuyển anh/chị tới nhân viên phụ trách để được giải đáp chính xác ạ.",
        "en": "For policy questions, I will connect you with our staff.",
    },
    "handoff.purchase": {
        "vi": "Dạ về việc mua hàng, em sẽ chuyển anh/chị tới nhân viên kinh doanh để hỗ trợ ạ.",
        "en": "For purchasing, I will connect you with our sales team.",
    },
    "handoff.shipping": {
        "vi": "Dạ về giao hàng, em sẽ chuyển anh/chị tới nhân viên phụ trách để hỗ trợ ạ.",
        "en": "For shipping, I will connect you with our staff.",
    },
    "handoff.human_request": {
        "vi": "Dạ em sẽ chuyển anh/chị tới nhân viên hỗ trợ ngay ạ.",
        "en": "I will connect you with a staff member.",
    },
    "agent.awaiting": {
        "vi": "Dạ yêu cầu của anh/chị đã được chuyển tới nhân viên, anh/chị vui lòng chờ trong giây lát ạ.",
        "en": "Your request has been forwarded to our staff. Please wait a moment.",
    },
    "agent.active": {
        "vi": "Dạ anh/chị đang trao đổi với nhân viên hỗ trợ ạ.",
        "en": "You are chatting with our support staff.",
    },
}


def has_direct_response(language: str) -> bool:
    """Whether fixed replies exist for this language; others go through AnswerComposer."""
    return language.split("-", 1)[0].lower() in SUPPORTED_LOCALES


def get_direct_response(code: str, language: str) -> str:
    """Fixed reply in the already resolved reply language (falls back to English)."""
    messages = DIRECT_RESPONSES.get(code)
    if messages is None:
        raise KeyError(f"Unknown direct response code: {code}")
    return messages[normalize_locale(language)]
