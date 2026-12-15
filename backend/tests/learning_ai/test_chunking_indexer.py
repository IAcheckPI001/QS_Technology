import asyncio
from itertools import permutations
from uuid import UUID

import pytest

from app.modules.learning_ai.chunking.chunk_builder import build_chunks
from app.modules.learning_ai.indexing.indexer import IndexSnapshot, sync_record as sync_record_async
from app.modules.learning_ai.review.lifecycle import new_revision
from app.modules.learning_ai.schemas.knowledge_record import PrivacyInfo, RecordStatus, Visibility


class FakeIndex:
    def __init__(self, current=None) -> None:
        self.current = current
        self.generation = 0
        self.space = None
        self.rows: dict[UUID, dict[str, str]] = {}
        self.vectors = {}

    async def snapshot(self, record_id, registry_version, model, dimensions):
        hashes = self.rows.get(record_id, {}).values() if (model, dimensions) == self.space else ()
        return IndexSnapshot(self.generation, self.current, frozenset(hashes))

    async def replace_if_current(self, record_id, generation, chunks, vectors_by_hash, model, dimensions):
        if self.generation != generation:
            return None
        rows = {c.chunk_id: c.embedding_text_hash for c in chunks}
        deleted = len(self.rows.get(record_id, {}).keys() - rows.keys())
        available = self.vectors if self.space == (model, dimensions) else {}
        available = {**available, **vectors_by_hash}
        self.vectors = {key: available[key] for key in rows.values()}
        self.rows[record_id] = rows
        self.space = (model, dimensions)
        self.generation += 1
        return deleted


def sync_record(*args):
    return asyncio.run(sync_record_async(*args))


def returning(make):
    async def embed(texts):
        return make(texts)
    return embed


class FakeEmbedder:
    model_id = "fake-embed@1"
    dimensions = 1

    def __init__(self) -> None:
        self.embedded: list[str] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.embedded.extend(texts)
        return [[float(len(t))] for t in texts]


def test_small_record_is_single_full_chunk(make_param_record, reg):
    record = make_param_record()

    chunks = build_chunks(record, reg)

    assert len(chunks) == 1
    c = chunks[0]
    assert (c.section, c.chunk_index, c.chunk_count) == ("full", 0, 1)
    assert "Phạm vi: chỉ áp dụng cho F86" in c.display_text
    assert "P01 (Pr.01)" in c.embedding_text
    assert c.filters.parameter_ids == ["P01"]
    assert c.filters.registry_version == record.provenance.registry_version


def test_procedure_split_keeps_units_and_safety_header(make_procedure_record, reg):
    chunks = build_chunks(make_procedure_record(), reg, max_chars=900)

    assert [c.section for c in chunks] == ["steps:1-2", "steps:3-5", "steps:6-6"]
    assert all("Ngắt nguồn trước khi mở vỏ" in c.display_text for c in chunks)
    assert ["Không siết quá lực" in c.display_text for c in chunks] == [False, False, True]
    assert "3. Thao tác bước 3" in chunks[1].display_text
    assert "5. Thao tác bước 5" in chunks[1].display_text
    assert [c.prev_chunk_id for c in chunks] == [None, chunks[0].chunk_id, chunks[1].chunk_id]
    assert [c.next_chunk_id for c in chunks] == [chunks[1].chunk_id, chunks[2].chunk_id, None]


def test_chunk_ids_are_deterministic(make_procedure_record, reg):
    record = make_procedure_record()

    first = [c.chunk_id for c in build_chunks(record, reg, max_chars=900)]
    second = [c.chunk_id for c in build_chunks(record, reg, max_chars=900)]
    assert first == second


def test_sync_record_reuses_unchanged_vectors(make_param_record, reg):
    record = make_param_record(status=RecordStatus.APPROVED)
    index, embedder = FakeIndex(record), FakeEmbedder()

    first = sync_record(record, reg, index, embedder)
    second = sync_record(record, reg, index, embedder)

    assert (first.upserted, first.reused, first.skipped_reason) == (1, 0, None)
    assert (second.upserted, second.reused) == (0, 1)
    assert len(embedder.embedded) == 1


def test_sync_record_removes_non_approved_record(make_param_record, reg):
    record = make_param_record(status=RecordStatus.APPROVED)
    index, embedder = FakeIndex(record), FakeEmbedder()
    sync_record(record, reg, index, embedder)

    superseded = record.model_copy(deep=True)
    superseded.lifecycle.status = RecordStatus.SUPERSEDED
    index.current = superseded
    result = sync_record(superseded, reg, index, embedder)

    assert result.deleted == 1
    assert result.skipped_reason == "status=superseded"
    assert index.rows[record.record_id] == {}


def test_sync_record_skips_restricted_record(make_param_record, reg):
    record = make_param_record(status=RecordStatus.APPROVED,
                               privacy=PrivacyInfo(redaction_applied=True, visibility=Visibility.RESTRICTED))

    result = sync_record(record, reg, FakeIndex(record), FakeEmbedder())

    assert result.skipped_reason == "visibility=restricted"


def test_reuse_across_revisions_and_model_changes(make_param_record, reg):
    record = make_param_record(status=RecordStatus.APPROVED)
    index, embedder = FakeIndex(), FakeEmbedder()
    for i in range(1000):
        if i:
            record = new_revision(record, actor="expert", change_summary="review")
            record.lifecycle.status = RecordStatus.APPROVED
        if i == 500:
            record.content.settings[0].value = "20"
        index.current = record
        sync_record(record, reg, index, embedder)
    assert len(embedder.embedded) == 2
    assert len(index.rows[record.record_id]) == 1
    embedder.model_id = "fake-embed@2"
    sync_record(record, reg, index, embedder)
    assert len(embedder.embedded) == 3


@pytest.mark.parametrize("vectors", [[], [[1], [2]], [[]], [[0]], [[1, 2]], [[float("nan")]], [[float("inf")]]])
def test_invalid_embeddings_preserve_index(make_param_record, reg, vectors):
    record = make_param_record(status=RecordStatus.APPROVED)
    index, embedder = FakeIndex(), FakeEmbedder()
    index.current = record
    sync_record(record, reg, index, embedder)
    before = dict(index.rows[record.record_id])
    new = new_revision(record, actor="expert", change_summary="change")
    new.lifecycle.status = RecordStatus.APPROVED
    new.content.settings[0].value = "11"
    index.current = new
    embedder.embed = returning(lambda texts: vectors)
    with pytest.raises(ValueError):
        sync_record(new, reg, index, embedder)
    assert index.rows[record.record_id] == before


def test_out_of_order_replay_and_withdrawal(make_param_record, reg):
    first = make_param_record(status=RecordStatus.APPROVED)
    retired = first.model_copy(deep=True)
    retired.lifecycle.status = RecordStatus.SUPERSEDED
    second = new_revision(first, actor="expert", change_summary="change")
    second.lifecycle.status = RecordStatus.APPROVED
    second.content.settings[0].value = "20"
    for events in permutations([first, retired, second]):
        index, embedder = FakeIndex(second), FakeEmbedder()
        for event in events:
            sync_record(event, reg, index, embedder)
        assert list(index.rows[first.record_id]) == [build_chunks(second, reg)[0].chunk_id]
        index.current = None
        sync_record(first, reg, index, embedder)
        assert not index.rows[first.record_id] and not index.vectors
        assert len(embedder.embedded) == 1


def test_revoke_while_embedding(make_param_record, reg):
    record = make_param_record(status=RecordStatus.APPROVED)
    index, embedder = FakeIndex(record), FakeEmbedder()

    def revoke(texts):
        index.current = None
        index.generation += 1
        return [[1.0]]

    embedder.embed = returning(revoke)
    result = sync_record(record, reg, index, embedder)
    assert result.skipped_reason == "stale_generation"
    assert not index.rows


def test_only_changed_section_is_embedded(make_procedure_record, reg):
    record = make_procedure_record()
    record.lifecycle.status = RecordStatus.APPROVED
    index, embedder = FakeIndex(record), FakeEmbedder()
    first = sync_record(record, reg, index, embedder)
    assert first.upserted > 1
    index.current = new_revision(record, actor="expert", change_summary="last step")
    index.current.lifecycle.status = RecordStatus.APPROVED
    index.current.content.steps[-1].action += "!"
    second = sync_record(index.current, reg, index, embedder)
    assert (second.upserted, second.reused) == (1, first.upserted - 1)
    embedder.dimensions = 2
    embedder.embed = returning(lambda texts: [[1, 2] for _ in texts])
    assert sync_record(record, reg, index, embedder).reused == 0
