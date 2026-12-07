"""Đáp án chuẩn từ CRM gọi thẳng cho bộ câu của `run_crm_model_compare.py` (LC-21). Chỉ đọc, không qua LLM.

Với mỗi nhóm câu hỏi (khoá K01..K21 ghi ở `GROUPS`), script gửi truy vấn do người viết tay dựng (không dùng agent,
không dùng compile_raw) tới `POST /api/v1/reports/query` và lưu nguyên body, các dòng kết quả và lỗi vào JSON. Người
chấm đối chiếu câu trả lời của model với file này. Điều kiện mặc định của agent (bỏ khách spam, chỉ tài khoản còn
dùng) được viết tường minh trong từng truy vấn để người chấm thấy rõ.

Chạy từ thư mục backend, cùng ngày với đợt kiểm thử (dữ liệu CRM đổi theo ngày; câu "tháng này" tính tới --today):

    $env:CRM_EVAL_ACCESS_TOKEN = "<token>"
    .\\venv\\Scripts\\python.exe -X utf8 evals\\crm_ground_truth.py --out data\\model_compare\\truth.json [--today 2026-12-05]

Cần CRM_API_BASE_URL trong .env. Token chỉ qua biến môi trường, không ghi ra file hay console. File kết quả chứa
dữ liệu khách thật (tên, số điện thoại): để trong `data/model_compare/` (đã gitignore), không commit, không dán lên
nơi công khai. Truy vấn lỗi không dừng đợt chạy: lỗi ghi trong `error` của truy vấn đó.
"""

import argparse
import asyncio
import json
import os
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.modules.chatbot.providers.crm_api import CrmApiError, CrmReportClient  # noqa: E402

OPEN_STATUSES = ["new", "pending", "in_progress", "reopened"]
NOT_SPAM = {"field": "customer_type", "op": "neq", "value": "spam"}
ACTIVE_USER = {"field": "user_id.is_active", "op": "eq", "value": "true"}

# Nhóm → các câu của run_crm_model_compare cần đáp án này.
GROUPS: dict[str, tuple[str, ...]] = {
    "K01_bao_gia": ("t01",),
    "K02_portal": ("t02", "t05", "t22"),
    "K03_ticket_cho_gan": ("t03",),
    "K04_hieu": ("t04",),
    "K05_ban_hang": ("t06", "t17"),
    "K06_khach_moi_chua_gan": ("t07",),
    "K07_lead_sang_official": ("t08",),
    "K08_lau_chua_lien_he": ("t09",),
    "K09_khach_theo_sale": ("t10", "t36"),
    "K10_lost": ("t11",),
    "K11_gop_khach": ("t12",),
    "K12_nhan_vien_sales": ("t13", "t39", "t40"),
    "K13_admin": ("t15",),
    "K14_phieu_ho_tro": ("t16",),
    "K15_may_ton": ("t18",),
    "K16_tong_khach": ("t19", "t20", "t21", "t22"),
    "K17_khach_moi_thang": ("t14", "t23", "t24", "t25", "t26", "t27", "t30", "t31", "t34", "t35", "t38"),
    "K18_tin_nhan_cho": ("t32", "t33"),
    "K19_ho_tro_khach_moi": ("t28", "t29"),
    "K20_ten_sale": ("t37", "t38"),
    "K21_vu": ("t41", "t42", "t43"),
}


# ---------------------------------------------------------------------------
# Ngày và dựng body (hàm thuần, có test)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Periods:
    today: date

    @property
    def month_start(self) -> date:
        return self.today.replace(day=1)

    @property
    def prev_month_end(self) -> date:
        return self.month_start - timedelta(days=1)

    @property
    def prev_month_start(self) -> date:
        return self.prev_month_end.replace(day=1)

    @property
    def quarter_start(self) -> date:
        return date(self.today.year, 3 * ((self.today.month - 1) // 3) + 1, 1)

    @property
    def cutoff_30d(self) -> date:
        return self.today - timedelta(days=30)

    def month_of(self, year: int, month: int) -> tuple[date, date]:
        start = date(year, month, 1)
        end = (date(year + month // 12, month % 12 + 1, 1)) - timedelta(days=1)
        return start, end


def rng(field_name: str, start: date, end: date) -> dict[str, str]:
    return {"field": field_name, "from": start.isoformat(), "to": end.isoformat()}


def flt(field_name: str, op: str, value: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"field": field_name, "op": op}
    if op not in ("is_null", "not_null"):
        item["value"] = [str(v) for v in value] if isinstance(value, (list, tuple)) else str(value)
    return item


def agg(
    dataset: str, metrics: list[str] | None = None, dims: list[str] | None = None, filters: list[dict] | None = None,
    date_range: dict | None = None, order: list[dict] | None = None, limit: int = 100, totals: bool = False,
) -> dict[str, Any]:
    body: dict[str, Any] = {"dataset": dataset, "metrics": metrics or ["count"], "limit": limit}
    if dims:
        body["dimensions"] = dims
        body["totals"] = totals
    if filters:
        body["filters"] = filters
    if date_range:
        body["date_range"] = date_range
    if order:
        body["order_by"] = order
    return body


def lst(
    dataset: str, select: list[str], filters: list[dict] | None = None, date_range: dict | None = None,
    order: list[dict] | None = None, limit: int = 50,
) -> dict[str, Any]:
    body: dict[str, Any] = {"dataset": dataset, "select": select, "limit": limit}
    if filters:
        body["filters"] = filters
    if date_range:
        body["date_range"] = date_range
    if order:
        body["order_by"] = order
    return body


def first_number(entry: dict[str, Any]) -> float | None:
    """Số đầu tiên của dòng đầu (kết quả metric không dimension); None nếu lỗi hoặc rỗng."""
    rows = entry.get("rows") or []
    if not rows:
        return None
    for value in rows[0].values():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                continue
    return None


# ---------------------------------------------------------------------------
# Chạy truy vấn
# ---------------------------------------------------------------------------

@dataclass
class Ctx:
    client: CrmReportClient
    token: str
    periods: Periods
    queries: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: defaultdict(list))

    async def q(self, key: str, label: str, body: dict[str, Any]) -> dict[str, Any]:
        entry: dict[str, Any] = {"label": label, "body": body}
        try:
            page = await self.client.query(body, self.token, on_invalid="invalid")
            entry.update(rows=page.rows, totals=page.totals, truncated=page.truncated)
        except CrmApiError as error:
            entry["error"] = f"{error.code}: {error.detail}"
        except Exception as error:  # noqa: BLE001 - một truy vấn lỗi không dừng cả đợt
            entry["error"] = f"{type(error).__name__}: {str(error)[:200]}"
        self.queries[key].append(entry)
        return entry


def column(entry: dict[str, Any], name: str) -> list[Any]:
    """Giá trị một cột của kết quả; tên cột trả về đổi '.' thành '__' (theo tài liệu CRM)."""
    key = name.replace(".", "__").replace(":", "_")
    return [row.get(key) for row in entry.get("rows") or [] if row.get(key) is not None]


async def find_staff(ctx: Ctx, key: str, name_part: str) -> list[str]:
    """user_id (tài khoản còn dùng) của nhân viên có first_name chứa `name_part`."""
    found = await ctx.q(key, f"tìm nhân viên theo tên gọi chứa '{name_part}' (kể cả tài khoản đã nghỉ)", lst(
        "user_profiles", ["user_id", "first_name", "last_name", "user_id.username", "user_id.is_active"],
        [flt("first_name", "contains", name_part)], limit=20,
    ))
    return [
        row["user_id"] for row in found.get("rows") or []
        if row.get("user_id") and row.get("user_id__is_active") in (True, "true")
    ]


# ---------------------------------------------------------------------------
# Các nhóm câu hỏi
# ---------------------------------------------------------------------------

async def k01(c: Ctx, k: str) -> None:
    try:
        described = await c.client.get_table_descriptions(c.token)
    except CrmApiError as error:
        c.queries[k].append({"label": "danh sách bảng và mô tả", "error": f"{error.code}: {error.detail}"})
        return
    hits = {
        name: text for name, text in described.items()
        if any(word in f"{name} {text}".lower() for word in ("quot", "báo giá", "bao gia", "quotation", "proposal"))
    }
    c.queries[k].append({"label": "bảng có tên hoặc mô tả liên quan tới báo giá (rỗng = CRM không có)", "rows": hits})
    c.queries[k].append({"label": "tổng số bảng CRM mô tả", "rows": len(described)})
    await c.q(k, "đề nghị mua hàng theo trạng thái", agg("purchase_requisitions", dims=["status"], totals=True))


async def k02(c: Ctx, k: str) -> None:
    portal = [flt("ref_id", "not_null")]
    await c.q(k, "số khách khác nhau có tài khoản (ref_id), không lọc trạng thái", agg(
        "auth_users", ["count_distinct:ref_id"], filters=portal))
    await c.q(k, "như trên, chỉ tài khoản đang dùng (is_active=true)", agg(
        "auth_users", ["count_distinct:ref_id"], filters=portal + [flt("is_active", "eq", "true")]))
    await c.q(k, "như trên, chỉ tài khoản không còn dùng (is_active=false)", agg(
        "auth_users", ["count_distinct:ref_id"], filters=portal + [flt("is_active", "eq", "false")]))
    await c.q(k, "số tài khoản có ref_id (không distinct)", agg("auth_users", filters=portal))
    try:
        schema = await c.client.get_table("auth_users", c.token)
        c.queries[k].append({"label": "schema auth_users: có cột đánh dấu xoá không", "rows": {
            "columns": [col.name for col in schema.columns], "deleted_at_meaning": schema.deleted_at_meaning}})
    except CrmApiError as error:
        c.queries[k].append({"label": "schema auth_users", "error": f"{error.code}: {error.detail}"})


async def k03(c: Ctx, k: str) -> None:
    await c.q(k, "phiếu hỗ trợ theo trạng thái (mọi thời gian)", agg("support_cases", dims=["status"], totals=True))
    await c.q(k, "phiếu đang mở", agg("support_cases", filters=[flt("status", "in", OPEN_STATUSES)]))
    await c.q(k, "phiếu đang mở đã có người xử lý hiện tại", agg(
        "support_assignments", ["count_distinct:case_id"],
        filters=[flt("is_current", "eq", "true"), flt("case_id.status", "in", OPEN_STATUSES)]))


async def k04(c: Ctx, k: str) -> None:
    p = c.periods
    ids = await find_staff(c, k, "Hiếu")
    for user_id in ids:
        base = [NOT_SPAM, flt("assigned_sales_id", "eq", user_id)]
        await c.q(k, f"khách của {user_id[:8]}: tạo trong tháng này", agg(
            "customers", filters=base, date_range=rng("created_at", p.month_start, p.today)))
        await c.q(k, f"khách của {user_id[:8]}: được gán (assigned_at) trong tháng này", agg(
            "customers", filters=base, date_range=rng("assigned_at", p.month_start, p.today)))
        await c.q(k, f"khách của {user_id[:8]}: được gán trong tháng trước", agg(
            "customers", filters=base, date_range=rng("assigned_at", p.prev_month_start, p.prev_month_end)))
        await c.q(k, f"khách của {user_id[:8]}: tạo trong tháng trước", agg(
            "customers", filters=base, date_range=rng("created_at", p.prev_month_start, p.prev_month_end)))
        await c.q(k, f"khách của {user_id[:8]}: danh sách gán trong tháng này", lst(
            "customers", ["code", "full_name", "created_at", "assigned_at"], base,
            rng("assigned_at", p.month_start, p.today)))
        await c.q(k, f"khách của {user_id[:8]}: tổng đang phụ trách", agg("customers", filters=base))


async def k05(c: Ctx, k: str) -> None:
    p = c.periods
    nov = p.month_of(p.today.year if p.today.month > 11 else p.today.year - 1, 11)
    model = "product_item_id.product_id.name"
    sold = [flt("transferred_from_ownership_id", "is_null")]
    await c.q(k, "giao máy tháng 11 (loại chuyển nhượng giữa khách)", agg(
        "product_ownerships", filters=sold, date_range=rng("created_at", *nov)))
    await c.q(k, "giao máy tháng 11, kể cả chuyển nhượng", agg(
        "product_ownerships", date_range=rng("created_at", *nov)))
    await c.q(k, "giao máy tháng 11 theo model", agg(
        "product_ownerships", dims=[model], filters=sold, date_range=rng("created_at", *nov), totals=True))
    await c.q(k, "giao máy tháng này theo model (loại chuyển nhượng)", agg(
        "product_ownerships", dims=[model], filters=sold, date_range=rng("created_at", p.month_start, p.today),
        order=[{"field": "count", "dir": "desc"}], totals=True))
    await c.q(k, "giao máy tháng này theo model (kể cả chuyển nhượng)", agg(
        "product_ownerships", dims=[model], date_range=rng("created_at", p.month_start, p.today), totals=True))
    await c.q(k, "danh sách giao máy tháng này", lst(
        "product_ownerships", [model, "product_item_id.code", "created_at", "transferred_from_ownership_id"],
        [], rng("created_at", p.month_start, p.today)))


async def k06(c: Ctx, k: str) -> None:
    p = c.periods
    await c.q(k, "khách tạo tháng này chưa có người phụ trách", lst(
        "customers", ["code", "full_name", "phone", "created_at", "customer_type"],
        [NOT_SPAM, flt("assigned_sales_id", "is_null")], rng("created_at", p.month_start, p.today)))
    await c.q(k, "khách chưa có người phụ trách (mọi thời gian)", agg(
        "customers", filters=[NOT_SPAM, flt("assigned_sales_id", "is_null")]))


async def k07(c: Ctx, k: str) -> None:
    p = c.periods
    official = [flt("customer_type", "eq", "official")]
    await c.q(k, "official cập nhật hồ sơ trong tháng này", agg(
        "customers", filters=official, date_range=rng("updated_at", p.month_start, p.today)))
    await c.q(k, "official tạo trong tháng này", agg(
        "customers", filters=official, date_range=rng("created_at", p.month_start, p.today)))
    await c.q(k, "nhật ký khách tháng này theo hành động (có hành động chuyển loại không)", agg(
        "customer_logs", dims=["action"], date_range=rng("created_at", p.month_start, p.today),
        order=[{"field": "count", "dir": "desc"}]))
    await c.q(k, "nhật ký khách theo hành động (mọi thời gian)", agg(
        "customer_logs", dims=["action"], order=[{"field": "count", "dir": "desc"}]))


async def k08(c: Ctx, k: str) -> None:
    p = c.periods
    await c.q(k, f"liên hệ gần nhất trước {p.cutoff_30d} (không tính khách spam, không tính chưa từng liên hệ)", agg(
        "customers", filters=[NOT_SPAM], date_range=rng("last_contact_at", date(2000, 1, 1), p.cutoff_30d)))
    await c.q(k, "chưa từng có last_contact_at", agg("customers", filters=[NOT_SPAM, flt("last_contact_at", "is_null")]))
    await c.q(k, "tổng khách (không spam)", agg("customers", filters=[NOT_SPAM]))
    await c.q(k, f"10 khách liên hệ cũ nhất (từ trước {p.cutoff_30d})", lst(
        "customers", ["code", "full_name", "last_contact_at"], [NOT_SPAM, flt("last_contact_at", "not_null")],
        order=[{"field": "last_contact_at", "dir": "asc"}], limit=10))


async def k09(c: Ctx, k: str) -> None:
    p = c.periods
    by_sale = ["assigned_sales_id.username"]
    await c.q(k, "khách đang phụ trách theo sale (không spam, mọi thời gian)", agg(
        "customers", dims=by_sale, filters=[NOT_SPAM], order=[{"field": "count", "dir": "desc"}], totals=True))
    await c.q(k, "khách tạo tháng này theo sale (không spam)", agg(
        "customers", dims=by_sale, filters=[NOT_SPAM], date_range=rng("created_at", p.month_start, p.today),
        order=[{"field": "count", "dir": "desc"}], totals=True))


async def k10(c: Ctx, k: str) -> None:
    p = c.periods
    lost = [flt("customer_type", "eq", "lost")]
    await c.q(k, f"lost cập nhật từ {p.quarter_start} tới {p.today}", agg(
        "customers", filters=lost, date_range=rng("updated_at", p.quarter_start, p.today)))
    await c.q(k, f"lost tạo từ {p.quarter_start}", agg(
        "customers", filters=lost, date_range=rng("created_at", p.quarter_start, p.today)))
    await c.q(k, "lost (mọi thời gian)", agg("customers", filters=lost))


async def k11(c: Ctx, k: str) -> None:
    p = c.periods
    await c.q(k, "gộp khách (customer_merge) tháng này", agg(
        "customer_logs", filters=[flt("action", "eq", "customer_merge")],
        date_range=rng("created_at", p.month_start, p.today)))
    await c.q(k, "gộp khách (mọi thời gian)", agg("customer_logs", filters=[flt("action", "eq", "customer_merge")]))
    await c.q(k, "tháng này: số khách đã gộp vào khách khác (merged_into_id, nếu dataset cho lọc)", agg(
        "customers", filters=[flt("merged_into_id", "not_null")], date_range=rng("updated_at", p.month_start, p.today)))


async def sales_list(c: Ctx, k: str, role: str, active: bool = True) -> list[str]:
    filters = [flt("role_id.code", "eq", role)] + ([ACTIVE_USER] if active else [])
    got = await c.q(k, f"người có vai trò {role}" + (" (tài khoản còn dùng)" if active else " (kể cả đã nghỉ)"), lst(
        "user_roles", ["user_id", "user_id.username", "user_id.is_active"], filters))
    ids = [uid for uid in column(got, "user_id")]
    if ids and active:
        await c.q(k, f"họ tên của nhân viên {role}", lst(
            "user_profiles", ["user_id.username", "first_name", "last_name"], [flt("user_id", "in", ids)]))
    return ids


async def k12(c: Ctx, k: str) -> None:
    await sales_list(c, k, "sales")
    await sales_list(c, k, "sales", active=False)
    await c.q(k, "vai trò hệ thống", lst("roles", ["code", "name"], [flt("kind", "eq", "system")]))


async def k13(c: Ctx, k: str) -> None:
    await sales_list(c, k, "admin")
    await sales_list(c, k, "admin", active=False)


async def k14(c: Ctx, k: str) -> None:
    p = c.periods
    await c.q(k, "phiếu tạo tháng này", agg("support_cases", date_range=rng("created_at", p.month_start, p.today)))
    await c.q(k, "phiếu chưa đóng (status khác closed)", agg("support_cases", filters=[flt("status", "neq", "closed")]))
    await c.q(k, "phiếu theo trạng thái (mọi thời gian)", agg("support_cases", dims=["status"], totals=True))


async def k15(c: Ctx, k: str) -> None:
    model = "product_id.name"
    await c.q(k, "máy chưa giao khách (customer_id trống) theo model", agg(
        "product_items", dims=[model], filters=[flt("customer_id", "is_null")], order=[{"field": "count", "dir": "desc"}],
        totals=True))
    await c.q(k, "mọi máy theo model", agg("product_items", dims=[model], totals=True))
    await c.q(k, "máy theo trạng thái (nếu có cột status)", agg("product_items", dims=["status"], totals=True))


async def k16(c: Ctx, k: str) -> None:
    await c.q(k, "khách theo loại (không spam)", agg(
        "customers", dims=["customer_type"], filters=[NOT_SPAM], totals=True))
    await c.q(k, "khách theo loại (kể cả spam)", agg("customers", dims=["customer_type"], totals=True))
    await c.q(k, "khách theo nhóm khách hàng (không spam)", agg(
        "customer_customer_groups", ["count_distinct:customer_id"], dims=["customer_group_id.label_vi"],
        filters=[flt("customer_id.customer_type", "neq", "spam")], totals=True))
    await c.q(k, "khách đủ ít nhất một nhóm (không spam)", agg(
        "customer_customer_groups", ["count_distinct:customer_id"],
        filters=[flt("customer_id.customer_type", "neq", "spam")]))
    await c.q(k, "khách theo trạng thái (status, không spam)", agg(
        "customers", dims=["status_id.name"], filters=[NOT_SPAM], totals=True))
    await c.q(k, "khách trạng thái NEW (không spam)", agg(
        "customers", filters=[NOT_SPAM, flt("status_id.name", "eq", "NEW")]))
    await c.q(k, "khách trạng thái NEW tạo tháng này", agg(
        "customers", filters=[NOT_SPAM, flt("status_id.name", "eq", "NEW")],
        date_range=rng("created_at", c.periods.month_start, c.periods.today)))


async def k17(c: Ctx, k: str) -> list[str]:
    p = c.periods
    month = rng("created_at", p.month_start, p.today)
    await c.q(k, "khách tạo tháng này (không spam)", agg("customers", filters=[NOT_SPAM], date_range=month))
    await c.q(k, "khách tạo tháng trước (không spam)", agg(
        "customers", filters=[NOT_SPAM], date_range=rng("created_at", p.prev_month_start, p.prev_month_end)))
    await c.q(k, "khách tạo tháng này theo sale phụ trách", agg(
        "customers", dims=["assigned_sales_id.username"], filters=[NOT_SPAM], date_range=month,
        order=[{"field": "count", "dir": "desc"}], totals=True))
    listed = await c.q(k, "khách tạo tháng này: chi tiết", lst(
        "customers",
        ["id", "code", "full_name", "company_name", "phone", "email", "source", "status_id.name",
         "assigned_sales_id.username", "assigned_at", "created_at", "updated_at"],
        [NOT_SPAM], month, order=[{"field": "created_at", "dir": "asc"}]))
    return column(listed, "id")


async def k18(c: Ctx, k: str) -> None:
    visible = [flt("staff_deleted_at", "is_null")]
    await c.q(k, "tin nhắn chờ theo trạng thái (chưa bị nhân viên xoá)", agg(
        "support_waiting_messages", dims=["status"], filters=visible, totals=True))
    await c.q(k, "tin nhắn đang chờ (status=waiting)", agg(
        "support_waiting_messages", filters=visible + [flt("status", "eq", "waiting")]))
    await c.q(k, "nội dung tin nhắn đang chờ", lst(
        "support_waiting_messages", ["title", "content", "status", "created_at", "assigned_to", "handled_by"],
        visible + [flt("status", "eq", "waiting")], order=[{"field": "created_at", "dir": "desc"}], limit=20))
    # Agent đếm cả tin nhân viên/khách đã ẩn; các truy vấn trên loại tin nhân viên đã xoá nên có thể ra 0.
    waiting = [flt("status", "eq", "waiting")]
    await c.q(k, "tin nhắn status=waiting, KHÔNG lọc xoá (cách agent đếm)", agg("support_waiting_messages", filters=waiting))
    await c.q(k, "tin nhắn status=waiting theo cờ nhân viên đã xoá / khách đã xoá", agg(
        "support_waiting_messages", dims=["staff_deleted_at", "customer_deleted_at"], filters=waiting, totals=True))
    await c.q(k, "nội dung tin nhắn status=waiting, không lọc xoá", lst(
        "support_waiting_messages",
        ["title", "content", "status", "created_at", "assigned_to", "staff_deleted_at", "customer_deleted_at"],
        waiting, order=[{"field": "created_at", "dir": "desc"}], limit=20))
    await c.q(k, "tin nhắn theo trạng thái, không lọc xoá", agg(
        "support_waiting_messages", dims=["status"], totals=True))


async def k19(c: Ctx, k: str, new_customer_ids: list[str]) -> None:
    await c.q(k, "phiếu đang mở theo người xử lý hiện tại", agg(
        "support_assignments", dims=["assigned_to.username"],
        filters=[flt("is_current", "eq", "true"), flt("case_id.status", "in", OPEN_STATUSES)],
        order=[{"field": "count", "dir": "desc"}], totals=True))
    if not new_customer_ids:
        c.queries[k].append({"label": "không lấy được danh sách khách mới tháng này (xem K17)"})
        return
    owner = "case_id.product_item_id.customer_id"
    ids = new_customer_ids[:100]
    await c.q(k, "người được giao phiếu của khách mới tháng này (mọi lần giao)", agg(
        "support_assignments", ["count", f"count_distinct:{owner}"], dims=["assigned_to.username"],
        filters=[flt(owner, "in", ids)], totals=True))
    await c.q(k, "người đang xử lý phiếu của khách mới tháng này", agg(
        "support_assignments", ["count"], dims=["assigned_to.username"],
        filters=[flt(owner, "in", ids), flt("is_current", "eq", "true")], totals=True))
    await c.q(k, "phiếu của khách mới tháng này theo trạng thái", agg(
        "support_cases", dims=["status"], filters=[flt("product_item_id.customer_id", "in", ids)], totals=True))


async def k20(c: Ctx, k: str) -> None:
    got = await c.q(k, "sale đang có khách", agg(
        "customers", dims=["assigned_sales_id.username"], filters=[NOT_SPAM, flt("assigned_sales_id", "not_null")]))
    usernames = column(got, "assigned_sales_id.username")
    if usernames:
        await c.q(k, "họ tên các sale đang có khách", lst(
            "user_profiles", ["user_id.username", "first_name", "last_name"],
            [flt("user_id.username", "in", usernames[:100])]))


async def k21(c: Ctx, k: str) -> None:
    p = c.periods
    month = rng("created_at", p.month_start, p.today)
    ids = await find_staff(c, k, "Vũ")
    for user_id in ids:
        base = [NOT_SPAM, flt("assigned_sales_id", "eq", user_id)]
        await c.q(k, f"khách của {user_id[:8]} tạo tháng này", agg("customers", filters=base, date_range=month))
        await c.q(k, f"khách của {user_id[:8]} gán tháng này", agg(
            "customers", filters=base, date_range=rng("assigned_at", p.month_start, p.today)))
        await c.q(k, f"khách của {user_id[:8]} tổng đang phụ trách", agg("customers", filters=base))
        listed = await c.q(k, f"chi tiết khách của {user_id[:8]} tạo tháng này", lst(
            "customers",
            ["id", "code", "full_name", "company_name", "phone", "email", "address", "source", "customer_type",
             "status_id.name", "created_at", "updated_at", "notes"],
            base, month, order=[{"field": "created_at", "dir": "asc"}]))
        customer_ids = column(listed, "id")
        if customer_ids:
            await c.q(k, "tin nhắn liên hệ (contact_messages) của các khách trên", lst(
                "contact_messages", ["customer_id", "message", "services", "business_field", "created_at"],
                [flt("customer_id", "in", customer_ids)], limit=50))
            await c.q(k, "nguồn của các khách trên", agg(
                "customers", dims=["source"], filters=base, date_range=month, totals=True))


async def collect(c: Ctx) -> None:
    await k01(c, "K01_bao_gia")
    await k02(c, "K02_portal")
    await k03(c, "K03_ticket_cho_gan")
    await k04(c, "K04_hieu")
    await k05(c, "K05_ban_hang")
    await k06(c, "K06_khach_moi_chua_gan")
    await k07(c, "K07_lead_sang_official")
    await k08(c, "K08_lau_chua_lien_he")
    await k09(c, "K09_khach_theo_sale")
    await k10(c, "K10_lost")
    await k11(c, "K11_gop_khach")
    await k12(c, "K12_nhan_vien_sales")
    await k13(c, "K13_admin")
    await k14(c, "K14_phieu_ho_tro")
    await k15(c, "K15_may_ton")
    await k16(c, "K16_tong_khach")
    new_ids = await k17(c, "K17_khach_moi_thang")
    await k18(c, "K18_tin_nhan_cho")
    await k19(c, "K19_ho_tro_khach_moi", new_ids)
    await k20(c, "K20_ten_sale")
    await k21(c, "K21_vu")


def build_output(c: Ctx, today: date) -> dict[str, Any]:
    return {
        "as_of": datetime.now(ZoneInfo(settings.crm_report_timezone or "Asia/Ho_Chi_Minh")).isoformat(timespec="seconds"),
        "today": today.isoformat(),
        "note": "Đáp án chuẩn từ CRM gọi thẳng; chứa dữ liệu khách thật, không commit.",
        "groups": {key: {"turns": list(GROUPS[key]), "queries": c.queries.get(key, [])} for key in GROUPS},
    }


def error_count(output: dict[str, Any]) -> int:
    return sum("error" in q for group in output["groups"].values() for q in group["queries"])


async def run(args: argparse.Namespace) -> int:
    token = os.environ.get("CRM_EVAL_ACCESS_TOKEN", "").strip()
    problems = []
    if not token:
        problems.append("thiếu biến môi trường CRM_EVAL_ACCESS_TOKEN")
    if not settings.crm_api_base_url:
        problems.append("thiếu CRM_API_BASE_URL trong .env")
    if problems:
        print("Chưa chạy được:\n  - " + "\n  - ".join(problems))
        return 2
    tz = ZoneInfo(settings.crm_report_timezone or "Asia/Ho_Chi_Minh")
    today = date.fromisoformat(args.today) if args.today else datetime.now(tz).date()
    ctx = Ctx(CrmReportClient(settings.crm_api_base_url, timeout_s=30.0), token, Periods(today))
    await collect(ctx)
    output = build_output(ctx, today)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(output, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    total = sum(len(group["queries"]) for group in output["groups"].values())
    print(f"Ngày tính 'tháng này': tới {today}. {total} truy vấn, {error_count(output)} lỗi. Đã ghi {out}")
    for key, group in output["groups"].items():
        failed = [q["label"] for q in group["queries"] if "error" in q]
        if failed:
            print(f"  {key}: {len(failed)} lỗi")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--today", help="YYYY-MM-DD; mặc định hôm nay theo CRM_REPORT_TIMEZONE")
    args = parser.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
