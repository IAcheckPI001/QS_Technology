"""Câu liệt kê/đếm cả danh mục bộ điều khiển (sau `RETRIEVAL_CATALOG_LISTING_ENABLED`).

Kiểm CRM DEV 2026-12-18: top-k chung chỉ thấy vài mảnh bảng chọn nên LLM đếm 2/4/8 dòng. Số dòng và thứ tự lấy
từ `REGISTRY["product_lines"]` (Toma chốt: 7 dòng, 11 mã kể cả EtherCAT); retrieval chỉ lấy nguồn mô tả từng dòng.
"""
from typing import Any

from app.modules.chatbot.extraction.registry import REGISTRY as R
from app.modules.chatbot.schemas.system import SubQueryAnalysis

CATALOG_LISTING = "catalog_listing"
INTENT = "lookup.product_catalog"


def is_catalog_listing(sub_query: SubQueryAnalysis) -> bool:
    """Không model, không điều kiện lọc (câu có điều kiện đi qua CatalogLookupStage của agent)."""
    entities = sub_query.entities
    plan = sub_query.retrieval_scope
    return (sub_query.intent == INTENT and plan is not None and not plan.model_filter
            and not entities.product_models and not entities.control_interface
            and not entities.excluded_control_interface and not entities.unmapped_conditions)


def search_models() -> list[str]:
    """Một mã có tài liệu catalog cho mỗi dòng, theo thứ tự danh mục."""
    covered = R["coverage"]["product_catalog"] or []
    return [code for line in R["product_lines"] for code in line["codes"][:1] if code in covered] or list(covered)


def catalog_payload() -> dict[str, Any]:
    lines = [{"order": i, "name": line["name"], "codes": list(line["codes"])}
             for i, line in enumerate(R["product_lines"], 1)]
    return {"line_count": len(lines), "code_count": sum(len(line["codes"]) for line in lines), "lines": lines}


PROMPT = (
    "\nCâu hỏi liệt kê hoặc đếm danh mục bộ điều khiển: <catalog> là danh mục chuẩn của công ty. Lấy số dòng, tên và "
    "thứ tự đúng theo <catalog> (line_count dòng; code_count mã nếu tính cả bản EtherCAT). Không đếm tên xuất hiện "
    "trong nguồn, không tách hay gộp dòng. Nguồn chỉ dùng để mô tả thêm và dẫn nguồn khi có."
)
