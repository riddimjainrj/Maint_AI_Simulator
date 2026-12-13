"""Exploratory data analysis endpoints, computed from the stored dataset on request."""

from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.ml.data import eda
from app.ml.data.dataset import (
    DEFAULT_DATASET_ID,
    DatasetNotFoundError,
    InvalidDatasetError,
    load_dataset,
)

router = APIRouter(prefix="/eda", tags=["eda"])

DatasetId = Annotated[
    str,
    Query(description="'ai4i2020' (default) or the id of an uploaded dataset."),
]


def get_frame(
    dataset_id: DatasetId = DEFAULT_DATASET_ID, settings: Settings = Depends(get_settings)
) -> pd.DataFrame:
    try:
        return load_dataset(settings.data_dir, dataset_id)
    except DatasetNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidDatasetError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {"message": "Stored dataset failed validation.", "report": exc.report.model_dump()},
        ) from exc


@router.get("/summary", response_model=eda.DatasetSummary)
def get_summary(frame: pd.DataFrame = Depends(get_frame)) -> eda.DatasetSummary:
    """Row counts, failure rate, product mix and descriptive statistics per sensor feature."""
    return eda.summary(frame)


@router.get("/correlations", response_model=eda.CorrelationMatrix)
def get_correlations(
    method: eda.CorrelationMethod = "pearson", frame: pd.DataFrame = Depends(get_frame)
) -> eda.CorrelationMatrix:
    """Correlation matrix of sensor features, machine failure and the failure-type flags."""
    return eda.correlations(frame, method)


@router.get("/distributions", response_model=eda.Distributions)
def get_distributions(
    bins: Annotated[int, Query(ge=5, le=100)] = 30, frame: pd.DataFrame = Depends(get_frame)
) -> eda.Distributions:
    """Histograms split by machine failure, and box plot statistics per class."""
    return eda.distributions(frame, bins)


@router.get("/failures", response_model=eda.FailureBreakdown)
def get_failures(frame: pd.DataFrame = Depends(get_frame)) -> eda.FailureBreakdown:
    """Failure counts by failure type and by product type, plus label consistency."""
    return eda.failure_breakdown(frame)
