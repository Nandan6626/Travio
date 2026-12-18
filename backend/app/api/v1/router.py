from fastapi import APIRouter

from app.api.v1.airports import router as airports_router
from app.api.v1.budget import router as budget_router
from app.api.v1.health import router as health_router
from app.api.v1.invites import router as invites_router
from app.api.v1.me import router as me_router
from app.api.v1.members import router as members_router
from app.api.v1.places import router as places_router
from app.api.v1.plan import router as plan_router
from app.api.v1.saved_places import router as saved_places_router
from app.api.v1.sharing import router as sharing_router
from app.api.v1.social import router as social_router
from app.api.v1.travel import router as travel_router
from app.api.v1.trips import router as trips_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(me_router)
api_router.include_router(places_router)
api_router.include_router(airports_router)
api_router.include_router(saved_places_router)
api_router.include_router(plan_router)
api_router.include_router(trips_router)
api_router.include_router(invites_router)
api_router.include_router(members_router)
api_router.include_router(travel_router)
api_router.include_router(budget_router)
api_router.include_router(social_router)
api_router.include_router(sharing_router)
