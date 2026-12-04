"""
CurricuLens Backend Entry Point (Updated for Stage 7 Reconciled PCRA)
FastAPI application initialization, middleware setup, and router registration.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.routes import health, upload, structure, comparison, cri, pcra, blooms, analytics, reports, auth


class SecurityHeadersMiddleware:
    """Pure ASGI middleware applying security headers and converting uncaught errors inside CORSMiddleware."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_with_security_headers(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                headers = list(message.get("headers", []))
                existing_keys = {k.decode("latin-1").lower() for k, _ in headers}
                defaults = (
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                )
                for key_bytes, val_bytes in defaults:
                    if key_bytes.decode("latin-1") not in existing_keys:
                        headers.append((key_bytes, val_bytes))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_security_headers)
        except Exception:
            if response_started:
                raise
            # Emit 500 JSON inside CORSMiddleware so CORS headers are preserved on unexpected errors.
            resp = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error."},
            )
            await resp(scope, receive, send_with_security_headers)


def create_application() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_TITLE,
        version=settings.APP_VERSION,
        docs_url="/docs" if settings.ENABLE_API_DOCS else None,
        redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
    )

    # Security headers & error shield inside CORS wrapper; CORSMiddleware registered LAST so it wraps all responses & errors.
    application.add_middleware(SecurityHeadersMiddleware)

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
