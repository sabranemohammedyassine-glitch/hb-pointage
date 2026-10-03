"""FastAPI application factory (DE-API-00)."""

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.context import RequestContextMiddleware, configure_logging
from app.core.db import get_db
from app.core.errors import ApiError, install_error_handlers
from app.modules.anomalies.router import router as anomalies_router
from app.modules.attendance.router import router as attendance_router
from app.modules.auth.router import router as auth_router
from app.modules.exports.router import router as exports_router
from app.modules.me.router import router as me_router
from app.modules.org.router import router as org_router
from app.modules.planning.router import router as planning_router
from app.modules.punch.router import router as punch_router
from app.modules.reporting.router import router as reporting_router
from app.modules.rules.router import router as rules_router
from app.modules.validation.router import router as validation_router

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="Pointage & Présence API",
        version="1.0.0",
        description="H-B PREMIUM COPRO attendance system. See docs/SDD.md §6.",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)

    @api.get("/health", tags=["ops"])
    def health(db: Session = Depends(get_db)) -> dict[str, str]:
        """Liveness plus DB readiness (SDD §10.4)."""
        try:
            db.execute(text("SELECT 1"))
        except Exception as exc:
            raise ApiError(503, "DB_UNAVAILABLE", "Database unavailable") from exc
        return {"status": "ok", "db": "ok"}

    for router in (
        auth_router,
        org_router,
        me_router,
        punch_router,
        rules_router,
        planning_router,
        attendance_router,
        anomalies_router,
        validation_router,
        reporting_router,
        exports_router,
    ):
        api.include_router(router)
    app.include_router(api)
    return app


app = create_app()
