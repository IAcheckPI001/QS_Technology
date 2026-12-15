"""Phát hiện xung đột bằng luật trên nội dung có cấu trúc.

Loại tri thức có giá trị rời rạc (tham số, thông số, đấu dây) → so sánh bằng code, chính xác,
rẻ, giải thích được. Procedure/troubleshooting → chỉ trả về danh sách ứng viên cần LLM/reviewer
so sánh ngữ nghĩa; không để LLM tự quyết xung đột.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from decimal import Decimal

from ..schemas.common import Applicability, ApplicabilityScope
from ..schemas.content import ParameterConfigContent, SpecFactContent, WiringContent
from ..schemas.knowledge_record import ConflictRef, KnowledgeRecord
from ..schemas.registry import RegistrySnapshot


def resolve_models(a: Applicability, reg: RegistrySnapshot) -> set[str] | None:
    """Tập model cụ thể; None = chưa xác định (phải coi là có thể giao nhau)."""
    if a.scope == ApplicabilityScope.UNDETERMINED:
        return None
    if a.scope == ApplicabilityScope.ALL_MODELS:
        models = set(reg.allowed("product_models"))
    elif a.scope == ApplicabilityScope.MODEL_FAMILY:
        models = set(reg.models_of_family(a.model_family or ""))
    else:
        models = set(a.product_models)
    return models - set(a.excluded_models)


def models_overlap(a: Applicability, b: Applicability, reg: RegistrySnapshot) -> bool:
    ma, mb = resolve_models(a, reg), resolve_models(b, reg)
    return True if ma is None or mb is None else bool(ma & mb)


def _norm(s: str | None) -> str:
    return " ".join(unicodedata.normalize("NFC", (s or "")).lower().split())


_SCALES = {"kHz": ("Hz", 3), "MHz": ("Hz", 6), "mHz": ("Hz", -3),
           "mV": ("V", -3), "kV": ("V", 3), "mA": ("A", -3), "ms": ("s", -3)}


def normalize_quantity(value: str, unit: str | None) -> tuple:
    # Không đoán dấu phân cách hàng nghìn, mã dạng 001 hay chữ hoa/thường của tiền tố SI.
    value, unit = value.strip(), (unit or "").strip()
    if re.fullmatch(r"[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value):
        base, exponent = _SCALES.get(unit, (unit, 0))
        return Decimal(f"{value}e{exponent}"), base
    return value, unit


def _keyed(record: KnowledgeRecord) -> dict[tuple, set[tuple]]:
    ct = record.content
    values: dict[tuple, set[tuple]] = {}
    if isinstance(ct, ParameterConfigContent):
        for s in ct.settings:
            values.setdefault(("param", s.parameter_id, _norm(s.condition)), set()).add(normalize_quantity(s.value, s.unit))
    elif isinstance(ct, SpecFactContent):
        for f in ct.facts:
            values.setdefault(("spec", f.spec_attributes, _norm(f.condition)), set()).add(normalize_quantity(f.value, f.unit))
    elif isinstance(ct, WiringContent):
        for w in ct.connections:
            key = ("wire", w.from_connector, _norm(w.from_pin))
            values.setdefault(key, set()).add((_norm(w.to_target), _norm(w.to_pin)))
    return values


def contradictory_claims(record: KnowledgeRecord) -> list[str]:
    # Một đầu nối có thể có nhiều đích. Chỉ buộc mỗi tham số/thông số có một giá trị mỗi điều kiện.
    return [f"{kind}:{name}|cond={condition or '-'}"
            for (kind, name, condition), values in _keyed(record).items()
            if kind != "wire" and len(values) > 1]


def detect_rule_conflicts(new: KnowledgeRecord, approved_candidates: list[KnowledgeRecord],
                          reg: RegistrySnapshot) -> tuple[list[ConflictRef], list[KnowledgeRecord]]:
    """Trả về (xung đột chắc chắn, ứng viên cần so sánh ngữ nghĩa)."""
    conflicts: list[ConflictRef] = []
    semantic: list[KnowledgeRecord] = []
    mine = _keyed(new)
    for other in approved_candidates:
        if other.record_id == new.record_id or not models_overlap(new.applicability, other.applicability, reg):
            continue
        theirs = _keyed(other)
        if not mine or not theirs:
            semantic.append(other)
            continue
        # Điều kiện viết tự do: không thể suy ra hai phạm vi loại trừ nhau chỉ vì khác chữ.
        if any(a[:2] == b[:2] and a != b and mine[a] != theirs[b] and
               (a[0] != "wire" or not a[2] or not b[2]) for a in mine for b in theirs):
            semantic.append(other)
        for key in sorted(mine.keys() & theirs.keys()):
            if mine[key] != theirs[key]:
                cid = hashlib.sha1(f"{new.revision_id}|{other.revision_id}|{key}".encode()).hexdigest()[:16]
                conflicts.append(ConflictRef(
                    conflict_id=cid, against_kind="knowledge_record", against_id=str(other.record_id),
                    against_revision=str(other.revision_id), field_path=f"{key[0]}:{key[1]}|cond={key[2] or '-'}",
                    description=f"giá trị mới {sorted(map(str, mine[key]))} ≠ đã duyệt "
                                f"{sorted(map(str, theirs[key]))}", detected_by="rule"))
    return conflicts, semantic
