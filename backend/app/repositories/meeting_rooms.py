from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.meeting_room import MeetingRoom, MeetingRoomBooking


async def create_room(session: AsyncSession, **fields) -> MeetingRoom:
    """管理员新建会议室。"""
    room = MeetingRoom(**fields)
    session.add(room)
    await session.flush()
    return room


async def get_room(session: AsyncSession, room_id: int) -> MeetingRoom | None:
    """按 id 取会议室。"""
    return await session.get(MeetingRoom, room_id)


async def list_rooms(session: AsyncSession, active_only: bool = True) -> list[MeetingRoom]:
    """会议室列表，默认只返回启用中的。"""
    stmt = select(MeetingRoom).order_by(MeetingRoom.name)
    if active_only:
        stmt = stmt.where(MeetingRoom.is_active.is_(True))
    return list((await session.execute(stmt)).scalars().all())


async def update_room(session: AsyncSession, room: MeetingRoom, **fields) -> MeetingRoom:
    """编辑会议室，仅更新传入的字段。"""
    for key, value in fields.items():
        if value is not None:
            setattr(room, key, value)
    await session.flush()
    return room


async def list_active_bookings_for_date(
    session: AsyncSession, room_id: int, booking_date: date
) -> list[MeetingRoomBooking]:
    """某会议室某日的生效预约列表。"""
    stmt = select(MeetingRoomBooking).where(
        MeetingRoomBooking.room_id == room_id,
        MeetingRoomBooking.booking_date == booking_date,
        MeetingRoomBooking.status == "active",
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_active_booking_for_slot(
    session: AsyncSession, room_id: int, booking_date: date, start_hour: int
) -> MeetingRoomBooking | None:
    """取某会议室某日某时段的生效预约（冲突判定依据）。"""
    stmt = select(MeetingRoomBooking).where(
        MeetingRoomBooking.room_id == room_id,
        MeetingRoomBooking.booking_date == booking_date,
        MeetingRoomBooking.start_hour == start_hour,
        MeetingRoomBooking.status == "active",
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_bookings_for_room_date(
    session: AsyncSession, room_id: int, booking_date: date
) -> list[MeetingRoomBooking]:
    """某会议室某日全部生效预约（用于展示预约人）。"""
    return await list_active_bookings_for_date(session, room_id, booking_date)


async def get_booking(session: AsyncSession, booking_id: int) -> MeetingRoomBooking | None:
    """按 id 取预约。"""
    return await session.get(MeetingRoomBooking, booking_id)


async def unlock_booking(session: AsyncSession, booking_id: int) -> MeetingRoomBooking | None:
    """管理员解锁：将任意预约置为 cancelled，释放时段。"""
    booking = await get_booking(session, booking_id)
    if booking is None or booking.status != "active":
        return None
    booking.status = "cancelled"
    await session.flush()
    return booking
