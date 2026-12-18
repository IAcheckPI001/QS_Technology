"""Offline CRM lab. Only prints paired synthetic inputs. Never calls a model or DB."""
import json
import os
from unittest.mock import patch

if __name__ == "__main__":
    os.environ.update(APP_ENV_FILE="", DATABASE_URL="postgresql+asyncpg://disabled@127.0.0.1:1/disabled")

from pytest import MonkeyPatch
from app.core.config import settings
from app.modules.chatbot.extraction.registry import REGISTRY, extend_technical_coverage
from app.modules.chatbot.stages.answer_composer import AnswerComposer
from tests.chatbot.service_fixtures import catalog, evidence

CASES = [
    ("count", "F54 có bao nhiêu trục?", "F54 có 4 trục.", True),
    ("condition", "F54 có hỗ trợ cảm ứng khi đeo găng tay không?", "F54 có màn hình cảm ứng.", False),
    ("incomplete", "F54 kích thước tổng thể là bao nhiêu?", "F54 có chiều rộng 210 mm. Chiều cao tùy phiên bản.", False),
    ("missing", "F54 có dùng được RTCP không?", None, False),
    ("direction", "Cách chép tệp từ USB vào bộ nhớ máy F54?", "F54 cho phép sao lưu tệp từ bộ nhớ máy ra USB.", False),
    ("qualified", "F54 có cảm ứng đa điểm không?", "F54 hỗ trợ cảm ứng đa điểm chỉ với tùy chọn M.", False),
    ("catalog", "Bên mình có những dòng bộ điều khiển nào?", None, False),
    ("catalog_size", "Có bao nhiêu dòng bộ điều khiển?", None, False),
]


def pairs():
    with MonkeyPatch.context() as m:
        for flag in ("semantic_key", "paraphrase", "preserve_query", "conditions"):
            m.setattr(settings, f"crm_review_{flag}_enabled", True)
        m.setitem(REGISTRY["coverage"], "technical_docs", dict(REGISTRY["coverage"]["technical_docs"]))
        extend_technical_coverage(["F54", "F86"])
        for name, question, content, verified in CASES:
            state = (catalog(m, question) if name.startswith("catalog")
                     else evidence(m, question, content, verified))
            composer = AnswerComposer(None)
            arms = []
            for enabled in (False, True):
                with patch.object(settings, "crm_lab_style", enabled):
                    arms.append(composer.build_messages(state))
            a, b = arms
            assert a[0] != b[0] and a[1:] == b[1:]
            if name.startswith("catalog"):
                assert "<catalog>" in a[-1]["content"]
            if content:
                assert content in a[-1]["content"]
            yield dict(case=name, question=question, A=a[0]["content"], B=b[0]["content"], user=a[-1]["content"])


if __name__ == "__main__":
    for pair in pairs():
        print(json.dumps(pair, ensure_ascii=False))
