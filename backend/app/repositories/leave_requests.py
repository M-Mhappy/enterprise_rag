from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.leave_request import LeaveRequest


async def create(session: AsyncSession, **fields) -> LeaveRequest:
    """创建请假单（status 默认 pending）。"""
    obj = LeaveRequest(**fields)
    session.add(obj)
    await session.flush()
    return obj


async def get(session: AsyncSession, leave_id: int) -> LeaveRequest | None:
    """按 id 取请假单。"""
    return await session.get(LeaveRequest, leave_id)


async def list_mine(session: AsyncSession, user_id: int) -> list[LeaveRequest]:
    """某员工自己的请假列表（最新在前）。"""
    stmt = (
        select(LeaveRequest)
        .where(LeaveRequest.user_id == user_id)
        .order_by(LeaveRequest.created_at.desc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def list_pending(session: AsyncSession) -> list[LeaveRequest]:
    """管理员待审列表（最早提交在前）。"""
    stmt = (
        select(LeaveRequest)
        .where(LeaveRequest.status == "pending")
        .order_by(LeaveRequest.created_at.asc())
    )
    return list((await session.execute(stmt)).scalars().all())
