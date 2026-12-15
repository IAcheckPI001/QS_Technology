"""Dấu hiệu điều kiện của một câu: mã, con số, từ phủ định hoặc chiều.

Retriever dùng để không ghép hai câu hỏi gần vector nhưng khác điều kiện. Vòng duyệt (D-020) dùng
cùng danh sách từ khi so câu trả lời, để lúc lưu và lúc tìm hiểu "cùng điều kiện" như nhau.
"""
import re

from app.modules.chatbot.retrieval.codes import extract_codes
from app.util.normalize import make_casefold_view

CONDITION_TERMS = re.compile(
    r"\b(?:không|chưa|cấm|bật|tắt|tăng|giảm|trước|sau|trên|dưới|no|not|without|on|off)\b")
_NUMBERS = re.compile(r"[+\-−]?\d+(?:[.,]\d+)?(?:\s*(?:khz|hz|ma|mv|v|a|mm|mm/s|%))?")


def condition_terms(text: str) -> list[str]:
    return CONDITION_TERMS.findall(make_casefold_view(text))


def question_conditions(question: str) -> tuple:
    """Lọc thận trọng khi hai câu gần vector nhưng khác mã, giá trị, phủ định hoặc hướng."""
    text = make_casefold_view(question)
    return (tuple(extract_codes(question)), tuple(_NUMBERS.findall(text)),
            tuple(CONDITION_TERMS.findall(text)))
