"""Persistence and threshold evaluation for incoming telemetry readings."""

from datetime import UTC

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.time_series import latest_outliers, linear_forecast
from app.core.config import Settings
from app.ml.data.schema import NUMERIC_FEATURES, PLAUSIBLE_RANGES
from app.ml.inference import ModelNotAvailableError, predict
from app.models.maintenance_report import MaintenanceReport
from app.models.telemetry import TelemetryReading
from app.schemas.reports import MaintenanceReportOut, TelemetryIngestResponse
from app.schemas.telemetry import (
    TelemetryReadingOut,
    TelemetryReadingRequest,
    ThresholdHit,
)

AI4I_TYPE_BY_CODE = {0.0: "L", 1.0: "M", 2.0: "H"}
FORECAST_HORIZON = 6


def _ai4i_failure_modes(values: dict[str, object], product_type: str) -> list[str]:
    """Apply the dataset's documented failure rules to one projected operating point."""
    air = float(values["air_temperature_k"])
    process = float(values["process_temperature_k"])
    speed = float(values["rotational_speed_rpm"])
    torque = float(values["torque_nm"])
    wear = float(values["tool_wear_min"])
    modes = []
    if 200 <= wear <= 240:
        modes.append("tool_wear_failure_band")
    if process - air < 8.6 and speed < 1380:
        modes.append("heat_dissipation_failure_condition")
    power_w = torque * speed * 2 * 3.141592653589793 / 60
    if power_w < 3500 or power_w > 9000:
        modes.append("power_failure_condition")
    overstrain_limit = {"L": 11000, "M": 12000, "H": 13000}[product_type]
    if wear * torque > overstrain_limit:
        modes.append("overstrain_failure_condition")
    return modes


def _ai4i_risk_forecast(
    records: list[TelemetryReading], models_dir,
) -> dict[str, object] | None:
    """Score current and projected AI4I-shaped readings with the deployed classifier."""
    eligible = [
        record
        for record in reversed(records)
        if all(key in record.parameters for key in NUMERIC_FEATURES)
        and record.parameters.get("product_type_code") in AI4I_TYPE_BY_CODE
    ]
    if not eligible:
        return None
    current = eligible[-1].parameters
    product_type = AI4I_TYPE_BY_CODE[float(current["product_type_code"])]
    input_row = {key: float(current[key]) for key in NUMERIC_FEATURES}
    input_row["type"] = product_type
    try:
        current_prediction = predict(models_dir, pd.DataFrame([input_row]))
    except ModelNotAvailableError:
        return None

    series_forecasts = {
        key: linear_forecast([float(row.parameters[key]) for row in eligible], FORECAST_HORIZON)
        for key in NUMERIC_FEATURES
    }
    future_risk: dict[str, object] | None = None
    if len(eligible) >= 8 and all(series_forecasts[key] for key in NUMERIC_FEATURES):
        for step in range(FORECAST_HORIZON):
            projected: dict[str, object] = {"type": product_type}
            for key in NUMERIC_FEATURES:
                low, high = PLAUSIBLE_RANGES[key]
                projected[key] = min(high, max(low, series_forecasts[key][step]))
            try:
                prediction = predict(models_dir, pd.DataFrame([projected]))
            except ModelNotAvailableError:
                break
            failure_modes = _ai4i_failure_modes(projected, product_type)
            if prediction.predicted_failure or failure_modes:
                future_risk = {
                    "kind": "ai4i_model_forecast",
                    "samples_ahead": step + 1,
                    "failure_score": prediction.failure_probability,
                    "model_threshold": prediction.threshold,
                    "model_version": prediction.model_version,
                    "failure_modes": failure_modes,
                    "projected_values": {key: projected[key] for key in NUMERIC_FEATURES},
                }
                break

    anomaly_rows = [
        {key: float(record.parameters[key]) for key in NUMERIC_FEATURES}
        for record in eligible[-13:]
    ]
    outliers = latest_outliers(anomaly_rows, NUMERIC_FEATURES)
    return {
        "current_failure_score": current_prediction.failure_probability,
        "model_threshold": current_prediction.threshold,
        "model_version": current_prediction.model_version,
        "current_failure_flag": current_prediction.predicted_failure,
        "forecast": future_risk,
        "outliers": outliers,
        "forecast_ready": len(eligible) >= 8,
    }


def create_telemetry_reading(
    db: Session,
    request: TelemetryReadingRequest,
    thresholds: dict[str, float],
    settings: Settings,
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
    risk_context = _ai4i_risk_forecast(recent, settings.models_dir)
    ai4i_alarm = bool(
        risk_context
        and (
            risk_context["current_failure_flag"]
            or risk_context["forecast"]
            or risk_context["outliers"]
        )
    )
    if risk_context and (
        risk_context["forecast"] or risk_context["outliers"] or risk_context["current_failure_flag"]
    ):
        active_observations.append(
            {
                "location": request.location,
                "observed_at": request.timestamp.isoformat(),
                "kind": "ai4i_forecast_and_anomaly_review",
                "model_version": risk_context["model_version"],
                "current_failure_score": risk_context["current_failure_score"],
                "model_threshold": risk_context["model_threshold"],
                "forecast": risk_context["forecast"],
                "statistical_outliers": risk_context["outliers"],
            }
        )
    report_generated = False
    if active_observations or ai4i_alarm:
        if risk_context and risk_context["forecast"]:
            forecast = risk_context["forecast"]
            mode_text = (
                ", ".join(str(mode).replace("_", " ") for mode in forecast["failure_modes"])
                if forecast["failure_modes"]
                else "the trained model's failure alert threshold"
            )
            summary = (
                f"AI4I trend forecast for {request.asset_name} indicates {mode_text} within "
                f"{forecast['samples_ahead']} simulated samples (model score "
                f"{forecast['failure_score']:.1%}; model alert threshold "
                f"{forecast['model_threshold']:.1%}). Review the trend and maintenance guidance."
            )
        elif risk_context and risk_context["current_failure_flag"]:
            summary = (
                f"AI4I model flags the current {request.asset_name} reading for maintenance review "
                f"(score {risk_context['current_failure_score']:.1%}; threshold {risk_context['model_threshold']:.1%})."
            )
        elif risk_context and risk_context["outliers"]:
            summary = f"Statistical anomaly detected in the recent AI4I sensor history for {request.asset_name}; review the measurements and trend."
        else:
            summary = (
                f"Threshold marker exceeded for {request.asset_name}; review the current "
                "abnormal sensor readings. This is a rule-based prototype draft, not a "
                "diagnosis or work authorization."
            )
        recommendations = (
            [
                "Verify the forecasted sensor trend and check instrument calibration before intervention.",
                "Inspect tool condition and wear; compare the readings with the equipment maker's approved limits and maintenance schedule.",
                "Review temperature difference, speed, torque, and operating context with qualified maintenance staff.",
                "Follow site isolation and lockout procedures before any physical inspection or maintenance.",
            ]
            if risk_context
            else [
                "Confirm the sensor reading, sensor condition, and trend against the commissioned baseline.",
                "Compare temperature and vibration with the installed equipment OEM limits and site procedures.",
                "Have qualified maintenance staff review operating context, noise, oil level, and leakage.",
                "Follow site isolation and lockout procedures before physical inspection or maintenance.",
            ]
        )
        if active_report:
            active_report.observations = active_observations
            active_report.summary = summary
            active_report.recommended_checks = recommendations
        else:
            active_report = MaintenanceReport(
                asset_id=request.asset_id,
                asset_name=request.asset_name,
                status="active",
                summary=summary,
                observations=active_observations,
                recommended_checks=recommendations,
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
