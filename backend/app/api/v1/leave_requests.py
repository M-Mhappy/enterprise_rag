from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUserDep, SessionDep
from app.repositories import leave_requests as repo
from app.schemas.leave_request import LeaveCreate, LeaveRead
from app.services.leave_requests import InvalidTransition, submit, withdraw

router = APIRouter(prefix="/leave-requests", tags=["leave"])


@router.post("", response_model=LeaveRead, status_code=201)
async def create_leave(
    payload: LeaveCreate,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> LeaveRead:
    """员工提交请假申请（固定表单）。"""
    leave = await submit(session, user_id=current_user.id, **payload.model_dump())
    await session.commit()
    return LeaveRead.model_validate(leave)


@router.get("", response_model=list[LeaveRead])
async def my_leaves(session: SessionDep, current_user: CurrentUserDep) -> list[LeaveRead]:
    """我的请假列表（含状态，最新在前）。"""
    rows = await repo.list_mine(session, current_user.id)
    return [LeaveRead.model_validate(row) for row in rows]


@router.post("/{leave_id}/withdraw", response_model=LeaveRead)
async def withdraw_my_leave(
    leave_id: int,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> LeaveRead:
    """撤回待审请假申请。"""
    try:
        leave = await withdraw(session, leave_id=leave_id, user_id=current_user.id)
    except InvalidTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await session.commit()
    return LeaveRead.model_validate(leave)
