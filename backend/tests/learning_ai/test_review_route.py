import pytest

from app.modules.learning_ai.review.feedback import decide_route


def current(answer="Nguồn cấp 24V.", *, valid=True, by="staff"):
    return {"answer": answer, "valid": valid, "approved_by": by, "version": 3}


@pytest.mark.parametrize(("action", "answer", "existing", "ambiguous", "expected"), [
    # Hỏi luôn sang chuyên gia, không lý do hệ thống.
    ("ask", "x", None, False, ("expert", None)),
    ("ask", "x", current(), True, ("expert", None)),
    ("confirm", "Nguồn cấp 24V.", None, True, ("expert", "ambiguous")),
    # Chưa có câu đã duyệt.
    ("confirm", "Nguồn cấp 24V.", None, False, ("publish", None)),
    ("edit", "Nguồn cấp 24V.", None, False, ("publish", None)),
    # Còn hiệu lực.
    ("edit", "Nguồn cấp 24V.", current(by="expert"), False, ("keep", None)),
    ("confirm", "Nguồn phải là 24 V.", current(by="expert"), False, ("keep", None)),
    ("edit", "Nguồn cấp 24V. Kiểm tra cực tính.", current(), False, ("publish", None)),
    ("edit", "Nguồn cấp 24V. Kiểm tra cực tính.", current(by="expert"), False, ("expert", "expert_owned")),
    ("edit", "Nguồn cấp 12V.", current(), False, ("expert", "contradiction")),
    ("confirm", "Nguồn cấp 12V.", current(), False, ("expert", "contradiction")),
    ("confirm", "Nguồn cấp 12V.", current(by="expert"), False, ("expert", "expert_owned")),
    # Nguồn đã đổi hoặc bị rút.
    ("confirm", "Nguồn cấp 12V.", current(valid=False), False, ("publish", None)),
    ("edit", "Nguồn cấp 24V.", current(valid=False), False, ("publish", None)),
    ("edit", "Nguồn cấp 24V.", current(valid=False, by="expert"), False, ("expert", "source_changed")),
])
def test_decide_route(action, answer, existing, ambiguous, expected):
    assert decide_route(action, answer, existing, ambiguous=ambiguous) == expected


def test_review_roles_are_tenant_scoped_and_independent_of_agent():
    from app.core.config import DEFAULT_CRM_AGENT_ID, Settings

    defaults = Settings.model_fields["crm_review_experts"].default_factory()
    expert = "00000000-0000-4000-8000-000000000002"
    assert expert not in defaults["qs_technology"]
    assert expert != DEFAULT_CRM_AGENT_ID
    assert Settings.parse_review_experts('{"other":["user"]}') == {"other": ["user"]}
    for malformed in ('{"other":"u"}', '{"other":[""]}', '{"other":[5]}', '[]'):
        with pytest.raises(ValueError):
            Settings.parse_review_experts(malformed)
