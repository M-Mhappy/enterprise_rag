from fastapi import APIRouter, HTTPException, status

from app.api.deps import AdminUserDep, SessionDep
from app.repositories import meeting_rooms as repo
from app.schemas.meeting_room import MeetingRoomCreate, MeetingRoomRead, MeetingRoomUpdate

router = APIRouter(prefix="/admin", tags=["admin-ops"])


@router.post("/meeting-rooms", response_model=MeetingRoomRead, status_code=201)
async def admin_create_room(
    payload: MeetingRoomCreate,
    session: SessionDep,
    _: AdminUserDep,
) -> MeetingRoomRead:
    """管理员新增会议室。"""
    room = await repo.create_room(session, **payload.model_dump())
    await session.commit()
    return MeetingRoomRead.model_validate(room)


@router.put("/meeting-rooms/{room_id}", response_model=MeetingRoomRead)
async def admin_update_room(
    room_id: int,
    payload: MeetingRoomUpdate,
    session: SessionDep,
    _: AdminUserDep,
) -> MeetingRoomRead:
    """管理员编辑会议室（含停用 is_active）。"""
    room = await repo.get_room(session, room_id)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会议室不存在")
    await repo.update_room(session, room, **payload.model_dump(exclude_unset=True))
    await session.commit()
    return MeetingRoomRead.model_validate(room)


@router.post("/meeting-rooms/bookings/{booking_id}/unlock")
async def admin_unlock_booking(
    booking_id: int,
    session: SessionDep,
    _: AdminUserDep,
) -> dict[str, str]:
    """管理员解锁：强制释放任意员工的生效预约。"""
    booking = await repo.unlock_booking(session, booking_id)
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="预约不存在或已取消")
    await session.commit()
    return {"status": "unlocked"}
