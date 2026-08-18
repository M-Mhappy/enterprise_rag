from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.expense_report import ExpenseAttachment, ExpenseReport


async def create(session: AsyncSession, **fields) -> ExpenseReport:
    """创建报销单（status 默认 pending）。"""
    obj = ExpenseReport(**fields)
    session.add(obj)
    await session.flush()
    return obj


async def get(session: AsyncSession, expense_id: int) -> ExpenseReport | None:
    """按 id 取报销单。"""
    return await session.get(ExpenseReport, expense_id)


async def list_mine(session: AsyncSession, user_id: int) -> list[ExpenseReport]:
    """某员工自己的报销列表（最新在前）。"""
    stmt = (
        select(ExpenseReport)
        .where(ExpenseReport.user_id == user_id)
        .order_by(ExpenseReport.created_at.desc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def list_pending(session: AsyncSession) -> list[ExpenseReport]:
    """管理员待审列表（最早提交在前）。"""
    stmt = (
        select(ExpenseReport)
        .where(ExpenseReport.status == "pending")
        .order_by(ExpenseReport.created_at.asc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def add_attachment(session: AsyncSession, **fields) -> ExpenseAttachment:
    """为报销单添加附件记录。"""
    attachment = ExpenseAttachment(**fields)
    session.add(attachment)
    await session.flush()
    return attachment


async def list_attachments(session: AsyncSession, expense_id: int) -> list[ExpenseAttachment]:
    """某报销单的附件列表。"""
    stmt = select(ExpenseAttachment).where(ExpenseAttachment.expense_id == expense_id)
    return list((await session.execute(stmt)).scalars().all())
