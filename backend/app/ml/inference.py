"""Load exported model bundles and run versioned inference.

Training (``app.ml.training.train``) exports one bundle per task to
``MODELS_DIR/<task>/v<N>/`` (``model.joblib`` + ``metadata.json``) and writes the
current version to ``MODELS_DIR/<task>/LATEST``. The machine-failure version ``N`` is
the MLflow registered model version of ``maintai-machine-failure``; the failure-type and
anomaly bundles from the same training run share that number.

Serving does not need MLflow: it only reads these files. Bundles are pickles, so load
them only from a models folder you trained yourself, with the library versions recorded
in their metadata.
"""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.ml.data.schema import FAILURE_TYPE_NAMES, FAILURE_TYPES
from app.ml.training.features import FEATURE_COLUMNS, build_features

MACHINE_FAILURE = "machine_failure"
FAILURE_TYPES_TASK = "failure_types"
ANOMALY = "anomaly"
_VERSION = re.compile(r"^v\d+$")


class ModelNotAvailableError(LookupError):
    pass


@dataclass(frozen=True)
class Bundle:
    task: str
    version: str
    payload: dict[str, Any]
    metadata: dict[str, Any]


@dataclass(frozen=True)
class FailureTypeResult:
    code: str
    name: str
    probability: float
    threshold: float
    predicted: bool


@dataclass(frozen=True)
class InferenceResult:
    model_version: str
    model_family: str
    registered_model: str | None
    dataset_version: str
    run_id: str
    failure_probability: float
    threshold: float
    predicted_failure: bool
    failure_types: list[FailureTypeResult] | None
    anomaly_score: float | None
    anomaly_threshold: float | None
    is_anomaly: bool | None


def latest_version(models_dir: Path, task: str = MACHINE_FAILURE) -> str:
    pointer = models_dir / task / "LATEST"
    if not pointer.is_file():
        raise ModelNotAvailableError(
            f"No trained '{task}' model in {models_dir}. Run "
            "`python -m app.ml.training.train` from backend/."
        )
    return pointer.read_text().strip()


def available_versions(models_dir: Path, task: str = MACHINE_FAILURE) -> list[str]:
    root = models_dir / task
    if not root.is_dir():
        return []
    versions = [p.name for p in root.iterdir() if _VERSION.fullmatch(p.name) and p.is_dir()]
    return sorted(versions, key=lambda v: int(v[1:]))


def load_bundle(models_dir: Path, task: str, version: str) -> Bundle:
    if not _VERSION.fullmatch(version):
        raise ModelNotAvailableError(f"Invalid model version '{version}' (expected e.g. 'v3').")
    folder = models_dir / task / version
    model_file, metadata_file = folder / "model.joblib", folder / "metadata.json"
    if not (model_file.is_file() and metadata_file.is_file()):
        raise ModelNotAvailableError(f"Model '{task}' {version} not found in {models_dir}.")
    return _cached_bundle(str(model_file), model_file.stat().st_mtime_ns, task, version)


@lru_cache(maxsize=16)
def _cached_bundle(model_file: str, _mtime_ns: int, task: str, version: str) -> Bundle:
    path = Path(model_file)
    metadata = json.loads((path.parent / "metadata.json").read_text())
    if metadata.get("features") != list(FEATURE_COLUMNS):
        raise ModelNotAvailableError(
            f"Model '{task}' {version} was trained on different features; retrain it."
        )
    return Bundle(task=task, version=version, payload=joblib.load(path), metadata=metadata)


def clear_cache() -> None:
    _cached_bundle.cache_clear()


def predict(models_dir: Path, frame: pd.DataFrame, version: str | None = None) -> InferenceResult:
    """Score one row (internal column names: sensor readings plus ``type``).

    ``version`` selects a specific machine-failure model (e.g. ``v2``); ``None`` uses
    ``LATEST``. The failure-type and anomaly models of the same version are used when
    present; otherwise those parts of the result are ``None``.
    """
    version = version or latest_version(models_dir)
    main = load_bundle(models_dir, MACHINE_FAILURE, version)
    features = build_features(frame)
    probability = float(main.payload["model"].predict_proba(features)[0, 1])
    threshold = float(main.payload["threshold"])

    failure_types = None
    if (models_dir / FAILURE_TYPES_TASK / version).is_dir():
        types_bundle = load_bundle(models_dir, FAILURE_TYPES_TASK, version)
        failure_types = []
        for code in FAILURE_TYPES:
            model = types_bundle.payload["models"].get(code)
            if model is None:  # mode skipped at training time (too few positives)
                continue
            p = float(model.predict_proba(features)[0, 1])
            t = float(types_bundle.payload["thresholds"][code])
            failure_types.append(
                FailureTypeResult(
                    code=code.upper(),
                    name=FAILURE_TYPE_NAMES[code],
                    probability=p,
                    threshold=t,
                    predicted=p >= t,
                )
            )

    anomaly_score = anomaly_threshold = is_anomaly = None
    if (models_dir / ANOMALY / version).is_dir():
        anomaly_bundle = load_bundle(models_dir, ANOMALY, version)
        raw_score = anomaly_bundle.payload["model"].score_samples(features)
        anomaly_score = float(-np.asarray(raw_score)[0])  # higher = more anomalous
        anomaly_threshold = float(anomaly_bundle.payload["threshold"])
        is_anomaly = anomaly_score >= anomaly_threshold

    meta = main.metadata
    return InferenceResult(
        model_version=version,
        model_family=meta["model_family"],
        registered_model=meta.get("registered_model"),
        dataset_version=meta["dataset_version"],
        run_id=meta["run_id"],
        failure_probability=probability,
        threshold=threshold,
        predicted_failure=probability >= threshold,
        failure_types=failure_types,
        anomaly_score=anomaly_score,
        anomaly_threshold=anomaly_threshold,
        is_anomaly=is_anomaly,
    )
