from datetime import datetime
from typing import TYPE_CHECKING
import uuid
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.profile import Profile


class TravelProfile(TimestampMixin, Base):
    """Per-user onboarding travel preferences used to personalize itineraries."""

    __tablename__ = "travel_profiles"
    __table_args__ = (
        CheckConstraint(
            "pace IN ('relaxed','balanced','packed')",
            name="pace_valid",
        ),
        CheckConstraint(
            "budget_level IN ('budget','mid','premium')",
            name="budget_level_valid",
        ),
        CheckConstraint(
            "food_pref IN ('any','vegetarian','vegan','jain','non_veg_lover')",
            name="food_pref_valid",
        ),
        CheckConstraint(
            "travel_with IN ('solo','partner','friends','family','kids')",
            name="travel_with_valid",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    pace: Mapped[str] = mapped_column(String(10), nullable=False)
    interests: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    budget_level: Mapped[str] = mapped_column(String(10), nullable=False)
    food_pref: Mapped[str] = mapped_column(String(20), nullable=False)
    travel_with: Mapped[str] = mapped_column(String(10), nullable=False)
    avoid: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    profile: Mapped["Profile"] = relationship(back_populates="travel_profile")
