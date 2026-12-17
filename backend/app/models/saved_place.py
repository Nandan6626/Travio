from typing import TYPE_CHECKING
import uuid
from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.profile import Profile


class SavedPlace(TimestampMixin, Base):
    """Per-user saved place snapshot with optional collection and personal note."""

    __tablename__ = "saved_places"
    __table_args__ = (
        UniqueConstraint("user_id", "place_key", name="uq_saved_places_user_place_key"),
        CheckConstraint(
            "category IN ('food','sights','stays','nature','temples','shopping','transport','other')",
            name="category_valid",
        ),
        CheckConstraint(
            "source IN ('explore','plan','trip','manual')",
            name="source_valid",
        ),
        Index("ix_saved_places_user_city", "user_id", "city"),
        Index("ix_saved_places_user_collection", "user_id", "collection"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    place_key: Mapped[str] = mapped_column(String(80), nullable=False)
    place_id: Mapped[str | None] = mapped_column(String(600), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    collection: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)

    profile: Mapped["Profile"] = relationship(back_populates="saved_places")
