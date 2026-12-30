from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analytics, auth, feedback, intelligence, product
from app.core.config import get_settings
from app.core.database import check_db_ready, init_db
from app.core.logging import configure_logging, logger


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.debug)
    settings.validate_production_settings()
    if settings.should_auto_create_schema:
        init_db()
    else:
        logger.info("AUTO_CREATE_SCHEMA disabled — run `alembic upgrade head` in release step.")
    logger.info(
        "ProductSignal AI started (provider=%s, env=%s, langfuse=%s, demo_public=%s)",
        settings.ai_provider,
        settings.app_env,
        settings.langfuse_enabled,
        settings.is_demo_public_enabled,
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ProductSignal AI API",
        description=(
            "AI-powered product intelligence platform transforming customer feedback into "
            "evidence-backed insights, RICE prioritization, editable PRDs, and roadmaps."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Workspace-Id"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.error("Unhandled exception: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred."},
        )

    @app.get("/health", tags=["Health"])
    def health():
        return {
            "status": "ok",
            "service": "productsignal-ai",
            "ai_provider": settings.ai_provider,
        }

    @app.get("/ready", tags=["Health"])
    def ready():
        ok, db_msg = check_db_ready()
        if not ok:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "database": db_msg},
            )
        return {
            "status": "ready",
            "database": db_msg,
            "ai_provider": settings.ai_provider,
            "langfuse_enabled": settings.langfuse_enabled,
        }

    api_prefix = "/api/v1"
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(feedback.router, prefix=api_prefix)
    app.include_router(intelligence.router, prefix=api_prefix)
    app.include_router(product.router, prefix=api_prefix)
    app.include_router(analytics.router, prefix=api_prefix)

    return app


app = create_app()
