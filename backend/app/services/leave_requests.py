from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.leave_request import LeaveRequest
from app.repositories import leave_requests as repo
from app.repositories import notifications as notif_repo


class InvalidTransition(Exception):
    """非法状态流转（如已审核的单再审/撤回）。"""


async def submit(session: AsyncSession, *, user_id: int, **fields) -> LeaveRequest:
    """员工提交请假申请，进入待审状态。"""
    return await repo.create(session, user_id=user_id, status="pending", **fields)


async def withdraw(session: AsyncSession, *, leave_id: int, user_id: int) -> LeaveRequest:
    """员工撤回待审申请。"""
    leave = await repo.get(session, leave_id)
    if leave is None or leave.user_id != user_id:
        raise ValueError("请假单不存在")
    if leave.status != "pending":
        raise InvalidTransition("仅待审状态可撤回")
    leave.status = "withdrawn"
    await session.flush()
    return leave


async def review(
    session: AsyncSession,
    *,
    leave_id: int,
    reviewer_id: int,
    approved: bool,
    comment: str,
) -> LeaveRequest:
    """管理员审核：批准/驳回，结果以站内通知返回员工。"""
    leave = await repo.get(session, leave_id)
    if leave is None:
        raise ValueError("请假单不存在")
    if leave.status != "pending":
        raise InvalidTransition("仅待审状态可审核")
    leave.status = "approved" if approved else "rejected"
    leave.reviewer_id = reviewer_id
    leave.review_comment = comment
    leave.reviewed_at = datetime.now(UTC)
    await session.flush()

    title = "请假已批准" if approved else "请假已驳回"
    body = (
        f"类型 {leave.leave_type}，{leave.start_date}~{leave.end_date}。"
        + (f"审核意见：{comment}" if comment else "")
    )
    await notif_repo.create(
        session,
        user_id=leave.user_id,
        title=title,
        body=body,
        related_type="leave",
        related_id=leave.id,
    )
    return leave
