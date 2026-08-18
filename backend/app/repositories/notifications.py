from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification


async def create(
    session: AsyncSession,
    *,
    user_id: int,
    title: str,
    body: str,
    related_type: str,
    related_id: int,
) -> Notification:
    """创建站内通知。"""
    notification = Notification(
        user_id=user_id,
        title=title,
        body=body,
        related_type=related_type,
        related_id=related_id,
    )
    session.add(notification)
    await session.flush()
    return notification


async def list_mine(session: AsyncSession, user_id: int, limit: int = 20) -> list[Notification]:
    """某员工的通知列表（最新在前）。"""
    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def unread_count(session: AsyncSession, user_id: int) -> int:
    """未读通知数（角标用）。"""
    stmt = select(Notification).where(
        Notification.user_id == user_id,
        Notification.is_read.is_(False),
    )
    return len(list((await session.execute(stmt)).scalars().all()))


async def mark_all_read(session: AsyncSession, user_id: int) -> None:
    """将该员工全部未读通知标记为已读。"""
    await session.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    await session.flush()
