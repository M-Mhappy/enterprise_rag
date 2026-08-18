from datetime import date
from decimal import Decimal

import pytest

from app.repositories import notifications as nrepo
from app.services.expense_reports import InvalidTransition, review, submit, withdraw


async def _mk(db_session, **overrides):
    fields = {
        "user_id": 1001,
        "category": "办公",
        "amount": Decimal("88.50"),
        "occurred_date": date(2026, 9, 1),
        "invoice_no": "I001",
        "reason": "采购文具",
        "requester_name": "张三",
    }
    fields.update(overrides)
    return await submit(db_session, **fields)


async def test_review_approves_and_notifies(db_session, seed_employee):
    """批准后状态 approved，员工收到报销通知。"""
    e = await _mk(db_session)
    reviewed = await review(db_session, expense_id=e.id, reviewer_id=1, approved=True, comment="同意")
    assert reviewed.status == "approved"
    assert reviewed.reviewer_id == 1
    assert await nrepo.unread_count(db_session, 1001) == 1
    mine = await nrepo.list_mine(db_session, 1001)
    assert mine[0].title == "报销已批准"
    assert mine[0].related_type == "expense"
    assert mine[0].related_id == e.id


async def test_review_rejects_and_notifies(db_session, seed_employee):
    """驳回后状态 rejected，员工收到通知。"""
    e = await _mk(db_session)
    reviewed = await review(db_session, expense_id=e.id, reviewer_id=1, approved=False, comment="发票模糊")
    assert reviewed.status == "rejected"
    assert await nrepo.unread_count(db_session, 1001) == 1


async def test_withdraw_pending_ok(db_session, seed_employee):
    """待审可撤回。"""
    e = await _mk(db_session)
    withdrawn = await withdraw(db_session, expense_id=e.id, user_id=1001)
    assert withdrawn.status == "withdrawn"


async def test_withdraw_non_owner_forbidden(db_session, seed_employee):
    """非本人不能撤回。"""
    e = await _mk(db_session)
    with pytest.raises(ValueError):
        await withdraw(db_session, expense_id=e.id, user_id=999)


async def test_cannot_review_non_pending(db_session, seed_employee):
    """已审核单不能再审。"""
    e = await _mk(db_session)
    await review(db_session, expense_id=e.id, reviewer_id=1, approved=False, comment="x")
    with pytest.raises(InvalidTransition):
        await review(db_session, expense_id=e.id, reviewer_id=1, approved=True, comment="")


async def test_cannot_withdraw_after_review(db_session, seed_employee):
    """已审核单不能撤回。"""
    e = await _mk(db_session)
    await review(db_session, expense_id=e.id, reviewer_id=1, approved=True, comment="")
    with pytest.raises(InvalidTransition):
        await withdraw(db_session, expense_id=e.id, user_id=1001)
