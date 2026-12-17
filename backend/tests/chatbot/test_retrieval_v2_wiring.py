"""D-009 bước 6: chat tra cứu trên doc_chunks_v2; coverage technical_docs nạp từ DB lúc khởi động. Không cần DB."""
from __future__ import annotations

import asyncio
import copy
import logging
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from app import main
from app.core.config import Settings
from app.modules.chatbot.extraction import validate_registry
from app.modules.chatbot.extraction.registry import REGISTRY, extend_technical_coverage
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository, MatchV2Options


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> list[dict[str, Any]]:
        return self._rows


class _Session:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows, self.calls = rows, []

    async def __aenter__(self) -> "_Session":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def execute(self, sql: Any, params: dict[str, Any] | None = None) -> _Result:
        self.calls.append((str(sql), params or {}))
        return _Result(self.rows)


@pytest.fixture
def coverage():
    """Khôi phục coverage của registry sau mỗi test (registry là biến module dùng chung)."""
    saved = copy.deepcopy(REGISTRY["coverage"])
    yield REGISTRY["coverage"]
    REGISTRY["coverage"].clear()
    REGISTRY["coverage"].update(saved)


def test_technical_docs_models_follows_approved_only() -> None:
    session = _Session([{"model": "F54"}, {"model": "F86"}])
    repo = DocChunkV2Repository(MatchV2Options(approved_only=True), session_factory=lambda: session)
    assert asyncio.run(repo.technical_docs_models()) == ["F54", "F86"]
    sql, params = session.calls[0]
    assert "from doc_chunks_v2" in sql and "domain = 'technical_docs'" in sql and "review_status" in sql
    assert params == {"approved_only": True}
    draft = DocChunkV2Repository(MatchV2Options(approved_only=False), session_factory=lambda: session)
    asyncio.run(draft.technical_docs_models())
    assert session.calls[1][1] == {"approved_only": False}


def test_extend_technical_coverage_adds_only_new_known_models(coverage) -> None:
    before_f86 = list(coverage["technical_docs"]["F86"])
    assert validate_registry._supported(["F54"], [{"domain": "technical_docs"}]) == ([], ["F54"])

    added = extend_technical_coverage(["F54", "F86", "XYZ"])

    assert added == ["F54"]                                              # model lạ bị bỏ, F86 đã có
    assert coverage["technical_docs"]["F54"] == REGISTRY["capabilities"]["control_interface"]["F54"]
    assert coverage["technical_docs"]["F86"] == before_f86               # không sửa model đã khai báo
    # Câu hướng dẫn F54 giờ được tra cứu thay vì `no_docs`.
    assert validate_registry._supported(["F54"], [{"domain": "technical_docs"}]) == (["F54"], [])
    assert extend_technical_coverage(["F54"]) == []                      # chạy lại không đổi gì


def test_build_doc_repository_uses_settings(monkeypatch) -> None:
    monkeypatch.setattr(main.settings, "retrieval_approved_only", False)
    repo = main.build_doc_repository()
    assert isinstance(repo, DocChunkV2Repository)
    assert repo.options == MatchV2Options(approved_only=False)          # các option khác: mặc định production
    monkeypatch.setattr(main.settings, "retrieval_approved_only", True)
    assert main.build_doc_repository().options.approved_only is True


def test_load_technical_coverage_extends_registry(coverage) -> None:
    session = _Session([{"model": "F54"}])
    repo = DocChunkV2Repository(MatchV2Options(approved_only=False), session_factory=lambda: session)
    assert asyncio.run(main.load_technical_coverage(repo)) == ["F54"]
    assert "F54" in coverage["technical_docs"]


def test_load_technical_coverage_db_error_keeps_static_registry(coverage, caplog) -> None:
    class _Broken:
        options = MatchV2Options()

        async def technical_docs_models(self) -> list[str]:
            raise OSError("db down")

    before = copy.deepcopy(coverage["technical_docs"])
    with caplog.at_level(logging.WARNING, logger="app.main"):
        assert asyncio.run(main.load_technical_coverage(_Broken())) == []    # type: ignore[arg-type]
    assert coverage["technical_docs"] == before
    assert "registry tĩnh" in caplog.text


def test_settings_retrieval_approved_only(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host/db")
    monkeypatch.delenv("RETRIEVAL_APPROVED_ONLY", raising=False)
    assert Settings(_env_file=None).retrieval_approved_only is True
    monkeypatch.setenv("RETRIEVAL_APPROVED_ONLY", "false")
    assert Settings(_env_file=None).retrieval_approved_only is False


@pytest.mark.parametrize("crm", [True, False])
def test_dev_widget_loads_coverage_only_at_crm_startup(crm, coverage, monkeypatch):
    from fastapi import FastAPI
    from scripts import widget_dev as widget

    config = widget.settings.model_copy(update={
        "crm_review_enabled": True, "openai_api_key": "test", "embedding_dimensions": 1536,
        "crm_chat_flow": "agent" if crm else "pipeline", "crm_widget_agent_ids": frozenset({"agent"}),
        "crm_review_experts": {"qs_technology": frozenset({"expert"})},
        "crm_api_base_url": "https://erp.qstcnc.com", "crm_query_audit_log": False,
        "chat_tokenizer_warmup": False, "chat_trace_persist": False,
    })
    monkeypatch.setenv("CRM_WIDGET_API_KEY" if crm else "QS_DEMO_KEY", "t" * 48)
    monkeypatch.setattr(widget, "CRM", crm)
    monkeypatch.setattr(widget, "TENANT", "qs_crm_dev" if crm else "qs_widget_dev")
    monkeypatch.setattr(widget, "settings", config)
    monkeypatch.setattr(widget, "rollback", False)
    monkeypatch.setattr(widget, "OpenAIProvider", Mock(return_value=AsyncMock()))
    monkeypatch.setattr(widget, "engine", AsyncMock())
    monkeypatch.setattr(widget, "lab_engine", Mock())
    monkeypatch.setattr(widget, "build_agent_runner", Mock())
    monkeypatch.setattr(widget, "index_pending", AsyncMock())
    session = _Session([{"model": name} for name in ("F86", "F54", "F10T", "6AH", "6AVE", "10iV", "XYZ")])
    factory = Mock(return_value=session)
    monkeypatch.setattr(widget, "async_sessionmaker", Mock(return_value=factory))
    expected = {"F86", "F54", "F10T", "6AH", "6AVE", "10iV"} if crm else {"F86"}

    async def run():
        app = FastAPI()
        async with widget.lifespan(app):
            assert set(coverage["technical_docs"]) == expected
            repo = app.state.chatbot_retriever._repository
            assert repo._session_factory is factory and repo.options.approved_only
            queries = [(sql, opts) for sql, opts in session.calls if "doc_chunks_v2" in sql]
            assert len(queries) == int(crm)
            if crm:
                sql, params = queries[0]
                assert "is_active" in sql and "audience = 'public'" in sql
                assert "review_status = 'approved'" in sql and params == {"approved_only": True}

    asyncio.run(run())
