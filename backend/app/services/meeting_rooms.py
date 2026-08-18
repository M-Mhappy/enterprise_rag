from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.meeting_room import MeetingRoomBooking
from app.repositories import meeting_rooms as repo


class BookingConflict(Exception):
    """该会议室此时段已被占用。"""


WORK_HOURS = list(range(9, 17))  # 可预约时段起点：9..16，各代表 1 小时


async def book_slot(
    session: AsyncSession,
    *,
    room_id: int,
    user_id: int,
    booking_date: date,
    start_hour: int,
) -> MeetingRoomBooking:
    """先到先得预约：有生效预约即冲突，否则创建并锁定时段。"""
    existing = await repo.get_active_booking_for_slot(session, room_id, booking_date, start_hour)
    if existing is not None:
        raise BookingConflict("该会议室此时段已被预约")
    booking = MeetingRoomBooking(
        room_id=room_id,
        user_id=user_id,
        booking_date=booking_date,
        start_hour=start_hour,
    )
    session.add(booking)
    await session.flush()
    return booking


async def cancel_booking(session: AsyncSession, *, booking_id: int, user_id: int) -> MeetingRoomBooking:
    """预约人取消自己的预约，即时释放时段。"""
    booking = await repo.get_booking(session, booking_id)
    if booking is None:
        raise ValueError("预约不存在")
    if booking.user_id != user_id:
        raise PermissionError("只能取消自己的预约")
    if booking.status != "active":
        raise ValueError("预约已取消")
    booking.status = "cancelled"
    await session.flush()
    return booking


async def free_hours_for_room(session: AsyncSession, room_id: int, booking_date: date) -> list[int]:
    """返回某会议室某日空闲的 start_hour 列表。"""
    taken = await repo.list_active_bookings_for_date(session, room_id, booking_date)
    taken_hours = {booking.start_hour for booking in taken}
    return [hour for hour in WORK_HOURS if hour not in taken_hours]
