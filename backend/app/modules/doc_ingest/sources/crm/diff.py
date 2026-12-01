"""So id của lần upload hiện hành với sổ nguồn theo doc_id nội bộ."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.modules.doc_ingest.sources.crm.lock import LockEntry, SourceLock
from app.modules.doc_ingest.sources.crm.tree import SAFE_ID, CrmDocument, Selected, Selection

Status = Literal["new", "updated", "unchanged", "missing_pdf", "anomaly", "removed", "skipped"]
ACTIONABLE: frozenset[str] = frozenset({"new", "updated", "missing_pdf"})


@dataclass
class PlanItem:
    status: Status
    reason: str
    crm_id: str
    name: str
    branch: str
    doc_id: str | None = None
    mode: str | None = None
    model: str | None = None
    document_type: str | None = None
    language: str | None = None
    version: str | None = None
    file_id: str | None = None
    file_size: int | None = None
    connection_types: tuple[str, ...] = ()
    locked_version: str | None = None
    locked_file_id: str | None = None
    locked_crm_id: str | None = None


def classify(sel: Selected, entry: LockEntry | None) -> tuple[Status, str]:
    doc = sel.doc
    if not SAFE_ID.fullmatch(doc.crm_id) or not SAFE_ID.fullmatch(sel.doc_id):
        return "anomaly", "thiếu id hoặc id không hợp lệ"
    if entry is None:
        return ("new", "chưa có trong sổ nguồn") if doc.download_pdf_url else ("anomaly", "thiếu URL tải PDF")
    if doc.crm_id == entry.crm_id:
        return "unchanged", "id CRM giữ nguyên"
    if not doc.download_pdf_url:
        return "anomaly", "thiếu URL tải PDF"
    return "updated", "id CRM đổi cho cùng doc_id"


def _item(status: Status, reason: str, doc: CrmDocument, sel: Selected | None = None,
          entry: LockEntry | None = None) -> PlanItem:
    return PlanItem(
        status=status, reason=reason, crm_id=doc.crm_id, name=doc.name, branch=doc.branch,
        doc_id=sel.doc_id if sel else (entry.doc_id if entry else None), mode=sel.mode if sel else None,
        model=sel.model if sel else None, document_type=doc.document_type, language=doc.language,
        version=doc.version, file_id=doc.file_id, file_size=doc.file_size,
        connection_types=tuple(doc.connection_types),
        locked_version=entry.version if entry else None, locked_file_id=entry.file_id if entry else None,
        locked_crm_id=entry.crm_id if entry else None)


def plan(selection: Selection, all_docs: list[CrmDocument], lock: SourceLock) -> list[PlanItem]:
    locked = lock.by_crm_id()
    by_doc_id = {entry.doc_id: entry for entry in lock.documents}
    items: list[PlanItem] = []
    for sel in selection.selected:
        previous = by_doc_id.get(sel.doc_id)
        existing = locked.get(sel.doc.crm_id)
        if existing is not None and existing.doc_id != sel.doc_id:
            items.append(_item("anomaly", "id CRM đã gắn với doc_id khác", sel.doc, sel, previous))
            continue
        status, reason = classify(sel, previous)
        items.append(_item(status, reason, sel.doc, sel, previous))
    items.extend(_item("anomaly", "ánh xạ id CRM và doc_id chưa xác định duy nhất", s.doc, s, by_doc_id.get(s.doc_id))
                 for s in selection.ambiguous)
    items.extend(_item("skipped", s.reason, s.doc, entry=locked.get(s.doc.crm_id)) for s in selection.skipped)
    in_tree = {d.crm_id for d in all_docs}
    current_slots = {s.doc_id for s in (*selection.selected, *selection.ambiguous)}
    for entry in lock.documents:
        if entry.crm_id not in in_tree and entry.doc_id not in current_slots and entry.state != "removed":
            items.append(PlanItem(status="removed", reason="không còn trong cây CRM", crm_id=entry.crm_id,
                                  name=entry.name, branch=entry.branch, doc_id=entry.doc_id, mode=entry.mode,
                                  model=entry.model, document_type=entry.document_type, language=entry.language,
                                  locked_version=entry.version, locked_file_id=entry.file_id, locked_crm_id=entry.crm_id))
    return items
