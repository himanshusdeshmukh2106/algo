"""
API Routes for the NIFTY 50 Trading System

This module defines all REST API endpoints for system control,
data retrieval, trade management, and Zerodha integration.
"""

from fastapi import APIRouter
from app.api.endpoints import strategy, trades, system, control, zerodha, strategies, rl_management

# Create main API router
api_router = APIRouter()

# Include endpoint routers
api_router.include_router(
    strategies.router,
    prefix="/strategies",
    tags=["strategies"]
)

api_router.include_router(
    strategy.router,
    prefix="/strategy",
    tags=["strategy"]
)

api_router.include_router(
    trades.router,
    prefix="/trades",
    tags=["trades"]
)

api_router.include_router(
    system.router,
    prefix="/system",
    tags=["system"]
)

api_router.include_router(
    control.router,
    prefix="/control",
    tags=["control"]
)

api_router.include_router(
    zerodha.router,
    prefix="/zerodha",
    tags=["zerodha"]
)

api_router.include_router(
    rl_management.router,
    tags=["rl-management"]
)

@api_router.get("/")
async def api_root():
    """API root endpoint"""
    return {"message": "NIFTY 50 Trading System API", "version": "1.0.0"}