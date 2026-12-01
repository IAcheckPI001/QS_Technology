import copy

import pytest

from app.modules.chatbot.extraction.product_catalog import RegistryProductCatalog
from app.modules.chatbot.extraction.registry import REGISTRY, RegistryError, extend_technical_coverage
from app.modules.chatbot.extraction.validate_registry import (
    guard_extracted_models,
    models_in_text,
    models_with_interfaces,
    resolve_models,
    resolve_sub_query,
    validate_registry,
)
from tests.chatbot.agent_fakes import sub_query

ETHERCAT = ["F86", "F86E", "F10T", "6AH", "6AHE", "6AV", "6AVE", "10iV", "10iVE", "10S"]
ASTRO_MECHATROLINK = ["6AH", "6AHE", "6AV", "6AVE", "10iV", "10iVE"]


@pytest.mark.parametrize(("required", "excluded", "match", "expected"), [
    (["ethercat"], [], "all", ETHERCAT),
    (["ethercat", "mechatrolink"], [], "all", ASTRO_MECHATROLINK),
    (["ethercat", "mechatrolink"], [], "any", ETHERCAT),
    (["pulse_train"], [], "all", REGISTRY["product_models"]),
    (["ethercat"], ["mechatrolink"], "all", ["F86", "F86E", "F10T", "10S"]),
    (["mechatrolink"], ["ethercat"], "all", []),
    ([], ["ethercat"], "all", ["F54"]),
])
def test_models_with_interfaces(required, excluded, match, expected):
    assert models_with_interfaces(required, excluded, match) == expected


def test_catalog_models_carry_names_and_documentation_coverage():
    models = {model.code: model for model in RegistryProductCatalog().find_by_interfaces(
        ["ethercat"], [], "all",
    )}

    assert list(models) == ETHERCAT
    assert models["F86"].name == "F86" and models["F86"].has_technical_docs
    assert models["F86"].documented_interfaces == ["pulse_train", "ethercat"]
    assert models["6AV"].name == "Astro 6AV"
    assert models["10iV"].name == "Astro 10iV"
    assert models["6AVE"].name == "Astro 6AVE (EtherCAT)"
    assert not models["6AV"].has_technical_docs
    assert models["6AV"].documented_interfaces == []


@pytest.mark.parametrize(("text", "expected"), [
    ("F86 hỗ trợ EtherCAT, Astro 6AV có Mechatrolink", ["F86", "6AV"]),
    ("dòng 10iV và 10iVE", ["10iV", "10iVE"]),
    ("F86E khác gì 6AHE", ["F86E", "6AHE"]),   # mã ngắn không khớp bên trong mã dài
    ("mã cũ ASTRO_6AH", ["6AH"]),
    ("Astro 6A có 6 trục", []),          # alias mơ hồ không chỉ ra model nào
    ("dòng astro-10i và 10S", ["10iV", "10S"]),
    ("dòng Astro 10 mới", []),                   # "Astro 10" vẫn mơ hồ (10iV, 10S)
    ("Astro 6AVE", ["6AVE"]),
    ("Không nhắc model", []),
])
def test_models_in_text(text, expected):
    assert models_in_text(text) == expected


@pytest.mark.parametrize(("alias", "model"), [
    ("Astro-6A (V)", "6AV"),
    ("Astro-6A (H)", "6AH"),
    ("Astro 6AVE (EtherCAT)", "6AVE"),
    ("Astro 6AHE (EtherCAT)", "6AHE"),
    ("F10T (Touch)", "F10T"),
    ("F10T (Cảm ứng)", "F10T"),
    ("QS F54", "F54"),
    ("F-86", "F86"),
    ("QS Astro-10I", "10iV"),
    ("QS Astro 10iV", "10iV"),
    ("Astro 10i VE", "10iVE"),
    ("QS Astro 10i VE", "10iVE"),
])
def test_alias_resolves_alone_and_inside_question(alias, model):
    assert resolve_models([alias]) == ([model], [], [])
    assert models_in_text(f"Đang dùng {alias}, kết nối thế nào?") == [model]


def test_guard_prefers_explicit_suffix_and_keeps_independent_model_mentions():
    raw = sub_query("So sánh Astro 10i VE và F86", "compare.product_models", ["10iV", "10iVE", "F86"])
    [guarded] = guard_extracted_models([raw], "So sánh Astro 10i VE và F86")

    assert guarded["product_models"] == ["10iVE", "F86"]
    assert guarded["dropped_models"] == ["10iV"]
    assert models_in_text("Astro 10i khác Astro 10iVE chỗ nào?") == ["10iV", "10iVE"]
    assert models_in_text("Astro 6AV có EtherCAT không?") == ["6AV"]
    assert models_in_text("Astro 10iH") == []


@pytest.mark.parametrize(("names", "expected"), [
    (["Astro 6AH", "ASTRO_6AV", "10iv"], (["6AH", "6AV", "10iV"], [], [])),
    (["Astro 6AVE", "Astro 6AHE"], (["6AVE", "6AHE"], [], [])),
    (["10i", "Astro 10i", "Astro 10iV"], (["10iV"], [], [])),
    (["10S", "ASTRO_10S"], (["10S"], [], [])),
    (["Astro 10"], ([], ["Astro 10"], [])),
    (["10X"], ([], [], ["10X"])),
])
def test_resolve_models_uses_crm_codes(names, expected):
    assert resolve_models(names) == expected


def test_astro_10_family_clarification_excludes_unverified_option():
    result = resolve_sub_query(sub_query("Astro 10 dùng thế nào?", "guide.operation", unresolved=["Astro 10"]))

    assert result["clarification"]["candidates"] == {"Astro 10": ["10iV", "10S"]}


def test_astro_10i_reaches_technical_docs_when_manual_is_available(monkeypatch):
    monkeypatch.setitem(REGISTRY["coverage"], "technical_docs", {})
    assert extend_technical_coverage(["10iV"]) == ["10iV"]
    result = resolve_sub_query(sub_query(
        "Tham số hướng về home của Astro 10i là gì?", "guide.configuration",
        unresolved=["Astro 10i"],
    ))

    assert result["route"] == "retrieve"
    assert result["retrieval_scope"]["model_filter"] == ["10iV"]
    assert result["retrieval_scope"]["targets"] == [{"domain": "technical_docs", "scopes": ["configuration"]}]
    assert result["clarification"] is None


def _broken_registry(monkeypatch, table):
    capabilities = copy.deepcopy(REGISTRY["capabilities"])
    capabilities["control_interface"] = table
    monkeypatch.setitem(REGISTRY, "capabilities", capabilities)


def test_registry_requires_every_model_in_capabilities(monkeypatch):
    table = dict(REGISTRY["capabilities"]["control_interface"])
    table.pop("F54")
    _broken_registry(monkeypatch, table)

    with pytest.raises(RegistryError, match="đúng mọi model"):
        validate_registry()


def test_registry_rejects_unknown_capability_interface(monkeypatch):
    table = {**REGISTRY["capabilities"]["control_interface"], "F86": ["ethercat", "profinet"]}
    _broken_registry(monkeypatch, table)

    with pytest.raises(RegistryError, match="F86 interface lạ"):
        validate_registry()


def test_resolved_sub_query_keeps_catalog_conditions():
    resolved = resolve_sub_query(sub_query(
        "Model hỗ trợ EtherCAT hoặc Mechatrolink, có 6 trục", "lookup.product_catalog",
        ci=["ethercat", "mechatrolink", "ethercat"], match="any", unmapped=[" 6 trục ", ""],
        dependency="general",
    ))

    entities = resolved["entities"]
    assert entities["control_interface"] == ["ethercat", "mechatrolink"]
    assert entities["interface_match"] == "any"
    assert entities["unmapped_conditions"] == ["6 trục"]
    assert resolved["route"] == "retrieve"


def test_interface_both_required_and_excluded_is_unclear():
    resolved = resolve_sub_query(sub_query(
        "Model hỗ trợ EtherCAT nhưng không hỗ trợ EtherCAT", "lookup.product_catalog",
        ci=["ethercat"], excluded=["ethercat"], dependency="general",
    ))

    assert resolved["route"] == "clarify"
    assert resolved["clarification"]["reason"] == "unclear_query"
    assert resolved["warnings"] == ["conflicting_interface_conditions"]
