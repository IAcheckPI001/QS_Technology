"""Link cố định mở tài liệu nguồn của câu trả lời chat: GET /chat/docs/{doc_id}/view (2026-12-16)."""

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.router import build_api_router
from app.core.config import Settings, settings
from app.modules.chatbot.dependencies import get_service_auth_service
from app.modules.chatbot.services import ServiceAuthService
from app.modules.documents.crm_tree import CrmDocumentTree
from app.modules.documents.links import router
from app.modules.documents.router import get_crm_tree, get_document_repository
from tests.chatbot.test_chat_routes import FakeServiceKeyStore
from tests.documents.test_documents_api import DOCS, FakeRepository

SIGNED = "/api/v1/public/company-docs/c-f54-op/view-pdf?exp=1&sig=abc"


def _tree(nodes, status=200) -> CrmDocumentTree:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"children": nodes})
    return CrmDocumentTree("https://erp.example/tree", "https://erp.example",
                           client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def _client(tree, repo=None, monkeypatch=None) -> tuple[TestClient, dict]:
    keys = FakeServiceKeyStore()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_document_repository] = lambda: repo or FakeRepository()
    app.dependency_overrides[get_crm_tree] = lambda: tree
    app.dependency_overrides[get_service_auth_service] = lambda: ServiceAuthService(keys)
    website = {"Authorization": "Bearer " + keys.issue(channel="website", integration_id="qs_website")}
    return TestClient(app), website


def test_redirects_to_fresh_signed_link_without_caching(monkeypatch) -> None:
    monkeypatch.setattr(settings, "crm_docs_base_url", "https://erp.example")
    client, website = _client(_tree([{"node_type": "document", "id": "c-f54-op", "view_pdf_url": SIGNED}]))
    assert client.get("/chat/docs/f54-operation-en/view", follow_redirects=False).status_code == 401
    response = client.get("/chat/docs/f54-operation-en/view", headers=website, follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "https://erp.example" + SIGNED
    assert response.headers["cache-control"] == "no-store" and response.headers["referrer-policy"] == "no-referrer"


def test_unknown_withdrawn_or_foreign_links_are_not_followed(monkeypatch) -> None:
    monkeypatch.setattr(settings, "crm_docs_base_url", "https://erp.example")
    nodes = [{"node_type": "document", "id": "c-f54-op", "view_pdf_url": "https://evil.example/x.pdf"},
             {"node_type": "document", "id": "c-f86-op", "view_pdf_url": SIGNED.replace("c-f54-op", "c-f86-op")}]
    withdrawn = FakeRepository()
    withdrawn_docs = [dict(DOCS[1], on_crm=False)]

    async def document(doc_id):
        return next((d for d in withdrawn_docs if d["doc_id"] == doc_id), None)
    withdrawn.document = document

    client, website = _client(_tree(nodes))
    for path in ("/chat/docs/nope/view", "/chat/docs/f54-operation-en/view"):
        response = client.get(path, headers=website, follow_redirects=False)
        assert (response.status_code, response.json()["detail"]["code"]) == (404, "document_not_found")
    assert client.get("/chat/docs/..%2Fetc/view", headers=website).status_code in (404, 422)
    gone, website = _client(_tree(nodes), repo=withdrawn)
    assert gone.get("/chat/docs/f86-operation-en/view", headers=website, follow_redirects=False).status_code == 404

    down, website = _client(_tree([], status=503))
    failed = down.get("/chat/docs/f54-operation-en/view", headers=website, follow_redirects=False)
    assert (failed.status_code, failed.json()["detail"]["code"]) == (502, "crm_unavailable")


def test_route_is_off_unless_flag_is_set() -> None:
    def paths(**kw):
        app = FastAPI()
        app.include_router(build_api_router(Settings(
            _env_file=None, DATABASE_URL="postgresql+psycopg://u:p@h/x", **kw)))
        return set(app.openapi()["paths"])
    assert "/chat/docs/{doc_id}/view" not in paths()
    assert "/chat/docs/{doc_id}/view" in paths(CHAT_DOC_LINKS_ENABLED=True)
