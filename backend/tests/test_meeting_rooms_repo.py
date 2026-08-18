from datetime import date

import pytest

from app.models.meeting_room import MeetingRoom
from app.repositories import meeting_rooms as repo
from app.services.meeting_rooms import BookingConflict, book_slot, cancel_booking


async def test_book_slot_locks_and_second_fails(db_session, seed_employee):
    """同一房间同一日期同一时段，第二个预约必须冲突。"""
    room = MeetingRoom(name="A", capacity=10, location="1F", equipment="投影")
    db_session.add(room)
    await db_session.flush()
    today = date.today()

    await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=today, start_hour=10)
    with pytest.raises(BookingConflict):
        await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=today, start_hour=10)


async def test_cancel_releases_slot(db_session, seed_employee):
    """取消预约后，同一时段可被再次预约（含同员工）。"""
    room = MeetingRoom(name="A", capacity=10)
    db_session.add(room)
    await db_session.flush()
    today = date.today()

    booking = await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=today, start_hour=11)
    await cancel_booking(db_session, booking_id=booking.id, user_id=1001)
    await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=today, start_hour=11)


async def test_cancel_by_wrong_user_forbidden(db_session, seed_employee):
    """非预约人不能取消他人预约。"""
    room = MeetingRoom(name="A", capacity=10)
    db_session.add(room)
    await db_session.flush()

    booking = await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=date.today(), start_hour=12)
    with pytest.raises(PermissionError):
        await cancel_booking(db_session, booking_id=booking.id, user_id=1)


async def test_admin_unlock_releases_any_booking(db_session, seed_employee):
    """管理员解锁后，该时段可被重新预约。"""
    room = MeetingRoom(name="A", capacity=10)
    db_session.add(room)
    await db_session.flush()

    booking = await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=date.today(), start_hour=13)
    await repo.unlock_booking(db_session, booking_id=booking.id)
    await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=date.today(), start_hour=13)


async def test_cancel_twice_raises_value_error(db_session, seed_employee):
    """重复取消同一预约应报错。"""
    room = MeetingRoom(name="A", capacity=10)
    db_session.add(room)
    await db_session.flush()

    booking = await book_slot(db_session, room_id=room.id, user_id=1001, booking_date=date.today(), start_hour=14)
    await cancel_booking(db_session, booking_id=booking.id, user_id=1001)
    with pytest.raises(ValueError):
        await cancel_booking(db_session, booking_id=booking.id, user_id=1001)
