"""Liveness and readiness probes."""

import logging

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.database.session import check_database_connection
from app.schemas.health import DependencyCheck, HealthResponse, ReadinessResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Liveness: the process is up. Does not touch external dependencies."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
def ready(response: Response) -> ReadinessResponse:
    """Readiness: the service can reach the dependencies it needs to serve traffic."""
    checks: dict[str, DependencyCheck] = {}
    try:
        check_database_connection()
        checks["database"] = DependencyCheck(status="ok")
    except Exception as exc:
        logger.warning("readiness check failed", extra={"dependency": "database"})
        checks["database"] = DependencyCheck(status="error", detail=type(exc).__name__)

    if all(check.status == "ok" for check in checks.values()):
        return ReadinessResponse(status="ready", checks=checks)
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(status="not_ready", checks=checks)
