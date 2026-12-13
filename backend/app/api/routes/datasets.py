"""Dataset listing and CSV upload with validation."""

import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.ml.data.dataset import DatasetInfo, list_datasets, read_csv_bytes, save_upload
from app.ml.data.validation import validate_dataframe
from app.schemas.datasets import (
    DatasetListResponse,
    DatasetResponse,
    UploadRejectedResponse,
    UploadResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/datasets", tags=["datasets"])


def to_response(info: DatasetInfo) -> DatasetResponse:
    return DatasetResponse(
        dataset_id=info.dataset_id,
        source=info.source,  # type: ignore[arg-type]
        version=info.version,
        size_bytes=info.size_bytes,
    )


@router.get("", response_model=DatasetListResponse)
def get_datasets(settings: Settings = Depends(get_settings)) -> DatasetListResponse:
    """Datasets available for EDA and training."""
    return DatasetListResponse(datasets=[to_response(d) for d in list_datasets(settings.data_dir)])


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_413_CONTENT_TOO_LARGE: {"model": UploadRejectedResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": UploadRejectedResponse},
    },
)
async def upload_dataset(
    file: UploadFile = File(..., description="CSV with the AI4I 2020 columns."),
    settings: Settings = Depends(get_settings),
) -> UploadResponse | JSONResponse:
    """Validate an AI4I-format CSV and, if it passes, store it as a new dataset.

    The response always includes the quality report. Files with errors are rejected
    with 422 and not stored; warnings (duplicates, label inconsistencies) are allowed.
    """
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"File exceeds {settings.max_upload_mb} MB."
        )
    try:
        frame = read_csv_bytes(data)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    report = validate_dataframe(frame)
    if not report.valid:
        logger.info("dataset upload rejected", extra={"issues": len(report.issues)})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=UploadRejectedResponse(
                detail="The CSV failed validation; see the report.", report=report
            ).model_dump(mode="json"),
        )

    info = save_upload(settings.data_dir, data)
    logger.info("dataset uploaded", extra={"dataset_id": info.dataset_id, "rows": report.row_count})
    return UploadResponse(dataset=to_response(info), report=report)
