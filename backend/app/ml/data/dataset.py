"""Locate, version and load datasets stored under ``DATA_DIR``.

Layout (nothing here is committed to git):

- ``raw/ai4i2020.csv``: the AI4I 2020 dataset, fetched by ``scripts/download_ai4i.py``.
- ``raw/uploads/<dataset_id>.csv``: CSVs uploaded through the API after validation.

A dataset's *version* is the SHA-256 of its file bytes. Training runs record it so a
model can always be traced back to the exact data it was trained on. Uploaded files are
named by the first 16 hex characters of that hash, which doubles as their id.
"""

import hashlib
import io
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

from app.ml.data.validation import QualityReport, to_internal, validate_dataframe

DEFAULT_DATASET_ID = "ai4i2020"
AI4I_FILENAME = "ai4i2020.csv"
UPLOADS_SUBDIR = "uploads"
_UPLOAD_ID = re.compile(r"^[0-9a-f]{16}$")


class DatasetNotFoundError(LookupError):
    pass


class InvalidDatasetError(ValueError):
    def __init__(self, report: QualityReport) -> None:
        super().__init__("dataset failed validation")
        self.report = report


@dataclass(frozen=True)
class DatasetInfo:
    dataset_id: str
    path: Path
    version: str
    size_bytes: int
    source: str  # "ai4i2020" or "upload"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def ai4i_path(data_dir: Path) -> Path:
    return data_dir / "raw" / AI4I_FILENAME


def uploads_dir(data_dir: Path) -> Path:
    return data_dir / "raw" / UPLOADS_SUBDIR


def resolve_dataset_path(data_dir: Path, dataset_id: str) -> Path:
    """Map an id to a file path. Ids are whitelisted, so no path traversal is possible."""
    if dataset_id == DEFAULT_DATASET_ID:
        path = ai4i_path(data_dir)
        hint = "Run `python scripts/download_ai4i.py` from the repository root."
    elif _UPLOAD_ID.fullmatch(dataset_id):
        path = uploads_dir(data_dir) / f"{dataset_id}.csv"
        hint = "Upload it again through POST /api/v1/datasets/upload."
    else:
        raise DatasetNotFoundError(f"Unknown dataset id '{dataset_id}'.")
    if not path.is_file():
        raise DatasetNotFoundError(f"Dataset '{dataset_id}' is not available. {hint}")
    return path


def dataset_info(data_dir: Path, dataset_id: str) -> DatasetInfo:
    path = resolve_dataset_path(data_dir, dataset_id)
    stat = path.stat()
    return DatasetInfo(
        dataset_id=dataset_id,
        path=path,
        version=_cached_hash(str(path), stat.st_mtime_ns, stat.st_size),
        size_bytes=stat.st_size,
        source="ai4i2020" if dataset_id == DEFAULT_DATASET_ID else "upload",
    )


def list_datasets(data_dir: Path) -> list[DatasetInfo]:
    ids = []
    if ai4i_path(data_dir).is_file():
        ids.append(DEFAULT_DATASET_ID)
    upload_root = uploads_dir(data_dir)
    if upload_root.is_dir():
        ids.extend(
            sorted(p.stem for p in upload_root.glob("*.csv") if _UPLOAD_ID.fullmatch(p.stem))
        )
    return [dataset_info(data_dir, dataset_id) for dataset_id in ids]


def read_csv_bytes(data: bytes) -> pd.DataFrame:
    """Parse CSV bytes; raises ``ValueError`` when the content is not a readable CSV."""
    try:
        return pd.read_csv(io.BytesIO(data))
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise ValueError(f"Could not parse CSV: {exc}") from exc


def save_upload(data_dir: Path, data: bytes) -> DatasetInfo:
    """Store validated CSV bytes under their content hash and return the dataset info."""
    dataset_id = sha256_bytes(data)[:16]
    target_dir = uploads_dir(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{dataset_id}.csv"
    if not target.exists():
        tmp = target.with_suffix(".csv.tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
    return dataset_info(data_dir, dataset_id)


def load_dataset(data_dir: Path, dataset_id: str = DEFAULT_DATASET_ID) -> pd.DataFrame:
    """Load, validate and convert a dataset to internal column names.

    Results are cached per (path, mtime, size), so repeated EDA calls do not re-read the
    file, and replacing the file invalidates the cache. Callers must not mutate the frame.
    """
    path = resolve_dataset_path(data_dir, dataset_id)
    stat = path.stat()
    return _cached_load(str(path), stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=8)
def _cached_load(path: str, _mtime_ns: int, _size: int) -> pd.DataFrame:
    raw = pd.read_csv(path)
    report = validate_dataframe(raw)
    if not report.valid:
        raise InvalidDatasetError(report)
    return to_internal(raw)


@lru_cache(maxsize=32)
def _cached_hash(path: str, _mtime_ns: int, _size: int) -> str:
    return sha256_file(Path(path))
