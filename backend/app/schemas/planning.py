from datetime import datetime
from typing import Any
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlanGenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=3, max_length=2000)

    @field_validator("prompt", mode="before")
    @classmethod
    def strip_prompt(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class PlanMessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=2000)

    @field_validator("content", mode="before")
    @classmethod
    def strip_content(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class PlanAcceptedOut(BaseModel):
    session_id: uuid.UUID
    status: str
    poll_after_ms: int = 2000


class PlanMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    kind: str
    content: str
    created_at: datetime


class PlanSessionSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    created_at: datetime
    updated_at: datetime
    has_plan: bool
    applied_trip_id: uuid.UUID | None = None


class PlanSessionListOut(BaseModel):
    sessions: list[PlanSessionSummaryOut]
    limit: int
    offset: int
    has_more: bool


class PlanVersionSummaryOut(BaseModel):
    version: int
    parent_version: int | None
    source: str
    instruction: str | None
    summary: str | None
    created_at: datetime


class PlanVersionDetailOut(BaseModel):
    version: int
    snapshot: dict[str, Any]


class PlanSessionDetailOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    step: str | None
    progress: int
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    messages: list[PlanMessageOut]
    snapshot: dict[str, Any] | None
    snapshot_version: int
    current_version: int
    can_undo: bool
    last_change_summary: str | None = None
    poll_after_ms: int | None
    applied_trip_id: uuid.UUID | None = None
    applied_snapshot_version: int | None = None
    applied_at: datetime | None = None
