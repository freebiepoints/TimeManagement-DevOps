import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class TriageReason(str, enum.Enum):
    SPILLOVER = "SPILLOVER"
    DISRUPTION = "DISRUPTION"
    PIVOT = "PIVOT"
    FRICTION = "FRICTION"


class FlexibleTask(Base):
    __tablename__ = "flexible_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    duration: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus), nullable=False, default=TaskStatus.PENDING
    )


class TriageLog(Base):
    __tablename__ = "triage_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reason: Mapped[TriageReason] = mapped_column(Enum(TriageReason), nullable=False)
    is_high_value_pivot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolution: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
