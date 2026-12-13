"""Top-level router composition."""

from fastapi import APIRouter

from app.api.routes import assistant, datasets, eda, health, predictions, telemetry

# Operational probes live at the root (/health, /ready) for load balancers and compose.
root_router = APIRouter()
root_router.include_router(health.router)

# Versioned domain endpoints.
api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(datasets.router)
api_v1_router.include_router(eda.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(telemetry.router)
api_v1_router.include_router(assistant.router)
