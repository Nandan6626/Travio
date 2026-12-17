from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile, get_fx_client
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.budget import (
    BudgetLimitIn,
    BudgetLimitOut,
    BudgetOut,
    ExpenseIn,
    ExpenseListOut,
    ExpenseOut,
    ExpenseUpdateIn,
)
from app.services.fx import FxClient
from app.services.trips.access import get_trip_for
from app.services.trips.budget import (
    create_expense,
    delete_expense,
    list_expenses,
    load_trip_budget_with_members,
    update_budget_limit,
    update_expense,
)

router = APIRouter(prefix="/trips", tags=["budget"])


@router.get("/{trip_id}/budget", response_model=BudgetOut)
async def get_trip_budget(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    fx: FxClient = Depends(get_fx_client),
) -> BudgetOut:
    """Compute the trip budget across planned stops, saved bookings, and expenses."""
    response.headers["Cache-Control"] = "no-store"
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="view")
    return await load_trip_budget_with_members(db, trip, fx)


@router.patch("/{trip_id}/budget-limit", response_model=BudgetLimitOut)
async def patch_trip_budget_limit(
    trip_id: Annotated[uuid.UUID, Path()],
    body: BudgetLimitIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> BudgetLimitOut:
    """Update the user's target budget limit for a trip (OWNER/EDITOR, stale-checked)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    return await update_budget_limit(db, trip, body)


@router.get("/{trip_id}/expenses", response_model=ExpenseListOut)
async def read_trip_expenses(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> ExpenseListOut:
    """List manual expenses for a trip (OWNER/EDITOR/VIEWER)."""
    response.headers["Cache-Control"] = "no-store"
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="view")
    return await list_expenses(db, trip)


@router.post(
    "/{trip_id}/expenses",
    response_model=ExpenseOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_trip_expense(
    trip_id: Annotated[uuid.UUID, Path()],
    body: ExpenseIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> ExpenseOut:
    """Record a manual expense against a trip (OWNER/EDITOR)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    return await create_expense(db, trip, profile.id, body)


@router.patch("/{trip_id}/expenses/{expense_id}", response_model=ExpenseOut)
async def patch_trip_expense(
    trip_id: Annotated[uuid.UUID, Path()],
    expense_id: Annotated[uuid.UUID, Path()],
    body: ExpenseUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> ExpenseOut:
    """Edit an existing manual expense (OWNER/EDITOR)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    return await update_expense(db, trip, expense_id, body)


@router.delete(
    "/{trip_id}/expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_trip_expense(
    trip_id: Annotated[uuid.UUID, Path()],
    expense_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a manual expense from a trip (OWNER/EDITOR)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await delete_expense(db, trip, expense_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
