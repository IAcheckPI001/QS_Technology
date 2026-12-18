"""Chính sách cho integration BFF riêng. CRM backend phải xác minh token và user_id trước khi gọi."""
from app.core.config import DEFAULT_CRM_AGENT_ID, settings
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.security.principal import (
    CRM_DEV_TENANT, WIDGET_INTEGRATION, PrincipalContext, RequestContext,
)

CALLBACK_INTEGRATION = "qs_crm_review"
REVIEWER_ID = DEFAULT_CRM_AGENT_ID  # Người nhận callback cũ, không dùng để cấp quyền duyệt widget.


def verified_context(principal: PrincipalContext, context: RequestContext, *, enabled: bool,
                     has_runner: bool, website: bool = False) -> RequestContext:
    """Phạm vi tài liệu và kho câu đã duyệt của lượt (D-019, D-020).

    Website dùng câu đã duyệt của tenant trong service key khi bật cả `enabled` và `website`; audience của
    kênh website chỉ là `public` nên câu dựa trên tài liệu nội bộ không bao giờ được chọn.
    """
    if context.channel == ChannelType.WEBSITE:
        if enabled and website and principal.authn_method == "service_key":
            return context.model_copy(update={"verified_tenant": principal.tenant_id})
        return context
    if context.channel != ChannelType.CRM or principal.subject_id != WIDGET_INTEGRATION:
        return context
    # Giữ identity CRM cho lịch sử và session, tách quyền tài liệu khỏi kênh.
    dev = principal.tenant_id == CRM_DEV_TENANT
    allowed = (settings.crm_widget_user_id_only and principal.acting_user_id in (
                   settings.crm_widget_agent_ids | settings.crm_dev_extra_agent_ids)
               if dev else principal.acting_user_id == DEFAULT_CRM_AGENT_ID)
    agent = (enabled and has_runner and principal.authn_method == "service_key"
             and allowed and principal.crm_access_token is not None
             and bool(principal.crm_access_token.get_secret_value().strip()))
    verified = enabled and principal.authn_method == "service_key" and principal.acting_user_id
    return context.model_copy(update={"public_docs_only": dev or not agent, "widget_agent": agent,
                                      "verified_tenant": principal.tenant_id if verified else None})
