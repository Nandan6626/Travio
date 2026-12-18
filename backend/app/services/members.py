import uuid
from fastapi import status
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.profile import Profile
from app.models.trip import TripMember
from app.schemas.invite import MemberOut
from app.services.trips.access import (
    format_owner_name,
    get_membership,
    require_trip_role,
)


async def list_members(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> list[MemberOut]:
    """List trip members ordered OWNER -> EDITOR -> VIEWER -> joined_at (any member)."""
    await require_trip_role(db, trip_id, caller_id, "VIEWER")

    role_order = case(
        (TripMember.role == "OWNER", 1),
        (TripMember.role == "EDITOR", 2),
        else_=3,
    )
    rows = (
        await db.execute(
            select(TripMember, Profile)
            .join(Profile, Profile.id == TripMember.user_id)
            .where(TripMember.trip_id == trip_id)
            .order_by(role_order.asc(), TripMember.created_at.asc())
        )
    ).all()

    return [
        MemberOut(
            user_id=member.user_id,
            display_name=format_owner_name(prof.display_name),
            avatar_url=prof.avatar_url,
            role=member.role,
            joined_at=member.created_at,
            is_you=(member.user_id == caller_id),
        )
        for member, prof in rows
    ]


async def change_member_role(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    target_user_id: uuid.UUID,
    new_role: str,
) -> MemberOut:
    """Update a non-owner member's role between EDITOR and VIEWER (OWNER only)."""
    await require_trip_role(db, trip_id, caller_id, "OWNER")

    target = await get_membership(db, trip_id, target_user_id)
    if target is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "member_not_found",
            "Member not found.",
        )

    if target.role == "OWNER":
        raise AppError(
            status.HTTP_409_CONFLICT,
            "cannot_change_owner",
            "The trip owner's role cannot be changed.",
        )

    target.role = new_role
    await db.commit()
    await db.refresh(target)

    prof = await db.get(Profile, target.user_id)
    return MemberOut(
        user_id=target.user_id,
        display_name=format_owner_name(prof.display_name if prof else None),
        avatar_url=prof.avatar_url if prof else None,
        role=target.role,
        joined_at=target.created_at,
        is_you=(target.user_id == caller_id),
    )


async def remove_member(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    target_user_id: uuid.UUID,
) -> None:
    """Remove a member (OWNER) or allow a non-owner to leave the trip."""
    await require_trip_role(db, trip_id, caller_id, "VIEWER")

    if target_user_id != caller_id:
        await require_trip_role(db, trip_id, caller_id, "OWNER")

    target = await get_membership(db, trip_id, target_user_id)
    if target is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "member_not_found",
            "Member not found.",
        )

    if target.role == "OWNER":
        raise AppError(
            status.HTTP_409_CONFLICT,
            "owner_cannot_leave",
            "The trip owner cannot leave or be removed. Delete the trip instead.",
        )

    await db.delete(target)
    await db.commit()
