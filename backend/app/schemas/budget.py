from datetime import date as DateValue
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Any, Literal
import uuid
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    field_validator,
)

from app.schemas.common import UtcDatetime

EXPENSE_CATEGORIES = (
    "stay",
    "food",
    "transport",
    "flights",
    "activities",
    "shopping",
    "other",
)
ExpenseCategory = Literal[
    "stay",
    "food",
    "transport",
    "flights",
    "activities",
    "shopping",
    "other",
]
CURRENCY_PATTERN = r"^[A-Z]{3}$"

_TWO_PLACES = Decimal("0.01")


def _serialize_money(value: Decimal | None) -> float | None:
    if value is None:
        return None
    return float(value.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP))


RoundedMoney = Annotated[
    Decimal,
    PlainSerializer(_serialize_money, return_type=float, when_used="json"),
]


class ExpenseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    category: ExpenseCategory
    amount: Decimal = Field(gt=Decimal("0"), le=Decimal("10000000"))
    currency: Annotated[str, Field(pattern=CURRENCY_PATTERN)] = "INR"
    spent_on: DateValue | None = None
    day_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    paid_by: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("title", "notes", mode="before")
    @classmethod
    def clean_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class ExpenseUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=120)
    category: ExpenseCategory | None = None
    amount: Decimal | None = Field(default=None, gt=Decimal("0"), le=Decimal("10000000"))
    currency: Annotated[str, Field(pattern=CURRENCY_PATTERN)] | None = None
    spent_on: DateValue | None = None
    day_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    paid_by: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("title", "notes", mode="before")
    @classmethod
    def clean_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trip_id: uuid.UUID
    day_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    category: ExpenseCategory
    title: str
    amount: RoundedMoney
    currency: str
    spent_on: DateValue | None = None
    paid_by: uuid.UUID | None = None
    paid_by_name: str | None = None
    notes: str | None = None
    created_by: uuid.UUID | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class BudgetMemberOut(BaseModel):
    user_id: uuid.UUID
    display_name: str
    role: str


class ExpenseListOut(BaseModel):
    items: list[ExpenseOut]
    members: list[BudgetMemberOut] = []


class BudgetLimitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    budget_limit: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100000000"))
    base_updated_at: UtcDatetime


class BudgetLimitOut(BaseModel):
    trip_id: uuid.UUID
    budget_limit: RoundedMoney | None = None
    currency: str
    updated_at: UtcDatetime


class BudgetTotalsOut(BaseModel):
    grand: RoundedMoney
    per_person: RoundedMoney
    planned: RoundedMoney
    booked: RoundedMoney
    spent: RoundedMoney


class BudgetCategoryOut(BaseModel):
    key: ExpenseCategory
    label: str
    planned: RoundedMoney
    booked: RoundedMoney
    spent: RoundedMoney
    total: RoundedMoney
    pct: RoundedMoney


class BudgetDayOut(BaseModel):
    day_number: int
    date: DateValue | None = None
    total: RoundedMoney


class BudgetLineOut(BaseModel):
    source: Literal["planned", "booking", "expense"]
    category: ExpenseCategory
    title: str
    amount_original: RoundedMoney
    currency_original: str
    amount: RoundedMoney | None = None
    day_number: int | None = None
    estimated: bool
    warning: str | None = None
    expense_id: uuid.UUID | None = None


class BudgetFxOut(BaseModel):
    base: str
    date: str | None = None
    stale: bool = False


class BudgetOut(BaseModel):
    currency: str
    travelers: int
    budget_limit: RoundedMoney | None = None
    totals: BudgetTotalsOut
    categories: list[BudgetCategoryOut]
    per_day: list[BudgetDayOut]
    whole_trip_total: RoundedMoney
    vs_limit: RoundedMoney | None = None
    status: Literal["under", "near", "over"] | None = None
    lines: list[BudgetLineOut]
    unconverted: list[BudgetLineOut]
    fx: BudgetFxOut | None = None
    warnings: list[str]
    trip_updated_at: UtcDatetime
    members: list[BudgetMemberOut] = []
