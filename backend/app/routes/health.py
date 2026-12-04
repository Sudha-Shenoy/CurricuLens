"""
Health and Status Routes
Provides root welcome and service health monitoring endpoints.
"""

from fastapi import APIRouter

router = APIRouter(tags=["System Health & Info"])


@router.get(
    "/",
    summary="Root Welcome Endpoint",
    description="Returns welcome message and application identification for CurricuLens.",
)
async def root():
    return {
        "application": "CurricuLens",
        "message": "Welcome to CurricuLens",
    }


@router.get(
    "/health",
    summary="System Health Check",
    description="Returns current operational status of the CurricuLens backend service.",
)
async def health_check():
    return {
        "application": "CurricuLens",
        "status": "running",
    }
