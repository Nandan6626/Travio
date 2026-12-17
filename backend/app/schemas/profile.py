import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UtcDatetime


class ProfileOut(BaseModel):
    """Serialized user profile returned by /api/v1/me."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str | None
    avatar_url: str | None
    home_city: str | None
    currency: str
    onboarding_done: bool = False
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ProfileUpdate(BaseModel):
    """Fields a user may update on their own profile."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    home_city: str | None = Field(default=None, max_length=120)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")

    @field_validator("display_name", "home_city", mode="before")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip()
        return value
