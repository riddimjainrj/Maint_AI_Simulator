from typing import Literal

from pydantic import BaseModel, Field

from app.ml.data.validation import QualityReport


class DatasetResponse(BaseModel):
    dataset_id: str
    source: Literal["ai4i2020", "upload"]
    version: str = Field(description="SHA-256 of the file bytes.")
    size_bytes: int


class DatasetListResponse(BaseModel):
    datasets: list[DatasetResponse]


class UploadResponse(BaseModel):
    dataset: DatasetResponse
    report: QualityReport


class UploadRejectedResponse(BaseModel):
    detail: str
    report: QualityReport | None = None
