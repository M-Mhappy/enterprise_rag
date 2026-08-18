from fastapi import APIRouter, HTTPException, status

from app.api.deps import AdminUserDep, SessionDep
from app.repositories import expense_reports as expense_repo
from app.repositories import leave_requests as leave_repo
from app.repositories import meeting_rooms as repo
from app.schemas.expense_report import ExpenseRead, ExpenseReviewAction
from app.schemas.leave_request import LeaveRead, ReviewAction
from app.schemas.meeting_room import MeetingRoomCreate, MeetingRoomRead, MeetingRoomUpdate
from app.services.expense_reports import InvalidTransition as ExpenseInvalidTransition
from app.services.expense_reports import review as review_expense
from app.services.leave_requests import InvalidTransition, review as review_leave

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


@router.get("/meeting-rooms", response_model=list[MeetingRoomRead])
async def admin_list_rooms(session: SessionDep, _: AdminUserDep) -> list[MeetingRoomRead]:
    """管理员会议室列表（含停用）。"""
    rooms = await repo.list_rooms(session, active_only=False)
    return [MeetingRoomRead.model_validate(room) for room in rooms]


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


@router.get("/leave-requests/pending", response_model=list[LeaveRead])
async def admin_pending_leaves(session: SessionDep, _: AdminUserDep) -> list[LeaveRead]:
    """管理员待审请假列表。"""
    rows = await leave_repo.list_pending(session)
    return [LeaveRead.model_validate(row) for row in rows]


@router.post("/leave-requests/{leave_id}/review", response_model=LeaveRead)
async def admin_review_leave(
    leave_id: int,
    payload: ReviewAction,
    session: SessionDep,
    admin: AdminUserDep,
) -> LeaveRead:
    """管理员审核请假：批准/驳回，结果站内通知员工。"""
    try:
        leave = await review_leave(
            session,
            leave_id=leave_id,
            reviewer_id=admin.id,
            approved=payload.approved,
            comment=payload.comment,
        )
    except InvalidTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await session.commit()
    return LeaveRead.model_validate(leave)


@router.get("/expense-reports/pending", response_model=list[ExpenseRead])
async def admin_pending_expenses(session: SessionDep, _: AdminUserDep) -> list[ExpenseRead]:
    """管理员待审报销列表。"""
    rows = await expense_repo.list_pending(session)
    return [ExpenseRead.model_validate(row) for row in rows]


@router.post("/expense-reports/{expense_id}/review", response_model=ExpenseRead)
async def admin_review_expense(
    expense_id: int,
    payload: ExpenseReviewAction,
    session: SessionDep,
    admin: AdminUserDep,
) -> ExpenseRead:
    """管理员审核报销：批准/驳回，结果站内通知员工。"""
    try:
        expense = await review_expense(
            session,
            expense_id=expense_id,
            reviewer_id=admin.id,
            approved=payload.approved,
            comment=payload.comment,
        )
    except ExpenseInvalidTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await session.commit()
    return ExpenseRead.model_validate(expense)
