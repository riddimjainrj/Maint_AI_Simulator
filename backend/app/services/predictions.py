"""Run a prediction and persist it."""

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.ml.inference import predict
from app.models.prediction import Prediction
from app.schemas.predictions import (
    AnomalyResult,
    FailureTypeOut,
    MachineFailureResult,
    ModelInfo,
    PredictionRequest,
    PredictionResponse,
)


def create_prediction(
    db: Session,
    settings: Settings,
    request: PredictionRequest,
    model_version: str | None,
    request_id: str | None,
) -> Prediction:
    inputs = request.model_dump(exclude={"asset_id"})
    frame = pd.DataFrame([{**inputs, "type": request.product_type}])
    result = predict(settings.models_dir, frame, model_version)
    record = Prediction(
        request_id=request_id,
        asset_id=request.asset_id,
        inputs=inputs,
        model_name=result.registered_model,
        model_version=result.model_version,
        model_family=result.model_family,
        dataset_version=result.dataset_version,
        run_id=result.run_id,
        failure_probability=result.failure_probability,
        threshold=result.threshold,
        predicted_failure=result.predicted_failure,
        failure_types=(
            None if result.failure_types is None else [vars(ft) for ft in result.failure_types]
        ),
        anomaly_score=result.anomaly_score,
        anomaly_threshold=result.anomaly_threshold,
        is_anomaly=result.is_anomaly,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def to_response(record: Prediction) -> PredictionResponse:
    anomaly = None
    if record.anomaly_score is not None:
        anomaly = AnomalyResult(
            score=record.anomaly_score,
            threshold=record.anomaly_threshold or 0.0,
            is_anomaly=bool(record.is_anomaly),
        )
    return PredictionResponse(
        id=record.id,
        created_at=record.created_at,
        asset_id=record.asset_id,
        inputs=record.inputs,
        model=ModelInfo(
            name=record.model_name,
            version=record.model_version,
            family=record.model_family,
            dataset_version=record.dataset_version,
            run_id=record.run_id,
        ),
        machine_failure=MachineFailureResult(
            probability=record.failure_probability,
            threshold=record.threshold,
            predicted=record.predicted_failure,
        ),
        failure_types=(
            [FailureTypeOut(**ft) for ft in record.failure_types]
            if record.failure_types is not None
            else None
        ),
        anomaly=anomaly,
    )
