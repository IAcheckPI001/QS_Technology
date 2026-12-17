"""_scope chặn lượt có tra cứu lỗi (kiểm CRM DEV 2026-12-18: câu "chưa tra cứu được" bị xuất bản)."""
from types import SimpleNamespace

import pytest

from app.modules.learning_ai.review.feedback import ReviewError, _scope


def _turn(status: str, chunks: list | None = None):
    snapshot = {"retrieval_status": status, "retrieval_domains": ["product_catalog"],
                "product_models": [], "public_docs_only": True, "chunks": chunks or []}
    return SimpleNamespace(status="completed", channel="crm", origin="live", model="m",
                           answer="Hiện tôi chưa tra cứu được tài liệu.", normalized_query=None,
                           query_origin="hiện tại công ty có bao nhiêu bộ điều khiển",
                           retrieval_snapshot=snapshot)


@pytest.mark.parametrize("status", ["error", "partial_error", "incomplete"])
def test_failed_retrieval_is_not_reviewable(status):
    with pytest.raises(ReviewError, match="turn_not_reviewable"):
        _scope(_turn(status))


@pytest.mark.parametrize("status", ["ok", "no_hits"])
def test_completed_retrieval_stays_reviewable(status):
    key, scope = _scope(_turn(status))
    assert key and scope["domain"] == "product_catalog" and scope["models"] == []
