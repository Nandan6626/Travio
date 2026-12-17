from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.expense import TripExpense
from app.models.profile import Profile
from app.models.travel import TripFlight, TripStay
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.schemas.budget import (
    BudgetCategoryOut,
    BudgetDayOut,
    BudgetFxOut,
    BudgetLimitIn,
    BudgetLimitOut,
    BudgetLineOut,
    BudgetMemberOut,
    BudgetOut,
    BudgetTotalsOut,
    EXPENSE_CATEGORIES,
    ExpenseIn,
    ExpenseListOut,
    ExpenseOut,
    ExpenseUpdateIn,
)
from app.services.duffel import ensure_utc
from app.services.fx import FxClient, FxRates, q2, to_decimal
from app.services.trips.editing import _touch_trip, check_not_stale

ZERO = Decimal("0.00")
MAX_BUDGET_LINES = 300

CATEGORY_LABELS: dict[str, str] = {
    "stay": "Stay",
    "food": "Food",
    "transport": "Transport",
    "flights": "Flights",
    "activities": "Activities",
    "shopping": "Shopping",
    "other": "Other",
}

_SOURCE_ORDER = {"planned": 0, "booking": 1, "expense": 2}


def map_stop_category_to_budget(category: str | None) -> str:
    """Map a TripItem stop category to one of the 7 budget categories."""
    cleaned = (category or "").strip().lower()
    if cleaned == "food":
        return "food"
    if cleaned == "transport":
        return "transport"
    if cleaned == "stays":
        return "stay"
    if cleaned == "shopping":
        return "shopping"
    return "activities"


def _flight_title(flight: TripFlight) -> str:
    snap = flight.snapshot_json or {}
    slices = snap.get("slices") or []
    route = ""
    if slices and isinstance(slices, list):
        first = slices[0] or {}
        orig = first.get("origin_iata") or ""
        dest = first.get("destination_iata") or ""
        if orig and dest:
            arrow = "⇄" if len(slices) > 1 else "→"
            route = f" ({orig} {arrow} {dest})"
    return f"Flight: {flight.owner_name}{route}"


def _build_raw_planned_lines(
    trip: Trip,
    days: Sequence[TripDay],
    has_real_stays: bool,
) -> list[dict]:
    lines: list[dict] = []
    trip_currency = (trip.currency or "INR").strip().upper()
    travelers_dec = Decimal(max(1, int(trip.travelers or 1)))

    for day in sorted(days, key=lambda d: d.day_number):
        for item in sorted(day.items, key=lambda i: i.position):
            if item.cost_estimate is None:
                continue
            unit_cost = to_decimal(item.cost_estimate)
            if unit_cost <= ZERO:
                continue
            group_cost = q2(unit_cost * travelers_dec)
            lines.append(
                {
                    "source": "planned",
                    "category": map_stop_category_to_budget(item.category),
                    "title": item.name,
                    "amount_original": group_cost,
                    "currency_original": trip_currency,
                    "day_number": day.day_number,
                    "estimated": item.cost_kind != "verified",
                    "warning": None,
                }
            )

    breakdown = trip.budget.get("breakdown") if isinstance(trip.budget, dict) else None
    if isinstance(breakdown, dict):
        extras_spec = [
            ("stay", "stay", "Accommodation estimate from your plan", has_real_stays),
            ("food", "food", "Meals estimate from your plan", False),
            ("transport", "transport", "Local transport estimate from your plan", False),
            ("other", "other", "Miscellaneous buffer from your plan", False),
        ]
        for key, cat, label, skip in extras_spec:
            if skip:
                continue
            raw_val = breakdown.get(key)
            if raw_val is None:
                continue
            amt = q2(to_decimal(raw_val))
            if amt <= ZERO:
                continue
            lines.append(
                {
                    "source": "planned",
                    "category": cat,
                    "title": label,
                    "amount_original": amt,
                    "currency_original": trip_currency,
                    "day_number": None,
                    "estimated": True,
                    "warning": None,
                }
            )

    return lines


def _build_raw_booking_lines(
    flights: Sequence[TripFlight],
    stays: Sequence[TripStay],
    *,
    now: datetime,
) -> tuple[list[dict], bool]:
    lines: list[dict] = []
    any_flight_flagged = False

    for flight in flights:
        is_flagged = (not flight.available) or (ensure_utc(flight.expires_at) <= now)
        if is_flagged:
            any_flight_flagged = True
        amt = q2(to_decimal(flight.total_amount))
        lines.append(
            {
                "source": "booking",
                "category": "flights",
                "title": _flight_title(flight),
                "amount_original": amt,
                "currency_original": (flight.total_currency or "INR").strip().upper(),
                "day_number": None,
                "estimated": False,
                "warning": "Price may have changed" if is_flagged else None,
            }
        )

    for stay in stays:
        if stay.price_total is None:
            continue
        amt = q2(to_decimal(stay.price_total))
        if amt < ZERO:
            continue
        lines.append(
            {
                "source": "booking",
                "category": "stay",
                "title": stay.name,
                "amount_original": amt,
                "currency_original": (stay.currency or "INR").strip().upper(),
                "day_number": None,
                "estimated": False,
                "warning": None,
            }
        )

    return lines, any_flight_flagged


def _build_raw_expense_lines(
    expenses: Sequence[TripExpense],
    day_number_by_id: dict[uuid.UUID, int],
) -> list[dict]:
    lines: list[dict] = []
    for exp in expenses:
        lines.append(
            {
                "source": "expense",
                "category": exp.category,
                "title": exp.title,
                "amount_original": q2(to_decimal(exp.amount)),
                "currency_original": (exp.currency or "INR").strip().upper(),
                "day_number": day_number_by_id.get(exp.day_id) if exp.day_id else None,
                "estimated": False,
                "warning": None,
                "expense_id": exp.id,
            }
        )
    return lines


async def compute_trip_budget(
    trip: Trip,
    days: Sequence[TripDay],
    flights: Sequence[TripFlight],
    stays: Sequence[TripStay],
    expenses: Sequence[TripExpense],
    fx: FxClient,
    *,
    now: datetime | None = None,
) -> BudgetOut:
    """Compute a complete Decimal trip budget across planned stops, bookings, and expenses."""
    curr_time = ensure_utc(now or datetime.now(timezone.utc))
    trip_currency = (trip.currency or "INR").strip().upper()
    travelers = max(1, int(trip.travelers or 1))

    sorted_days = sorted(days, key=lambda d: d.day_number)
    day_number_by_id = {d.id: d.day_number for d in sorted_days}

    planned_raw = _build_raw_planned_lines(trip, sorted_days, has_real_stays=len(stays) > 0)
    booking_raw, any_flight_flagged = _build_raw_booking_lines(flights, stays, now=curr_time)
    expense_raw = _build_raw_expense_lines(expenses, day_number_by_id)

    all_raw = [*planned_raw, *booking_raw, *expense_raw]

    needs_fx = any(line["currency_original"] != trip_currency for line in all_raw)
    fx_rates: FxRates | None = await fx.rates(trip_currency) if needs_fx else None

    cat_buckets: dict[str, dict[str, Decimal]] = {
        cat: {"planned": ZERO, "booked": ZERO, "spent": ZERO}
        for cat in EXPENSE_CATEGORIES
    }
    day_totals: dict[int, Decimal] = {d.day_number: ZERO for d in sorted_days}
    whole_trip_total = ZERO

    planned_total = ZERO
    booked_total = ZERO
    spent_total = ZERO

    converted_lines: list[BudgetLineOut] = []
    unconverted_lines: list[BudgetLineOut] = []

    used_fx = False
    fx_date: str | None = None
    fx_stale = False

    for raw in all_raw:
        src_cur = raw["currency_original"]
        orig_amt = raw["amount_original"]

        if src_cur == trip_currency:
            conv_amt = q2(orig_amt)
        else:
            conv_amt, info = FxClient.convert_from_rates(
                orig_amt, src_cur, trip_currency, fx_rates
            )
            if info.get("date"):
                fx_date = info["date"]
            if info.get("stale"):
                fx_stale = True
            if conv_amt is not None:
                used_fx = True

        line_out = BudgetLineOut(
            source=raw["source"],
            category=raw["category"],
            title=raw["title"],
            amount_original=orig_amt,
            currency_original=src_cur,
            amount=conv_amt,
            day_number=raw["day_number"],
            estimated=raw["estimated"],
            warning=raw["warning"],
            expense_id=raw.get("expense_id"),
        )

        if conv_amt is None:
            unconverted_lines.append(line_out)
            continue

        converted_lines.append(line_out)
        cat = raw["category"]
        src = raw["source"]
        if src == "planned":
            planned_total += conv_amt
            cat_buckets[cat]["planned"] += conv_amt
        elif src == "booking":
            booked_total += conv_amt
            cat_buckets[cat]["booked"] += conv_amt
        else:
            spent_total += conv_amt
            cat_buckets[cat]["spent"] += conv_amt

        day_num = raw["day_number"]
        if day_num is not None and day_num in day_totals:
            day_totals[day_num] += conv_amt
        else:
            whole_trip_total += conv_amt

    planned_total = q2(planned_total)
    booked_total = q2(booked_total)
    spent_total = q2(spent_total)
    grand_total = q2(planned_total + booked_total + spent_total)
    per_person = q2(grand_total / Decimal(travelers))
    whole_trip_total = q2(whole_trip_total)

    categories_out: list[BudgetCategoryOut] = []
    for cat in EXPENSE_CATEGORIES:
        p = q2(cat_buckets[cat]["planned"])
        b = q2(cat_buckets[cat]["booked"])
        s = q2(cat_buckets[cat]["spent"])
        t = q2(p + b + s)
        pct = (
            q2((t / grand_total) * Decimal("100"))
            if grand_total > ZERO
            else ZERO
        )
        categories_out.append(
            BudgetCategoryOut(
                key=cat,
                label=CATEGORY_LABELS[cat],
                planned=p,
                booked=b,
                spent=s,
                total=t,
                pct=pct,
            )
        )

    per_day_out = [
        BudgetDayOut(
            day_number=d.day_number,
            date=d.date,
            total=q2(day_totals[d.day_number]),
        )
        for d in sorted_days
    ]

    budget_limit = (
        q2(to_decimal(trip.budget_limit)) if trip.budget_limit is not None else None
    )
    vs_limit: Decimal | None = None
    limit_status: str | None = None
    if budget_limit is not None:
        vs_limit = q2(budget_limit - grand_total)
        if grand_total > budget_limit:
            limit_status = "over"
        elif budget_limit == ZERO or grand_total >= budget_limit * Decimal("0.90"):
            limit_status = "near"
        else:
            limit_status = "under"

    converted_lines.sort(
        key=lambda l: (
            l.day_number is None,
            l.day_number if l.day_number is not None else 9999,
            _SOURCE_ORDER.get(l.source, 9),
        )
    )

    warnings: list[str] = []
    if fx_stale and fx_date:
        warnings.append(f"Exchange rates are from {fx_date}.")
    if unconverted_lines:
        warnings.append(
            "Some amounts are in other currencies and are not in the total because exchange rates were unavailable."
        )
    if any_flight_flagged:
        warnings.append("Some saved flights have expired or may have changed price.")

    fx_out = (
        BudgetFxOut(base=trip_currency, date=fx_date, stale=fx_stale)
        if used_fx or fx_stale
        else None
    )

    return BudgetOut(
        currency=trip_currency,
        travelers=travelers,
        budget_limit=budget_limit,
        totals=BudgetTotalsOut(
            grand=grand_total,
            per_person=per_person,
            planned=planned_total,
            booked=booked_total,
            spent=spent_total,
        ),
        categories=categories_out,
        per_day=per_day_out,
        whole_trip_total=whole_trip_total,
        vs_limit=vs_limit,
        status=limit_status,
        lines=converted_lines[:MAX_BUDGET_LINES],
        unconverted=unconverted_lines,
        fx=fx_out,
        warnings=warnings,
        trip_updated_at=trip.updated_at,
    )


async def load_trip_budget(
    db: AsyncSession,
    trip: Trip,
    fx: FxClient,
) -> BudgetOut:
    """Load trip days/items/flights/stays/expenses and compute BudgetOut."""
    days = (
        await db.execute(
            select(TripDay)
            .where(TripDay.trip_id == trip.id)
            .options(selectinload(TripDay.items))
            .order_by(TripDay.day_number)
        )
    ).scalars().all()
    flights = (
        await db.execute(
            select(TripFlight)
            .where(TripFlight.trip_id == trip.id)
            .order_by(TripFlight.created_at.desc())
        )
    ).scalars().all()
    stays = (
        await db.execute(
            select(TripStay)
            .where(TripStay.trip_id == trip.id)
            .order_by(TripStay.check_in.asc())
        )
    ).scalars().all()
    expenses = (
        await db.execute(
            select(TripExpense)
            .where(TripExpense.trip_id == trip.id)
            .order_by(TripExpense.spent_on.desc(), TripExpense.created_at.desc())
        )
    ).scalars().all()

    return await compute_trip_budget(trip, days, flights, stays, expenses, fx)


async def load_trip_budget_with_members(
    db: AsyncSession,
    trip: Trip,
    fx: FxClient,
) -> BudgetOut:
    budget_out = await load_trip_budget(db, trip, fx)
    members = await list_member_info(db, trip.id)
    return budget_out.model_copy(update={"members": members})


def _expense_to_out(
    row: TripExpense,
    names_by_user: dict[uuid.UUID, str],
) -> ExpenseOut:
    return ExpenseOut(
        id=row.id,
        trip_id=row.trip_id,
        day_id=row.day_id,
        item_id=row.item_id,
        category=row.category,
        title=row.title,
        amount=q2(to_decimal(row.amount)),
        currency=row.currency,
        spent_on=row.spent_on,
        paid_by=row.paid_by,
        paid_by_name=names_by_user.get(row.paid_by) if row.paid_by else None,
        notes=row.notes,
        created_by=row.created_by,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _member_display_names(
    db: AsyncSession,
    trip_id: uuid.UUID,
) -> dict[uuid.UUID, str]:
    members = await list_member_info(db, trip_id)
    return {m.user_id: m.display_name for m in members}


async def list_member_info(
    db: AsyncSession,
    trip_id: uuid.UUID,
) -> list[BudgetMemberOut]:
    rows = (
        await db.execute(
            select(TripMember.user_id, TripMember.role, Profile.display_name, Profile.email)
            .join(Profile, Profile.id == TripMember.user_id)
            .where(TripMember.trip_id == trip_id)
        )
    ).all()
    result: list[BudgetMemberOut] = []
    for uid, role, display_name, email in rows:
        if display_name and display_name.strip():
            label = display_name.strip()
        elif email and "@" in email:
            label = email.split("@", 1)[0]
        else:
            label = "Member"
        result.append(BudgetMemberOut(user_id=uid, display_name=label, role=role))
    return result


async def list_expenses(db: AsyncSession, trip: Trip) -> ExpenseListOut:
    """List manual expenses for a trip ordered newest first along with member names."""
    rows = (
        await db.execute(
            select(TripExpense)
            .where(TripExpense.trip_id == trip.id)
            .order_by(TripExpense.spent_on.desc(), TripExpense.created_at.desc())
        )
    ).scalars().all()
    members = await list_member_info(db, trip.id)
    names = {m.user_id: m.display_name for m in members}
    return ExpenseListOut(
        items=[_expense_to_out(r, names) for r in rows],
        members=members,
    )


async def _validate_expense_refs(
    db: AsyncSession,
    trip: Trip,
    *,
    day_id: uuid.UUID | None,
    item_id: uuid.UUID | None,
    paid_by: uuid.UUID | None,
    spent_on,
) -> None:
    if spent_on is not None and trip.start_date is not None:
        end_date = trip.start_date + timedelta(days=max(int(trip.num_days or 1) - 1, 0))
        min_date = trip.start_date - timedelta(days=30)
        max_date = end_date + timedelta(days=30)
        if spent_on < min_date or spent_on > max_date:
            raise HTTPException(
                status_code=422,
                detail="Expense date must be within 30 days of the trip dates",
            )

    if day_id is not None:
        found_day = (
            await db.execute(
                select(TripDay.id).where(
                    TripDay.id == day_id,
                    TripDay.trip_id == trip.id,
                )
            )
        ).scalar_one_or_none()
        if found_day is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Day not found on this trip",
            )

    if item_id is not None:
        item_day_id = (
            await db.execute(
                select(TripItem.day_id)
                .join(TripDay, TripDay.id == TripItem.day_id)
                .where(TripItem.id == item_id, TripDay.trip_id == trip.id)
            )
        ).scalar_one_or_none()
        if item_day_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stop not found on this trip",
            )
        if day_id is not None and item_day_id != day_id:
            raise HTTPException(
                status_code=422,
                detail="Stop does not belong to the selected day",
            )

    if paid_by is not None:
        member = (
            await db.execute(
                select(TripMember.user_id).where(
                    TripMember.trip_id == trip.id,
                    TripMember.user_id == paid_by,
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise HTTPException(
                status_code=422,
                detail="Payer must be a member of this trip",
            )


async def create_expense(
    db: AsyncSession,
    trip: Trip,
    user_id: uuid.UUID,
    body: ExpenseIn,
) -> ExpenseOut:
    """Create a manual expense on a trip and advance trips.updated_at."""
    await _validate_expense_refs(
        db,
        trip,
        day_id=body.day_id,
        item_id=body.item_id,
        paid_by=body.paid_by,
        spent_on=body.spent_on,
    )
    now = datetime.now(timezone.utc)
    row = TripExpense(
        trip_id=trip.id,
        day_id=body.day_id,
        item_id=body.item_id,
        category=body.category,
        title=body.title,
        amount=q2(body.amount),
        currency=body.currency,
        spent_on=body.spent_on,
        paid_by=body.paid_by,
        notes=body.notes,
        created_by=user_id,
        updated_at=now,
    )
    db.add(row)
    _touch_trip(trip)
    await db.commit()
    await db.refresh(row)
    names = await _member_display_names(db, trip.id)
    return _expense_to_out(row, names)


async def update_expense(
    db: AsyncSession,
    trip: Trip,
    expense_id: uuid.UUID,
    body: ExpenseUpdateIn,
) -> ExpenseOut:
    """Update a manual expense on a trip and advance trips.updated_at."""
    row = (
        await db.execute(
            select(TripExpense).where(
                TripExpense.id == expense_id,
                TripExpense.trip_id == trip.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense not found",
        )

    fields = body.model_fields_set
    new_day_id = body.day_id if "day_id" in fields else row.day_id
    new_item_id = body.item_id if "item_id" in fields else row.item_id
    new_paid_by = body.paid_by if "paid_by" in fields else row.paid_by
    new_spent_on = body.spent_on if "spent_on" in fields else row.spent_on

    await _validate_expense_refs(
        db,
        trip,
        day_id=new_day_id,
        item_id=new_item_id,
        paid_by=new_paid_by,
        spent_on=new_spent_on,
    )

    if "title" in fields:
        if not body.title:
            raise HTTPException(status_code=422, detail="Title is required")
        row.title = body.title
    if "category" in fields:
        if not body.category:
            raise HTTPException(status_code=422, detail="Category is required")
        row.category = body.category
    if "amount" in fields:
        if body.amount is None:
            raise HTTPException(status_code=422, detail="Amount is required")
        row.amount = q2(body.amount)
    if "currency" in fields:
        if not body.currency:
            raise HTTPException(status_code=422, detail="Currency is required")
        row.currency = body.currency
    if "spent_on" in fields:
        row.spent_on = body.spent_on
    if "day_id" in fields:
        row.day_id = body.day_id
    if "item_id" in fields:
        row.item_id = body.item_id
    if "paid_by" in fields:
        row.paid_by = body.paid_by
    if "notes" in fields:
        row.notes = body.notes

    row.updated_at = datetime.now(timezone.utc)
    _touch_trip(trip)
    await db.commit()
    await db.refresh(row)
    names = await _member_display_names(db, trip.id)
    return _expense_to_out(row, names)


async def delete_expense(
    db: AsyncSession,
    trip: Trip,
    expense_id: uuid.UUID,
) -> None:
    """Delete a manual expense from a trip and advance trips.updated_at."""
    row = (
        await db.execute(
            select(TripExpense).where(
                TripExpense.id == expense_id,
                TripExpense.trip_id == trip.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense not found",
        )
    await db.delete(row)
    _touch_trip(trip)
    await db.commit()


async def update_budget_limit(
    db: AsyncSession,
    trip: Trip,
    body: BudgetLimitIn,
) -> BudgetLimitOut:
    """Set or clear trip.budget_limit with optimistic stale check."""
    check_not_stale(trip, body.base_updated_at)
    prev = trip.updated_at
    trip.budget_limit = q2(body.budget_limit) if body.budget_limit is not None else None
    _touch_trip(trip, prev_updated_at=prev)
    await db.commit()
    await db.refresh(trip)
    return BudgetLimitOut(
        trip_id=trip.id,
        budget_limit=trip.budget_limit,
        currency=(trip.currency or "INR").strip().upper(),
        updated_at=trip.updated_at,
    )
