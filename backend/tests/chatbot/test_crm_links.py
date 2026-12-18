"""Link mở trang CRM (CRM_DEEP_LINKS_ENABLED): LLM viết crm:<bảng>/<id>, backend dựng đường dẫn sau P4."""
from uuid import UUID

import httpx

from app.modules.chatbot.providers.crm_api import CrmReportClient
from app.modules.chatbot.reporting.raw import links
from app.modules.chatbot.reporting.raw.provenance import UNKNOWN, Evidence
from app.modules.chatbot.reporting.raw.schema import CrmSchemaCache
from app.modules.chatbot.tools import ToolRegistry, build_crm_query_tool
from tests.chatbot.agent_fakes import ScriptedToolProvider, agent_runner, answer, calls
from tests.chatbot.crm_fakes import TZ
from tests.chatbot.test_crm_query_tool import BASE_URL, FakeCrmApi
from tests.chatbot.test_identifier_guard import _state
from tests.chatbot.test_tool_delivery import _run

CUSTOMER = "59cdbe15-1433-4398-aaaa-d44206f5707f"
OTHER = "11111111-2222-4333-8444-555555555555"


def _evidence(**ids: list[str]) -> Evidence:
    evidence = Evidence()
    for kind, values in ids.items():
        for value in values:
            evidence.add(value, UNKNOWN if kind == "unknown" else kind)
    return evidence


def _resolve(text: str, evidence: Evidence, enabled: bool = True):
    return links.resolve(text, lambda: evidence, enabled=enabled)


def test_sourced_id_becomes_relative_path():
    text, report = _resolve(f"[Mở khách C000404](crm:customers/{CUSTOMER})", _evidence(customers=[CUSTOMER]))
    assert text == f"[Mở khách C000404](/crm/customers/{CUSTOMER})"
    assert report.built == 1 and not report.dropped


def test_query_routes_keep_their_parameter():
    text, _ = _resolve(f"[Chat](crm:chat_conversations/{CUSTOMER})", _evidence(chat_conversations=[CUSTOMER]))
    assert text == f"[Chat](/erp/internal-chat?c={CUSTOMER})"


def test_unsourced_wrong_table_and_unknown_route_keep_label_only():
    evidence = _evidence(support_cases=[CUSTOMER])
    text, report = _resolve(
        f"[A](crm:customers/{OTHER}) [B](crm:customers/{CUSTOMER}) [C](crm:work_orders/{CUSTOMER}) "
        "[D](crm:customers/C000404)", evidence,
    )
    assert text == "A B C D"
    assert report.dropped == {"unsourced": 1, "incompatible": 1, "no_route": 2}


def test_uuid_typed_by_user_is_accepted():
    text, _ = _resolve(f"[Khách](crm:customers/{CUSTOMER})", _evidence(unknown=[CUSTOMER]))
    assert f"/crm/customers/{CUSTOMER}" in text


def test_limit_and_one_bad_link_does_not_affect_others():
    ids = [str(UUID(int=i + 1)) for i in range(links.MAX_LINKS + 2)]
    text, report = _resolve(" ".join(f"[K{i}](crm:customers/{v})" for i, v in enumerate(ids)),
                            _evidence(customers=ids))
    assert report.built == links.MAX_LINKS and report.dropped == {"limit": 2}
    assert text.count("](/crm/customers/") == links.MAX_LINKS


def test_invented_crm_url_dropped_external_kept():
    text, report = _resolve(
        "[Mở](https://crm.qstechnology.vn/customers/C000404) [ERP](https://erp.qstcnc.com/crm/customers) "
        "[Web khách](https://example.com/a)", Evidence(),
    )
    assert text == "Mở ERP [Web khách](https://example.com/a)"
    assert report.dropped == {"crm_url": 2}


def test_disabled_drops_crm_scheme_and_leaves_urls():
    text, report = _resolve(
        f"[Mở](crm:customers/{CUSTOMER}) [X](https://crm.qstechnology.vn/x)", _evidence(customers=[CUSTOMER]),
        enabled=False,
    )
    assert text == "Mở [X](https://crm.qstechnology.vn/x)"
    assert report.dropped == {"disabled": 1}


def test_no_link_does_not_build_evidence():
    called = []
    links.resolve("Không có link.", lambda: called.append(1) or Evidence(), enabled=True)
    assert not called


ERP = "https://erp.qstcnc.com"


def test_base_url_prefixes_built_links_and_survives_second_pass():
    text, report = links.resolve(f"[Mở](crm:customers/{CUSTOMER})", lambda: _evidence(customers=[CUSTOMER]),
                                 enabled=True, base=ERP)
    assert text == f"[Mở]({ERP}/crm/customers/{CUSTOMER})" and report.built == 1
    again, report = links.resolve(text, Evidence, enabled=True, base=ERP)
    assert again == text and not report.dropped
    assert links.route("chat_conversations", CUSTOMER, ERP) == f"{ERP}/erp/internal-chat?c={CUSTOMER}"


def test_base_url_does_not_whitelist_invented_paths():
    text, report = links.resolve(f"[A]({ERP}/customers/C000404) [B]({ERP}/crm/customers/{CUSTOMER}/edit)",
                                 Evidence, enabled=True, base=ERP)
    assert text == "A B" and report.dropped == {"crm_url": 2}


def test_base_url_setting_accepts_origin_only():
    import pytest
    from app.core.config import Settings
    check = Settings._crm_web_origin
    assert check("https://erp.qstcnc.com/".rstrip("/")) == ERP
    assert check(" ") == ""
    for bad in ("http://erp.qstcnc.com", "https://erp.qstcnc.com/crm", "erp.qstcnc.com"):
        with pytest.raises(ValueError):
            check(bad)


def test_route_requires_uuid():
    assert links.route("customers", CUSTOMER.upper()) == f"/crm/customers/{CUSTOMER}"
    assert links.route("customers", "C000404") is None
    assert links.route("work_orders", CUSTOMER) is None


def _registry(api, *, deep_links=True, tables=False):
    client = CrmReportClient(BASE_URL, timeout_s=5, transport=httpx.MockTransport(api))
    return ToolRegistry([build_crm_query_tool(
        client, CrmSchemaCache(client, ttl_s=600), tz=TZ,
        pagination_guard="enforce" if tables else "off", deterministic_tables=tables, deep_links=deep_links,
    )])


QUERY = dict(dataset="customers", mode="list", select=["id", "code", "full_name"],
             filters=[dict(field="phone", op="eq", value="0355676868")])
ROW = {"id": CUSTOMER, "code": "C000404", "full_name": "Nguyễn A"}


def _ask(reply: str, *, deep_links=True, text="trỏ link tới khách hàng có sđt: 0355676868"):
    api = FakeCrmApi([{"rows": [ROW]}, {"rows": [{"count": 1}]}])
    provider = ScriptedToolProvider([calls(("q", "crm_query", QUERY)), answer(reply)])
    state = _state(text)
    [out] = _run(agent_runner(provider, _registry(api, deep_links=deep_links)), state)
    return out, provider


def test_agent_answer_link_built_from_query_row():
    out, provider = _ask(f"Khách: [C000404 - Nguyễn A](crm:customers/{CUSTOMER})")
    assert out == f"Khách: [C000404 - Nguyễn A](/crm/customers/{CUSTOMER})"
    guide = "\n".join(str(m.get("content")) for m in provider.calls[0].messages)
    assert "crm:<bảng>/<id>" in guide


def test_agent_invented_id_and_url_lose_link():
    out, _ = _ask(f"[A](crm:customers/{OTHER}) [B](https://crm.qstechnology.vn/customers/C000404)")
    assert out == "A B"


def test_flag_off_guide_silent_and_crm_links_stripped():
    out, provider = _ask(f"[A](crm:customers/{CUSTOMER})", deep_links=False)
    assert out == "A"
    guide = "\n".join(str(m.get("content")) for m in provider.calls[0].messages)
    assert "crm:<bảng>/<id>" not in guide


def test_deterministic_table_links_rows_without_showing_id():
    rows = [{"id": str(UUID(int=i + 1)), "code": f"KH{i:03}", "created_at": "2026-12-01 00:00:00"}
            for i in range(1, 4)]
    api = FakeCrmApi([{"rows": rows}, {"rows": [{"count": 3}]}])
    query = dict(dataset="customers", mode="list", select=["id", "code", "created_at"],
                 order_by=[dict(field="created_at", dir="desc")], limit=3)
    provider = ScriptedToolProvider([calls(("q", "crm_query", query)), answer("[[CRM_TABLE]]")])
    state = _state("Liệt kê 3 khách hàng mới nhất kèm link")
    [out] = _run(agent_runner(provider, _registry(api, tables=True)), state)
    for row in rows:
        assert f"[{row['code']}](/crm/customers/{row['id']})" in out
    assert "| id |" not in out and "| Mã |" in out


def test_deterministic_table_without_id_has_no_links():
    rows = [{"code": "KH001", "created_at": "2026-12-01 00:00:00"}]
    api = FakeCrmApi([{"rows": rows}, {"rows": [{"count": 1}]}])
    query = dict(dataset="customers", mode="list", select=["code", "created_at"],
                 order_by=[dict(field="created_at", dir="desc")], limit=1)
    provider = ScriptedToolProvider([calls(("q", "crm_query", query)), answer("[[CRM_TABLE]]")])
    [out] = _run(agent_runner(provider, _registry(api, tables=True)), _state("Liệt kê 1 khách hàng mới nhất"))
    assert "KH001" in out and "/crm/customers/" not in out
