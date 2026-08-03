from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message, MessageRole


async def create_message(
    session: AsyncSession,
    *,
    conversation_id: int,
    role: MessageRole,
    content: str,
    citations: list[dict] | None = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
) -> Message:
    message = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        citations=citations or [],
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )
    session.add(message)
    await session.flush()
    return message


async def list_messages_for_conversation(
    session: AsyncSession,
    *,
    conversation_id: int,
) -> list[Message]:
    result = await session.execute(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc())
    )
    return list(result.scalars().all())


async def recent_messages_for_conversation(
    session: AsyncSession,
    *,
    conversation_id: int,
    limit: int,
) -> list[Message]:
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    return list(reversed(result.scalars().all()))
