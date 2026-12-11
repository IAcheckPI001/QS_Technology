"""Chuỗi JSON giữ nguyên tiếng Việt, dùng khi đưa dữ liệu vào prompt hoặc đo kích thước output tool."""

import json
from typing import Any


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
