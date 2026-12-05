"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.bonds import router as bonds_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.elasticity import router as elasticity_router
from app.api.v1.health import router as health_router
from app.api.v1.market_data import router as market_data_router
from app.api.v1.pricing import router as pricing_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(bonds_router)
api_v1_router.include_router(market_data_router)
api_v1_router.include_router(pricing_router)
api_v1_router.include_router(elasticity_router)
