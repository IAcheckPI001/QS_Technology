"""Chuẩn bị báo cáo duyệt và tái sử dụng kết quả đã xác minh giữa hai bản."""

from __future__ import annotations

import json
from pathlib import Path

from app.modules.doc_ingest.build.builder import load_carry
from app.modules.doc_ingest.build.loader import load_enrichment
from app.modules.doc_ingest.enrich.prompt import prompt_version
from app.modules.doc_ingest.profile import load_profile
from app.modules.doc_ingest.report.run_diff import compare_runs, write_comparison
from app.modules.doc_ingest.sources.crm.lock import write_atomic


def prepare_review(previous: Path | None, run: Path, profile: str) -> tuple[Path, bool]:
    out = run / "review"
    if previous is None:
        return write_comparison({"old_run": None, "new_run": str(run), "requires_review": True,
                                 "counts": {"first_run": 1}, "embedding_inputs_reusable": 0,
                                 "changes": []}, out), False
    diff = compare_runs(previous, run)
    build, earlier = run / "build", previous / "build"
    verified = {item["before"]["key"]: item["after"]["key"] for item in diff["changes"]
                if item["status"] == "unchanged"}
    changed = False
    review_path = build / "chunk_review.json"
    old_review = earlier / "chunk_review.json"
    if verified and review_path.is_file() and old_review.is_file():
        prior = load_carry(old_review, earlier / "chunks.jsonl")
        current = load_carry(review_path, build / "chunks.jsonl")
        previous_verdicts = [r for r in prior.review.reviews if r.chunk_key in verified]
        old_chunks = {c.chunk_key: c for c in prior.chunks}
        by_target = {verified[r.chunk_key]: r for r in previous_verdicts}
        pending = {r.chunk_key: i for i, r in enumerate(current.review.reviews) if r.verdict == "pending"}
        # Keep the one-to-one mapping made by the evidence comparison.
        for chunk in current.chunks:
            old = by_target.get(chunk.chunk_key)
            if old is None or chunk.chunk_key not in pending or old.verdict == "pending":
                continue
            original = old_chunks.get(old.chunk_key)
            if original is not None and original.content_hash == old.content_hash == chunk.content_hash:
                current.review.reviews[pending[chunk.chunk_key]] = old.model_copy(update={"chunk_key": chunk.chunk_key})
                changed = True
        if changed:
            write_atomic(review_path, current.review.model_dump_json(indent=1).encode("utf-8"))
    if (build / "chunks.jsonl").is_file():
        old_enrichment, new_enrichment = load_enrichment(previous), load_enrichment(run)
        chunks = [json.loads(line) for line in (build / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
                  if line.strip()]
        keys = {(c["content_hash"], tuple(c["section_path"])) for c in chunks if c["chunk_role"] != "parent"}
        version = prompt_version(load_profile(profile).glossary)
        carried = [record for key, record in old_enrichment.items()
                   if key in keys and key not in new_enrichment and record.prompt_version == version]
        if carried:
            target = build / "enrichment.jsonl"
            existing = target.read_text(encoding="utf-8").splitlines() if target.is_file() else []
            lines = existing + [record.model_dump_json() for record in carried]
            write_atomic(target, ("\n".join(lines) + "\n").encode("utf-8"))
            changed = True
    return write_comparison(diff, out), changed
