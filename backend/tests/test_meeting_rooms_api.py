from datetime import date

from app.models.meeting_room import MeetingRoom
from app.services.meeting_rooms import book_slot


async def _seed_room(db_session):
    room = MeetingRoom(name="A室", capacity=8, location="1F", equipment="投影,白板")
    db_session.add(room)
    await db_session.flush()
    return room


async def test_list_available_rooms(client, db_session, employee_client, seed_employee):
    """员工可按容量筛选当天可用会议室，含空闲时段。"""
    room = await _seed_room(db_session)
    resp = await client.get(
        "/api/v1/meeting-rooms/available",
        params={"booking_date": date.today().isoformat(), "min_capacity": 1},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert any(r["id"] == room.id for r in data)
    assert 10 in data[0]["free_hours"]


async def test_book_slot_success(client, db_session, employee_client, seed_employee):
    """员工预约成功，状态 active。"""
    room = await _seed_room(db_session)
    resp = await client.post("/api/v1/meeting-rooms/bookings", json={
        "room_id": room.id, "booking_date": date.today().isoformat(), "start_hour": 10,
    })
    assert resp.status_code == 201
    assert resp.json()["status"] == "active"
    assert resp.json()["booker_name"] == "张三"


async def test_book_slot_conflict(client, db_session, employee_client, seed_employee):
    """同房同时段第二个预约返回 409。"""
    room = await _seed_room(db_session)
    r1 = await client.post("/api/v1/meeting-rooms/bookings", json={
        "room_id": room.id, "booking_date": date.today().isoformat(), "start_hour": 11,
    })
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/meeting-rooms/bookings", json={
        "room_id": room.id, "booking_date": date.today().isoformat(), "start_hour": 11,
    })
    assert r2.status_code == 409


async def test_cancel_own_booking(client, db_session, employee_client, seed_employee):
    """员工取消自己的预约。"""
    room = await _seed_room(db_session)
    b = await client.post("/api/v1/meeting-rooms/bookings", json={
        "room_id": room.id, "booking_date": date.today().isoformat(), "start_hour": 12,
    })
    bid = b.json()["id"]
    resp = await client.delete(f"/api/v1/meeting-rooms/bookings/{bid}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


async def test_admin_crud_room(client, db_session, admin_client, seed_employee):
    """管理员新增/编辑会议室。"""
    resp = await client.post("/api/v1/admin/meeting-rooms", json={
        "name": "B室", "capacity": 12, "location": "2F", "equipment": "视频",
    })
    assert resp.status_code == 201
    rid = resp.json()["id"]
    upd = await client.put(f"/api/v1/admin/meeting-rooms/{rid}", json={"capacity": 20})
    assert upd.status_code == 200
    assert upd.json()["capacity"] == 20
    assert upd.json()["name"] == "B室"


async def test_admin_list_rooms_includes_inactive(client, db_session, admin_client, seed_employee):
    """管理员列表含停用会议室。"""
    r = await client.post("/api/v1/admin/meeting-rooms", json={
        "name": "D室", "capacity": 4, "location": "", "equipment": "",
    })
    rid = r.json()["id"]
    await client.put(f"/api/v1/admin/meeting-rooms/{rid}", json={"is_active": False})
    lst = await client.get("/api/v1/admin/meeting-rooms")
    assert lst.status_code == 200
    assert any(x["id"] == rid and not x["is_active"] for x in lst.json())


async def test_admin_unlock(client, db_session, admin_client, seed_employee):
    """管理员解锁任意预约（预约由服务层直建，避免身份覆盖冲突）。"""
    room = await _seed_room(db_session)
    booking = await book_slot(
        db_session, room_id=room.id, user_id=1001,
        booking_date=date.today(), start_hour=14,
    )
    resp = await client.post(f"/api/v1/admin/meeting-rooms/bookings/{booking.id}/unlock")
    assert resp.status_code == 200
    assert resp.json()["status"] == "unlocked"
    # 解锁后时段可被重新预约
    await book_slot(db_session, room_id=room.id, user_id=1001,
                    booking_date=date.today(), start_hour=14)


async def test_employee_cannot_admin(client, db_session, employee_client, seed_employee):
    """普通员工访问管理员接口返回 403。"""
    resp = await client.post("/api/v1/admin/meeting-rooms", json={
        "name": "X", "capacity": 5, "location": "", "equipment": "",
    })
    assert resp.status_code == 403
