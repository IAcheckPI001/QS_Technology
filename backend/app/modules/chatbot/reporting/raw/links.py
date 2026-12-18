"""Link mở trang CRM trong câu trả lời (cờ CRM_DEEP_LINKS_ENABLED, mặc định tắt).

LLM không viết URL. LLM viết `[nhãn](crm:<bảng>/<uuid>)`; backend đổi thành đường dẫn tương đối theo bảng route dưới
đây, chỉ khi uuid có bằng chứng P4 đúng loại bảng (output crm_query của lượt, facts của phiên, tin nhắn người dùng).
Widget nhúng trong ERP gửi đường dẫn này lên trang cha (`qs-chat:navigate`), ERP chuyển trang bằng router.

Nguồn route: danh sách CRM gửi 2026-12-18 (`chatbot-deep-links.md`, từ `qs-crm-fe/src/routeTree.gen.ts`).
Không có ở đây, có chủ ý: `work_orders` (phiếu dịch vụ, CRM đã bỏ), `goods_issues` (chưa có `?issueId=`),
`auth_users` (trang sửa người dùng), `/portal/*`, `/admin/*`. Xem docs/ai/reports/crm_deep_links_proposal_2026-12-18.md.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .provenance import UNKNOWN, UUID_RE, Evidence

# Bảng crm_query → mẫu đường dẫn; `{id}` là UUID của bản ghi.
ROUTES: dict[str, str] = {
    "customers": "/crm/customers/{id}",
    "products": "/crm/products/{id}",
    "product_items": "/crm/product-items/{id}",
    "campaigns": "/crm/campaigns/{id}",
    "support_cases": "/crm/support-cases/{id}",
    "support_waiting_messages": "/crm/waiting-messages/{id}",     # id của tin gốc (CRM xác nhận 2026-12-18)
    "chat_conversations": "/erp/internal-chat?c={id}",
    "tasks": "/erp/tasks?taskId={id}",
    "projects": "/erp/projects?projectId={id}",
    "manufacturing_work_orders": "/erp/manufacturing/work-orders/{id}",
    "boms": "/erp/manufacturing/boms/{id}",
    "purchase_requisitions": "/erp/procurement/purchase-requisitions/{id}",
    "purchase_orders": "/erp/procurement/purchase-orders?poId={id}",
    "goods_receipts": "/erp/inventory/goods-receipts?receiptId={id}",
    "stocktakes": "/erp/inventory/stocktakes?stocktakeId={id}",
    "suppliers": "/erp/procurement/suppliers/{id}",
    "warehouses": "/erp/inventory/warehouses/{id}",                # CRM nhận mã kho hoặc UUID
    "company_doc_nodes": "/erp/manualhub/folders?nodeId={id}",
    "manualhub_documents": "/erp/manualhub/detail/{id}",
    "organizations": "/erp/agents/{id}",                          # đại lý (CRM xác nhận 2026-12-18)
}

MAX_LINKS = 20                       # bằng một trang crm_query; link sau đó chỉ giữ chữ
SCHEME = "crm:"
# Domain của công ty: link tuyệt đối tới đây là URL CRM do LLM tự viết (host, đường dẫn đoán) → bỏ link.
OWN_DOMAINS = ("qstechnology.vn", "qstechnology.me", "qstcnc.com")

# Link Markdown nội tuyến; nhãn không chứa `]`, đích không chứa khoảng trắng hay `)`.
_LINK = re.compile(r"(?<!!)\[([^\[\]\n]*)\]\(([^()\s]+)\)")
_TARGET = re.compile(r"crm:([a-z_]+)/([^/?#\s]+)", re.IGNORECASE)

NO_ROUTE = "no_route"
UNSOURCED = "unsourced"
INCOMPATIBLE = "incompatible"
LIMIT = "limit"
DISABLED = "disabled"
CRM_URL = "crm_url"


def route(table: str, record_id: object, base: str = "") -> str | None:
    """Link của một bản ghi đã chắc chắn (dòng output thật), hoặc None khi bảng không có route/id không phải UUID.

    `base`: origin ERP (CRM_WEB_BASE_URL, vd https://erp.qstcnc.com); rỗng = đường dẫn tương đối."""
    template = ROUTES.get(table)
    if template is None or not isinstance(record_id, str) or not UUID_RE.fullmatch(record_id):
        return None
    return base + template.format(id=record_id.lower())


# Đường dẫn đúng mẫu route với một UUID: link backend đã dựng (bảng, bảng đọc lại từ history) đi qua lại resolve.
_BUILT_PATH = re.compile("|".join(
    re.escape(template).replace(re.escape("{id}"), "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
    for template in ROUTES.values()
))


def _built(href: str, base: str) -> bool:
    return bool(base) and href.startswith(base + "/") and _BUILT_PATH.fullmatch(href[len(base):]) is not None


@dataclass
class LinkReport:
    built: int = 0
    dropped: Counter[str] = field(default_factory=Counter)

    def trace(self) -> dict[str, object]:
        """Thuộc tính trace: số link, lý do bỏ; không có id."""
        return {"crm_links": self.built, "crm_links_dropped": dict(sorted(self.dropped.items()))}


def _own_domain(href: str) -> bool:
    try:
        host = (urlsplit(href).hostname or "").lower()
    except ValueError:
        return False
    return any(host == domain or host.endswith("." + domain) for domain in OWN_DOMAINS)


def resolve(
    answer: str, evidence: Callable[[], Evidence], *, enabled: bool, base: str = "",
) -> tuple[str, LinkReport]:
    """Đổi `crm:` thành link đã kiểm (`base` + đường dẫn); link không đạt chỉ giữ nhãn.

    `evidence` gọi lười: lượt không có link `crm:` thì không dựng bằng chứng. Link `base` + đúng mẫu route + UUID
    (bảng backend dựng) giữ nguyên; URL khác tới domain công ty bị bỏ link."""
    report = LinkReport()
    cache: list[Evidence] = []

    def replace(match: re.Match[str]) -> str:
        label, href = match.group(1), match.group(2)
        if href.lower().startswith(("http://", "https://")):
            if enabled and _built(href, base):
                return match.group(0)
            if enabled and _own_domain(href):
                report.dropped[CRM_URL] += 1
                return label
            return match.group(0)
        if not href.lower().startswith(SCHEME):
            return match.group(0)
        if not enabled:
            report.dropped[DISABLED] += 1
            return label
        target = _TARGET.fullmatch(href)
        table = target.group(1).lower() if target else ""
        record_id = target.group(2).lower() if target else ""
        if table not in ROUTES or not UUID_RE.fullmatch(record_id):
            report.dropped[NO_ROUTE] += 1
            return label
        if not cache:
            cache.append(evidence())
        seen = cache[0].ids.get(record_id)
        if not seen:
            report.dropped[UNSOURCED] += 1
            return label
        if table not in seen and UNKNOWN not in seen:
            report.dropped[INCOMPATIBLE] += 1
            return label
        if report.built >= MAX_LINKS:
            report.dropped[LIMIT] += 1
            return label
        report.built += 1
        return f"[{label}]({base}{ROUTES[table].format(id=record_id)})"

    return _LINK.sub(replace, answer), report


GUIDE = (
    "Link mở trang CRM: khi người dùng muốn mở, trỏ link hoặc xem chi tiết bản ghi, crm_query phải select cột id "
    "của bảng đó. Viết link dạng [nhãn](crm:<bảng>/<id>) với <bảng> là dataset đã truy vấn và <id> là giá trị id "
    "trong kết quả (hoặc id đã có trong session_state). Không bao giờ tự viết URL, tên miền hay đường dẫn CRM. "
    f"Bảng có trang: {', '.join(ROUTES)}. Bảng khác thì nói không có trang để mở. "
    f"Nhiều bản ghi: mỗi dòng một link, tối đa {MAX_LINKS}; còn nhiều hơn thì nói rõ số dòng chưa có link."
)
