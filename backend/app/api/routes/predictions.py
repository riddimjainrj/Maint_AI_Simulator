"""Failure predictions from the latest (or a chosen) trained model version."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import request_id_ctx
from app.database.session import get_db
from app.ml.inference import ModelNotAvailableError, available_versions, latest_version
from app.models.prediction import Prediction
from app.schemas.predictions import ModelVersionsResponse, PredictionRequest, PredictionResponse
from app.services.predictions import create_prediction, to_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("/models", response_model=ModelVersionsResponse)
def get_model_versions(settings: Settings = Depends(get_settings)) -> ModelVersionsResponse:
    """Machine-failure model versions available for inference."""
    try:
        latest = latest_version(settings.models_dir)
    except ModelNotAvailableError:
        latest = None
    return ModelVersionsResponse(latest=latest, versions=available_versions(settings.models_dir))


@router.post(
    "",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Requested model version does not exist."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"description": "No trained model is available."},
    },
)
def post_prediction(
    body: PredictionRequest,
    model_version: Annotated[
        str | None,
        Query(pattern=r"^v\d+$", description="Model version, e.g. 'v2'. Defaults to the latest."),
    ] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PredictionResponse:
    """Predict machine failure (plus failure modes and an anomaly score) for one reading.

    The result and the exact model version are stored and can be fetched again with
    ``GET /api/v1/predictions/{id}``.
    """
    try:
        record = create_prediction(
            db,
            settings,
            body,
            model_version,
            request_id=request_id_ctx.get(),
        )
    except ModelNotAvailableError as exc:
        code = status.HTTP_404_NOT_FOUND if model_version else status.HTTP_503_SERVICE_UNAVAILABLE
        raise HTTPException(code, str(exc)) from exc
    logger.info(
        "prediction created",
        extra={
            "prediction_id": record.id,
            "model_version": record.model_version,
            "predicted_failure": record.predicted_failure,
        },
    )
    return to_response(record)


@router.get("/{prediction_id}", response_model=PredictionResponse)
def get_prediction(prediction_id: str, db: Session = Depends(get_db)) -> PredictionResponse:
    record = db.get(Prediction, prediction_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prediction not found.")
    return to_response(record)
