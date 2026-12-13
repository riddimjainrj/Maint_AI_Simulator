"""Human-review maintenance report schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.telemetry import TelemetryReadingOut


class MaintenanceReportOut(BaseModel):
    id: str
    created_at: datetime
    updated_at: datetime
    asset_id: str
    asset_name: str
    status: Literal["active", "cleared"]
    summary: str
    observations: list[dict[str, Any]]
    recommended_checks: list[str]


class MaintenanceReportsResponse(BaseModel):
    reports: list[MaintenanceReportOut]
    count: int


class TelemetryIngestResponse(BaseModel):
    reading: TelemetryReadingOut
    report_generated: bool
    report: MaintenanceReportOut | None

