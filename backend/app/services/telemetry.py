"""Persistence and threshold evaluation for incoming telemetry readings."""

from datetime import UTC

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.maintenance_report import MaintenanceReport
from app.models.telemetry import TelemetryReading
from app.schemas.reports import MaintenanceReportOut, TelemetryIngestResponse
from app.schemas.telemetry import (
    TelemetryReadingOut,
    TelemetryReadingRequest,
    ThresholdHit,
)


def create_telemetry_reading(
    db: Session,
    request: TelemetryReadingRequest,
    thresholds: dict[str, float],
) -> TelemetryIngestResponse:
    hits = [
        {
            "parameter": name,
            "value": value,
            "threshold": thresholds[name],
            "unit": request.units.get(name),
        }
        for name, value in request.parameters.items()
        if name in thresholds and value >= thresholds[name]
    ]
    observed_at = request.timestamp
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=UTC)
    record = TelemetryReading(
        observed_at=observed_at,
        asset_id=request.asset_id,
        asset_name=request.asset_name,
        site=request.site,
        location=request.location,
        source=request.source,
        parameters=request.parameters,
        units=request.units,
        threshold_hits=hits,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    active_report = db.scalar(
        select(MaintenanceReport)
        .where(MaintenanceReport.asset_id == request.asset_id, MaintenanceReport.status == "active")
        .order_by(MaintenanceReport.created_at.desc())
        .limit(1)
    )
    recent = list(
        db.scalars(
            select(TelemetryReading)
            .where(TelemetryReading.asset_id == request.asset_id)
            .order_by(TelemetryReading.received_at.desc())
            .limit(500)
        )
    )
    latest_by_location: dict[str, TelemetryReading] = {}
    for item in recent:
        latest_by_location.setdefault(item.location, item)
    active_observations = [
        {
            "location": item.location,
            "observed_at": item.observed_at.isoformat(),
            "hits": item.threshold_hits,
        }
        for item in latest_by_location.values()
        if item.threshold_hits
    ]
    report_generated = False
    if active_observations:
        summary = (
            f"Threshold marker exceeded for {request.asset_name}; review the current "
            "abnormal sensor readings. This is a rule-based prototype draft, not a "
            "diagnosis or work authorization."
        )
        if active_report:
            active_report.observations = active_observations
            active_report.summary = summary
        else:
            active_report = MaintenanceReport(
                asset_id=request.asset_id,
                asset_name=request.asset_name,
                status="active",
                summary=summary,
                observations=active_observations,
                recommended_checks=[
                    (
                        "Confirm the sensor reading, sensor condition, and trend "
                        "against the commissioned baseline."
                    ),
                    (
                        "Compare temperature and vibration with the installed gearbox "
                        "OEM limits and site procedures."
                    ),
                    (
                        "Have qualified maintenance staff review operating context, "
                        "noise, oil level, and leakage."
                    ),
                    (
                        "Follow site isolation and lockout procedures before physical "
                        "inspection or maintenance."
                    ),
                ],
            )
            db.add(active_report)
            report_generated = True
    elif active_report:
        active_report.status = "cleared"

    db.commit()
    if active_report:
        db.refresh(active_report)
    return TelemetryIngestResponse(
        reading=to_telemetry_response(record),
        report_generated=report_generated,
        report=(
            MaintenanceReportOut.model_validate(active_report, from_attributes=True)
            if active_report
            else None
        ),
    )


def to_telemetry_response(record: TelemetryReading) -> TelemetryReadingOut:
    hits = [ThresholdHit(**hit) for hit in record.threshold_hits]
    return TelemetryReadingOut(
        id=record.id,
        received_at=record.received_at,
        timestamp=record.observed_at,
        asset_id=record.asset_id,
        asset_name=record.asset_name,
        site=record.site,
        location=record.location,
        source=record.source,
        parameters=record.parameters,
        units=record.units,
        abnormal=bool(hits),
        threshold_hits=hits,
    )


def list_telemetry_readings(
    db: Session,
    asset_id: str | None,
    limit: int,
    abnormal_only: bool,
) -> list[TelemetryReadingOut]:
    statement = select(TelemetryReading)
    if asset_id:
        statement = statement.where(TelemetryReading.asset_id == asset_id)
    if abnormal_only:
        # JSON querying differs by dialect; filter a bounded result set in Python.
        statement = statement.order_by(TelemetryReading.received_at.desc()).limit(limit * 5)
    else:
        statement = statement.order_by(TelemetryReading.received_at.desc()).limit(limit)
    readings = [to_telemetry_response(record) for record in db.scalars(statement)]
    if abnormal_only:
        return [reading for reading in readings if reading.abnormal][:limit]
    return readings


def count_telemetry_readings(db: Session, asset_id: str | None) -> int:
    statement = select(func.count()).select_from(TelemetryReading)
    if asset_id:
        statement = statement.where(TelemetryReading.asset_id == asset_id)
    return int(db.scalar(statement) or 0)


def list_maintenance_reports(
    db: Session, asset_id: str | None, limit: int
) -> list[MaintenanceReportOut]:
    statement = select(MaintenanceReport)
    if asset_id:
        statement = statement.where(MaintenanceReport.asset_id == asset_id)
    statement = statement.order_by(MaintenanceReport.created_at.desc()).limit(limit)
    return [
        MaintenanceReportOut.model_validate(report, from_attributes=True)
        for report in db.scalars(statement)
    ]
