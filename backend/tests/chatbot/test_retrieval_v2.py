"""D-009: trích mã từ câu hỏi, repository `doc_chunks_v2` (tham số SQL, bỏ cột thừa), chấm điểm của
`evals/run_retrieval_eval.py`. Không cần DB."""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from typing import Any

from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository, MatchV2Options
from app.modules.chatbot.retrieval.codes import extract_codes, normalize_code

ROOT = Path(__file__).resolve().parents[2]


def _eval_module():
    spec = importlib.util.spec_from_file_location("run_retrieval_eval", ROOT / "evals" / "run_retrieval_eval.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module          # dataclass cần module có trong sys.modules
    spec.loader.exec_module(module)
    return module


def test_extract_codes() -> None:
    assert extract_codes("Tham số #12010 dùng để làm gì?") == ["#12010"]
    assert extract_codes("Cổng CN10 trên bộ điều khiển F86", exclude=["F86"]) == ["CN10"]
    assert extract_codes("m1920, M1920 và #0008; AX1.ENA, PUL1+") == ["M1920", "#8", "AX1.ENA", "PUL1+"]
    assert extract_codes("đấu dây 24V cho cảm biến NPN trên F54", exclude=["F54"]) == []
    assert extract_codes("cach dau day tay quay MPG co nut EMG") == []
    assert normalize_code("x 41") == "X41"


class _Mappings:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> list[dict[str, Any]]:
        return self._rows


class _Session:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows, self.calls = rows, []

    async def __aenter__(self) -> "_Session":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def execute(self, sql: Any, params: dict[str, Any]) -> _Mappings:
        self.calls.append((str(sql), params))
        return _Mappings(self.rows)


ROW = {"id": 7, "parent_id": 3, "chunk_key": "d:B0007", "chunk_role": "child", "chunk_type": "wiring",
       "doc_id": "d", "doc_version": "v1", "doc_title": "Doc", "section_title": "S", "section_path": ["1 A"],
       "page_start": 1, "page_end": 1, "printed_page_start": 1, "printed_page_end": 1, "content": "c",
       "assets": "[]", "vector_score": 0.6, "keyword_score": None, "code_score": 1.0, "vector_rank": 2,
       "keyword_rank": None, "code_rank": 1, "fused_score": 0.03}


def test_v2_repository_params_and_extra_columns() -> None:
    session = _Session([ROW])
    repo = DocChunkV2Repository(MatchV2Options(codes=("#12010",), approved_only=False, unaccent=True),
                                session_factory=lambda: session)
    matches = asyncio.run(repo.match(embedding=[0.1, 0.2], query_text="q", domain="technical_docs", scopes=[],
                                     models=[], control_interface=[], spec_attributes=[], vector_k=20, fts_k=20,
                                     rrf_k=60, spec_boost=0.005))
    sql, params = session.calls[0]
    assert "match_doc_chunks_v2" in sql
    assert params["codes"] == ["#12010"] and params["models"] is None and params["approved_only"] is False
    assert params["unaccent"] is True and params["include_parents"] is False and params["chunk_types"] is None
    match = matches[0]                                    # doc_version, doc_title, trang in bị bỏ, không lỗi
    assert match.chunk_key == "d:B0007" and match.code_rank == 1 and match.assets == []
    asyncio.run(repo.fetch_by_ids([7]))
    fetch_sql, fetch_params = session.calls[1]
    assert "from doc_chunks_v2" in fetch_sql and fetch_params["approved_only"] is False


def test_default_options_are_production_behaviour() -> None:
    o = MatchV2Options()
    assert o.approved_only and not o.include_parents and not o.unaccent and o.codes == () and o.type_boost == 0
    # Toma 2026-11-13: bật làm sạch câu FTS; trọng số giữ 1. Toma 2026-11-14 (R-2): scope cộng điểm 0,003.
    assert (o.vector_weight, o.fts_weight, o.code_weight, o.fts_clean) == (1.0, 1.0, 1.0, True)
    assert o.scope_mode == "boost" and o.scope_boost == 0.003
    session = _Session([])
    repo = DocChunkV2Repository(session_factory=lambda: session)
    asyncio.run(repo.match(embedding=[0.1], query_text="Cách đấu cảm biến về home trên bộ điều khiển F54",
                           domain="technical_docs", scopes=[], models=["F54"], control_interface=[],
                           spec_attributes=[], vector_k=20, fts_k=20, rrf_k=60, spec_boost=0.005))
    assert session.calls[0][1]["query_text"] == "đấu cảm biến home"
    off = DocChunkV2Repository(MatchV2Options(fts_clean=False), session_factory=lambda: session)
    asyncio.run(off.match(embedding=[0.1], query_text="Cách đấu F54", domain="technical_docs", scopes=[],
                          models=["F54"], control_interface=[], spec_attributes=[], vector_k=20, fts_k=20,
                          rrf_k=60, spec_boost=0.005))
    assert session.calls[1][1]["query_text"] == "Cách đấu F54"


def test_v2_repository_accepts_legacy_10i_tag_in_catalog_only() -> None:
    session = _Session([])
    repo = DocChunkV2Repository(session_factory=lambda: session)
    models = ["10iV"]
    for domain in ("product_catalog", "technical_docs"):
        asyncio.run(repo.match(
            embedding=[0.1], query_text="Astro 10i có bao nhiêu trục", domain=domain, scopes=[],
            models=models, control_interface=[], spec_attributes=[], vector_k=20, fts_k=20,
            rrf_k=60, spec_boost=0.005,
        ))
    assert session.calls[0][1]["models"] == ["10iV", "10i"]
    assert session.calls[1][1]["models"] == models == ["10iV"]


def test_clean_fts_query() -> None:
    from app.modules.chatbot.retrieval.fts_query import clean_fts_query

    assert clean_fts_query("Cách đấu cảm biến về home trên bộ điều khiển F54", ["F54"]) == "đấu cảm biến home"
    assert clean_fts_query("Tham số #12010 dùng để làm gì?", []) == "Tham số #12010 làm"
    assert clean_fts_query("Hướng dẫn đấu nối Servo trong bộ điều khiển F54", ["F54"]) == "đấu nối Servo"
    assert clean_fts_query("cach dau day tay quay MPG tren bo dieu khien F54", ["F54"]) == "dau day tay quay MPG"
    assert clean_fts_query("như thế nào?", []) == "như thế nào?"                              # rỗng → câu gốc
    # Từ mang nghĩa kỹ thuật được giữ: đầu vào/đầu ra (input/output), "không" (triệu chứng lỗi).
    assert clean_fts_query("Cách đấu tín hiệu đầu vào và đầu ra", []) == "đấu tín hiệu đầu vào đầu ra"
    assert clean_fts_query("Máy không về home", []) == "Máy không home"


def test_v2_repository_r2_r4_params() -> None:
    session = _Session([ROW])
    options = MatchV2Options(fts_clean=True, fts_weight=0.5, scope_mode="boost", scope_boost=0.01)
    repo = DocChunkV2Repository(options, session_factory=lambda: session)
    asyncio.run(repo.match(embedding=[0.1], query_text="Cách đấu cảm biến về home trên bộ điều khiển F54",
                           domain="technical_docs", scopes=["installation"], models=["F54"], control_interface=[],
                           spec_attributes=[], vector_k=20, fts_k=20, rrf_k=60, spec_boost=0.005))
    sql, params = session.calls[0]
    assert "p_scope_mode => :scope_mode" in sql and "fts_weight => :fts_weight" in sql
    assert params["query_text"] == "đấu cảm biến home"          # câu FTS đã làm sạch; embedding không đổi
    assert params["scope_mode"] == "boost" and params["scope_boost"] == 0.01 and params["fts_weight"] == 0.5
    assert params["scopes"] == ["installation"]                 # scope vẫn truyền, hàm SQL quyết lọc hay cộng điểm
    bad = DocChunkV2Repository(MatchV2Options(scope_mode="soft"), session_factory=lambda: session)
    try:
        asyncio.run(bad.match(embedding=[0.1], query_text="q", domain="d", scopes=[], models=None,
                              control_interface=[], spec_attributes=[], vector_k=1, fts_k=1, rrf_k=60, spec_boost=0))
    except ValueError as exc:
        assert "scope_mode" in str(exc)
    else:
        raise AssertionError("scope_mode lạ phải báo lỗi")


def test_eval_scoring(tmp_path: Path) -> None:
    ev = _eval_module()
    cases_file = tmp_path / "c.yaml"
    cases_file.write_text(
        "cases:\n"
        "  - id: Q1\n    question: q\n    models: [F54]\n"
        "    expected:\n      - {chunk_key: d:B1, content_hash: h1, section_path: [A]}\n"
        "    acceptable:\n      - {chunk_key: d:B2, content_hash: h2, section_path: [A]}\n", encoding="utf-8")
    case = ev.load_cases(cases_file)[0]
    index = {1: ev.ChunkInfo("d:B1", "h1", ("A",), "child", "wiring", "S1"),
             2: ev.ChunkInfo("d:B2", "h2", ("A",), "child", "wiring", "S2"),
             3: ev.ChunkInfo("d:B3", "h3", ("B",), "standalone", "figure", "S3")}
    cands = [ev.Candidate(3, 0.7, 0.05, True), ev.Candidate(2, 0.6, 0.04, True), ev.Candidate(1, 0.5, 0.03, True),
             ev.Candidate(9, 0.1, 0.01, False)]
    r = ev.score_case(case, "base", cands, {3, 2}, index)
    assert (r.rank_gold, r.rank_expected, r.in_context, r.relevant) == (2, 3, True, 3)
    assert r.expected_vector == 0.5 and r.best_wrong_vector == 0.7
    assert [t["gold"] for t in r.top] == ["", "CHAP_NHAN", "MONG_DOI"]
    assert case.model_in_question is False
    assert case.expected_route(with_context=False) == "clarify" and case.expected_route(with_context=True) == "retrieve"
    miss = ev.score_case(case, "base", [ev.Candidate(3, 0.7, 0.05, True)], {3}, index)
    s = ev.summarize([r, miss])
    assert s == {"recall@1": 0.0, "recall@5": 0.5, "mrr": 0.25, "mong_doi@1": 0.0, "ngu_canh": 0.5}
    tagged = ev.Case(**{**case.__dict__, "tags": ("dau_day", "tu_khoa")})
    by_tag = ev.summarize_by_tag([tagged], [r], "base")
    assert set(by_tag) == {"dau_day", "tu_khoa"} and by_tag["dau_day"]["n"] == 1 and by_tag["dau_day"]["mrr"] == 0.5


def test_eval_gold_fields_and_context_precision(tmp_path: Path) -> None:
    import pytest

    ev = _eval_module()
    f = tmp_path / "g.yaml"
    f.write_text(
        "cases:\n"
        "  - id: G1\n    question: q\n    source: staff\n    facts: ['220 x 140', 're:CN1']\n    perturb_of: G0\n"
        "    expected:\n      - {chunk_key: d:B1, content_hash: h1, section_path: [A]}\n"
        "  - id: G2\n    question: gia?\n    source: real\n    expect_abstain: true\n    expected_intent: [handoff.human]\n",
        encoding="utf-8")
    g1, g2 = ev.load_cases(f)
    assert (g1.source, g1.facts, g1.perturb_of, g1.expect_abstain) == ("staff", ("220 x 140", "re:CN1"), "G0", False)
    assert g2.expect_abstain and g2.source == "real"
    index = {1: ev.ChunkInfo("d:B1", "h1", ("A",), "child", "t", "S1"), 3: ev.ChunkInfo("d:B3", "h3", ("B",), "child", "t", "S3")}
    r = ev.score_case(g1, "base", [ev.Candidate(3, 0.7, 0.05, True), ev.Candidate(1, 0.5, 0.03, True)], {1, 3}, index)
    assert (r.context_total, r.context_gold) == (2, 1) and r.top[0]["chunk_id"] == 3
    empty = ev.score_case(g1, "base", [], set(), index)
    assert ev.summarize_context([r, empty]) == {"ctx_precision": 0.5, "nhieu": 1.0, "ctx_chunks": 2.0}
    bad = tmp_path / "b.yaml"
    bad.write_text("cases:\n  - id: B\n    question: q\n    source: x\n    expected_intent: [a]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="source"):
        ev.load_cases(bad)


def test_threshold_analysis() -> None:
    ev = _eval_module()
    mk = lambda cands: ev.CaseResult("c", "core:base", None, None, False, 0, None, None, cands=cands)  # noqa: E731
    rows = [mk([(0.7, 0.05, False), (0.6, 0.04, True), (0.5, 0.03, False), (0.3, 0.02, True)]),
            mk([(0.4, 0.05, True), (0.3, 0.04, False)]), mk([])]
    grid = {(g["t"], g["k"]): g for g in ev.threshold_analysis(rows, "core:base", (0.25, 0.45, 0.65), (2, 6))}
    assert grid[(0.25, 6)]["n"] == 2 and grid[(0.25, 6)]["recall"] == 1.0
    assert grid[(0.25, 2)] == {"t": 0.25, "k": 2, "n": 2, "recall": 1.0, "precision": 0.5, "noise": 1.0, "chunks": 2.0, "empty": 0.0}
    # ngưỡng 0,45: câu 1 giữ [sai, đúng, sai], câu 2 hết chunk (0,4 < 0,45); câu không có ứng viên bị bỏ khỏi mẫu
    assert grid[(0.45, 6)] == {"t": 0.45, "k": 6, "n": 2, "recall": 0.5, "precision": 0.333, "noise": 1.0, "chunks": 1.5, "empty": 0.5}
    assert grid[(0.65, 6)]["recall"] == 0.0 and grid[(0.65, 6)]["empty"] == 0.5 and grid[(0.65, 2)]["precision"] == 0.0
    assert any("Ngưỡng" in line for line in ev.render_threshold(rows, ["core:base"]))


def test_eval_routing(tmp_path: Path) -> None:
    from types import SimpleNamespace as NS

    ev = _eval_module()
    cases_file = tmp_path / "c.yaml"
    cases_file.write_text(
        "cases:\n  - id: Q8\n    question: Cổng CN10 trên F86 dùng để làm gì?\n    models: [F86]\n"
        "    expected_intent: [guide.installation]\n"
        "    expected:\n      - {chunk_key: d:B1, content_hash: h1, section_path: [A]}\n", encoding="utf-8")
    case = ev.load_cases(cases_file)[0]
    assert case.model_in_question and case.expected_route(False) == "retrieve"

    def analysis(intent: str, route: str, domain: str | None) -> NS:
        scope = NS(targets=[NS(domain=domain)]) if domain else None
        return NS(sub_queries=[NS(intent=intent, route=NS(value=route), retrieval_scope=scope, clarification=None,
                                  entities=NS(product_models=["F86"]))])

    wrong = ev.routing_result(case, "website", analysis("lookup.product_info", "retrieve", "product_catalog"), False)
    assert (wrong.intent_ok, wrong.route_ok, wrong.domain_ok) == (False, True, False)
    right = ev.routing_result(case, "website", analysis("guide.installation", "retrieve", "technical_docs"), False)
    assert (right.intent_ok, right.route_ok, right.domain_ok) == (True, True, True)
    assert ev.summarize_routing([wrong, right]) == {"intent_dung": 0.5, "route_dung": 1.0, "domain_dung": 0.5,
                                                    "tat_ca_dung": 0.5}
    # Route `retrieve` nhưng execution không phát lệnh tìm (sub-query bị giữ chờ làm rõ, D26) → route sai, và là một
    # quyết định khác với lần có tìm (không ổn định).
    held = ev.routing_result(case, "website", analysis("guide.installation", "retrieve", "technical_docs"), False,
                             searched=False)
    assert held.intent_ok and held.domain_ok and not held.route_ok and not held.all_ok
    assert held.signature != right.signature
    # `expected_domain` dạng danh sách: tìm ở một trong các domain là đúng.
    cases_file.write_text(
        "cases:\n  - id: H1\n    question: F86 cấp nguồn bao nhiêu volt?\n    models: [F86]\n"
        "    expected_intent: [lookup.product_info, guide.installation]\n"
        "    expected_domain: [product_catalog, technical_docs]\n    expected: []\n", encoding="utf-8")
    both = ev.load_cases(cases_file)[0]
    assert both.expected_domain == "product_catalog|technical_docs"
    assert ev.routing_result(both, "web1", analysis("guide.installation", "retrieve", "technical_docs"), False).all_ok
    assert ev.routing_result(both, "web1", analysis("lookup.product_info", "retrieve", "product_catalog"), False).all_ok
    assert not ev.routing_result(both, "web1", analysis("lookup.company_info", "retrieve", "company_info"),
                                 False).domain_ok


def test_eval_repeat_stability_confusion_and_split(tmp_path: Path) -> None:
    """R-1 giai đoạn A: nhiều lần chạy bước phân tích, bảng nhầm intent, định tuyến theo tag, phần dev/test."""
    from types import SimpleNamespace as NS

    ev = _eval_module()
    cases_file = tmp_path / "c.yaml"
    cases_file.write_text(
        "cases:\n"
        "  - id: R1\n    question: 'Tham số #12100 trên F54 là gì'\n    models: [F54]\n"
        "    tags: ['cap:product_info~configuration']\n    expected_intent: [guide.configuration]\n"
        "  - id: R2\n    question: F54 có mấy cổng USB\n    models: [F54]\n    domain: product_catalog\n"
        "    tags: ['cap:product_info~configuration']\n    expected_intent: [lookup.product_info]\n    split: test\n",
        encoding="utf-8")
    cases = ev.load_cases(cases_file)
    assert [c.split for c in cases] == ["dev", "test"]
    assert [c.id for c in ev.load_cases(cases_file, split="test")] == ["R2"]
    assert [c.id for c in ev.load_cases(cases_file, split="dev")] == ["R1"]
    assert len(ev.load_cases(cases_file, split="all")) == 2
    r1, r2 = cases

    def analysis(intent: str, domain: str) -> NS:
        return NS(sub_queries=[NS(intent=intent, route=NS(value="retrieve"), clarification=None,
                                  retrieval_scope=NS(targets=[NS(domain=domain)]),
                                  entities=NS(product_models=["F54"]))])

    routing = [
        ev.routing_result(r1, "web1", analysis("lookup.product_info", "product_catalog"), False, run=1),
        ev.routing_result(r1, "web1", analysis("guide.configuration", "technical_docs"), False, run=2),
        ev.routing_result(r1, "web1", None, False, run=3, error="analysis_timeout"),
        *(ev.routing_result(r2, "web1", analysis("lookup.product_info", "product_catalog"), False, run=n)
          for n in (1, 2, 3)),
    ]
    assert routing[2].error == "analysis_timeout" and not routing[2].all_ok and routing[1].all_ok
    stability = ev.routing_stability(routing)
    assert stability["so_lan"] == 3 and stability["on_dinh"] == 0.5 and stability["khong_on_dinh"] == ["R1"]
    assert stability["bien_tat_ca_dung"] == (0.5, 1.0) and stability["loi_phan_tich"] == 1
    assert ev.intent_confusion(routing) == {
        ("guide.configuration", "lookup.product_info"): ["R1"],
        ("guide.configuration", "(lỗi: analysis_timeout)"): ["R1"]}
    by_tag = ev.summarize_routing_by_tag(cases, routing)["cap:product_info~configuration"]
    assert by_tag["n"] == 2 and by_tag["tat_ca_dung"] == round(4 / 6, 3)
    assert ev.percentile([], 95) == 0.0 and ev.percentile([10.0, 30.0, 20.0, 40.0], 50) == 20.0
    assert ev.percentile([10.0, 30.0, 20.0, 40.0], 95) == 40.0

    report = ev.render(cases, [], {"at": "t", "cases": "c.yaml", "retriever": "r", "repeat": 3, "mode": "routing",
                                   "split": "all", "analysis_latency": {"so_lan_goi": 6, "p50_ms": 900,
                                                                        "p95_ms": 1500, "max_ms": 1600}}, routing)
    # R1: lần 1 sai intent + domain, lần 2 đúng, lần 3 lỗi (sai cả ba); R2 đúng cả 3 lần.
    assert "| web1 | 3 | 0.667 | 0.833 | 0.667 | 0.667 | 0.5 | 0.5–1.0 | 1 |" in report
    assert "| web1 | guide.configuration | lookup.product_info | 1 | R1 |" in report
    assert "Câu không ổn định (web1):" in report and "| R2 |" in report and "✔✔✔" in report and "✘✔✘" in report
    assert "p50 900 ms, p95 1500 ms" in report


def test_eval_target_boost_variant_overrides_primary_targets_only() -> None:
    from app.modules.chatbot.schemas.system import RetrievalQuery, RetrievalRequest

    ev = _eval_module()
    query = RetrievalQuery(sub_query_id="q1", query="q", answer_mode="full")
    primary = RetrievalRequest(task_id="t", domain="product_catalog", queries=[query], boost=0.003)
    secondary = RetrievalRequest(task_id="t", domain="technical_docs", queries=[query])
    swept = ev._with_target_boost([primary, secondary], ev.WEB_VARIANTS["sb0.003_tb0.005"])
    assert [r.boost for r in swept] == [0.005, 0.0] and primary.boost == 0.003
    assert [r.boost for r in ev._with_target_boost([primary, secondary], ev.WEB_VARIANTS["sb0.003_tb0"])] == [0, 0]
    assert ev._with_target_boost([primary], ev.WEB_VARIANTS["scope_boost0.003"]) == [primary]
    assert ev._with_target_boost(None, ev.WEB_VARIANTS["sb0.003_tb0"]) is None
    options = ev._options(ev.WEB_VARIANTS["sb0.003_tb0.005"], [])       # target_boost không phải tham số SQL
    assert (options.scope_mode, options.scope_boost) == ("boost", 0.003)


def test_eval_timed_provider_and_null_retriever() -> None:
    from types import SimpleNamespace as NS

    ev = _eval_module()

    class Provider:
        model = "m"

        async def chat_complete_json(self, messages: list, response_format: Any = None) -> dict:
            return {"sub_queries": []}

    timed = ev.TimedProvider(Provider())
    assert asyncio.run(timed.chat_complete_json(messages=[])) == {"sub_queries": []}
    assert timed.model == "m" and timed.summary()["so_lan_goi"] == 1
    request = NS(queries=[NS(sub_query_id="q1")])
    result = asyncio.run(ev.NullRetriever().search([request]))
    assert result.sub_query_id == "q1" and result.hits == [] and result.metadata == {"no_hits": "true"}
