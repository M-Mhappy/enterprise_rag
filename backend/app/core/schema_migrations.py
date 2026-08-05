from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


async def run_startup_migrations(connection: AsyncConnection) -> None:
    await allow_query_planning_token_logs(connection)
    await update_retrieval_score_threshold_default(connection)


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
            CHECK (call_type IN ('embedding', 'query_planning', 'chat_completion'))
            """
        )
    )
