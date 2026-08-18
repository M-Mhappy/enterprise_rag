from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class MeetingRoom(Base):
    """会议室：名称/容量/位置/设备，由管理员维护。"""

    __tablename__ = "meeting_rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    capacity: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(Text, default="")
    equipment: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MeetingRoomBooking(Base):
    """预约：当天 9:00-17:00 内某 1 小时时段，先到先得。

    status: active | cancelled（取消/解锁后保留历史，释放时段）。
    部分唯一索引保证同房间同日期同时段仅一个 active 预约。
    """

    __tablename__ = "meeting_room_bookings"
    __table_args__ = (
        Index(
            "uq_booking_slot_active", "room_id", "booking_date", "start_hour",
            unique=True, postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("meeting_rooms.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    booking_date: Mapped[date] = mapped_column(Date)
    start_hour: Mapped[int] = mapped_column(Integer)  # 9..16，表示 9:00-10:00 … 16:00-17:00
    status: Mapped[str] = mapped_column(Text, default="active")  # active|cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
