from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.user import User


async def create_conversation(session: AsyncSession, *, user_id: int, title: str) -> Conversation:
    conversation = Conversation(user_id=user_id, title=title)
    session.add(conversation)
    await session.flush()
    return conversation


async def get_conversation_for_user(
    session: AsyncSession,
    *,
    conversation_id: int,
    user_id: int,
) -> Conversation | None:
    result = await session.execute(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def list_conversations_for_user(
    session: AsyncSession,
    *,
    user_id: int,
    limit: int,
    offset: int,
) -> list[Conversation]:
    result = await session.execute(
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def touch_conversation(session: AsyncSession, *, conversation_id: int) -> None:
    await session.execute(
        update(Conversation).where(Conversation.id == conversation_id).values(updated_at=datetime.now(UTC))
    )


async def update_conversation_summary(
    session: AsyncSession,
    *,
    conversation_id: int,
    history_summary: str,
    summary_message_id: int,
) -> None:
    await session.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id)
        .values(
            history_summary=history_summary,
            summary_message_id=summary_message_id,
            summary_updated_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
    )


async def list_conversations_for_admin(
    session: AsyncSession,
    *,
    limit: int,
    offset: int,
    user_id: int | None = None,
) -> tuple[list[tuple[Conversation, User]], int]:
    conditions = []
    if user_id is not None:
        conditions.append(Conversation.user_id == user_id)

    total_result = await session.execute(select(func.count()).select_from(Conversation).where(*conditions))
    total = int(total_result.scalar_one())
    result = await session.execute(
        select(Conversation, User)
        .join(User, User.id == Conversation.user_id)
        .where(*conditions)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return [(conversation, user) for conversation, user in result.all()], total


async def get_conversation_for_admin(
    session: AsyncSession,
    *,
    conversation_id: int,
) -> tuple[Conversation, User] | None:
    result = await session.execute(
        select(Conversation, User).join(User, User.id == Conversation.user_id).where(Conversation.id == conversation_id)
    )
    row = result.one_or_none()
    if row is None:
        return None
    conversation, user = row
    return conversation, user
