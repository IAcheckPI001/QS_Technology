"""Đọc cây `company-docs/website-tree` của CRM và chọn tài liệu cần đồng bộ (hàm thuần, không gọi mạng).

Mỗi lượt upload có `id` CRM riêng. `version` và mã file cũ chỉ là metadata.
URL đã ký (`exp`, `sig`) chỉ dùng để tải.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from app.modules.doc_ingest.sources.crm.config import CrmConfig

_FILE_ID = re.compile(r"/files/([^/?#]+?)(?:\.pdf)?(?:[?#]|$)", re.IGNORECASE)
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")


def file_id(file_url: str | None) -> str | None:
    match = _FILE_ID.search(file_url or "")
    return match.group(1) if match else None


@dataclass
class CrmDocument:
    """Một node `document` của cây, kèm thư mục cha (nhánh và thư mục model)."""

    crm_id: str
    name: str
    path: tuple[str, ...]                 # tên các thư mục từ dưới gốc "Website" tới thư mục chứa tài liệu
    version: str
    file_id: str | None
    file_size: int | None
    language: str | None
    document_type: str | None
    connection_types: list[str]
    updated_at: str | None
    download_pdf_url: str | None          # URL đã ký: chỉ dùng lúc tải, không lưu
    is_current: bool | None = None

    @property
    def branch(self) -> str:
        return self.path[0] if self.path else ""

    @property
    def folder(self) -> str:
        return self.path[-1] if self.path else ""


def _connection_types(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str) and value.strip():
        return [v.strip(" '\"") for v in value.strip("[]").split(",") if v.strip(" '\"")]
    return []


def documents(tree: dict[str, Any]) -> list[CrmDocument]:
    out: list[CrmDocument] = []

    def walk(node: dict[str, Any], path: tuple[str, ...]) -> None:
        if node.get("node_type") == "document":
            size = node.get("file_size")
            out.append(CrmDocument(
                crm_id=str(node.get("id") or ""), name=str(node.get("name") or ""), path=path,
                version=str(node.get("version") or ""), file_id=file_id(node.get("file_url")),
                file_size=int(size) if str(size or "").isdigit() else None,
                language=(str(node["language"]).lower() if node.get("language") else None),
                document_type=(str(node["document_type"]) if node.get("document_type") else None),
                connection_types=_connection_types(node.get("connection_types")),
                updated_at=node.get("updated_at"), download_pdf_url=node.get("download_pdf_url"),
                is_current=node.get("is_current") if isinstance(node.get("is_current"), bool) else None))
            return
        for child in node.get("children") or []:
            walk(child, (*path, str(node.get("name") or "")) if node is not tree else path)

    walk(tree, ())
    return out


@dataclass
class Selected:
    doc: CrmDocument
    doc_id: str
    mode: str                              # build | run_only
    model: str | None = None
    doc_type_key: str | None = None


@dataclass
class Skipped:
    doc: CrmDocument
    reason: str


@dataclass
class Selection:
    selected: list[Selected] = field(default_factory=list)
    skipped: list[Skipped] = field(default_factory=list)
    ambiguous: list[Selected] = field(default_factory=list)
    out_of_scope: int = 0                  # tài liệu thuộc nhánh không đồng bộ


def _model_rule(config: CrmConfig, doc: CrmDocument):
    prefix = doc.name.split(" - ", 1)[0].strip().lower()
    return next((r for r in config.models if r.prefix.lower() == prefix), None)


def _choose_current(group: list[Selected], result: Selection) -> None:
    eligible = [s for s in group if s.doc.is_current is not False]
    current = [s for s in eligible if s.doc.is_current is True]
    choices = current or eligible
    if len(choices) == 1:
        chosen = choices[0]
        result.selected.append(chosen)
        result.skipped.extend(Skipped(s.doc, f"đã chọn bản hiện hành ({chosen.doc.name})")
                              for s in group if s is not chosen)
    elif choices:
        result.ambiguous.extend(choices)
    else:
        result.skipped.extend(Skipped(s.doc, "CRM đánh dấu không hiện hành") for s in group)


def select(docs: list[CrmDocument], config: CrmConfig, registry: set[str]) -> Selection:
    """Lọc nhánh, ánh xạ model và loại tài liệu, chọn một bản mỗi (model, loại) theo `language_priority`.

    Không chọn theo `document_group_id`: dữ liệu thật có bản Installation (vi) và Operation (en) của 6AVE chung group.
    """
    branches = {b.name: b for b in config.branches}
    result = Selection()
    candidates: dict[tuple[str, str], list[CrmDocument]] = {}
    slots: dict[str, list[Selected]] = {}
    for doc in docs:
        branch = branches.get(doc.branch)
        if branch is None:
            result.out_of_scope += 1
            continue
        if branch.mode == "run_only":
            doc_id = config.run_only_doc_ids.get(doc.name)
            if doc_id is None:
                result.skipped.append(Skipped(doc, "chưa có doc_id trong run_only_doc_ids"))
            else:
                slots.setdefault(doc_id, []).append(Selected(doc, doc_id, "run_only"))
            continue
        rule = _model_rule(config, doc)
        if rule is None:
            result.skipped.append(Skipped(doc, "không nhận ra model từ tên tài liệu"))
            continue
        if rule.folder != doc.folder:
            result.skipped.append(Skipped(doc, f"tên thư mục '{doc.folder}' khác cấu hình '{rule.folder}'"))
            continue
        if rule.model not in registry:
            result.skipped.append(Skipped(doc, f"model lạ với registry: {rule.model}"))
            continue
        if doc.document_type not in config.document_types:
            result.skipped.append(Skipped(doc, f"document_type chưa ánh xạ: {doc.document_type}"))
            continue
        candidates.setdefault((rule.model, doc.document_type), []).append(doc)

    priority = {lang: i for i, lang in enumerate(config.language_priority)}
    for (model, dtype), group in sorted(candidates.items()):
        active = [d for d in group if d.is_current is not False]
        result.skipped.extend(Skipped(d, "CRM đánh dấu không hiện hành") for d in group if d.is_current is False)
        if not active:
            continue
        group = active
        group.sort(key=lambda d: (priority.get(d.language or "", len(priority)), d.name))
        chosen, rest = group[0], group[1:]
        if chosen.language not in priority:
            result.skipped.extend(Skipped(d, f"ngôn ngữ ngoài language_priority: {d.language}") for d in group)
            continue
        slug = config.document_types[dtype].slug
        doc_id = f"{model.lower()}-{slug}-{chosen.language}"
        slots.setdefault(doc_id, []).extend(Selected(d, doc_id, "build", model, dtype)
                                            for d in group if d.language == chosen.language)
        result.skipped.extend(Skipped(d, f"đã chọn bản {chosen.language} cùng loại ({chosen.name})")
                              for d in rest if d.language != chosen.language)
    for group in slots.values():
        _choose_current(group, result)
    occurrences = Counter(s.doc.crm_id for s in (*result.selected, *result.ambiguous))
    result.ambiguous.extend(s for s in result.selected if occurrences[s.doc.crm_id] > 1)
    result.selected = [s for s in result.selected if occurrences[s.doc.crm_id] == 1]
    result.selected.sort(key=lambda s: s.doc_id)
    return result


def sanitized_tree(tree: dict[str, Any]) -> dict[str, Any]:
    """Bản sao cây bỏ query của mọi URL (chữ ký `exp`, `sig`) để lưu snapshot."""
    def clean(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: (v.split("?", 1)[0] if isinstance(v, str) and k.endswith("_url") else clean(v))
                    for k, v in node.items()}
        if isinstance(node, list):
            return [clean(v) for v in node]
        return node

    return clean(tree)
