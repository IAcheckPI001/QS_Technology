"""Link cố định mở tài liệu nguồn của câu trả lời chat (widget website và CRM, qua widget-backend).

`GET /chat/docs/{doc_id}/view` tra `crm_id` trong `crm_documents`, xin link xem PDF đã ký mới từ cây tài liệu công khai
của CRM (cache `CRM_DOCS_CACHE_S`) rồi chuyển hướng 307. Widget gắn `#page=N`; trình duyệt giữ phần này qua chuyển hướng.
Không chạy trong lúc sinh câu trả lời và không lưu URL ký. Chỉ mount khi `CHAT_DOC_LINKS_ENABLED=true`.
"""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.modules.chatbot.dependencies import get_website_principal, request_id_of
from app.modules.chatbot.routers.sse import error_response
from app.modules.chatbot.schemas.security.principal import PrincipalContext
from app.modules.documents.crm_tree import CrmDocumentTree, CrmTreeError
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.router import get_crm_tree, get_document_repository

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat/docs", tags=["chat-doc-links"])

DOC_ID = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"


def _same_site(url: str) -> bool:
    """Chỉ chuyển hướng tới đúng máy chủ CRM đã cấu hình, không để route thành chuyển hướng mở."""
    target, base = urlsplit(url), urlsplit(settings.crm_docs_base_url)
    return target.scheme == "https" and target.hostname == base.hostname and not target.username


@router.get("/{doc_id}/view")
async def view_document(
    request: Request,
    doc_id: str = Path(pattern=DOC_ID),
    _: PrincipalContext = Depends(get_website_principal),
    repository: DocumentRepository = Depends(get_document_repository),
    crm_tree: CrmDocumentTree = Depends(get_crm_tree),
):
    try:
        row = await repository.document(doc_id)
    except SQLAlchemyError:
        logger.exception("doc link lookup failed request_id=%s", request_id_of(request))
        return error_response(request, 503, "database_unavailable", "Document data could not be loaded. Please try again.")
    if row is None or not row.get("on_crm"):
        return error_response(request, 404, "document_not_found", "This document is not available.")
    try:
        url = await crm_tree.pdf_url(row["crm_id"], "view")
    except CrmTreeError:
        return error_response(request, 502, "crm_unavailable", "The document service could not be reached.")
    if url is None or not _same_site(url):
        return error_response(request, 404, "document_not_found", "This document is not available.")
    # URL ký có hạn: không cho trình duyệt hay proxy lưu lại chuyển hướng này.
    return RedirectResponse(url, status_code=307, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
