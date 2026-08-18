from datetime import date

from app.repositories import notifications as nrepo
from app.services.expense_reports import submit as submit_expense
from app.services.leave_requests import submit as submit_leave
from app.services.meeting_rooms import book_slot


async def test_meeting_room_full_flow(client, db_session, admin_client, seed_employee):
    """会议室端到端：管理员建室 → 员工(服务层)预约 → 管理员查可用/解锁 → 可再约。"""
    # 1. 管理员建会议室
    room = await client.post("/api/v1/admin/meeting-rooms", json={
        "name": "C室", "capacity": 6, "location": "3F", "equipment": "",
    })
    assert room.status_code == 201
    rid = room.json()["id"]

    # 2. 员工（服务层）预约时段 15:00
    booking = await book_slot(
        db_session, room_id=rid, user_id=1001,
        booking_date=date.today(), start_hour=15,
    )

    # 3. 管理员查可用：该房间 free_hours 不含 15
    avail = await client.get(
        "/api/v1/meeting-rooms/available",
        params={"booking_date": date.today().isoformat()},
    )
    assert avail.status_code == 200
    target = next(r for r in avail.json() if r["id"] == rid)
    assert 15 not in target["free_hours"]

    # 4. 管理员解锁
    unlock = await client.post(f"/api/v1/admin/meeting-rooms/bookings/{booking.id}/unlock")
    assert unlock.status_code == 200
    assert unlock.json()["status"] == "unlocked"

    # 5. 解锁后可重新预约
    await book_slot(db_session, room_id=rid, user_id=1001,
                    booking_date=date.today(), start_hour=15)


async def test_leave_and_expense_full_flow(client, db_session, admin_client, seed_employee):
    """请假/报销全链路：提交 → 待审 → 审核 → 员工收到通知。"""
    leave = await submit_leave(
        db_session, user_id=1001, leave_type="病假", reason="感冒",
        start_date=date(2026, 9, 1), end_date=date(2026, 9, 1),
        requester_name="张三", supervisor="李经理",
    )
    expense = await submit_expense(
        db_session, user_id=1001, category="办公", amount=88.50,
        occurred_date=date(2026, 9, 1), invoice_no="", reason="文具",
        requester_name="张三",
    )

    # 管理员审核：请假批准、报销驳回
    r_leave = await client.post(
        f"/api/v1/admin/leave-requests/{leave.id}/review",
        json={"approved": True, "comment": "同意"},
    )
    r_expense = await client.post(
        f"/api/v1/admin/expense-reports/{expense.id}/review",
        json={"approved": False, "comment": "发票不清晰"},
    )
    assert r_leave.status_code == 200 and r_leave.json()["status"] == "approved"
    assert r_expense.status_code == 200 and r_expense.json()["status"] == "rejected"

    # 员工收到 2 条通知（一条请假批准、一条报销驳回）
    assert await nrepo.unread_count(db_session, 1001) == 2
