from datetime import date

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUserDep, SessionDep
from app.repositories import meeting_rooms as repo
from app.repositories.users import get_user_by_id
from app.schemas.meeting_room import (
    AvailableRoomRead,
    BookingCreate,
    BookingRead,
)
from app.services.meeting_rooms import BookingConflict, book_slot, cancel_booking, free_hours_for_room

router = APIRouter(prefix="/meeting-rooms", tags=["meeting-rooms"])


async def _booking_read(session, booking) -> BookingRead:
    """组装 BookingRead，从 users 表补充预约人姓名（员工互见）。"""
    user = await get_user_by_id(session, booking.user_id)
    return BookingRead(
        id=booking.id,
        room_id=booking.room_id,
        user_id=booking.user_id,
        booker_name=user.full_name if user else "",
        booking_date=booking.booking_date,
        start_hour=booking.start_hour,
        status=booking.status,
        created_at=booking.created_at,
    )


@router.get("/available", response_model=list[AvailableRoomRead])
async def list_available(
    session: SessionDep,
    _: CurrentUserDep,
    booking_date: date = Query(default_factory=date.today),
    min_capacity: int = Query(default=1, ge=1),
) -> list[AvailableRoomRead]:
    """查询某日可用会议室（按容量筛选，含空闲时段）。"""
    rooms = await repo.list_rooms(session, active_only=True)
    result: list[AvailableRoomRead] = []
    for room in rooms:
        if room.capacity < min_capacity:
            continue
        free = await free_hours_for_room(session, room.id, booking_date)
        result.append(AvailableRoomRead(
            id=room.id,
            name=room.name,
            capacity=room.capacity,
            location=room.location,
            equipment=room.equipment,
            free_hours=free,
        ))
    return result


@router.get("/{room_id}/bookings", response_model=list[BookingRead])
async def list_room_bookings(
    room_id: int,
    session: SessionDep,
    _: CurrentUserDep,
    booking_date: date = Query(default_factory=date.today),
) -> list[BookingRead]:
    """查看某会议室某日的预约情况（展示预约人）。"""
    bookings = await repo.list_bookings_for_room_date(session, room_id, booking_date)
    return [await _booking_read(session, b) for b in bookings]


@router.post("/bookings", response_model=BookingRead, status_code=201)
async def create_booking(
    payload: BookingCreate,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> BookingRead:
    """先到先得预约：提交即锁时段，冲突返回 409。"""
    room = await repo.get_room(session, payload.room_id)
    if room is None or not room.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会议室不存在或已停用")
    try:
        booking = await book_slot(
            session,
            room_id=payload.room_id,
            user_id=current_user.id,
            booking_date=payload.booking_date,
            start_hour=payload.start_hour,
        )
    except BookingConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    await session.commit()
    return await _booking_read(session, booking)


@router.delete("/bookings/{booking_id}", response_model=BookingRead)
async def cancel_my_booking(
    booking_id: int,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> BookingRead:
    """取消自己的预约，即时释放时段。"""
    try:
        booking = await cancel_booking(session, booking_id=booking_id, user_id=current_user.id)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await session.commit()
    return await _booking_read(session, booking)
