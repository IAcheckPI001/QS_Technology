-- DEV only. Run after chat_traces.sql and crm_widget_dev.sql.
CREATE TABLE IF NOT EXISTS qs_crm_dev.chat_traces (
    LIKE public.chat_traces INCLUDING ALL,
    CHECK (channel = 'crm')
);
REVOKE ALL ON qs_crm_dev.chat_traces FROM PUBLIC, anon, authenticated;
