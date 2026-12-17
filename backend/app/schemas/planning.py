from typing import Any
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UtcDatetime


class PlanGenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=3, max_length=2000)
    use_saved_places: bool = False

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


class PlanSessionRenameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        if isinstance(value, str):
            cleaned = value.strip()
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
                raise ValueError("Title cannot contain control characters")
            return cleaned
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
    created_at: UtcDatetime


class PlanSessionSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    has_plan: bool
    destination_name: str | None = None
    num_days: int | None = None
    applied_trip_id: uuid.UUID | None = None
    applied_trip_title: str | None = None
    current_version: int = 0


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
    created_at: UtcDatetime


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
    created_at: UtcDatetime
    updated_at: UtcDatetime
    messages: list[PlanMessageOut]
    snapshot: dict[str, Any] | None
    snapshot_version: int
    current_version: int
    can_undo: bool
    last_change_summary: str | None = None
    planned_for: str | None = None
    poll_after_ms: int | None
    applied_trip_id: uuid.UUID | None = None
    applied_snapshot_version: int | None = None
    applied_at: UtcDatetime | None = None
