from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal
import uuid

from app.schemas.itinerary import Itinerary

PLAN_STEPS: list[tuple[str, int]] = [
    ("understanding", 10),
    ("finding_places", 35),
    ("checking_weather", 60),
    ("building_days", 80),
    ("checking_budget", 90),
]

ProgressReporter = Callable[[str, int], Awaitable[None]]


@dataclass(frozen=True)
class PlanMessageInput:
    role: str
    kind: str
    content: str


@dataclass(frozen=True)
class PlanProfileInput:
    home_city: str | None = None
    currency: str = "INR"


@dataclass(frozen=True)
class PlanRequest:
    session_id: uuid.UUID
    user_id: uuid.UUID
    prompt: str
    messages: list[PlanMessageInput] = field(default_factory=list)
    profile: PlanProfileInput | None = None
    travel_profile: dict[str, Any] | None = None
    saved_places: list[dict[str, Any]] | None = None
    mode: Literal["create", "edit"] = "create"
    current_itinerary: dict | None = None
    edit_instruction: str | None = None


@dataclass(frozen=True)
class Ready:
    itinerary: Itinerary
    note: str | None = None
    summary: str | None = None


@dataclass(frozen=True)
class NeedsInput:
    question: str


PlanResult = Ready | NeedsInput


class PlannerError(Exception):
    """Expected planning failure carrying a short code and user-friendly message."""

    def __init__(self, code: str, friendly_message: str) -> None:
        super().__init__(friendly_message)
        self.code = code
        self.friendly_message = friendly_message


class Planner(ABC):
    """Interface implemented by fake and AI trip planners."""

    @abstractmethod
    async def plan(
        self,
        request: PlanRequest,
        report: ProgressReporter,
    ) -> PlanResult:
        """Produce a trip itinerary or ask one clarifying question."""
