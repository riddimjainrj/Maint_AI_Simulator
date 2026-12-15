"""Receive and inspect streaming sensor readings."""

import json
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db, get_session_factory
from app.models.telemetry import TelemetryReading
from app.schemas.reports import MaintenanceReportsResponse, TelemetryIngestResponse
from app.schemas.telemetry import TelemetryReadingRequest, TelemetryReadingsResponse
from app.services.telemetry import (
    count_telemetry_readings,
    create_telemetry_reading,
    list_maintenance_reports,
    list_telemetry_readings,
    to_telemetry_response,
)

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


def _telemetry_event_stream(asset_id: str | None, last_event_id: str | None) -> Iterator[str]:
    """Poll committed readings and emit SSE events for external consumers."""
    cursor_time = datetime.now(UTC)
    cursor_id = ""
    if last_event_id and "|" in last_event_id:
        timestamp, _, cursor_id = last_event_id.rpartition("|")
        try:
            cursor_time = datetime.fromisoformat(timestamp)
            if cursor_time.tzinfo is None:
                cursor_time = cursor_time.replace(tzinfo=UTC)
        except ValueError:
            cursor_time, cursor_id = datetime.now(UTC), ""
    yield "retry: 2000\n\n"
    while True:
        with get_session_factory()() as db:
            statement = select(TelemetryReading).where(
                or_(
                    TelemetryReading.received_at > cursor_time,
                    and_(
                        TelemetryReading.received_at == cursor_time,
                        TelemetryReading.id > cursor_id,
                    ),
                )
            )
            if asset_id:
                statement = statement.where(TelemetryReading.asset_id == asset_id)
            rows = list(
                db.scalars(
                    statement.order_by(TelemetryReading.received_at, TelemetryReading.id).limit(100)
                )
            )
            events = [
                (
                    row.received_at,
                    row.id,
                    json.dumps(to_telemetry_response(row).model_dump(mode="json")),
                )
                for row in rows
            ]
        if events:
            for received_at, reading_id, payload in events:
                cursor_time, cursor_id = received_at, reading_id
                yield (
                    f"id: {received_at.isoformat()}|{reading_id}\n"
                    f"event: telemetry\ndata: {payload}\n\n"
                )
            time.sleep(1)
        else:
            yield ": keep-alive\n\n"
            time.sleep(1)


@router.get("/stream")
def stream_readings(
    asset_id: Annotated[str | None, Query(max_length=64)] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID", max_length=200)] = None,
) -> StreamingResponse:
    """Stream telemetry over SSE, resuming from the last event after reconnects."""
    return StreamingResponse(
        _telemetry_event_stream(asset_id, last_event_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/readings",
    response_model=TelemetryIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
def receive_reading(
    body: TelemetryReadingRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TelemetryIngestResponse:
    """Store a reading and create/update one report per abnormal episode."""
    return create_telemetry_reading(db, body, settings.telemetry_thresholds, settings)


@router.get("/readings", response_model=TelemetryReadingsResponse)
def list_readings(
    asset_id: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    abnormal_only: bool = False,
    db: Session = Depends(get_db),
) -> TelemetryReadingsResponse:
    """Return newest readings first for the live dashboard and history view."""
    readings = list_telemetry_readings(db, asset_id, limit, abnormal_only)
    return TelemetryReadingsResponse(
        readings=readings,
        count=len(readings),
        total_count=count_telemetry_readings(db, asset_id),
    )


@router.get("/thresholds")
def get_thresholds(settings: Settings = Depends(get_settings)) -> dict[str, float]:
    """Expose the active threshold markers for the current prototype."""
    return settings.telemetry_thresholds


@router.get("/reports", response_model=MaintenanceReportsResponse)
def list_reports(
    asset_id: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
) -> MaintenanceReportsResponse:
    reports = list_maintenance_reports(db, asset_id, limit)
    return MaintenanceReportsResponse(reports=reports, count=len(reports))
