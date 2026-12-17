"""Kho thử riêng trên Supabase. Chỉ đọc tài liệu từ public."""
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker

SCHEMA = "qs_widget_lab"
TENANT = "qs_widget_localhost"


def lab_engine(engine, *, schema=SCHEMA, require_review_lookup=False, require_drafts=False):
    if schema not in {SCHEMA, "qs_widget_dev", "qs_crm_dev"}:
        raise ValueError("Chỉ dùng schema thử")
    # ORM khai báo schema public, còn repository duyệt và retrieval dùng SQL không ghi schema.
    isolated = engine.execution_options(schema_translate_map={"public": schema})

    @event.listens_for(isolated.sync_engine, "begin")
    def scope(connection):
        connection.exec_driver_sql(f"set local search_path = {schema}, public, extensions")
        # Không bao giờ để INSERT/UPDATE đi vào public nếu thiếu bảng thử.
        guard = """
            select current_schema = 'qs_widget_lab'
               and 'crm_reviews'::regclass = 'qs_widget_lab.crm_reviews'::regclass
               and 'verified_answers'::regclass = 'qs_widget_lab.verified_answers'::regclass
               and 'chat_sessions'::regclass = 'qs_widget_lab.chat_sessions'::regclass
               and 'chat_history'::regclass = 'qs_widget_lab.chat_history'::regclass
        """
        if require_review_lookup:
            guard += " and 'crm_review_lookups'::regclass = 'qs_widget_lab.crm_review_lookups'::regclass"
        if require_drafts:
            guard += """ and 'crm_review_drafts'::regclass = 'qs_widget_lab.crm_review_drafts'::regclass
                and exists (select from pg_class where oid='crm_review_drafts'::regclass
                            and relrowsecurity and relpersistence='u')
                and exists (select from pg_constraint where conrelid='crm_review_drafts'::regclass
                            and confrelid='qs_widget_lab.chat_history'::regclass and contype='f')"""
        if not connection.exec_driver_sql(guard.replace(SCHEMA, schema)).scalar_one():
            raise RuntimeError("Kho thử chưa được tách khỏi public")

    return isolated


async def supabase_factory(stack):
    from app.db.engine import engine

    stack.push_async_callback(engine.dispose)
    async with engine.connect() as conn:
        if not await conn.scalar(text("select to_regnamespace('qs_widget_lab') is not null")):
            raise SystemExit("Cần áp backend/sql/widget_lab.sql trên Supabase trước khi chạy")
    return async_sessionmaker(lab_engine(engine), expire_on_commit=False, autoflush=False)
