"""Sổ nguồn `crm_sources.lock.json`: tài liệu CRM nào đã được đưa vào kho tri thức, tới phiên bản nào.

Commit cùng repo (chung cho team). Không chứa URL đã ký. Ghi có thứ tự ổn định để diff git dễ đọc.
"""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from app.modules.doc_ingest.sources.crm.client import CrmError

State = Literal["fetched", "processed", "loaded_draft", "approved", "removed"]


class LockEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crm_id: str
    doc_id: str
    name: str
    branch: str
    mode: Literal["build", "run_only"]
    model: str | None = None
    document_type: str | None = None
    language: str | None = None
    connection_types: list[str] = Field(default_factory=list)
    version: str
    file_id: str | None = None
    file_size: int | None = None
    sha256: str
    state: State
    pdf_path: str                       # tương đối với gốc repo
    manifest: str | None = None         # tương đối với gốc repo; run_only: None
    synced_at: str                      # YYYY-MM-DD
    run_dir: str | None = None          # run kiểm chứng cho bản upload này
    review_report: str | None = None


class SourceLock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    documents: list[LockEntry] = Field(default_factory=list)
    history: list[LockEntry] = Field(default_factory=list)

    def by_crm_id(self) -> dict[str, LockEntry]:
        return {e.crm_id: e for e in self.documents}

    def upsert(self, entry: LockEntry) -> None:
        previous = [e for e in self.documents if e.doc_id == entry.doc_id and e.crm_id != entry.crm_id]
        replaced = {e.crm_id for e in previous} | {entry.crm_id}
        self.history = [e for e in self.history if e.crm_id not in replaced] + previous
        self.documents = [e for e in self.documents if e.doc_id != entry.doc_id] + [entry]
        self.documents.sort(key=lambda e: e.doc_id)


def load_lock(path: Path, source: str) -> SourceLock:
    if not path.is_file():
        return SourceLock(source=source)
    return SourceLock.model_validate_json(path.read_text(encoding="utf-8"))


def save_lock(lock: SourceLock, path: Path) -> None:
    write_atomic(path, (json.dumps(lock.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            tmp.replace(path)
        finally:
            handle.close()
            tmp.unlink(missing_ok=True)


@contextmanager
def source_lease(path: Path):
    """Một tiến trình ghi sổ tại một thời điểm. Hệ điều hành nhả khóa khi tiến trình kết thúc."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(path.suffix + ".lck").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise CrmError("đang có tiến trình cập nhật sổ nguồn") from exc
        yield
