from datetime import date

import pytest

from app.repositories import notifications as notif_repo
from app.services.leave_requests import InvalidTransition, review, submit, withdraw


async def _submit(db_session):
    return await submit(
        db_session, user_id=1001, leave_type="年假", reason="回老家",
        start_date=date(2026, 9, 1), end_date=date(2026, 9, 3),
        requester_name="张三", supervisor="李经理",
    )


async def test_withdraw_pending_ok(db_session, seed_employee):
    """待审可撤回，状态变 withdrawn。"""
    lr = await _submit(db_session)
    withdrawn = await withdraw(db_session, leave_id=lr.id, user_id=1001)
    assert withdrawn.status == "withdrawn"


async def test_withdraw_non_owner_forbidden(db_session, seed_employee):
    """非本人不能撤回。"""
    lr = await _submit(db_session)
    with pytest.raises(ValueError):
        await withdraw(db_session, leave_id=lr.id, user_id=999)


async def test_review_approves_and_notifies(db_session, seed_employee):
    """管理员批准后状态 approved，员工收到站内通知。"""
    lr = await _submit(db_session)
    reviewed = await review(db_session, leave_id=lr.id, reviewer_id=1, approved=True, comment="同意")
    assert reviewed.status == "approved"
    assert reviewed.reviewer_id == 1
    assert reviewed.review_comment == "同意"
    assert reviewed.reviewed_at is not None
    assert await notif_repo.unread_count(db_session, 1001) == 1
    mine = await notif_repo.list_mine(db_session, 1001)
    assert mine[0].title == "请假已批准"
    assert mine[0].related_type == "leave"
    assert mine[0].related_id == lr.id


async def test_review_rejects_and_notifies(db_session, seed_employee):
    """管理员驳回后状态 rejected，员工收到通知。"""
    lr = await _submit(db_session)
    reviewed = await review(db_session, leave_id=lr.id, reviewer_id=1, approved=False, comment="人手不足")
    assert reviewed.status == "rejected"
    assert await notif_repo.unread_count(db_session, 1001) == 1


async def test_cannot_review_non_pending(db_session, seed_employee):
    """已审核的单不能再审。"""
    lr = await _submit(db_session)
    await review(db_session, leave_id=lr.id, reviewer_id=1, approved=False, comment="不批")
    with pytest.raises(InvalidTransition):
        await review(db_session, leave_id=lr.id, reviewer_id=1, approved=True, comment="")


async def test_cannot_withdraw_after_review(db_session, seed_employee):
    """已审核的单不能撤回。"""
    lr = await _submit(db_session)
    await review(db_session, leave_id=lr.id, reviewer_id=1, approved=True, comment="")
    with pytest.raises(InvalidTransition):
        await withdraw(db_session, leave_id=lr.id, user_id=1001)
