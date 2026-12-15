"""Đồng bộ record ĐÃ DUYỆT sang index truy xuất. Idempotent, có thể chạy lại toàn bộ.

Kích hoạt bởi outbox event (record_approved / record_superseded / record_archived / registry_changed
/ embedding_model_changed) — KHÔNG gọi trực tiếp trong request duyệt để tránh dual-write.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence
from uuid import UUID

from app.util.embeddings import validate_vectors
from ..chunking.chunk_builder import build_chunks
from ..schemas.derived import Chunk
from ..schemas.knowledge_record import KnowledgeRecord, RecordStatus, Visibility
from ..schemas.registry import RegistrySnapshot


class Embedder(Protocol):
    """Cùng dạng async với `QueryEmbedder` của chatbot, thêm định danh không gian vector."""
    model_id: str                                   # vd "text-embedding-3-large@2024-01"
    dimensions: int
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class IndexSnapshot:
    """Đọc nhất quán revision đang hiệu lực và hash của chính record trong không gian vector đích."""
    generation: int
    record: KnowledgeRecord | None
    hashes: frozenset[str]


class SearchIndex(Protocol):
    """generation tăng khi đổi bản hiệu lực, quyền xem, cấu hình index hoặc ghi thành công."""

    async def snapshot(self, record_id: UUID, registry_version: str, model: str, dimensions: int) -> IndexSnapshot:
        """Từ chối cấu hình lỗi thời. Record None nghĩa là đã rút, không dùng cho lỗi đọc."""
        ...

    async def replace_if_current(self, record_id: UUID, generation: int, chunks: Sequence[Chunk],
                           vectors_by_hash: dict[str, list[float]], model: str, dimensions: int) -> int | None:
        """Trong một transaction kiểm generation, ghép vector cũ theo hash, thay tập chunk.

        Tập rỗng thu hồi mọi bản của record. Trả số chunk đã xóa, None nếu thua ghi đồng thời.
        """
        ...


@dataclass
class SyncResult:
    record_id: UUID
    upserted: int = 0
    reused: int = 0
    deleted: int = 0
    skipped_reason: str | None = None


def is_indexable(record: KnowledgeRecord) -> str | None:
    if record.lifecycle.status != RecordStatus.APPROVED:
        return f"status={record.lifecycle.status.value}"
    if record.privacy.visibility != Visibility.INTERNAL:
        return "visibility=restricted"
    return None


async def sync_record(record: KnowledgeRecord, reg: RegistrySnapshot, index: SearchIndex,
                      embedder: Embedder) -> SyncResult:
    # Event chỉ là tín hiệu. Bản trong event có thể đã bị thu hồi hoặc thay thế.
    record_id = record.record_id
    model, dimensions = embedder.model_id, embedder.dimensions
    if not model or dimensions <= 0:
        raise ValueError("Cấu hình embedding không hợp lệ")
    snapshot = await index.snapshot(record_id, reg.version, model, dimensions)
    current = snapshot.record
    if current is not None and current.record_id != record_id:
        raise ValueError("Snapshot sai record_id")
    reason = is_indexable(current) if current is not None else "withdrawn"
    chunks = build_chunks(current, reg) if current is not None and not reason else []
    missing = {c.embedding_text_hash: c.embedding_text for c in chunks
               if c.embedding_text_hash not in snapshot.hashes}
    vectors = await embedder.embed(list(missing.values())) if missing else []
    if (embedder.model_id, embedder.dimensions) != (model, dimensions):
        raise ValueError("Cấu hình embedding bị thay đổi")
    validate_vectors(vectors, len(missing), dimensions)
    deleted = await index.replace_if_current(record_id, snapshot.generation, chunks,
                                       dict(zip(missing, vectors, strict=True)), model, dimensions)
    if deleted is None:
        return SyncResult(record_id, skipped_reason="stale_generation")
    return SyncResult(record_id, upserted=len(missing), reused=len(chunks) - len(missing),
                      deleted=deleted, skipped_reason=reason)
