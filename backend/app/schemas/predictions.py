"""Request and response models for /api/v1/predictions."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ml.data.schema import PLAUSIBLE_RANGES


def _range(name: str) -> dict[str, float]:
    low, high = PLAUSIBLE_RANGES[name]
    return {"ge": low, "le": high}


class PredictionRequest(BaseModel):
    """One machine reading, in the units of the AI4I dataset."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "asset_id": "mill-07",
                    "product_type": "L",
                    "air_temperature_k": 302.1,
                    "process_temperature_k": 310.6,
                    "rotational_speed_rpm": 1350,
                    "torque_nm": 62.4,
                    "tool_wear_min": 210,
                }
            ]
        },
    )

    asset_id: str | None = Field(default=None, max_length=64, description="Optional machine id.")
    product_type: Literal["L", "M", "H"] = Field(description="Product quality variant.")
    air_temperature_k: float = Field(**_range("air_temperature_k"))
    process_temperature_k: float = Field(**_range("process_temperature_k"))
    rotational_speed_rpm: float = Field(**_range("rotational_speed_rpm"))
    torque_nm: float = Field(**_range("torque_nm"))
    tool_wear_min: float = Field(**_range("tool_wear_min"))


class ModelInfo(BaseModel):
    name: str | None = Field(description="MLflow registered model name.")
    version: str = Field(description="Exported model version, e.g. 'v3'.")
    family: str
    dataset_version: str = Field(description="SHA-256 of the training data.")
    run_id: str = Field(description="MLflow run that trained the model.")


class MachineFailureResult(BaseModel):
    probability: float = Field(ge=0, le=1)
    threshold: float
    predicted: bool


class FailureTypeOut(BaseModel):
    code: str
    name: str
    probability: float = Field(ge=0, le=1)
    threshold: float
    predicted: bool


class AnomalyResult(BaseModel):
    score: float = Field(description="Isolation Forest score; higher = more unusual.")
    threshold: float
    is_anomaly: bool
    note: str = "Anomaly score, not a failure probability."


class PredictionResponse(BaseModel):
    id: str
    created_at: datetime
    asset_id: str | None
    inputs: dict[str, float | str | None]
    model: ModelInfo
    machine_failure: MachineFailureResult
    failure_types: list[FailureTypeOut] | None
    anomaly: AnomalyResult | None


class ModelVersionsResponse(BaseModel):
    latest: str | None
    versions: list[str]
