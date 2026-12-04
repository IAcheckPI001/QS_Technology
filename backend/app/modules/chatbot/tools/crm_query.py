"""Tool `crm_query`: query CRM Reporting API do LLM tự dựng (danh sách hoặc thống kê, mọi bảng).

Phương án C (quyết định 2026-11-10): câu hỏi quá đa dạng cho catalog cố định, nên LLM chọn
bảng/cột/join theo `crm_schema` và contract của CRM. Dịch vụ AI kiểm tra hình dạng query, chặn
bảng/cột bí mật, đổi preset ngày ra ngày cụ thể (`reporting/raw/compile.py`); CRM dựng SQL
tham số hoá và giới hạn dữ liệu theo token của nhân viên. 400 của CRM trả lại cho LLM
(`crm_query_invalid`) để sửa. Danh sách chạy thêm một query `count` song song để có tổng.
"""

import json
import logging
from collections.abc import Callable, Collection
from datetime import tzinfo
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
from app.modules.chatbot.reporting.raw import provenance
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
from app.modules.chatbot.schemas.system.raw_query import RawQuery

from .base import (
    TOOL_CALL_LIMIT,
    TRUNCATION_MARGIN_TOKENS,
    Progress,
    ToolArgumentError,
    ToolContext,
    ToolOutput,
    ToolRejected,
    ToolSpec,
)
from .crm_common import crm_credential, query_all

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
- Danh sách: nêu total; has_more thì đề nghị xem tiếp (gọi lại với offset = next_offset). Có paging_hint: làm theo, không gửi thêm trang (kể cả song song) vì crm_queries_left không đủ cho pages_left. Thống kê: totals là tổng toàn bộ.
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

    def to_llm(self, budget_tokens: int, count: Callable[[str], int]) -> dict[str, Any]:
        """Giữ phần mô tả; bỏ dòng cuối tới khi vừa budget."""
        payload = self.model_dump(mode="json")
        for key in ("pages_left", "crm_queries_left", "paging_hint"):
            if payload.get(key) is None:
                payload.pop(key, None)
        rows = payload["rows"]
        budget = budget_tokens - TRUNCATION_MARGIN_TOKENS
        kept = len(rows)
        while kept and count(_j({**payload, "rows": rows[:kept]})) > budget:
            kept -= 1
        if kept < len(rows):
            payload["rows"] = rows[:kept]
            payload["truncated"] = True
            payload["omitted_rows"] = len(rows) - kept
        return payload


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
    total = output.total if output.total is not None else output.returned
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
) -> ToolSpec:
    """audit: ghi cả giá trị query (sau cờ CRM_QUERY_AUDIT_LOG); None = tắt.

    identifier_guard (P4): off = không kiểm; log = ghi vi phạm vào audit/trace, không chặn; enforce = chặn."""
    audit = audit or QueryAudit(enabled=False)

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

        def compile_now(columns: KnownColumns | None) -> CompiledRaw:
            return compile_raw(
                arguments, now=state.request_context.received_at, tz=tz,
                relation_target=relation_target, column_type=column_type,
                stated_years=years, known_columns=columns,
            )

        try:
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
                latency_ms=_elapsed_ms(started_at),
            )
            raise
        output = _output(compiled, arguments.dataset, tz, pages[0].rows, pages[0].totals,
                         pages[1].rows if len(pages) > 1 else None)
        # Đọc sau khi chờ CRM: call song song cùng bước đã tăng bộ đếm, nên số còn lại là số thật.
        output = with_paging(output, MAX_CRM_QUERIES_PER_TURN - turn.crm_queries)
        if output.paging_hint:
            current_span().set(pages_left=output.pages_left, crm_queries_left=output.crm_queries_left)
        outcome: QueryOutcome = "ok" if output.returned else "empty"
        if identifier_guard != "off":
            _remember_identifiers(turn, provenance.rows_evidence(
                arguments.dataset, compiled.columns, output.rows, relation_target, column_type,
            ))
            # Truy vấn đã gửi mà không còn vi phạm ở các cột này: điều đã chặn trước đó coi như được tra lại.
            sent_keys = {f"{arguments.dataset}:{item.field}" for item in arguments.filters}
            turn.identity_blocked = [key for key in turn.identity_blocked if key not in sent_keys or key in violated]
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
            latency_ms=_elapsed_ms(started_at),
        )
        return output

    return ToolSpec(
        name=CRM_QUERY_TOOL_NAME,
        description=CRM_QUERY_DESCRIPTION,
        input_model=RawQuery,
        output_model=QueryOutput,
        run=run,
        guide=CRM_QUERY_GUIDE,
        read_only=True,
        concurrency_safe=True,
        max_calls_per_turn=MAX_QUERY_ATTEMPTS_PER_TURN,
        timeout_s=timeout_s,
        on_invalid_args=on_invalid_args,
        progress=query_progress,
        remember=query_memory,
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
    "Còn {rows_left} dòng ({pages_left} trang) nhưng lượt chỉ còn {queries_left} lần gửi CRM: không phân trang "
    "tiếp. Câu hỏi cần con số thì đếm bằng mode aggregate; cần danh sách thì thêm điều kiện lọc hoặc date_range "
    "đúng điều kiện câu hỏi để thu hẹp, và order_by theo thứ tự có nghĩa. Trả lời bằng total và các dòng đã có, "
    "nói rõ danh sách chưa đầy đủ."
)


def with_paging(output: QueryOutput, queries_left: int) -> QueryOutput:
    """LC-19: danh sách còn trang thì nêu số trang và số lần gửi CRM còn lại; không đủ lấy hết thì kèm chỉ dẫn."""
    if not output.has_more or output.total is None or output.next_offset is None:
        return output
    limit = max(output.applied.limit, 1)
    rows_left = max(output.total - output.next_offset, 0)
    pages_left = -(-rows_left // limit)
    queries_left = max(queries_left, 0)
    hint = None
    if pages_left > queries_left:
        hint = PAGING_HINT.format(rows_left=rows_left, pages_left=pages_left, queries_left=queries_left)
    return output.model_copy(update={
        "pages_left": pages_left, "crm_queries_left": queries_left, "paging_hint": hint,
    })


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
        has_more = total is not None and compiled.offset + returned < total
    else:
        total = None
        has_more = returned >= compiled.limit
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
        total=total,
        totals=map_totals(compiled.columns, totals),
        has_more=has_more,
        next_offset=compiled.offset + returned if has_more else None,
    )


def _user_texts(state: RunState) -> list[str]:
    """Câu hỏi hiện tại và các lượt người dùng trước (năm có thể nêu ở lượt trước: "trong số đó...")."""
    texts = [state.input.message.text or ""]
    if state.context is not None:
        texts += [item.content for item in state.context.conversation.history if item.role == "user"]
    return texts


def _j(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _elapsed_ms(started_at: float) -> int:
    return round((perf_counter() - started_at) * 1000)


__all__ = ["CRM_QUERY_TOOL_NAME", "QueryOutput", "QueryTurnState", "build_crm_query_tool"]
