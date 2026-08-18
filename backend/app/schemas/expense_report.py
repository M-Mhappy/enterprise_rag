from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

EXPENSE_CATEGORIES = {"差旅", "办公", "招待", "其他"}


class ExpenseCreate(BaseModel):
    """员工提交报销单（单行明细固定字段）。"""

    category: str
    amount: Decimal = Field(ge=0, le=Decimal("9999999999.99"))
    occurred_date: date
    invoice_no: str = Field(default="", max_length=64)
    reason: str = Field(min_length=1, max_length=200)
    requester_name: str = Field(min_length=1, max_length=32)

    @field_validator("category")
    @classmethod
    def _cat_ok(cls, value: str) -> str:
        if value not in EXPENSE_CATEGORIES:
            raise ValueError("category 必须为 差旅/办公/招待/其他")
        return value


class AttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    size_bytes: int
    mime_type: str


class ExpenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category: str
    amount: Decimal
    occurred_date: date
    invoice_no: str
    reason: str
    requester_name: str
    status: str
    review_comment: str | None
    reviewed_at: datetime | None
    created_at: datetime
    attachments: list[AttachmentRead] = []

    @field_serializer("amount")
    def _serialize_amount(self, value: Decimal) -> str:
        """统一两位小数输出（金融惯例），如 520.00。"""
        return f"{value:.2f}"


class ExpenseReviewAction(BaseModel):
    """管理员审核动作（与请假 ReviewAction 同构）。"""

    approved: bool
    comment: str = Field(default="", max_length=200)
