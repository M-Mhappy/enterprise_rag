from datetime import date
from decimal import Decimal

from app.models.user import User, UserRole
from app.repositories import expense_reports as repo


async def test_create_and_list_mine(db_session, seed_employee):
    """员工创建报销单，可在"我的报销"查到，初始 pending。"""
    e = await repo.create(
        db_session, user_id=1001, category="差旅", amount=Decimal("520.00"),
        occurred_date=date(2026, 9, 1), invoice_no="INV001",
        reason="出差北京", requester_name="张三", status="pending",
    )
    assert e.status == "pending"
    mine = await repo.list_mine(db_session, 1001)
    assert len(mine) == 1
    assert mine[0].id == e.id
    assert mine[0].category == "差旅"
    assert mine[0].amount == Decimal("520.00")


async def test_list_mine_isolation(db_session, seed_employee):
    """员工 A 看不到员工 B 的报销单。"""
    db_session.add(User(
        id=1002, email="test_employee2@company.com", password_hash="x",
        role=UserRole.EMPLOYEE, full_name="李四",
    ))
    await db_session.flush()
    await repo.create(
        db_session, user_id=1001, category="办公", amount=Decimal("10.00"),
        occurred_date=date(2026, 9, 1), invoice_no="", reason="x",
        requester_name="张三", status="pending",
    )
    await repo.create(
        db_session, user_id=1002, category="招待", amount=Decimal("99.90"),
        occurred_date=date(2026, 9, 2), invoice_no="", reason="y",
        requester_name="李四", status="pending",
    )
    mine = await repo.list_mine(db_session, 1001)
    assert len(mine) == 1
    assert mine[0].user_id == 1001


async def test_list_pending(db_session, seed_employee):
    """管理员待审列表只含 pending。"""
    await repo.create(
        db_session, user_id=1001, category="其他", amount=Decimal("1.00"),
        occurred_date=date(2026, 9, 1), invoice_no="", reason="x",
        requester_name="张三", status="pending",
    )
    pend = await repo.list_pending(db_session)
    assert len(pend) == 1
    assert pend[0].status == "pending"


async def test_add_and_list_attachments(db_session, seed_employee):
    """报销单可挂多个附件并可查询。"""
    e = await repo.create(
        db_session, user_id=1001, category="办公", amount=Decimal("10.00"),
        occurred_date=date(2026, 9, 1), invoice_no="", reason="x",
        requester_name="张三", status="pending",
    )
    a = await repo.add_attachment(
        db_session, expense_id=e.id, filename="invoice.png",
        stored_name="abc.png", file_path="/tmp/abc.png",
        mime_type="image/png", size_bytes=1024,
    )
    atts = await repo.list_attachments(db_session, e.id)
    assert len(atts) == 1
    assert atts[0].id == a.id
    assert atts[0].filename == "invoice.png"
