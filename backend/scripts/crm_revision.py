"""Lệnh offline nạp và chuyển bản tài liệu CRM qua loader v2."""
from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.chunking_loader.load_ingest_run import (
    _with_session, activate_revision, read_rows, registry_models, run_apply, validate_rows,
)
from app.modules.doc_ingest.publish.assets import plan_assets, read_ledger
from app.modules.doc_ingest.sources.crm.client import fetch_tree, http_fetcher
from app.modules.doc_ingest.sources.crm.config import LOCK_FILE, REPO_ROOT, load_config
from app.modules.doc_ingest.sources.crm.config import registry_models as crm_registry_models
from app.modules.doc_ingest.sources.crm.lock import load_lock, save_lock, source_lease
from app.modules.doc_ingest.sources.crm.process import read_receipt, reusable_run
from app.modules.doc_ingest.sources.crm.tree import documents, select


def staged_rows(rows: list[dict[str, Any]], export: Path) -> list[dict[str, Any]]:
    """Stage theo bản upload CRM, kiểm cả liên kết ảnh đã publish."""
    version = rows[0]["doc_version"]
    if not re.fullmatch(r"crm-[A-Za-z0-9][A-Za-z0-9_-]*", version) or any(
        ((row.get("metadata") or {}).get("crm") or {}).get("crm_id") != version.removeprefix("crm-") for row in rows
    ):
        raise ValueError("cần export từ crm-process có revision và id nguồn khớp")
    if any(row["assets"] for row in rows):
        run = export.resolve().parent.parent
        assets = plan_assets(run)
        ledger = read_ledger(run)["items"]
        expected = {(a["bucket"], a["path"]) for row in rows for a in row["assets"]}
        verified = {(a.bucket, a.path) for a in assets.entries
                    if ledger.get(f"{a.bucket}/{a.path}", {}).get("state") == "published"
                    and ledger[f"{a.bucket}/{a.path}"].get("sha256") == a.sha256}
        if assets.problems or not expected <= verified:
            raise ValueError("thiếu ảnh đã publish và đối chiếu SHA-256; chạy publish-assets trước")
    return [dict(row, is_active=False) for row in rows]


def activate_current_crm(doc_id: str, target: str, expected: str | None, lock_path: Path | None) -> None:
    config = load_config()
    lock_path = lock_path or LOCK_FILE
    with source_lease(lock_path):
        lock = load_lock(lock_path, config.api_url)
        entry = next((e for e in lock.documents if e.doc_id == doc_id), None)
        if entry is None or target != f"crm-{entry.crm_id}" or entry.state not in ("processed", "loaded_draft", "approved"):
            raise ValueError("revision không khớp bản đã xử lý trong sổ nguồn")
        docs = documents(fetch_tree(http_fetcher(config.user_agent, config.timeout_s), config.api_url))
        selected = next((s for s in select(docs, config, crm_registry_models()).selected if s.doc_id == doc_id), None)
        if selected is None or selected.doc.crm_id != entry.crm_id:
            raise ValueError("CRM đã đổi bản hiện hành; lập lại kế hoạch trước khi chuyển")
        asyncio.run(_with_session(lambda session: activate_revision(session, doc_id, target, expected)))
        entry.state = "approved"
        save_lock(lock, lock_path)


def stage_current_crm(rows: list[dict[str, Any]], export: Path, lock_path: Path | None) -> None:
    config = load_config()
    lock_path = lock_path or LOCK_FILE
    with source_lease(lock_path):
        lock = load_lock(lock_path, config.api_url)
        entry = next((e for e in lock.documents if e.doc_id == rows[0]["doc_id"]), None)
        if (entry is None or not entry.run_dir
                or export.resolve() != (REPO_ROOT / entry.run_dir / "build/doc_chunks_v2.jsonl").resolve()
                or entry.state not in ("processed", "loaded_draft")):
            raise ValueError("export không khớp run hiện hành đã xử lý trong sổ nguồn")
        target = f"crm-{entry.crm_id}"
        if rows[0]["doc_version"] != target:
            run = export.resolve().parent.parent
            receipt = read_receipt(run)
            if (rows[0]["doc_version"] != f"crm-{receipt.get('crm_id')}"
                    or not reusable_run(run, entry, receipt.get("signature", ""))):
                raise ValueError("run dùng lại thiếu bằng chứng PDF giống hệt")
            # Giữ ảnh đã xuất bản của PDF trùng, cập nhật provenance của bản upload.
            rows = [dict(row, doc_version=target, metadata={**row["metadata"], "crm": {
                "crm_id": entry.crm_id, "version": entry.version, "file_id": entry.file_id,
                "sha256": entry.sha256, "synced_at": entry.synced_at,
            }}) for row in rows]
        asyncio.run(run_apply(staged_rows(rows, export), False, stage=True))
        entry.state = "loaded_draft"
        save_lock(lock, lock_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--stage", type=Path, metavar="EXPORT")
    actions.add_argument("--activate", action="store_true")
    actions.add_argument("--rollback", action="store_true")
    parser.add_argument("--doc-id")
    parser.add_argument("--doc-version")
    parser.add_argument("--expected-active")
    parser.add_argument("--lock", type=Path)
    args = parser.parse_args(argv)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        if args.stage:
            rows = read_rows(args.stage)
            errors = validate_rows(rows, registry_models())
            if errors:
                raise ValueError("\n".join(errors[:30]))
            stage_current_crm(rows, args.stage, args.lock)
        else:
            if not args.doc_id or not args.doc_version:
                parser.error("--activate/--rollback cần --doc-id và --doc-version")
            if args.rollback:
                asyncio.run(_with_session(lambda session: activate_revision(
                    session, args.doc_id, args.doc_version, args.expected_active)))
            else:
                activate_current_crm(args.doc_id, args.doc_version, args.expected_active, args.lock)
    except (ValueError, OSError, RuntimeError) as error:
        print(f"Lỗi revision: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
