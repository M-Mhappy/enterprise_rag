from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.expense_report import ExpenseReport
from app.repositories import expense_reports as repo
from app.repositories import notifications as notif_repo


class InvalidTransition(Exception):
    """非法状态流转（与请假服务同构）。"""


async def submit(session: AsyncSession, *, user_id: int, **fields) -> ExpenseReport:
    """员工提交报销单，进入待审状态。"""
    return await repo.create(session, user_id=user_id, status="pending", **fields)


async def withdraw(session: AsyncSession, *, expense_id: int, user_id: int) -> ExpenseReport:
    """员工撤回待审报销单。"""
    expense = await repo.get(session, expense_id)
    if expense is None or expense.user_id != user_id:
        raise ValueError("报销单不存在")
    if expense.status != "pending":
        raise InvalidTransition("仅待审状态可撤回")
    expense.status = "withdrawn"
    await session.flush()
    return expense


async def review(
    session: AsyncSession,
    *,
    expense_id: int,
    reviewer_id: int,
    approved: bool,
    comment: str,
) -> ExpenseReport:
    """管理员审核：批准/驳回，结果以站内通知返回员工。批准即终态（不打款）。"""
    expense = await repo.get(session, expense_id)
    if expense is None:
        raise ValueError("报销单不存在")
    if expense.status != "pending":
        raise InvalidTransition("仅待审状态可审核")
    expense.status = "approved" if approved else "rejected"
    expense.reviewer_id = reviewer_id
    expense.review_comment = comment
    expense.reviewed_at = datetime.now(UTC)
    await session.flush()

    title = "报销已批准" if approved else "报销已驳回"
    body = (
        f"类目 {expense.category}，金额 {expense.amount} 元。"
        + (f"审核意见：{comment}" if comment else "")
    )
    await notif_repo.create(
        session,
        user_id=expense.user_id,
        title=title,
        body=body,
        related_type="expense",
        related_id=expense.id,
    )
    return expense
