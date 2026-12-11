

from functools import lru_cache

import tiktoken

# Model OpenAI đời mới mà bản tiktoken đang cài chưa biết (vd gpt-6-luna): dùng o200k_base như họ gpt-4o/4.1,
# không rơi về cl100k_base (đếm tiếng Việt nhiều hơn ~50%, làm Prune báo vượt budget giả).
_O200K_PREFIXES = ("gpt-4o", "gpt-4.1", "gpt-5", "gpt-6", "o1", "o3", "o4")


@lru_cache(maxsize=16)
def _get_encoding(model: str):
    """Cache tokenizer để tránh khởi tạo lại nhiều lần."""
    try:
        return tiktoken.encoding_for_model(model)
    except KeyError:
        if model.strip().lower().startswith(_O200K_PREFIXES):
            return tiktoken.get_encoding("o200k_base")
        # Fallback chỉ là ước lượng theo encoding này,
        # không đảm bảo chính xác với model không được hỗ trợ.
        return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, model: str) -> int:
    """
    Đếm token của một chuỗi văn bản theo tokenizer tương ứng.

    Lưu ý: Kết quả không bao gồm overhead của message,
    role, tool schema hoặc metadata trong request.
    """
    if not text:
        return 0

    encoding = _get_encoding(model)
    return len(encoding.encode(text))
