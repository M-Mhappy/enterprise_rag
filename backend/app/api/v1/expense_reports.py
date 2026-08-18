from datetime import date
from decimal import Decimal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUserDep, SessionDep
from app.core.config import settings
from app.models.user import UserRole
from app.repositories import expense_reports as repo
from app.schemas.expense_report import AttachmentRead, ExpenseRead
from app.services.expense_attachments import save_attachment
from app.services.expense_reports import InvalidTransition, submit, withdraw

router = APIRouter(prefix="/expense-reports", tags=["expense"])

EXPENSE_CATEGORIES = {"差旅", "办公", "招待", "其他"}


def _read(expense) -> ExpenseRead:
    """组装 ExpenseRead；attachments 由调用方填充。"""
    return ExpenseRead(
        id=expense.id,
        user_id=expense.user_id,
        category=expense.category,
        amount=expense.amount,
        occurred_date=expense.occurred_date,
        invoice_no=expense.invoice_no,
        reason=expense.reason,
        requester_name=expense.requester_name,
        status=expense.status,
        review_comment=expense.review_comment,
        reviewed_at=expense.reviewed_at,
        created_at=expense.created_at,
        attachments=[],
    )


async def _read_with_attachments(session, expense) -> ExpenseRead:
    """组装 ExpenseRead 并填充附件列表。"""
    result = _read(expense)
    attachments = await repo.list_attachments(session, expense.id)
    result.attachments = [
        AttachmentRead(
            id=a.id, filename=a.filename, size_bytes=a.size_bytes, mime_type=a.mime_type,
        )
        for a in attachments
    ]
    return result


@router.post("", response_model=ExpenseRead, status_code=201)
async def create_expense(
    session: SessionDep,
    current_user: CurrentUserDep,
    category: str = Form(...),
    amount: Decimal = Form(...),
    occurred_date: date = Form(...),
    invoice_no: str = Form(""),
    reason: str = Form(...),
    requester_name: str = Form(...),
    files: list[UploadFile] = File(default=[]),
) -> ExpenseRead:
    """员工提交报销单：multipart 表单 + 发票附件（≤5 个，图片/PDF）。"""
    # 手动校验（Form 参数不走 Pydantic 模型）
    if category not in EXPENSE_CATEGORIES:
        raise HTTPException(status_code=400, detail="category 必须为 差旅/办公/招待/其他")
    if amount < 0:
        raise HTTPException(status_code=400, detail="amount 不能为负")
    if not reason or len(reason) > 200:
        raise HTTPException(status_code=400, detail="reason 长度需在 1-200 字")
    if len(invoice_no) > 64:
        raise HTTPException(status_code=400, detail="invoice_no 过长")
    if not requester_name:
        raise HTTPException(status_code=400, detail="requester_name 不能为空")
    if len(files) > settings.expense_attachment_max_count:
        raise HTTPException(
            status_code=400,
            detail=f"附件最多 {settings.expense_attachment_max_count} 个",
        )

    expense = await submit(
        session,
        user_id=current_user.id,
        category=category,
        amount=amount,
        occurred_date=occurred_date,
        invoice_no=invoice_no,
        reason=reason,
        requester_name=requester_name,
    )
    for file in files:
        try:
            target, stored_name, mime, size = await save_attachment(file)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await repo.add_attachment(
            session,
            expense_id=expense.id,
            filename=file.filename or stored_name,
            stored_name=stored_name,
            file_path=str(target),
            mime_type=mime,
            size_bytes=size,
        )
    await session.commit()
    return await _read_with_attachments(session, expense)


@router.get("", response_model=list[ExpenseRead])
async def my_expenses(session: SessionDep, current_user: CurrentUserDep) -> list[ExpenseRead]:
    """我的报销列表（含附件）。"""
    rows = await repo.list_mine(session, current_user.id)
    return [await _read_with_attachments(session, row) for row in rows]


@router.post("/{expense_id}/withdraw", response_model=ExpenseRead)
async def withdraw_my_expense(
    expense_id: int,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> ExpenseRead:
    """撤回待审报销单。"""
    try:
        expense = await withdraw(session, expense_id=expense_id, user_id=current_user.id)
    except InvalidTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await session.commit()
    return await _read_with_attachments(session, expense)


@router.get("/{expense_id}/attachments/{attachment_id}")
async def download_attachment(
    expense_id: int,
    attachment_id: int,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> FileResponse:
    """下载报销附件：本人或管理员可访问，其余 404。"""
    expense = await repo.get(session, expense_id)
    if expense is None or (
        expense.user_id != current_user.id and current_user.role != UserRole.ADMIN
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="报销单不存在")
    attachments = await repo.list_attachments(session, expense_id)
    attachment = next((a for a in attachments if a.id == attachment_id), None)
    if attachment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    return FileResponse(
        attachment.file_path,
        filename=attachment.filename,
        media_type=attachment.mime_type,
    )
