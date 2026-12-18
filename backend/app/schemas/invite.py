from datetime import date as DateValue
from typing import Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UtcDatetime

InviteRole = Literal["EDITOR", "VIEWER"]
MemberRole = Literal["OWNER", "EDITOR", "VIEWER"]
InviteStatus = Literal["active", "expired", "revoked", "used_up"]


class InviteCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: InviteRole = "EDITOR"
    expires_in_days: Literal[1, 7, 30] = 7
    max_uses: int = Field(default=10, ge=1, le=50)


class InviteCreatedOut(BaseModel):
    id: uuid.UUID
    role: InviteRole
    expires_at: UtcDatetime
    max_uses: int
    use_count: int
    token: str
    url_path: str


class InviteOut(BaseModel):
    id: uuid.UUID
    role: InviteRole
    expires_at: UtcDatetime
    max_uses: int
    use_count: int
    revoked_at: UtcDatetime | None = None
    created_at: UtcDatetime
    last_used_at: UtcDatetime | None = None
    status: InviteStatus


class InviteListOut(BaseModel):
    items: list[InviteOut]


class InviteTokenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Service enforces strict token regex and maps invalid format to 404 invite_not_found
    token: str = Field(min_length=1, max_length=256)


class InvitePreviewOut(BaseModel):
    trip_id: uuid.UUID | None = None
    trip_title: str
    city: str | None = None
    start_date: DateValue | None = None
    end_date: DateValue | None = None
    member_count: int
    role: InviteRole
    invited_by: str
    expires_at: UtcDatetime
    already_member: bool
    your_role: MemberRole | None = None


class InviteAcceptOut(BaseModel):
    trip_id: uuid.UUID
    role: MemberRole
    already_member: bool


class MemberOut(BaseModel):
    user_id: uuid.UUID
    display_name: str
    avatar_url: str | None = None
    role: MemberRole
    joined_at: UtcDatetime
    is_you: bool


class MemberListOut(BaseModel):
    items: list[MemberOut]


class MemberRoleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: InviteRole
