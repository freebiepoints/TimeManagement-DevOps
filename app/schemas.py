from datetime import datetime, timezone

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models import TaskStatus, TriageReason


class FlexibleTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    duration: int = Field(gt=0)
    scheduled_at: AwareDatetime | None = None
    status: TaskStatus = TaskStatus.PENDING


class FlexibleTaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    duration: int | None = Field(default=None, gt=0)
    scheduled_at: AwareDatetime | None = None
    status: TaskStatus | None = None

    @model_validator(mode="after")
    def reject_nulls(self):
        if any(
            getattr(self, field) is None
            for field in self.model_fields_set
            if field != "scheduled_at"
        ):
            raise ValueError("Updated fields cannot be null")
        return self


class FlexibleTaskResponse(FlexibleTaskCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scheduled_at: datetime | None = None

    @field_validator("scheduled_at", mode="before")
    @classmethod
    def normalize_naive_database_datetime(
        cls, value: datetime | None
    ) -> datetime | None:
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class TriageLogCreate(BaseModel):
    reason: TriageReason
    is_high_value_pivot: bool = False
    resolution: str = Field(min_length=1)


class TriageLogUpdate(BaseModel):
    reason: TriageReason | None = None
    is_high_value_pivot: bool | None = None
    resolution: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def reject_nulls(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Updated fields cannot be null")
        return self


class TriageLogResponse(TriageLogCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class BalancePointsResponse(BaseModel):
    points: int
    completed_tasks: int
    high_value_pivots: int
