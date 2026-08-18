from fastapi import APIRouter

from app.api.deps import CurrentUserDep, SessionDep
from app.repositories import notifications as repo

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(session: SessionDep, current_user: CurrentUserDep) -> dict:
    """我的通知列表 + 未读数（角标）。"""
    items = await repo.list_mine(session, current_user.id)
    return {
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "body": n.body,
                "related_type": n.related_type,
                "related_id": n.related_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
        "unread_count": await repo.unread_count(session, current_user.id),
    }


@router.post("/read-all")
async def read_all(session: SessionDep, current_user: CurrentUserDep) -> dict[str, str]:
    """全部标记已读。"""
    await repo.mark_all_read(session, current_user.id)
    await session.commit()
    return {"status": "ok"}
