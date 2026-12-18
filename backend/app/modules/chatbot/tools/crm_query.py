"""Tool `crm_query`: query CRM Reporting API do LLM tự dựng (danh sách hoặc thống kê, mọi bảng).

Phương án C (quyết định 2026-11-10): câu hỏi quá đa dạng cho catalog cố định, nên LLM chọn
bảng/cột/join theo `crm_schema` và contract của CRM. Dịch vụ AI kiểm tra hình dạng query, chặn
bảng/cột bí mật, đổi preset ngày ra ngày cụ thể (`reporting/raw/compile.py`); CRM dựng SQL
tham số hoá và giới hạn dữ liệu theo token của nhân viên. 400 của CRM trả lại cho LLM
(`crm_query_invalid`) để sửa. Danh sách chạy thêm một query `count` song song để có tổng.
"""

import logging
from dataclasses import replace
from collections.abc import Callable, Collection
from datetime import datetime, tzinfo
from time import perf_counter
from typing import Any, Literal

from pydantic import Field

from app.core.tracing import current_span, set_root, span
from app.modules.chatbot.providers.crm_api import CrmReportClient
from app.modules.chatbot.reporting.dates import stated_years
from app.modules.chatbot.reporting.raw.audit import QueryAudit, QueryOutcome, outcome_of_error
from app.modules.chatbot.reporting.raw.compile import (
    CompiledRaw,
    KnownColumns,
    RawQueryError,
    compile_raw,
    count_of,
    map_rows,
    map_totals,
)
from app.modules.chatbot.reporting.raw import links, paging, provenance, table
from app.modules.chatbot.reporting.raw.policy import (
    column_blocked,
    static_column_type,
    static_relation,
    table_blocked,
)
from app.modules.chatbot.reporting.raw.schema import CrmSchemaCache, compact_type
from app.modules.chatbot.schemas.default import SystemModel
from app.modules.chatbot.schemas.system import (
    ChoiceOption,
    PendingChoice,
    RunState,
    SessionEntity,
    SessionLookup,
    ToolMemory,
    ToolTurnState,
)
from app.modules.chatbot.schemas.system.facts import MAX_CHOICE_OPTIONS, MAX_LIST_ROWS, clip
from app.modules.chatbot.schemas.system.raw_query import MAX_QUERY_OFFSET, RawQuery

from .base import (
    TOOL_CALL_LIMIT,
    TOOL_OUTPUT_TOO_LARGE,
    Progress,
    ToolArgumentError,
    ToolContext,
    ToolOutput,
    ToolRejected,
    ToolSpec,
)
from .crm_common import crm_credential, query_all
from app.util.json_text import to_json
from app.util.timing import elapsed_ms

CRM_QUERY_TOOL_NAME = "crm_query"
IDENTIFIER_UNVERIFIED = "crm_identifier_unverified"   # P4: filter định danh không có nguồn hoặc sai loại (enforce)

logger = logging.getLogger(__name__)

# Chỉ dẫn bước chốt khi còn query bị P4 chặn mà chưa tra lại được: kết quả bị chặn không phải "không có dữ liệu".
IDENTITY_BLOCKED_NOTE = (
    "Một truy vấn bị chặn vì định danh khách/tài khoản/bản ghi chưa xác minh được và chưa được tra lại thành công. "
    "KHÔNG diễn giải thành \"không có dữ liệu\" hay \"bằng 0\". Nói rõ chưa xác định được đúng khách, tài khoản hoặc bản ghi "
    "đang nói tới và hỏi người dùng cho biết thêm (mã, tên đầy đủ); phần đã xác minh vẫn trả lời bình thường."
)

# Trần mỗi lượt (2026-11-12): 4 lần gửi CRM; lần bị compile/validate chặn không tốn lượt CRM nên
# chỉ chịu trần thử tổng (runner áp qua max_calls_per_turn).
MAX_CRM_QUERIES_PER_TURN = 4
MAX_QUERY_ATTEMPTS_PER_TURN = 6
# SCH-1 (2026-11-27): tối đa số bảng tải schema sống dọc đường dẫn khi lần biên dịch đầu báo thiếu quan hệ.
MAX_PATH_SCHEMA_LOADS = 6

CRM_QUERY_DESCRIPTION = (
    "Đọc dữ liệu CRM/ERP (khách hàng, phiếu hỗ trợ, thiết bị, mua hàng, kho, sản xuất, dự án, nhân "
    "viên, ...) trong phạm vi quyền của tài khoản nhân viên, qua Reporting API: danh sách bản ghi "
    "(select) hoặc số liệu (metrics, có thể chia nhóm theo dimensions), filter AND, join fk.cột, "
    "khoảng ngày. Chỉ dùng cột/quan hệ đã thấy trong crm_schema."
)

CRM_QUERY_GUIDE = """Chọn bảng gốc (dataset) theo nghĩa câu hỏi:
- khách hàng, khách mới (created_at), sale phụ trách (assigned_sales_id) → customers; khách tiềm năng từ form → leads; học viên → students.
- phiếu hỗ trợ (đếm, trạng thái, danh sách) → support_cases; ai được giao/đã hỗ trợ bao nhiêu phiếu hoặc khách → support_assignments.
- "bán được", thiết bị giao cho khách → product_ownerships (không có bảng đơn bán hàng); máy cụ thể → product_items; model → products.
- mua hàng → purchase_orders/purchase_requisitions; tồn kho → stock; nhập/xuất kho → goods_receipts/goods_issues/stock_movements.
- nhân viên: họ tên → user_profiles (first_name = tên gọi, last_name = họ và tên đệm; chọn cả hai thì output có full_name hệ thống ghép sẵn "họ tên đệm tên", in họ tên bằng full_name, không tự ghép); tài khoản (username, email, đang hoạt động) → auth_users. Nhân viên theo vai trò (sales, kho, kế toán...) → user_roles: filter role_id.code, metric count_distinct:user_id; hệ thống tự lọc user_id.is_active (tài khoản còn dùng). auth_users gồm cả tài khoản khách và đại lý: không đếm auth_users để trả lời "bao nhiêu nhân viên".
- khách liên hệ về vấn đề gì, hỏi/nhu cầu/dịch vụ quan tâm → contact_messages (filter customer_id eq id khách từ <session_state>/kết quả; select message, services, business_field, created_at; order_by created_at desc) và customers.notes (nội dung form web cũng chép vào đây). KHÔNG kết luận "không có dữ liệu" nếu chưa tra hai nguồn này.
- lịch sử chăm sóc khách của sale (cuộc gọi, ghi chú) → activities; nhật ký sửa khách → customer_logs: không phải nội dung khách liên hệ.

Quy trình:
- Mỗi lượt gọi crm_schema MỘT lần cho mọi bảng cần (bảng gốc + bảng đích của join), kể cả lượt hỏi tiếp (history không giữ schema), rồi crm_query. Không đoán tên cột/quan hệ.
- mode: con số/thống kê → aggregate; danh sách/liệt kê/tìm → list. Cần cả hai thì gọi hai crm_query trong cùng một bước.
- Join: fk.cột theo relations, chỉ đi từ bảng có khoá ngoại sang bảng đích. Thông tin ở bảng con (referenced_by, vd user_roles) thì lấy bảng con làm dataset. Cần tên người/vật tư/khách trong kết quả: chọn hoặc nhóm thẳng cột tên qua join (vd dimensions [assigned_sales_id.username], select [material_id.name]), không lấy UUID rồi gọi thêm query để tra tên.
- Có username hoặc mã: lọc thẳng qua join trong cùng query (vd assigned_sales_id.username eq "<username>", user_id.username eq ...), không tra id trước. KHÔNG BAO GIỜ đặt tên người, tên khách hay mã vào cột uuid.
- Username, mã, UUID chỉ dùng NGUYÊN VĂN từ kết quả tool trong lượt này, <session_state> hoặc chữ nhân viên gõ; không tự suy từ họ tên hay câu trả lời trước, không tự thêm/bỏ phần sau @. Chưa có thì tra user_profiles trước.
- Bản ghi đã nhắc ở lượt trước (vd "tin nhắn 1", "phiếu đó"): có trong <session_state> thì lọc thẳng bằng id đó; không có thì KHÔNG hỏi nhân viên UUID. Lọc lại bằng cột chữ đã thấy trong câu trả lời trước (title, content, code, tên): trên chính bảng đó, hoặc từ bảng con qua quan hệ (vd message_id.content contains "<đoạn chữ>"). tool_invalid_args vì đặt chữ vào cột uuid cũng sửa theo cách này rồi gọi lại.
- Chỉ có TÊN nhân viên (vd "nhân viên Hiếu"): lượt 1 tra user_profiles (select user_id, user_id.username, user_id.is_active, last_name, first_name; filter first_name contains tên đó); đọc kết quả rồi lượt 2 lọc bảng chính bằng cột trỏ tới auth_users, eq user_id vừa nhận. Không gọi song song, không viết giá trị giữ chỗ. Trùng tên: hỏi hiện tại thì bỏ người is_active false, còn nhiều thì hỏi lại (kèm họ tên, username); 0 người: nói không tìm thấy.
- contains không phân biệt hoa thường nhưng PHÂN BIỆT dấu tiếng Việt: giữ đúng chữ người dùng gõ; 0 kết quả với chữ không dấu thì gợi ý gõ có dấu.
- Giá trị trạng thái/loại/vai trò: lấy từ crm_schema (cột:kiểu=a|b|c, known_values, note), so cả giá trị và nhãn; KHÔNG tự dịch hay đoán mã. Không khớp mục nào thì nói không có (kèm danh sách), không trả lời "0". Chưa biết giá trị: aggregate dimensions=[cột], metrics=[count] để xem.
- Ngày: kỳ thời gian luôn đặt ở date_range. Tương đối: preset (today, this_week, this_month, last_month, this_year...). "tháng N": preset=month, month=N (year=null: tháng N gần nhất tính tới hôm nay; câu hỏi nêu năm thì điền year). "năm YYYY": preset=year, year=YYYY. Khoảng ngày tuỳ ý: preset=custom + from_date/to_date (bao gồm cả hai đầu). CHỈ đặt date_range khi câu hỏi nêu một kỳ (hôm nay, tuần này, tháng 10, năm nay...). "hiện tại", "hiện có", "đang có", "tới giờ" hỏi trạng thái bây giờ, không phải kỳ: date_range = null. Điều kiện ngày thứ hai trên cột ngày khác (vd tạo tháng 10 nhưng đóng tháng 11): filter contains "YYYY-MM" trên cột đó; filter ngày kiểu khác bị từ chối. Nhóm theo kỳ: dimensions cột_day/cột_month/cột_year (customers: created_day/created_month/created_year).
- Xoá mềm: CRM tự loại dòng đã xoá; không thêm filter deleted_at, trừ bảng có crm_schema.deleted_at ghi "KẾT THÚC".
- Giờ: thời điểm trong rows là giờ Việt Nam; date_range và cột_day/_month/_year cắt theo ngày UTC (ranh giới 07:00 giờ Việt Nam): chỉ nói khi hỏi một ngày hay khung giờ cụ thể.
- hidden_columns: khoá/bí mật bị ẩn, không truy vấn được; nói rõ là không được phép xem.
- Lỗi: crm_query_invalid, tool_invalid_args → sửa đúng chỗ detail nêu rồi gọi lại; crm_forbidden → không có quyền, nói thẳng, không thử lại; crm_auth_failed → cần đăng nhập lại; crm_unavailable → thu hẹp điều kiện, thử lại một lần.

Đọc output:
- applied.filters có "(mặc định: ...)": điều kiện hệ thống tự thêm (vd không tính khách spam); nêu trong câu trả lời, không tự đặt lại filter đó; cần tính cả phần bị loại thì include_inactive=true. applied.ignored: phần bị bỏ hoặc sửa; kiểm kết quả vẫn đúng ý câu hỏi.
- Chỉ dùng rows đã thấy. returned là số dòng thấy, fetched_rows là số dòng CRM gửi, total là tổng nếu biết. has_more hoặc truncated thì nói rõ chưa đủ. Xem tiếp chỉ khi có next_offset, giữ nguyên truy vấn và dùng đúng offset đó, không tự cộng limit hoặc gọi các trang song song. Có paging_hint thì làm theo. Thống kê: totals là tổng toàn bộ, không phải số nhóm. tool_output_too_large: giảm cột, không kết luận rỗng.
- rows rỗng: không có dữ liệu thỏa điều kiện; kiểm lại filter (tên vào cột uuid? sai giá trị? thừa date_range?) trước khi kết luận.
- Cuối câu trả lời ghi ngắn: bảng, kỳ đã dùng có tháng/năm (vd "tháng 12/2025"), điều kiện lọc chính và giả định nghiệp vụ (vd "bán được" = thiết bị giao cho khách; "nhân viên sales" = người có vai trò sales, tài khoản còn dùng). Không nói "hiện tại" nếu chưa lọc trạng thái hiện tại.
- Chưa hỗ trợ OR/NOT, so sánh >/<, HAVING, join cha → con: tách nhiều query rồi tổng hợp (vd "khách chưa có máy": danh sách khách, rồi product_items dimensions=[customer_id], so hai danh sách khi cả hai không has_more), hoặc nói rõ chưa làm được.
- Không in JSON query hay tên API trừ khi được hỏi."""


class AppliedDateRange(SystemModel):
    field: str
    from_date: str
    to_date: str
    timezone: str


class AppliedRawQuery(SystemModel):
    dataset: str
    mode: Literal["list", "aggregate"]
    filters: list[str]
    date_range: AppliedDateRange | None
    order_by: list[str]
    limit: int
    offset: int
    ignored: list[str] = Field(default_factory=list)


class QueryOutput(ToolOutput):
    size_hint = "Giảm số cột hoặc độ dài trường, giữ điều kiện lọc. Chưa có dòng nào hiển thị."
    applied: AppliedRawQuery
    columns: list[str]
    rows: list[dict[str, Any]] = Field(default_factory=list)
    returned: int
    total: int | None           # danh sách: số bản ghi thỏa điều kiện; thống kê: None
    totals: dict[str, Any] | None = None   # thống kê có dimension: tổng toàn bộ
    has_more: bool
    next_offset: int | None
    # LC-19: danh sách còn trang mà số lần gửi CRM còn lại trong lượt không đủ lấy hết (chỉ có khi has_more).
    pages_left: int | None = None
    crm_queries_left: int | None = None
    paging_hint: str | None = None
    stable_order: bool = Field(default=True, exclude=True)
    page_fingerprint: str = Field(default="", exclude=True)
    page_columns: list[str] = Field(default_factory=list, exclude=True)
    page_started: datetime | None = Field(default=None, exclude=True)
    page_target: int | None = Field(default=None, exclude=True)
    remaining_queries: int | None = Field(default=None, exclude=True)
    verified_filters: list[str] = Field(default_factory=list, exclude=True)
    fetched_rows: int = 0
    visible_rows: int = 0
    omitted_rows: int = 0

    def for_turn(self, state: RunState) -> "QueryOutput":
        turn = state.agent.tool_state(QueryTurnState) if state.agent else None
        if turn is None:
            return self
        return with_paging(self, MAX_CRM_QUERIES_PER_TURN - turn.crm_queries)

    def delivery_metrics(self, *, dropped: bool = False) -> dict[str, int]:
        if dropped:
            return {"fetched_rows": len(self.rows), "visible_rows": 0, "omitted_rows": len(self.rows)}
        return {"fetched_rows": self.fetched_rows, "visible_rows": self.visible_rows,
                "omitted_rows": self.omitted_rows}

    def visible_output(self, payload: dict[str, Any]) -> "QueryOutput":
        return self.model_copy(update={
            **{key: payload[key] for key in ("rows", "returned", "fetched_rows", "visible_rows",
                                            "omitted_rows", "has_more", "next_offset")},
            **{key: payload.get(key) for key in ("pages_left", "crm_queries_left", "paging_hint")},
        })

    def _page(self, kept: int) -> dict[str, Any]:
        fetched = len(self.rows)
        more = kept < fetched or self.has_more
        page = self.model_copy(update={
            "rows": self.rows[:kept], "returned": kept, "fetched_rows": fetched,
            "visible_rows": kept, "omitted_rows": fetched - kept, "has_more": more,
            "next_offset": self.applied.offset + kept if more and kept else None,
        })
        page = with_paging(page, self.remaining_queries)
        if self.page_target and self.applied.offset + kept >= self.page_target:
            page.next_offset = None
            page.pages_left = None
            page.paging_hint = "Đã đủ số dòng được yêu cầu."
        payload = page.model_dump(mode="json")
        for key in ("pages_left", "crm_queries_left", "paging_hint"):
            if payload[key] is None:
                payload.pop(key)
        if kept < fetched:
            payload["truncated"] = True
        return payload

    def to_llm(self, budget_tokens: int, count: Callable[[str], int]) -> dict[str, Any]:
        return self.fit(budget_tokens, count, {})

    def fit(self, budget_tokens: int, count: Callable[[str], int], extra: dict[str, Any]) -> dict[str, Any]:
        """Đo đúng JSON gửi model, kể cả turn_budget. Thử nguyên trang trước."""
        def fits(page: dict[str, Any]) -> bool:
            return count(to_json({**page, **extra})) <= budget_tokens

        full = self._page(len(self.rows))
        if fits(full):
            return full
        best = {"error": TOOL_OUTPUT_TOO_LARGE}
        # Kích thước không tăng đều: thêm dòng có thể làm biến mất paging_hint
        # hoặc thay chỉ dẫn ở trần offset. Tìm nhị phân riêng trong từng khoảng.
        starts = {1, MAX_QUERY_OFFSET + 1 - self.applied.offset}
        if self.total is not None and self.remaining_queries is not None:
            pages = 1 + self.remaining_queries
            starts.add(-(-(self.total - self.applied.offset) // pages))
        high = len(self.rows) - 1
        for start in sorted(starts, reverse=True):
            if not 1 <= start <= high:
                continue
            # Nếu dòng đầu khoảng không vừa, bỏ cả khoảng chỉ sau một phép đo.
            if start != 1:
                candidate = self._page(start)
                if not fits(candidate):
                    high = start - 1
                    continue
                best = candidate
            low = start + 1 if start != 1 else start
            while low <= high:
                kept = (low + high) // 2
                page = self._page(kept)
                if fits(page):
                    best = page
                    low = kept + 1
                else:
                    high = kept - 1
            break
        return best


class QueryTurnState(ToolTurnState):
    """Các lần gọi crm_query trong lượt: lần thử thứ mấy, kết quả từng lần (giám sát việc LLM
    phải sửa query hoặc ra rỗng; chỉ metadata, ghi lên root span)."""

    attempts: int = 0
    crm_queries: int = 0        # lần thật sự gửi CRM (không tính lần bị compile/validate chặn)
    outcomes: list[str] = Field(default_factory=list)
    # P4: bằng chứng định danh từ output crm_query của lượt này (giá trị chữ thường → loại), username, và
    # (dataset:cột) đang bị chặn mà chưa có lần tra lại thành công. Chỉ metadata định danh, không dòng dữ liệu.
    identifier_ids: dict[str, list[str]] = Field(default_factory=dict)
    identifier_usernames: list[str] = Field(default_factory=list)
    identity_blocked: list[str] = Field(default_factory=list)
    # Output list đã gửi LLM, theo tool_call_id; chỉ sống trong lượt, không serialize vào history/trace.
    candidates: dict[str, QueryOutput] = Field(default_factory=dict, exclude=True, repr=False)
    page_claimed: bool = False
    order_repair: bool = False


def identity_final_note(state: RunState) -> str | None:
    """`ToolSpec.final_note`: nhắc khi còn query bị P4 chặn mà chưa tra lại thành công."""
    turn = state.agent.tool_state(QueryTurnState) if state.agent is not None else None
    return IDENTITY_BLOCKED_NOTE if turn is not None and turn.identity_blocked else None


def _begin_attempt(context: ToolContext) -> int:
    state = context.turn_state(QueryTurnState)
    state.attempts += 1
    return state.attempts


def _finish_attempt(context: ToolContext, outcome: QueryOutcome) -> None:
    state = context.turn_state(QueryTurnState)
    state.outcomes = [*state.outcomes, outcome]
    current_span().set(outcome=outcome)
    set_root(crm_query_attempts=state.attempts, crm_query_outcomes=state.outcomes)


def _value_count(value: object) -> int:
    if value is None:
        return 0
    return len(value) if isinstance(value, list) else 1


def query_shape(query: RawQuery) -> dict[str, object]:
    """Thuộc tính trace: bảng, cột, toán tử, số giá trị; không có giá trị filter."""
    date_range = query.date_range
    return {
        "dataset": query.dataset,
        "mode": query.mode,
        "select": list(query.select),
        "dimensions": list(query.dimensions),
        "metrics": list(query.metrics),
        "filters": [f"{item.field} {item.op}" for item in query.filters],
        "filter_value_counts": [str(_value_count(item.value)) for item in query.filters],
        "date_field": date_range.field if date_range else None,
        "date_preset": date_range.preset if date_range else None,
        "include_inactive": query.include_inactive,
        "limit": query.limit,
        "offset": query.offset,
    }


# Tra nhân viên theo tên (guide: "Chỉ có TÊN nhân viên"): cột tên và cột trạng thái tài khoản.
_PERSON_DATASET = "user_profiles"
_NAME_COLUMNS = ("first_name", "last_name")
_ACTIVE_COLUMN = "user_id.is_active"


def query_progress(output: QueryOutput) -> Progress:
    """Tín hiệu cho runner: rỗng khi 0 dòng; mơ hồ khi tra nhân viên theo tên ra hơn một người còn
    hoạt động (guide yêu cầu hỏi lại). Chỉ đọc metadata và cột trạng thái, không đọc giá trị tên."""
    if not output.returned:
        return "empty"
    applied = output.applied
    by_name = any(
        item.split(" ", 2)[:2] in [[column, "contains"] for column in _NAME_COLUMNS]
        for item in applied.filters
    )
    if applied.dataset == _PERSON_DATASET and applied.mode == "list" and by_name:
        active = [row for row in output.rows if row.get(_ACTIVE_COLUMN) is not False]
        if len(active) > 1:
            return "ambiguous"
    return "ok"


# facts (Đợt 1 gói A): chỉ các cột này được ghi vào phiên. Không bao giờ ghi SĐT, email khách, địa chỉ,
# nội dung, ghi chú (danh sách cho phép, không phải danh sách chặn).
_LABEL_COLUMNS = ("full_name", "title", "name", "code")
_KEY_COLUMNS = {"username": ("username", "user_id.username"), "code": ("code",)}
_PERSON_TABLES = {"user_profiles", "auth_users"}
_CUSTOMER_TABLES = {"customers"}


def _row_entity(dataset: str, row: dict[str, Any], ordinal: int | None) -> SessionEntity | None:
    if dataset == "user_profiles":
        record_id, kind, table = row.get("user_id"), "person", "auth_users"
    else:
        kind = "person" if dataset in _PERSON_TABLES else "customer" if dataset in _CUSTOMER_TABLES else "record"
        record_id, table = row.get("id"), dataset
    keys = {
        key: clip(value)
        for key, columns in _KEY_COLUMNS.items()
        # username chỉ là định danh của chính dòng khi bảng là người (bảng khác: username của người join tới)
        if (key != "username" or kind == "person")
        and (value := next((row[column] for column in columns if row.get(column)), None))
    }
    if not record_id and not keys:
        return None
    names = [str(row[column]) for column in ("last_name", "first_name") if row.get(column)]
    label = " ".join(names) or next((str(row[column]) for column in _LABEL_COLUMNS if row.get(column)), "")
    return SessionEntity(
        kind=kind, table=table, id=str(record_id) if record_id else None, keys=keys,
        label=clip(label), ordinal=ordinal, source_tool=CRM_QUERY_TOOL_NAME,
    )


def query_memory(output: QueryOutput) -> ToolMemory:
    """Định danh của các dòng đầu danh sách (kèm vị trí) và tóm tắt lần tra; thống kê chỉ có tóm tắt."""
    applied = output.applied
    columns = [" ".join(item.split(" ", 2)[:2]) for item in applied.filters]   # bỏ giá trị filter
    summary = f"{applied.dataset} {applied.mode}" + (f" lọc {', '.join(columns)}" if columns else "")
    entities: list[SessionEntity] = []
    if applied.mode == "list":
        for index, row in enumerate(output.rows[:MAX_LIST_ROWS], start=1):
            if (entity := _row_entity(applied.dataset, row, index)) is not None:
                entities.append(entity)
    # Số dòng thấy được (đặc biệt số nhóm) không phải tổng số bản ghi của lần tra.
    total = output.total if applied.mode == "list" else None
    return ToolMemory(
        entities=entities,
        lookup=SessionLookup(tool=CRM_QUERY_TOOL_NAME, summary=clip(summary, 200), total=total),
        is_list=applied.mode == "list",
        choice=person_choice(output),
    )


def person_choice(output: QueryOutput) -> PendingChoice | None:
    """LC-20: tra nhân viên theo tên ra nhiều người còn hoạt động (`ambiguous`) → các lựa chọn để hỏi lại.

    Nhãn là họ tên ("họ tên đệm tên"), key là username (hoặc user_id khi thiếu); không ghi email hay SĐT.
    """
    if query_progress(output) != "ambiguous":
        return None
    options: list[ChoiceOption] = []
    for row in output.rows:
        if row.get(_ACTIVE_COLUMN) is False:
            continue
        key = row.get("user_id.username") or row.get("user_id")
        if not key:
            continue
        names = [str(row[column]) for column in ("last_name", "first_name") if row.get(column)]
        label = " ".join(names) or str(key)
        options.append(ChoiceOption(n=len(options) + 1, label=clip(label), key=clip(str(key))))
        if len(options) >= MAX_CHOICE_OPTIONS:
            break
    if len(options) < 2:
        return None
    return PendingChoice(kind="person", source_tool=CRM_QUERY_TOOL_NAME, options=options)


def build_crm_query_tool(
    client: CrmReportClient,
    cache: CrmSchemaCache,
    *,
    tz: tzinfo,
    timeout_s: float = 20.0,
    audit: QueryAudit | None = None,
    identifier_guard: Literal["off", "log", "enforce"] = "off",
    pagination_guard: Literal["off", "log", "enforce"] = "off",
    pagination_ttl_s: int = 600,
    deterministic_tables: bool = False,
    deep_links: bool = False,
    link_base: str = "",
) -> ToolSpec:
    """audit: ghi cả giá trị query (sau cờ CRM_QUERY_AUDIT_LOG); None = tắt.

    identifier_guard (P4): off = không kiểm; log = ghi vi phạm vào audit/trace, không chặn; enforce = chặn.
    deep_links: link `crm:<bảng>/<id>` trong câu trả lời thành đường dẫn CRM tương đối (`reporting/raw/links.py`);
    bằng chứng P4 vẫn được ghi kể cả khi identifier_guard = off. link_base: origin ERP ghép trước đường dẫn."""
    audit = audit or QueryAudit(enabled=False)
    enforce = pagination_guard == "enforce"

    def relation_target(table: str, column: str) -> str | None:
        """Bảng đích của khoá ngoại: schema sống đã cache (nếu có) trước, rồi index tĩnh."""
        live = cache.cached(table)
        if live is not None and column in live.relations:
            return live.relations[column]
        return static_relation(table, column)

    def column_type(table: str, column: str) -> str | None:
        """Kiểu gọn của cột: schema sống đã cache (nếu có) trước, rồi index tĩnh."""
        live = cache.cached(table)
        if live is not None and column in live.columns:
            return compact_type(live.columns[column])
        return static_column_type(table, column)

    def known_columns(table: str) -> Collection[str] | None:
        """Chỉ schema sống đã cache: index tĩnh có thể lệch CRM (13 bảng), dùng nó sẽ chặn nhầm cột thật."""
        live = cache.cached(table)
        return live.columns.keys() if live is not None else None

    def identifier_evidence(state: RunState, turn: QueryTurnState) -> provenance.Evidence:
        """Bằng chứng định danh: output crm_query của lượt này, facts của phiên, tin nhắn của lượt này."""
        evidence = provenance.Evidence(
            ids={value: set(kinds) for value, kinds in turn.identifier_ids.items()},
            usernames=set(turn.identifier_usernames),
        )
        conversation = state.context.conversation.state if state.context is not None else None
        evidence.merge(provenance.facts_evidence(
            conversation.facts if conversation is not None else None, state.principal.acting_user_id,
        ))
        evidence.merge(provenance.text_evidence(state.input.message.text or ""))
        return evidence

    async def load_path_schemas(arguments: RawQuery, token: str) -> list[str]:
        """Tải schema sống của các bảng dọc đường dẫn chưa có trong cache; trả tên bảng đã tải.

        Index tĩnh có thể thiếu khoá ngoại mới của CRM (SCH-1): đi từng đoạn khoá ngoại, tải bảng hiện tại,
        lấy bảng đích từ quan hệ sống. Không tải bảng bị chặn; lỗi tải bỏ qua (CRM tự kiểm ở /reports/query).
        """
        loaded: list[str] = []
        for path in query_paths(arguments):
            table = arguments.dataset
            for segment in path.split(".")[:-1]:
                if cache.cached(table) is None:
                    if len(loaded) >= MAX_PATH_SCHEMA_LOADS:
                        return loaded
                    try:
                        await cache.table(table, token)
                    except Exception:    # noqa: BLE001
                        logger.info("crm_query path schema load failed table=%s", table)
                        break
                    loaded.append(table)
                target = relation_target(table, segment)
                if target is None or column_blocked(table, segment) or table_blocked(target):
                    break
                table = target
        return loaded

    def on_invalid_args(arguments_raw: str, detail: str, context: ToolContext) -> None:
        """Argument LLM gửi không validate được (không tới run): vẫn tính một lần thử."""
        attempt = _begin_attempt(context)
        _finish_attempt(context, "invalid_args")
        logger.info("crm_query invalid args attempt=%d", attempt)
        audit.record(
            request_id=context.parent_state.request_context.request_id,
            tool_call_id=context.tool_call_id, attempt=attempt, phase="invalid_args",
            outcome="invalid_args", arguments_raw=arguments_raw,
            error_code="tool_invalid_args", error_detail=detail,
        )

    async def run(arguments: RawQuery, context: ToolContext) -> QueryOutput:
        state = context.parent_state
        attempt = _begin_attempt(context)
        token, credential = crm_credential(state.principal)
        current_span().set(credential_source=credential, attempt=attempt, **query_shape(arguments))
        if not token:
            logger.warning("crm_query rejected: no acting user")
            _finish_attempt(context, "crm_error")
            raise ToolRejected("crm_user_missing", "no CRM user is attached to this conversation")
        common = {
            "request_id": state.request_context.request_id,
            "tool_call_id": context.tool_call_id,
            "attempt": attempt,
            "arguments": arguments.model_dump(mode="json"),
        }
        years = stated_years(_user_texts(state), state.request_context.received_at, tz)
        text = state.input.message.text
        turn = context.turn_state(QueryTurnState)
        prior = None
        started = state.request_context.received_at
        if deterministic_tables and arguments.mode == "list" and paging.list_request(text):
            arguments = paging.contact_columns(text, arguments)

        def compile_now(columns: KnownColumns | None) -> CompiledRaw:
            return compile_raw(
                arguments, now=started, tz=tz,
                relation_target=relation_target, column_type=column_type,
                stated_years=years, known_columns=columns,
            )

        try:
            if pagination_guard != "off":
                try:
                    prepared, previous = paging.prepare(state, arguments, pagination_ttl_s)
                    if prepared.offset != arguments.offset:
                        current_span().set(pagination_adjusted=True)
                    if enforce:
                        arguments, prior = prepared, previous
                        if prior:
                            started = prior.started_at
                except RawQueryError:
                    current_span().set(pagination_rejected=True)
                    if enforce:
                        raise
            # Lỗi hình dạng, bảng/cột bị chặn, sai kiểu giá trị: chặn trước, không gọi CRM lần nào.
            try:
                compiled = compile_now(None)
            except RawQueryError as error:
                # Thiếu quan hệ theo index tĩnh có thể do CRM đã thêm khoá ngoại (SCH-1): tải schema sống
                # dọc đường dẫn rồi biên dịch lại một lần; không tải được gì mới thì giữ lỗi cũ.
                if "has no relation" not in str(error):
                    raise
                loaded = await load_path_schemas(arguments, token)
                if not loaded:
                    raise
                current_span().set(path_schemas=loaded)
                compiled = compile_now(None)
            # Rồi kiểm tên cột theo schema sống của bảng gốc (cache dùng chung), kể cả khi LLM không
            # gọi crm_schema hoặc gọi song song (LC-4). Lỗi lấy schema không chặn query: CRM tự kiểm.
            if cache.cached(arguments.dataset) is None:
                try:
                    await cache.table(arguments.dataset, token)
                except Exception:        # noqa: BLE001
                    logger.info("crm_query schema prefetch failed dataset=%s", arguments.dataset)
            compiled = compile_now(known_columns)
            if deterministic_tables and compiled.mode == "list" and paging.list_request(text):
                # ID vẫn có trong body để phân trang, không đi vào output, facts hoặc bảng khi chỉ là khóa phụ.
                # Có link CRM: giữ id trong output để dựng link từng dòng, bảng vẫn không hiện cột id.
                if ("id" in compiled.columns and paging.matches_subject(text, arguments.dataset)
                        and paging.hide_key(text, prior)
                        and not (deep_links and arguments.dataset in links.ROUTES)):
                    if len(compiled.columns) == 1:
                        raise RawQueryError("Chọn ít nhất một cột hiển thị ngoài khóa phụ id.")
                    compiled = replace(compiled, columns=tuple(k for k in compiled.columns if k != "id"))
            if enforce and compiled.mode == "list":
                if prior and (not compiled.stable_order or paging.fingerprint(state, compiled) != prior.fingerprint):
                    raise RawQueryError("Điều kiện hoặc thứ tự đã thay đổi. Không xem tiếp bằng truy vấn này.")
                if compiled.offset and not compiled.stable_order:
                    raise RawQueryError("Không thể dùng offset khi thiếu khóa sắp xếp ổn định.")
                if not compiled.stable_order and paging.list_request(text) and not turn.order_repair:
                    turn.order_repair = True
                    raise RawQueryError("Thiếu chỗ cho khóa phân trang. Giảm cột không bắt buộc (tối đa 11 "
                                        "với khóa đơn), giữ các trường người dùng yêu cầu và thứ tự sắp xếp.")
                if prior:
                    if turn.page_claimed:
                        raise RawQueryError("Chỉ được lấy một trang tiếp theo mỗi lượt.")
                    turn.page_claimed = True
                    current_span().set(pagination_verified=True, effective_offset=compiled.offset)
        except RawQueryError as error:
            _finish_attempt(context, "rejected")
            logger.info(
                "crm_query rejected attempt=%d dataset=%s detail=%s", attempt, arguments.dataset, error,
            )
            audit.record(
                **common, phase="rejected", outcome="rejected",
                error_code="tool_invalid_args", error_detail=str(error),
            )
            raise ToolArgumentError(str(error)) from None
        turn = context.turn_state(QueryTurnState)
        guard_checks: list[str] = []
        violated: set[str] = set()
        if identifier_guard != "off":
            violations = provenance.check_filters(
                arguments.filters, arguments.dataset, identifier_evidence(state, turn), relation_target, column_type,
            )
            guard_checks = [item.label() for item in violations]
            violated = {f"{arguments.dataset}:{item.field}" for item in violations}
            if violations:
                # Chỉ tên cột, vị trí và lý do: không có giá trị filter.
                current_span().set(identifier_violations=guard_checks, identifier_mode=identifier_guard)
                set_root(crm_identifier_violations=[*guard_checks][:10], crm_identifier_mode=identifier_guard)
            if violations and identifier_guard == "enforce":
                detail = provenance.describe(violations)
                turn.identity_blocked = [*dict.fromkeys([*turn.identity_blocked, *violated])]
                _finish_attempt(context, "rejected")
                logger.info("crm_query identifier blocked attempt=%d dataset=%s checks=%s", attempt, arguments.dataset, guard_checks)
                audit.record(
                    **common, phase="rejected", outcome="rejected", error_code=IDENTIFIER_UNVERIFIED,
                    error_detail=detail, identifier_check=guard_checks,
                )
                raise ToolRejected(IDENTIFIER_UNVERIFIED, detail)
        date_from = compiled.date_range["from"] if compiled.date_range else None
        date_to = compiled.date_range["to"] if compiled.date_range else None
        # Ngày đã đổi ra và phần bị bỏ qua không phải PII: luôn vào span để thấy LLM hiểu sai contract.
        current_span().set(ignored=list(compiled.ignored), date_from=date_from, date_to=date_to)
        sent = {
            **common,
            "phase": "sent",
            "body": compiled.body,
            "count_body": compiled.count_body,
            "ignored": list(compiled.ignored),
            "date_from": date_from,
            "date_to": date_to,
            "identifier_check": guard_checks or None,
        }
        if turn.crm_queries >= MAX_CRM_QUERIES_PER_TURN:
            detail = f"crm_query allows at most {MAX_CRM_QUERIES_PER_TURN} CRM queries per turn"
            _finish_attempt(context, "rejected")
            audit.record(**common, phase="rejected", outcome="rejected",
                         error_code=TOOL_CALL_LIMIT, error_detail=detail)
            raise ToolRejected(TOOL_CALL_LIMIT, detail)
        turn.crm_queries += 1       # tăng trước khi chờ CRM: call song song cùng bước đếm đúng
        bodies = [compiled.body, *([compiled.count_body] if compiled.count_body else [])]
        started_at = perf_counter()
        try:
            with span("query.fetch", "internal", dataset=arguments.dataset, queries=len(bodies)):
                pages = await query_all(client, bodies, token, on_invalid="invalid")
        except ToolRejected as error:
            failed = outcome_of_error(error.code)
            _finish_attempt(context, failed)
            audit.record(
                **sent, outcome=failed, error_code=error.code, error_detail=error.detail,
                latency_ms=elapsed_ms(started_at),
            )
            raise
        output = _output(compiled, arguments.dataset, tz, pages[0].rows, pages[0].totals,
                         pages[1].rows if len(pages) > 1 else None)
        if compiled.mode == "list" and (enforce or deterministic_tables):
            if prior and prior.total is not None and output.total is not None and prior.total != output.total:
                _finish_attempt(context, "rejected")
                detail = "Tổng dữ liệu CRM đã thay đổi. Hãy mở lại danh sách từ đầu."
                audit.record(**sent, outcome="rejected", error_code="tool_invalid_args", error_detail=detail)
                raise ToolArgumentError(detail)
            output.page_fingerprint = paging.fingerprint(state, compiled)
            output.page_columns = list(compiled.columns)
            if (deep_links and arguments.dataset in links.ROUTES and "id" in compiled.columns
                    and paging.matches_subject(text, arguments.dataset) and paging.hide_key(text, prior)
                    and len(compiled.columns) > 1):
                output.page_columns.remove("id")
            output.page_started = started
            if enforce:
                output.page_target = prior.target if prior else (None if compiled.offset else paging.requested_size(text))
        # Đọc sau khi chờ CRM: call song song cùng bước đã tăng bộ đếm, nên số còn lại là số thật.
        output = with_paging(output, MAX_CRM_QUERIES_PER_TURN - turn.crm_queries)
        if output.paging_hint:
            current_span().set(pages_left=output.pages_left, crm_queries_left=output.crm_queries_left)
        outcome: QueryOutcome = "ok" if output.returned else "empty"
        if identifier_guard != "off":
            sent_keys = {f"{arguments.dataset}:{item.field}" for item in arguments.filters}
            output.verified_filters = sorted(sent_keys - violated)
        _finish_attempt(context, outcome)
        current_span().set(returned=output.returned, total=output.total, has_more=output.has_more)
        logger.info(
            "crm_query done attempt=%d outcome=%s credential=%s dataset=%s mode=%s returned=%d "
            "total=%s has_more=%s ignored=%s",
            attempt, outcome, credential, arguments.dataset, compiled.mode, output.returned,
            output.total, output.has_more, ",".join(compiled.ignored) or "-",
        )
        audit.record(
            **sent, outcome=outcome, returned=output.returned, total=output.total,
            latency_ms=elapsed_ms(started_at),
        )
        return output

    def on_visible(state: RunState, call_id: str, output: QueryOutput) -> None:
        assert state.agent is not None
        turn = state.agent.ensure_tool_state(QueryTurnState)
        if deterministic_tables and output.applied.mode == "list" and output.returned and query_progress(output) == "ok":
            turn.candidates[call_id] = output
        if identifier_guard == "off" and not deep_links:
            return
        _remember_identifiers(turn, provenance.rows_evidence(
            output.applied.dataset, output.columns, output.rows, relation_target, column_type,
        ))
        # Query đã gửi không còn vi phạm ở các cột này: điều bị chặn trước đó coi như đã tra lại.
        turn.identity_blocked =[key for key in turn.identity_blocked if key not in output.verified_filters]

    def answer_from_context(state: RunState) -> str | None:
        text = state.input.message.text
        if table.position(text) is None or not state.context or not state.context.conversation.state.crm_page:
            return None
        page = paging.previous(state, pagination_ttl_s)
        if not page:
            return "Không thể xác nhận bảng đã hiển thị. Vui lòng mở lại danh sách."
        assert state.agent is not None
        state.agent.next_page = page
        return table.recall(state, page, text)

    def turn_guide(state: RunState) -> str:
        text = state.input.message.text
        if not paging.list_request(text):
            return ""
        hints = []
        if enforce:
            hints.append("Danh sách: để chỗ cho khóa phụ, chọn tối đa 11 cột nếu khóa đơn; giữ cột được yêu cầu. "
                         "Backend tự thêm khóa id khi cần, không chọn id hay order_by id trừ khi người dùng muốn hiển thị. "
                         "Mỗi lượt chỉ lấy một trang, không tự tính offset.")
            if "đầy đủ" in text.lower() and "khách" in text.lower() and not paging.continuing(text):
                hints.append("Hồ sơ khách đầy đủ mặc định dùng code, full_name, company_name, email, phone, "
                             "main_phone, website, source, assigned_sales_id.username, created_at, updated_at. "
                             "Tránh UUID nội bộ khi không được hỏi.")
            if paging.continuing(text):
                page = paging.previous(state, pagination_ttl_s)
                if not page or page.status != "ready":
                    return "Không có trang an toàn để xem tiếp. Không gọi lại, đề nghị mở danh sách mới."
                hints.append(f"Gọi crm_query list {page.dataset}, giữ nguyên bộ lọc và thứ tự {page.order}, "
                             f"offset={page.next_offset}. Backend khôi phục các cột của trang trước.")
        if deterministic_tables and paging.matches_subject(text):
            hints.append("Phải gọi crm_query trước. Chỉ sau khi nhận kết quả, backend sẽ dựng bảng, "
                         "không chép lại dữ liệu. Email và điện thoại của khách là email, phone.")
        return " ".join(hints)

    def table_candidate(state: RunState) -> tuple[str, QueryOutput] | None:
        """Kết quả duy nhất backend được tự dựng thành bảng. delivery_note và compose dùng chung
        để không bảo LLM trả [[CRM_TABLE]] khi compose sẽ không dựng bảng."""
        turn = state.agent.tool_state(QueryTurnState) if state.agent else None
        text = state.input.message.text
        if not (turn and deterministic_tables and paging.list_request(text) and len(turn.candidates) == 1):
            return None
        call_id, result = next(iter(turn.candidates.items()))
        # Còn kết quả thành công khác (ngoài crm_schema) thì không biết nguồn nào là câu trả lời.
        competing = any(step.kind == "tool" and step.status == "ok" and step.name != "crm_schema"
                        and step.tool_call_id != call_id for step in state.agent.steps)
        # Bảng trung gian (vd tra nhân viên để lọc khách) không phải đối tượng người dùng hỏi.
        selected = paging.matches_subject(text, result.applied.dataset)
        if competing or turn.identity_blocked or not result.page_started or not selected:
            return None
        return call_id, result

    def delivery_note(state: RunState) -> str:
        if table_candidate(state) is None:
            return ""
        return ("Bảng đã sẵn sàng. Nếu đủ dữ liệu cho trang này chỉ trả [[CRM_TABLE]]. "
                "Backend tự trình bày toàn bộ dòng đã nhận và ghi rõ còn trang. Không sao chép bảng.")

    def requires_attempt(state: RunState) -> bool:
        if not paging.continuing(state.input.message.text):
            return False
        page = paging.previous(state, pagination_ttl_s)
        return page is not None and page.status == "ready"

    def compose(state: RunState, answer: str) -> str:
        assert state.agent is not None
        turn = state.agent.tool_state(QueryTurnState)
        text = state.input.message.text
        if (candidate := table_candidate(state)) is not None:
            _, result = candidate
            page = paging.make_page(
                state, dataset=result.applied.dataset, columns=result.page_columns, order=result.applied.order_by,
                fingerprint=result.page_fingerprint, offset=result.applied.offset, count=result.returned,
                total=result.total, more=result.has_more, stable=result.stable_order,
                target=result.page_target, started=result.page_started, page_size=result.applied.limit,
            )
            # Link từng dòng dựng từ id của chính dòng output, không qua LLM nên không cần kiểm P4.
            link = (lambda row: links.route(result.applied.dataset, row.get("id"), link_base)) if deep_links else None
            response = table.render(result, page, can_continue=enforce, link=link)
            if enforce:
                page.table_digest = paging.table_digest(state, response)
                page.signature = paging.sign_page(state, page)
                state.agent.next_page = page
            set_root(displayed_rows=page.displayed_rows, page_status=page.status,
                     display_offset=page.offset, table_rendered=True)
            return response
        if enforce and paging.continuing(text):
            page = paging.previous(state, pagination_ttl_s)
            if page and page.status == "end":
                return "Đã hết danh sách hoặc đã hiển thị đủ số dòng yêu cầu."
            return "Không thể xác nhận trang kế tiếp an toàn. Vui lòng mở lại danh sách từ đầu."
        if enforce and not turn and state.agent.answered_without_tools:
            if "danh sách" in text.lower() and not paging.list_request(text):
                state.agent.next_page = paging.previous(state, pagination_ttl_s)
        if deterministic_tables and "[[CRM_TABLE]]" in answer:
            return "Chưa xác định được một bảng kết quả duy nhất. Vui lòng chọn lại danh sách cần xem."
        return answer

    def compose_links(state: RunState, answer: str) -> str:
        """Bảng/trang trước (compose), rồi đổi `crm:` thành đường dẫn đã kiểm P4. Cờ tắt thì chỉ bỏ link `crm:`."""
        if enforce or deterministic_tables:
            answer = compose(state, answer)
        assert state.agent is not None
        turn = state.agent.tool_state(QueryTurnState) or QueryTurnState()
        answer, report = links.resolve(
            answer, lambda: identifier_evidence(state, turn), enabled=deep_links, base=link_base,
        )
        if report.built or report.dropped:
            set_root(**report.trace())
        return answer

    return ToolSpec(
        name=CRM_QUERY_TOOL_NAME,
        description=CRM_QUERY_DESCRIPTION,
        input_model=RawQuery,
        output_model=QueryOutput,
        run=run,
        guide=CRM_QUERY_GUIDE + ("\n\n" + links.GUIDE if deep_links else ""),
        read_only=True,
        concurrency_safe=True,
        max_calls_per_turn=MAX_QUERY_ATTEMPTS_PER_TURN,
        timeout_s=timeout_s,
        on_invalid_args=on_invalid_args,
        progress=query_progress,
        remember=query_memory,
        on_visible=on_visible if identifier_guard != "off" or deterministic_tables or deep_links else None,
        turn_guide=turn_guide if enforce or deterministic_tables else None,
        answer_from_context=answer_from_context if enforce and deterministic_tables else None,
        requires_attempt=requires_attempt if enforce else None,
        delivery_note=delivery_note if deterministic_tables else None,
        # Luôn chạy compose_links: cờ link tắt vẫn bỏ link `crm:` sót lại (vd lịch sử khi cờ đang bật).
        compose_answer=compose_links,
        final_note=identity_final_note,
        # 400 của query do LLM dựng (cột/quan hệ sai): sửa được như tool_invalid_args. Định danh bị P4 chặn
        # cũng sửa được bằng cách tra lại định danh đúng.
        repairable_errors=frozenset({"tool_invalid_args", "crm_query_invalid", IDENTIFIER_UNVERIFIED}),
    )


def _remember_identifiers(turn: QueryTurnState, evidence: provenance.Evidence) -> None:
    """Gộp bằng chứng định danh của một output vào state của lượt (có trần)."""
    for value, kinds in evidence.ids.items():
        if value not in turn.identifier_ids and len(turn.identifier_ids) >= provenance.MAX_EVIDENCE:
            continue
        turn.identifier_ids[value] = sorted({*turn.identifier_ids.get(value, []), *kinds})
    known = set(turn.identifier_usernames)
    for name in sorted(evidence.usernames - known):
        if len(turn.identifier_usernames) < provenance.MAX_EVIDENCE:
            turn.identifier_usernames.append(name)


def query_paths(query: RawQuery) -> list[str]:
    """Mọi đường dẫn cột của query (select, dimensions, cột của metric, filters, date_range, order_by)."""
    paths = [*query.select, *query.dimensions]
    paths += [metric.split(":", 1)[1] for metric in query.metrics if ":" in metric]
    paths += [item.field for item in query.filters]
    if query.date_range is not None:
        paths.append(query.date_range.field)
    paths += [item.field for item in query.order_by]
    return list(dict.fromkeys(path for path in paths if "." in path))


PAGING_HINT = (
    "Còn {rows_left} dòng ({pages_left} trang) nhưng lượt chỉ còn {queries_left} lần gửi CRM. "
    "Dừng phân trang, dùng aggregate để đếm hoặc nêu rõ danh sách chưa đủ."
)


def with_paging(output: QueryOutput, queries_left: int | None) -> QueryOutput:
    """LC-19: ước lượng từ số dòng thực sự đọc được. Không phát offset đứng yên hoặc vượt trần."""
    remaining = max(queries_left, 0) if queries_left is not None else None
    page = output.model_copy(update={
        "remaining_queries": remaining, "pages_left": None, "crm_queries_left": None, "paging_hint": None,
    })
    if not page.has_more:
        return page
    page.crm_queries_left = remaining
    cursor = page.applied.offset + page.returned
    if not page.returned or not page.stable_order or cursor > MAX_QUERY_OFFSET:
        page.next_offset = None
        page.paging_hint = "Không thể xem tiếp an toàn. Thu hẹp bộ lọc hoặc giảm số cột và khóa sắp xếp."
        return page
    page.next_offset = cursor
    if page.total is not None:
        rows_left = max(page.total - cursor, page.omitted_rows)
        page.pages_left = -(-rows_left // page.returned)
        if remaining is not None and page.pages_left > remaining:
            page.paging_hint = PAGING_HINT.format(
                rows_left=rows_left, pages_left=page.pages_left, queries_left=remaining,
            )
    elif remaining == 0:
        page.paging_hint = "Đã hết lượt gửi CRM. Nêu rõ chưa xác nhận đủ dữ liệu."
    return page


FULL_NAME_COLUMN = "full_name"


def with_full_names(columns: list[str], rows: list[dict[str, Any]]) -> tuple[list[str], list[dict[str, Any]]]:
    """LC-18: thêm cột họ tên ghép sẵn theo thứ tự Việt Nam (last_name = họ và tên đệm, rồi first_name).

    Mỗi cặp `<tiền tố>first_name` + `<tiền tố>last_name` cùng được chọn (vd `first_name`/`last_name` của
    user_profiles, hay qua join) sinh `<tiền tố>full_name` ngay sau cặp đó, để LLM không tự ghép đảo thứ tự.
    Bỏ qua khi query đã chọn cột cùng tên (vd customers.full_name là cột thật).
    """
    added: dict[str, tuple[str, str]] = {}
    for column in columns:
        if not column.endswith("last_name"):
            continue
        prefix = column[: -len("last_name")]
        if prefix and not prefix.endswith("."):
            continue
        first, target = f"{prefix}first_name", f"{prefix}{FULL_NAME_COLUMN}"
        if first in columns and target not in columns:
            added[target] = (column, first)
    if not added:
        return columns, rows
    ordered: list[str] = []
    for column in columns:
        ordered.append(column)
        for target, pair in added.items():
            if column == max(pair, key=columns.index):      # sau cột thứ hai của cặp
                ordered.append(target)
    named = []
    for row in rows:
        row = dict(row)
        for target, (last, first) in added.items():
            parts = [str(row[key]).strip() for key in (last, first) if row.get(key) not in (None, "")]
            row[target] = " ".join(part for part in parts if part) or None
        named.append(row)
    return ordered, named


def _output(
    compiled: CompiledRaw,
    dataset: str,
    tz: tzinfo,
    rows: list[dict[str, Any]],
    totals: dict[str, Any] | None,
    count_rows: list[dict[str, Any]] | None,
) -> QueryOutput:
    columns, items = with_full_names(list(compiled.columns), map_rows(compiled.columns, rows[:compiled.limit], tz))
    returned = len(items)
    if compiled.mode == "list":
        total = count_of(count_rows or [])
        if total is not None and (total < 0 or (returned and total < compiled.offset + returned)):
            total = None  # count và select chạy riêng, dữ liệu có thể thay đổi giữa hai lần đọc
        has_more = compiled.offset + returned < total if total is not None else returned >= compiled.limit
    else:
        total = None
        has_more = bool(compiled.body.get("dimensions")) and returned >= compiled.limit
    date_range = None
    if compiled.date_range is not None:
        date_range = AppliedDateRange(
            field=compiled.date_range["field"], from_date=compiled.date_range["from"],
            to_date=compiled.date_range["to"], timezone=str(tz),
        )
    order_by = [f"{item['field']} {item['dir']}" for item in compiled.body.get("order_by", [])]
    return QueryOutput(
        applied=AppliedRawQuery(
            dataset=dataset, mode=compiled.mode, filters=list(compiled.filters), date_range=date_range,
            order_by=order_by, limit=compiled.limit, offset=compiled.offset, ignored=list(compiled.ignored),
        ),
        columns=columns,
        rows=items,
        returned=returned,
        fetched_rows=returned,
        visible_rows=returned,
        stable_order=compiled.stable_order,
        total=total,
        totals=map_totals(compiled.columns, totals),
        has_more=has_more,
        next_offset=compiled.offset + returned if has_more and returned else None,
    )


def _user_texts(state: RunState) -> list[str]:
    """Câu hỏi hiện tại và các lượt người dùng trước (năm có thể nêu ở lượt trước: "trong số đó...")."""
    texts = [state.input.message.text or ""]
    if state.context is not None:
        texts += [item.content for item in state.context.conversation.history if item.role == "user"]
    return texts


__all__ = ["CRM_QUERY_TOOL_NAME", "QueryOutput", "QueryTurnState", "build_crm_query_tool"]
