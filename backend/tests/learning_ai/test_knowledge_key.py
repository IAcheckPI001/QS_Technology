from app.modules.learning_ai.schemas.derived import Chunk
from app.util.json_text import to_json
from app.util.knowledge_key import knowledge_key


def test_key_matches_stored_format_and_normalizes_question():
    # Khóa đã lưu trong verified_answers tạo bằng sha256 của JSON này; đổi công thức làm mất khớp exact.
    stored = Chunk.hash_text(to_json(["bảo trì f86 thế nào", "technical_docs", ["F54", "F86"], True]))
    assert knowledge_key("  Bảo trì  F86 thế nào ? ", "technical_docs", ["F86", "F54", "F86"], True) == stored
    assert knowledge_key("Bảo trì F86 thế nào", "technical_docs", ["F86", "F54"], False) != stored
