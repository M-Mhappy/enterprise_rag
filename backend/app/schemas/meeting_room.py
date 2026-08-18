from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MeetingRoomCreate(BaseModel):
    """管理员新增会议室。"""

    name: str = Field(min_length=1, max_length=64)
    capacity: int = Field(gt=0, le=500)
    location: str = ""
    equipment: str = ""


class MeetingRoomUpdate(BaseModel):
    """管理员编辑会议室，仅更新传入字段。"""

    name: str | None = Field(default=None, min_length=1, max_length=64)
    capacity: int | None = Field(default=None, gt=0, le=500)
    location: str | None = None
    equipment: str | None = None
    is_active: bool | None = None


class MeetingRoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity: int
    location: str
    equipment: str
    is_active: bool


class BookingCreate(BaseModel):
    """员工预约：同房间同时段仅一个生效预约（数据库部分唯一索引兜底）。"""

    room_id: int
    booking_date: date
    start_hour: int = Field(ge=9, le=16)

    @field_validator("booking_date")
    @classmethod
    def _not_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("booking_date must not be in the past")
        return value


class BookingRead(BaseModel):
    """预约展示，booker_name 由 API 层从 users 表补充（员工互见预约人）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    room_id: int
    user_id: int
    booker_name: str
    booking_date: date
    start_hour: int
    status: str
    created_at: datetime


class AvailableRoomRead(BaseModel):
    """当天某会议室的可用性：free_hours 为该日空闲的 start_hour 列表。"""

    id: int
    name: str
    capacity: int
    location: str
    equipment: str
    free_hours: list[int]
