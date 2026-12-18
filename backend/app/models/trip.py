from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.expense import TripExpense
    from app.models.travel import TripFlight, TripStay


class Trip(TimestampMixin, Base):
    """Saved user trip containing ordered days, stops, and sharing memberships."""

    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("num_days >= 0 AND num_days <= 30", name="num_days_range"),
        CheckConstraint("travelers >= 1 AND travelers <= 20", name="travelers_range"),
        CheckConstraint(
            "budget_limit IS NULL OR budget_limit >= 0",
            name="budget_limit_non_negative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    destination_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    destination_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    num_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    travelers: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
        server_default="2",
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )
    budget_limit: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )
    budget: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("planning_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    share_token: Mapped[str | None] = mapped_column(
        String(64),
        unique=True,
        nullable=True,
    )
    share_enabled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    share_show_budget: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )

    members: Mapped[list["TripMember"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    days: Mapped[list["TripDay"]] = relationship(
        back_populates="trip",
        order_by="TripDay.day_number",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    flights: Mapped[list["TripFlight"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        lazy="noload",
    )
    stays: Mapped[list["TripStay"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        lazy="noload",
    )
    expenses: Mapped[list["TripExpense"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        lazy="noload",
    )


class TripMember(Base):
    """Membership linking a user profile to a trip with OWNER/EDITOR/VIEWER role."""

    __tablename__ = "trip_members"
    __table_args__ = (
        CheckConstraint("role IN ('OWNER','EDITOR','VIEWER')", name="role_valid"),
    )

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("trips.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("profiles.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    trip: Mapped["Trip"] = relationship(back_populates="members")


class TripDay(Base):
    """Single day in a trip with optional weather, route geometry, and ordered items."""

    __tablename__ = "trip_days"
    __table_args__ = (
        CheckConstraint("day_number >= 1", name="day_number_positive"),
        UniqueConstraint("trip_id", "day_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[date | None] = mapped_column(Date, nullable=True)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    weather: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    route: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    trip: Mapped["Trip"] = relationship(back_populates="days")
    items: Mapped[list["TripItem"]] = relationship(
        back_populates="day",
        order_by="TripItem.position",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class TripItem(TimestampMixin, Base):
    """Scheduled stop or activity inside a trip day (cost_estimate is per person)."""

    __tablename__ = "trip_items"
    __table_args__ = (
        CheckConstraint("position >= 1", name="position_positive"),
        Index("ix_trip_items_day_position", "day_id", "position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    day_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("trip_days.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    start_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    duration_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    travel_from_prev_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_kind: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="estimated",
        server_default="estimated",
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    place_id: Mapped[str | None] = mapped_column(String(600), nullable=True)

    day: Mapped["TripDay"] = relationship(back_populates="items")
