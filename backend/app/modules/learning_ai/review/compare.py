"""So câu trả lời mới với bản đã duyệt (D-020). Luật thuần, không gọi LLM.

`same`: cùng nội dung sau chuẩn hóa. `supplement`: nhân viên được xuất bản. `contradiction`: chuyển chuyên gia.
Bổ sung khi bản mới giữ đủ mã, con số kèm đơn vị của bản cũ và: (A) mọi câu cũ còn nguyên, câu thêm không phủ
định giá trị cũ; hoặc (B) viết lại nhưng giữ nguyên các từ phủ định/chiều. Giới hạn đã chấp nhận: đổi ý chỉ bằng lời,
không có số, mã hay từ điều kiện, vẫn là bổ sung. Số thập phân dấu phẩy không quy đổi nên bị coi là khác.
"""
from collections import Counter
import re
from typing import Literal

from app.modules.chatbot.retrieval.codes import extract_codes
from app.modules.chatbot.retrieval.conditions import condition_terms
from app.modules.chatbot.sources import without_source_ids
from app.util.normalize import make_casefold_view, normalize_nfc

from .conflict_detector import normalize_quantity

Comparison = Literal["same", "supplement", "contradiction"]

_UNITS = {unit.casefold(): unit for unit in
          ("kHz", "Hz", "kV", "mV", "V", "mA", "A", "kW", "W", "mm/s", "mm", "ms", "s", "rpm", "°C", "%")}
# Chữ thường "mhz" không phân biệt mili và mega: giữ nguyên, nên khác với "MHz".
_QUANTITY = re.compile(r"(?<![\w.,#/])([+\-−]?\d+(?:[.,]\d+)?)(?:\s*(MHz|mHz|°C|mm/s|[A-Za-z%]+))?(?![\w/])")
_SENTENCE = re.compile(r"(?<=[.!?;:])\s+|\n+")
_MARKER = re.compile(r"^(?:[-*•]+|\d+[.)])\s+")
_NEGATIONS = {"không", "chưa", "cấm", "no", "not", "without"}


def _unit(unit: str | None) -> str | None:
    if unit is None or unit in ("MHz", "mHz"):
        return unit
    return _UNITS.get(unit.casefold(), unit.casefold())


def _values(text: str) -> Counter:
    values = Counter(("code", code) for code in extract_codes(text))
    for number, unit in _QUANTITY.findall(text):
        values[("qty", normalize_quantity(number.replace("−", "-"), _unit(unit or None)))] += 1
    return values


def _sentences(text: str) -> list[str]:
    out = []
    for part in _SENTENCE.split(make_casefold_view(text)):
        part = " ".join(_MARKER.sub("", part.strip()).split()).rstrip(" .!?;:")
        if part:
            out.append(part)
    return out


def compare_answers(old: str, new: str) -> Comparison:
    old, new = normalize_nfc(without_source_ids(old)), normalize_nfc(without_source_ids(new))
    old_sentences, new_sentences = _sentences(old), _sentences(new)
    old_values, new_values = _values(old), _values(new)
    # So câu trên bản chữ thường; giá trị so trên bản gốc vì đơn vị phân biệt hoa/thường (MHz, mHz).
    kept = all(new_values[key] >= count for key, count in old_values.items())
    if old_sentences == new_sentences and old_values == new_values:
        return "same"
    if not kept:
        return "contradiction"
    if set(old_sentences) <= set(new_sentences):
        # Thêm câu mới: chỉ chặn câu thêm phủ định một giá trị đã có (vd. "Không dùng 24V…").
        added = [s for s in new_sentences if s not in set(old_sentences)]
        if any(_NEGATIONS & set(condition_terms(s)) and _values(s).keys() & old_values.keys() for s in added):
            return "contradiction"
        return "supplement"
    if Counter(condition_terms(old)) == Counter(condition_terms(new)):
        return "supplement"
    return "contradiction"
