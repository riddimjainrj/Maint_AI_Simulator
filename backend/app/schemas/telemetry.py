"""Schemas for MaintAI's incoming equipment telemetry stream."""

import math
import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TelemetryReadingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    asset_id: str = Field(min_length=1, max_length=64)
    asset_name: str = Field(min_length=1, max_length=200)
    site: str | None = Field(default=None, max_length=120)
    location: str = Field(min_length=1, max_length=200)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: Literal["simulation", "field"] = "simulation"
    parameters: dict[str, float] = Field(min_length=1, max_length=32)
    units: dict[str, str] = Field(default_factory=dict, max_length=32)

    @field_validator("parameters")
    @classmethod
    def validate_parameters(cls, values: dict[str, float]) -> dict[str, float]:
        for key, value in values.items():
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_ -]{0,50}", key):
                raise ValueError(f"Invalid parameter name: {key!r}")
            if not math.isfinite(value):
                raise ValueError(f"Parameter {key!r} must be finite")
        return values

    @field_validator("units")
    @classmethod
    def validate_unit_keys(cls, values: dict[str, str]) -> dict[str, str]:
        if any(len(key) > 51 or len(value) > 24 for key, value in values.items()):
            raise ValueError("Unit keys or values are too long")
        return values


class ThresholdHit(BaseModel):
    parameter: str
    value: float
    threshold: float
    unit: str | None


class TelemetryReadingOut(BaseModel):
    id: str
    received_at: datetime
    timestamp: datetime
    asset_id: str
    asset_name: str
    site: str | None
    location: str
    source: Literal["simulation", "field"]
    parameters: dict[str, float]
    units: dict[str, str]
    abnormal: bool
    threshold_hits: list[ThresholdHit]


class TelemetryReadingsResponse(BaseModel):
    readings: list[TelemetryReadingOut]
    count: int
    total_count: int

