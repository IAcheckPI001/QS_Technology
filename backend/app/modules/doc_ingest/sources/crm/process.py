"""Chuẩn bị run CRM cục bộ, bỏ qua parse khi có run cùng PDF và cấu hình."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from app.modules.doc_ingest.manifest import load_manifest
from app.modules.doc_ingest.profile import load_profile
from app.modules.doc_ingest.sources.crm.client import CrmError
from app.modules.doc_ingest.sources.crm.commands import repo_relative
from app.modules.doc_ingest.sources.crm.config import REPO_ROOT, CrmConfig
from app.modules.doc_ingest.sources.crm.lock import LockEntry, load_lock, save_lock, write_atomic
from app.modules.doc_ingest.sources.crm.review_revision import prepare_review

MODULE = Path(__file__).resolve().parents[2]
RECEIPT = "crm-processing.json"
# Code chỉ chạy sau build cho gói ảnh thử; đổi nó không làm đổi run nên không buộc parse lại.
POST_BUILD_ONLY = frozenset({"parse/key_scan.py"})


def _sha_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def processing_signature(profile: str, manifest: Path | None, ingest_python: Path) -> str:
    packages = subprocess.check_output([
        str(ingest_python), "-c",
        "from importlib.metadata import version; import sys; "
        "print(sys.version); print([version(p) for p in "
        "('docling','docling-core','docling-ibm-models','rapidocr','pypdfium2','pillow','torch')])",
    ], timeout=20, text=True).strip()
    files = [MODULE / name for name in ("cli.py", "geometry.py", "pipeline.py", "s0.py", "table_patch_io.py")]
    for folder in ("parse", "normalize", "validate", "schemas", "build", "export", "technical_refs", "table_patches"):
        files.extend(p for p in (MODULE / folder).rglob("*") if p.suffix in (".py", ".yaml")
                     and p.relative_to(MODULE).as_posix() not in POST_BUILD_ONLY)
    payload = {
        "profile": load_profile(profile).model_dump(mode="json"),
        "ocr": "auto", "table_mode": "accurate",
        "manifest": load_manifest(manifest).model_dump(mode="json", exclude={"source", "doc_version"})
        if manifest else None,
        "code": [(p.relative_to(MODULE).as_posix(), _sha_file(p)) for p in sorted(files) if p.is_file()],
        "packages": packages,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def read_receipt(path: Path) -> dict:
    try:
        value = json.loads((path / RECEIPT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def reusable_run(path: Path, entry: LockEntry, signature: str) -> bool:
    receipt = read_receipt(path)
    if any(receipt.get(key) != value for key, value in
           (("doc_id", entry.doc_id), ("pdf_sha256", entry.sha256), ("signature", signature), ("mode", entry.mode))):
        return False
    outputs = receipt.get("outputs")
    return (isinstance(outputs, dict) and bool(outputs)
            and (path / "run_report.json").is_file()
            and (path / "review/diff.json").is_file()
            and (entry.mode != "build" or (path / "build/doc_chunks_v2.jsonl").is_file())
            and all((path / name).is_file() and _sha_file(path / name) == digest
                    for name, digest in outputs.items()))


def _run_cli(python: Path, args: list[str]) -> None:
    subprocess.run([str(python), "-m", "app.modules.doc_ingest.cli", *args],
                   cwd=REPO_ROOT / "backend", check=True)


def _build_revision(entry: LockEntry, config: CrmConfig, pdf: Path, manifest: Path | None,
                    ingest_python: Path, runs_dir: Path, signature: str) -> Path:
    run_id = f"crm-{entry.crm_id}-{signature[:12]}"
    run = runs_dir / entry.doc_id / run_id
    report = run / "run_report.json"
    if report.is_file() and all((run / name).is_file() for name in (
        "normalized/elements.jsonl", "normalized/tables.jsonl", "report/index.html",
    )):
        parsed_source = json.loads(report.read_text(encoding="utf-8")).get("source", {})
        if parsed_source.get("pdf_sha256") != entry.sha256:
            raise CrmError("PDF của run đã có không khớp SHA-256 trong sổ nguồn")
    else:
        _run_cli(ingest_python, ["run", "--pdf", str(pdf), "--doc-id", entry.doc_id,
                                 "--run-id", run_id, "--out", str(runs_dir),
                                 "--profile", config.profile, "--no-build"])
    if manifest is not None:
        _run_cli(Path(sys.executable), ["build", "--run-dir", str(run), "--manifest", str(manifest)])
    return run


def _record_run(run: Path, entry: LockEntry, signature: str) -> None:
    outputs = ["normalized/elements.jsonl", "normalized/tables.jsonl", "report/index.html"]
    outputs.extend(path.relative_to(run).as_posix() for path in sorted((run / "pages").glob("p*.png")))
    # Ảnh là bằng chứng. Kiểm tra cả các file crop trước khi cho dùng lại run.
    with (run / "normalized/elements.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            image = json.loads(line).get("image") if line.strip() else None
            if image:
                outputs.extend(image[key] for key in ("original_path", "preview_path") if image.get(key))
    receipt = {"doc_id": entry.doc_id, "crm_id": entry.crm_id, "pdf_sha256": entry.sha256,
               "mode": entry.mode, "signature": signature, "outputs": {p: _sha_file(run / p) for p in outputs}}
    write_atomic(run / RECEIPT, json.dumps(receipt, ensure_ascii=False, indent=2).encode("utf-8"))


def process_fetched(config: CrmConfig, lock_path: Path, runs_dir: Path, ingest_python: Path,
                    only: list[str] | None = None, *, baseline: Path | None = None,
                    visual_key_crops_out: Path | None = None) -> int:
    """Chuẩn bị PDF đã tải. Chạy lại cùng đầu vào thì dùng run xác nhận trước đó."""
    lock = load_lock(lock_path, config.api_url)
    entries = [e for e in lock.documents if e.state == "fetched" and (not only or e.doc_id in only)
               and Path(e.pdf_path).name == "document.pdf" and Path(e.pdf_path).parent.name == e.crm_id]
    failures = 0
    for entry in entries:
        pdf = REPO_ROOT / entry.pdf_path
        manifest = REPO_ROOT / entry.manifest if entry.manifest else None
        public = False
        try:
            if _sha_file(pdf) != entry.sha256:
                raise CrmError("PDF cục bộ không khớp SHA-256 trong sổ nguồn")
            if entry.mode == "build" and manifest is None:
                raise CrmError("bản build thiếu manifest")
            if manifest is not None:
                snapshot = load_manifest(manifest)
                public = snapshot.audience == "public"
                source = snapshot.source
                if source is None or source.crm_id != entry.crm_id or source.sha256 != entry.sha256:
                    raise CrmError("manifest không khớp bản upload đã tải")
                manifest = pdf.parent / "ingest-manifest.yaml"
                snapshot = snapshot.model_copy(update={"doc_version": f"crm-{entry.crm_id}"})
                write_atomic(manifest, snapshot.model_dump_json(indent=2).encode("utf-8"))
            signature = processing_signature(config.profile, manifest, ingest_python)
            candidates = sorted((runs_dir / entry.doc_id).glob("crm-*"), reverse=True)
            reuse = next((path for path in candidates if reusable_run(path, entry, signature)), None)
            run = reuse or _build_revision(entry, config, pdf, manifest, ingest_python, runs_dir, signature)
            if reuse is None:
                baselines = [e for e in reversed(lock.history) if e.doc_id == entry.doc_id and e.run_dir
                             and (REPO_ROOT / e.run_dir / "run_report.json").is_file()]
                previous = next((e for e in baselines if e.state == "approved"), baselines[0] if baselines else None)
                previous_run = baseline or (REPO_ROOT / previous.run_dir if previous else None)
                if baseline:
                    baseline_id = json.loads((baseline / "run_report.json").read_text(encoding="utf-8")).get("doc_id")
                    if baseline_id != entry.doc_id:
                        raise CrmError("run gốc không cùng doc_id")
                review, rebuild = prepare_review(previous_run, run, config.profile)
                if rebuild and manifest is not None:
                    _run_cli(Path(sys.executable), ["build", "--run-dir", str(run), "--manifest", str(manifest)])
                _record_run(run, entry, signature)
            else:
                review = run / "review/diff.md"
            if visual_key_crops_out is not None and manifest is not None and public and entry.mode == "build":
                out = visual_key_crops_out.resolve() / run.name
                try:
                    _run_cli(ingest_python, ["visual-build", "--key-crops", "--run-dir", str(run),
                                             "--pdf", str(pdf), "--manifest", str(manifest), "--out", str(out)])
                except (OSError, subprocess.SubprocessError) as error:
                    # Gói ảnh là thử nghiệm: lỗi chỉ cảnh báo, run chính vẫn sang `processed`.
                    print(f"{entry.doc_id}: cảnh báo, bỏ qua gói ảnh thử ({error})")
            entry.run_dir = repo_relative(run)
            entry.review_report = repo_relative(review) if review.is_file() else None
            entry.state = "processed"
            save_lock(lock, lock_path)
            print(f"{entry.doc_id}: {'dùng lại' if reuse else 'đã dựng'} {run.name}")
            if entry.review_report:
                print(f"  Báo cáo duyệt: {entry.review_report}")
        except (OSError, ValueError, subprocess.SubprocessError, CrmError) as error:
            failures += 1
            print(f"{entry.doc_id}: lỗi chuẩn bị run ({error})")
    return failures
