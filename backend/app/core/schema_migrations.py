from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

import asyncpg

from app.core.admin_ops_ddl import ADMIN_OPS_DDL
from app.core.config import settings


async def run_startup_migrations(connection: AsyncConnection) -> None:
    await add_conversation_summary_columns(connection)
    await allow_query_planning_token_logs(connection)
    await update_retrieval_score_threshold_default(connection)
    await ensure_admin_ops_tables()


async def ensure_admin_ops_tables() -> None:
    """为已有库幂等创建行政业务新表（会议室/请假/报销/通知）。

    SQLAlchemy asyncpg 的 prepared statement 不支持多语句，故用 asyncpg
    原生连接（simple query 协议）执行多语句 DDL + DO 块。
    """
    url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url)
    try:
        await conn.execute(ADMIN_OPS_DDL)
    finally:
        await conn.close()


async def add_conversation_summary_columns(connection: AsyncConnection) -> None:
    await connection.execute(
        text(
            """
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS history_summary TEXT NOT NULL DEFAULT ''
            """
        )
    )
    await connection.execute(
        text(
            """
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS summary_message_id BIGINT
            """
        )
    )
    await connection.execute(
        text(
            """
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS summary_updated_at TIMESTAMPTZ
            """
        )
    )


async def allow_query_planning_token_logs(connection: AsyncConnection) -> None:
    await connection.execute(
        text(
            """
            ALTER TABLE token_usage_logs
            DROP CONSTRAINT IF EXISTS token_usage_logs_call_type_check
            """
        )
    )


async def update_retrieval_score_threshold_default(connection: AsyncConnection) -> None:
    await connection.execute(
        text(
            """
            ALTER TABLE retrieval_logs
            ALTER COLUMN score_threshold SET DEFAULT 0.5
            """
        )
    )
    await connection.execute(
        text(
            """
            ALTER TABLE token_usage_logs
            ADD CONSTRAINT token_usage_logs_call_type_check
            CHECK (call_type IN ('embedding', 'query_planning', 'chat_completion', 'conversation_summary'))
            """
        )
    )
