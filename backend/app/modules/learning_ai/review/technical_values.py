"""Cùng bộ trích thông số cho kiểm nháp và đối chiếu phiên bản D-020."""
from collections import Counter
from decimal import Decimal
import re

from app.modules.chatbot.retrieval.codes import extract_codes
from app.util.normalize import normalize_nfc

_SCALES = {"kHz": ("Hz", 3), "MHz": ("Hz", 6), "mHz": ("Hz", -3),
           "mV": ("V", -3), "kV": ("V", 3), "mA": ("A", -3), "ms": ("s", -3),
           "kW": ("W", 3), "µm": ("m", -6), "mm": ("m", -3), "cm": ("m", -2)}
_UNITS = {unit.casefold(): unit for unit in
          ("kHz", "Hz", "kV", "mV", "V", "mA", "A", "kW", "W", "ms", "s", "rpm", "°C", "µm")}
_UNITS.update({"giây": "s", "vòng/phút": "rpm", "phút": "min", "giờ": "h"})
# Không ăn luôn từ nối tiếng Việt sau số. Với đơn vị dính liền giữ cả hậu tố lạ.
_UNIT = (r"(?:mm|m|cm|xung|vòng)\s*/\s*(?:s|min|phút|giây|vòng)|trục\s+chính|trục|xung|"
         r"giây|phút|giờ|ngày|lần|vòng|min|rpm|[mk]?hz|[mk]?[vaw]|[µμucm]?m|ms|s|h|°\s*c|%")
_NUMBER = r"[+\-−]?\d+(?:[.,]\d+)?"
_QUANTITY = re.compile(rf"(?<![\w.,#/])({_NUMBER})(?:\s*({_UNIT})|([a-z]+))?(?![\w/])", re.I)
_ORDER = re.compile(r"(?m)^[ \t]*(?:\*\*)?\d+[.)](?:\*\*)?[ \t]+")
_LIMIT = re.compile(r"(tối đa|lớn nhất|ít nhất|tối thiểu|nhỏ nhất|nhiều nhất|[<>≤≥]=?)\s*(?:là\s*)?$")


def normalize_quantity(value: str, unit: str | None) -> tuple:
    # Không đoán dấu phân cách hàng nghìn, mã dạng 001 hay chữ hoa/thường của tiền tố SI.
    value, unit = value.strip(), (unit or "").strip()
    if re.fullmatch(r"[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value) and not re.fullmatch(
            r"[+-]?[1-9]\d{0,2}\.\d{3}", value):
        base, exponent = _SCALES.get(unit, (unit, 0))
        return Decimal(f"{value}e{exponent}"), base
    return value, unit


def values(text: str) -> Counter:
    body = _ORDER.sub("", normalize_nfc(text).replace("**", ""))
    body = re.sub(r"(?<=\d)\s*[-–…]\s*(?=\d)", " đến ", body)
    result = Counter(("code", code) for code in extract_codes(body))
    for match in _QUANTITY.finditer(body):
        number, suffix, attached = match.groups()
        unit = re.sub(r"\s*/\s*", "/", suffix or attached or "").replace("° ", "°")
        if unit not in ("MHz", "mHz"):
            unit = _UNITS.get(unit.casefold(), unit.casefold())
        quantity = normalize_quantity(number.replace("−", "-"), unit)
        result["qty", quantity] += 1
        limit = _LIMIT.search(body[max(0, match.start()-32):match.start()].casefold())
        if limit:
            word = limit[1]
            if word in ("lớn nhất", "nhiều nhất", "tối đa", "<=", "≤"):
                word = "≤"
            if word in ("nhỏ nhất", "ít nhất", "tối thiểu", ">=", "≥"):
                word = "≥"
            result["limit", word, quantity] += 1
    return result
