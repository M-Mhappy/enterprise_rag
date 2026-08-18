from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

LEAVE_TYPES = {"事假", "病假", "年假"}


class LeaveCreate(BaseModel):
    """员工提交请假申请（固定表单字段）。"""

    leave_type: str
    reason: str = Field(min_length=1, max_length=200)
    start_date: date
    end_date: date
    requester_name: str = Field(min_length=1, max_length=32)
    supervisor: str = Field(default="", max_length=32)

    @field_validator("leave_type")
    @classmethod
    def _type_ok(cls, value: str) -> str:
        if value not in LEAVE_TYPES:
            raise ValueError("leave_type 必须为 事假/病假/年假")
        return value

    @field_validator("end_date")
    @classmethod
    def _end_after_start(cls, value: date, info) -> date:
        start = info.data.get("start_date")
        if start and value < start:
            raise ValueError("end_date 不得早于 start_date")
        return value


class LeaveRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    leave_type: str
    reason: str
    start_date: date
    end_date: date
    requester_name: str
    supervisor: str
    status: str
    review_comment: str | None
    reviewed_at: datetime | None
    created_at: datetime


class ReviewAction(BaseModel):
    """管理员审核动作：approved=True 批准，False 驳回；comment 为审核意见。"""

    approved: bool
    comment: str = Field(default="", max_length=200)
