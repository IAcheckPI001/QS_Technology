"""Khóa nội dung của câu trả lời đã duyệt, dùng chung cho lúc lưu phản hồi và lúc truy xuất."""
import hashlib

from app.util.json_text import to_json
from app.util.normalize import normalize_nfc


def knowledge_key(question: str, domain: str, models: list[str], internal: bool) -> str:
    normalized = " ".join(normalize_nfc(question).lower().split()).rstrip(" ?")
    payload = to_json([normalized, domain, sorted(set(models)), internal])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
