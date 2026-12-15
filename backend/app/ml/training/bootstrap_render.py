"""Build a small, reproducible AI4I classifier into the Render backend image.

The image build downloads the canonical UCI CSV, checks its published SHA-256, trains a
Random Forest, and writes the same model-bundle layout used by live inference. This keeps
the Render service self-contained while the full MLflow training workflow remains
available for experiments and model comparison.
"""

from __future__ import annotations

import hashlib
import io
import json
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

from app.core.config import get_settings
from app.ml.data.schema import TARGET
from app.ml.data.validation import to_internal, validate_dataframe
from app.ml.training.evaluation import best_f1_threshold
from app.ml.training.features import FEATURE_COLUMNS, build_features

UCI_URL = "https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip"
EXPECTED_SHA256 = "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"


def _download_csv() -> bytes:
    request = urllib.request.Request(UCI_URL, headers={"User-Agent": "MaintAI-render-build/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        archive_bytes = response.read()
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(csv_names) != 1:
            raise RuntimeError(f"Expected one CSV in the UCI archive, found {csv_names}")
        csv_bytes = archive.read(csv_names[0])
    digest = hashlib.sha256(csv_bytes).hexdigest()
    if digest != EXPECTED_SHA256:
        raise RuntimeError(f"AI4I SHA-256 mismatch: expected {EXPECTED_SHA256}, got {digest}")
    return csv_bytes


def main() -> None:
    csv_bytes = _download_csv()
    raw = pd.read_csv(io.BytesIO(csv_bytes))
    quality = validate_dataframe(raw)
    if not quality.valid:
        raise RuntimeError(f"UCI AI4I dataset failed validation: {quality.issues}")
    frame = to_internal(raw)
    y = frame[TARGET].astype(int)
    train_idx, validation_idx = train_test_split(
        frame.index.to_numpy(), test_size=0.2, random_state=42, stratify=y
    )
    features = build_features(frame)
    model = RandomForestClassifier(
        n_estimators=250,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(features.iloc[train_idx], y.iloc[train_idx])
    validation_scores = model.predict_proba(features.iloc[validation_idx])[:, list(model.classes_).index(1)]
    threshold = best_f1_threshold(y.iloc[validation_idx].to_numpy(), validation_scores)
    dataset_version = hashlib.sha256(csv_bytes).hexdigest()

    settings = get_settings()
    dataset_path = settings.data_dir / "raw" / "ai4i2020.csv"
    dataset_path.parent.mkdir(parents=True, exist_ok=True)
    dataset_path.write_bytes(csv_bytes)
    manifest = {
        "dataset": "AI4I 2020 Predictive Maintenance Dataset",
        "uci_id": 601,
        "source": UCI_URL,
        "license": "CC BY 4.0",
        "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "file": dataset_path.name,
        "sha256": dataset_version,
        "bytes": len(csv_bytes),
        "rows": len(frame),
    }
    (dataset_path.parent / "ai4i2020.manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    version_dir = settings.models_dir / "machine_failure" / "v1"
    version_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "threshold": threshold}, version_dir / "model.joblib")
    metadata = {
        "task": "machine_failure",
        "model_family": "random_forest",
        "dataset_id": "ai4i2020",
        "dataset_version": dataset_version,
        "features": list(FEATURE_COLUMNS),
        "threshold": threshold,
        "run_id": f"render-build-{dataset_version[:12]}",
        "selection_metric": "F1 threshold selected on stratified validation split",
        "note": "Synthetic AI4I score; not a calibrated real-world failure probability or RUL estimate.",
    }
    (version_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    pointer_dir = settings.models_dir / "machine_failure"
    (pointer_dir / "LATEST").write_text("v1\n", encoding="utf-8")
    print(f"Built AI4I failure model v1 from dataset {dataset_version}; threshold={threshold:.4f}")


if __name__ == "__main__":
    main()
