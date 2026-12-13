"""Stored predictions, so every result can be fetched again and audited later."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    request_id: Mapped[str | None] = mapped_column(String(64))
    asset_id: Mapped[str | None] = mapped_column(String(64), index=True)

    # Inputs exactly as received (sensor readings and product type).
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON)

    # Which model produced it: enough to reproduce the result.
    model_name: Mapped[str | None] = mapped_column(String(100))
    model_version: Mapped[str] = mapped_column(String(16))
    model_family: Mapped[str] = mapped_column(String(64))
    dataset_version: Mapped[str] = mapped_column(String(64))
    run_id: Mapped[str] = mapped_column(String(64))

    failure_probability: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    predicted_failure: Mapped[bool] = mapped_column(Boolean)
    failure_types: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    anomaly_score: Mapped[float | None] = mapped_column(Float)
    anomaly_threshold: Mapped[float | None] = mapped_column(Float)
    is_anomaly: Mapped[bool | None] = mapped_column(Boolean)
