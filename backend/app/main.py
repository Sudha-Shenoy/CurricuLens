"""
CurricuLens Backend Entry Point (Updated for Stage 7 Reconciled PCRA)
FastAPI application initialization, middleware setup, and router registration.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routes import health, upload, structure, comparison, cri, pcra, blooms, analytics, reports, auth


def create_application() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_TITLE,
        version=settings.APP_VERSION,
        docs_url="/docs" if settings.ENABLE_API_DOCS else None,
        redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Configure CORS strictly from environment-configured origins
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
    )

    # Register modular routes
    application.include_router(health.router)
    application.include_router(upload.router)
    application.include_router(structure.router)
    application.include_router(comparison.router)
    application.include_router(cri.router)
    application.include_router(pcra.router)
    application.include_router(blooms.router)
    application.include_router(analytics.router)
    application.include_router(reports.router)
    application.include_router(auth.router)

    return application


app = create_application()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
