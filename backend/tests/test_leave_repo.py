from datetime import date

from app.models.user import User, UserRole
from app.repositories import leave_requests as repo


async def test_create_and_list_mine(db_session, seed_employee):
    """员工创建请假单，可在"我的请假"列表查到，初始状态 pending。"""
    lr = await repo.create(
        db_session, user_id=1001, leave_type="年假", reason="回老家探亲",
        start_date=date(2026, 9, 1), end_date=date(2026, 9, 3),
        requester_name="张三", supervisor="李经理",
    )
    assert lr.status == "pending"
    mine = await repo.list_mine(db_session, 1001)
    assert len(mine) == 1
    assert mine[0].id == lr.id
    assert mine[0].leave_type == "年假"


async def test_list_mine_isolation(db_session, seed_employee):
    """员工 A 看不到员工 B 的请假单。"""
    db_session.add(User(
        id=1002, email="test_employee2@company.com", password_hash="x",
        role=UserRole.EMPLOYEE, full_name="李四",
    ))
    await repo.create(
        db_session, user_id=1001, leave_type="事假", reason="x",
        start_date=date(2026, 9, 1), end_date=date(2026, 9, 1),
        requester_name="张三", supervisor="李经理",
    )
    await repo.create(
        db_session, user_id=1002, leave_type="病假", reason="y",
        start_date=date(2026, 9, 2), end_date=date(2026, 9, 2),
        requester_name="李四", supervisor="王经理",
    )
    mine = await repo.list_mine(db_session, 1001)
    assert len(mine) == 1
    assert mine[0].user_id == 1001


async def test_list_pending(db_session, seed_employee):
    """管理员待审列表只包含 pending 状态的请假单。"""
    await repo.create(
        db_session, user_id=1001, leave_type="事假", reason="x",
        start_date=date(2026, 9, 1), end_date=date(2026, 9, 1),
        requester_name="张三", supervisor="李经理",
    )
    pend = await repo.list_pending(db_session)
    assert len(pend) == 1
    assert pend[0].status == "pending"
