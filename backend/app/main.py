"""Pahadnama AI Studio — FastAPI application entrypoint."""

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.services import automation, publishing

configure_logging(level=logging.DEBUG if settings.DEBUG else logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    from datetime import UTC, datetime

    scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")
    for job, seconds in [
        (automation.tick, 30),
        (automation.render_tick, 3),
        (publishing.tick, 30),
    ]:
        scheduler.add_job(
            job,
            "interval",
            seconds=seconds,
            id=job.__module__ + "." + job.__name__,
            coalesce=True,
            max_instances=1,
            misfire_grace_time=120,
            next_run_time=datetime.now(UTC),
        )
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    """App factory: builds and configures the FastAPI instance."""
    app = FastAPI(
        lifespan=lifespan,
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        docs_url="/docs" if settings.APP_ENV != "production" else None,
        openapi_url="/openapi.json" if settings.APP_ENV != "production" else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Studio-Session"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        if request.url.path.endswith("/production/upload"):
            length = request.headers.get("content-length", "")
            if not length.isdecimal() or int(length) > 251 * 1024 * 1024:
                return JSONResponse(
                    {
                        "success": False,
                        "error": {
                            "code": "upload_limit",
                            "message": "Upload a file under 250 MB.",
                        },
                    },
                    status_code=413,
                )
        origin = request.headers.get("origin")
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and origin
            and origin not in settings.cors_origins
        ):
            return JSONResponse(
                {
                    "success": False,
                    "error": {"code": "origin_denied", "message": "Untrusted origin"},
                },
                status_code=403,
            )
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        if settings.APP_ENV == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    logger.info("Started %s in %s mode", settings.APP_NAME, settings.APP_ENV)
    return app


app = create_app()
