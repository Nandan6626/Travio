from typing import Any
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UtcDatetime


def _validate_comment_body(value: Any) -> Any:
    if not isinstance(value, str):
        raise ValueError("Comment must be text")
    cleaned = value.strip()
    if len(cleaned) < 1 or len(cleaned) > 1000:
        raise ValueError("Comment must be between 1 and 1000 characters")
    return cleaned


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day_id: uuid.UUID | None = None
    body: str = Field(max_length=2000)

    @field_validator("body", mode="before")
    @classmethod
    def check_body(cls, value: Any) -> Any:
        return _validate_comment_body(value)


class CommentEditIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(max_length=2000)

    @field_validator("body", mode="before")
    @classmethod
    def check_body(cls, value: Any) -> Any:
        return _validate_comment_body(value)


class CommentAuthorOut(BaseModel):
    user_id: uuid.UUID
    display_name: str
    avatar_url: str | None = None


class CommentOut(BaseModel):
    id: uuid.UUID
    day_id: uuid.UUID | None = None
    author: CommentAuthorOut
    body: str
    created_at: UtcDatetime
    edited_at: UtcDatetime | None = None
    deleted: bool
    is_mine: bool
    can_edit: bool
    can_delete: bool


class CommentListOut(BaseModel):
    items: list[CommentOut]
    has_more: bool


class VoteSummaryOut(BaseModel):
    count: int
    mine: bool
    voters: list[str]


class VoteOut(BaseModel):
    item_id: uuid.UUID
    count: int
    mine: bool
    voters: list[str]


class SocialSummaryOut(BaseModel):
    comment_counts: dict[str, int]
    votes: dict[str, VoteSummaryOut]
    latest_activity_at: UtcDatetime | None = None
