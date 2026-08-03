from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.token_usage import TokenUsageDaily, TokenUsageLog


async def create_token_usage_log(
    session: AsyncSession,
    *,
    user_id: int,
    conversation_id: int | None,
    message_id: int | None,
    provider: str,
    model_name: str,
    call_type: str,
    input_tokens: int,
    output_tokens: int,
    estimated_cost: Decimal | None = None,
    metadata: dict | None = None,
) -> TokenUsageLog:
    log = TokenUsageLog(
        user_id=user_id,
        conversation_id=conversation_id,
        message_id=message_id,
        provider=provider,
        model_name=model_name,
        call_type=call_type,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost=estimated_cost,
        metadata_json=metadata or {},
    )
    session.add(log)
    await session.flush()

    await upsert_daily_usage(
        session,
        user_id=user_id,
        provider=provider,
        model_name=model_name,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost=estimated_cost or Decimal("0"),
    )
    return log


async def upsert_daily_usage(
    session: AsyncSession,
    *,
    user_id: int,
    provider: str,
    model_name: str,
    input_tokens: int,
    output_tokens: int,
    estimated_cost: Decimal,
) -> None:
    usage_date = datetime.now(UTC).date()
    stmt = insert(TokenUsageDaily).values(
        user_id=user_id,
        usage_date=usage_date,
        provider=provider,
        model_name=model_name,
        total_input_tokens=input_tokens,
        total_output_tokens=output_tokens,
        estimated_cost=estimated_cost,
        call_count=1,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[
            TokenUsageDaily.user_id,
            TokenUsageDaily.usage_date,
            TokenUsageDaily.provider,
            TokenUsageDaily.model_name,
        ],
        set_={
            "total_input_tokens": TokenUsageDaily.total_input_tokens + input_tokens,
            "total_output_tokens": TokenUsageDaily.total_output_tokens + output_tokens,
            "estimated_cost": TokenUsageDaily.estimated_cost + estimated_cost,
            "call_count": TokenUsageDaily.call_count + 1,
            "updated_at": datetime.now(UTC),
        },
    )
    await session.execute(stmt)


async def list_token_usage_logs(
    session: AsyncSession,
    *,
    limit: int,
    offset: int,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    user_id: int | None = None,
) -> tuple[list[TokenUsageLog], int]:
    conditions = _token_conditions(start_at=start_at, end_at=end_at, user_id=user_id)
    total_result = await session.execute(select(func.count()).select_from(TokenUsageLog).where(*conditions))
    total = int(total_result.scalar_one())
    result = await session.execute(
        select(TokenUsageLog)
        .where(*conditions)
        .order_by(TokenUsageLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all()), total


async def get_token_usage_summary(
    session: AsyncSession,
    *,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> dict[str, Any]:
    conditions = _token_conditions(start_at=start_at, end_at=end_at)
    totals_result = await session.execute(
        select(
            func.coalesce(func.sum(TokenUsageLog.input_tokens), 0),
            func.coalesce(func.sum(TokenUsageLog.output_tokens), 0),
            func.count(TokenUsageLog.id),
        ).where(*conditions)
    )
    input_tokens, output_tokens, call_count = totals_result.one()

    per_user_result = await session.execute(
        select(
            User.id,
            User.email,
            User.full_name,
            func.coalesce(func.sum(TokenUsageLog.input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(TokenUsageLog.output_tokens), 0).label("output_tokens"),
            func.count(TokenUsageLog.id).label("call_count"),
        )
        .join(User, User.id == TokenUsageLog.user_id)
        .where(*conditions)
        .group_by(User.id, User.email, User.full_name)
        .order_by((func.coalesce(func.sum(TokenUsageLog.input_tokens), 0) + func.coalesce(func.sum(TokenUsageLog.output_tokens), 0)).desc())
    )
    per_user = []
    for row in per_user_result.all():
        user_input = int(row.input_tokens or 0)
        user_output = int(row.output_tokens or 0)
        per_user.append(
            {
                "user_id": row.id,
                "email": row.email,
                "full_name": row.full_name,
                "input_tokens": user_input,
                "output_tokens": user_output,
                "total_tokens": user_input + user_output,
                "call_count": int(row.call_count or 0),
            }
        )
    input_total = int(input_tokens or 0)
    output_total = int(output_tokens or 0)
    return {
        "input_tokens": input_total,
        "output_tokens": output_total,
        "total_tokens": input_total + output_total,
        "call_count": int(call_count or 0),
        "per_user": per_user,
    }


def _token_conditions(
    *,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    user_id: int | None = None,
) -> list:
    conditions = []
    if start_at is not None:
        conditions.append(TokenUsageLog.created_at >= start_at)
    if end_at is not None:
        conditions.append(TokenUsageLog.created_at < end_at)
    if user_id is not None:
        conditions.append(TokenUsageLog.user_id == user_id)
    return conditions
