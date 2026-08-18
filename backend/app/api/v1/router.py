from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.admin_ops import router as admin_ops_router
from app.api.v1.auth import router as auth_router
from app.api.v1.chat import router as chat_router
from app.api.v1.expense_reports import router as expense_router
from app.api.v1.leave_requests import router as leave_router
from app.api.v1.meeting_rooms import router as meeting_router
from app.api.v1.notifications import router as notif_router


api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(chat_router)
api_router.include_router(admin_router)
api_router.include_router(meeting_router)
api_router.include_router(leave_router)
api_router.include_router(expense_router)
api_router.include_router(notif_router)
api_router.include_router(admin_ops_router)
