"""Training pipeline on small synthetic data (the real dataset is not needed in CI)."""

import json
import math

import joblib
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("mlflow")

from app.ml.data.schema import FAILURE_TYPES  # noqa: E402
from app.ml.data.validation import to_internal  # noqa: E402
from app.ml.training.evaluation import best_f1_threshold, binary_metrics, confusion  # noqa: E402
from app.ml.training.features import (  # noqa: E402
    FEATURE_COLUMNS,
    LeakageError,
    assert_no_leakage,
    build_features,
)
from app.ml.training.train import (  # noqa: E402
    REGISTERED_MODEL,
    TrainConfig,
    run_training,
    stratified_split,
)
from tests.ai4i_factory import make_ai4i_frame  # noqa: E402


def learnable_frame(rows: int = 800, seed: int = 0) -> pd.DataFrame:
    """Synthetic AI4I-shaped data where failures depend on torque, so models can learn."""
    raw = make_ai4i_frame(rows=rows, seed=seed, failure_rate=0.0)
    rng = np.random.default_rng(seed)
    risky = raw["Torque [Nm]"] > 52
    failed = risky & (rng.random(rows) < 0.8)
    raw["Machine failure"] = failed.astype(int)
    modes = rng.choice(["HDF", "PWF", "OSF", "TWF"], size=rows)
    for code in ("TWF", "HDF", "PWF", "OSF", "RNF"):
        raw[code] = (failed & (modes == code)).astype(int)
    return to_internal(raw)


def test_features_exclude_labels_and_ids() -> None:
    features = build_features(learnable_frame(50))
    assert list(features.columns) == list(FEATURE_COLUMNS)
    for forbidden in ("machine_failure", *FAILURE_TYPES, "udi", "product_id"):
        assert forbidden not in features.columns


def test_leakage_guard_rejects_failure_flags() -> None:
    with pytest.raises(LeakageError):
        assert_no_leakage(["torque_nm", "twf"])
    with pytest.raises(LeakageError):
        assert_no_leakage(["machine_failure"])


def test_engineered_features() -> None:
    frame = learnable_frame(5)
    features = build_features(frame)
    row = frame.iloc[0]
    assert features.loc[0, "temp_diff_k"] == pytest.approx(
        row.process_temperature_k - row.air_temperature_k
    )
    assert features.loc[0, "power_w"] == pytest.approx(
        row.torque_nm * row.rotational_speed_rpm * 2 * math.pi / 60
    )
    assert features.loc[0, "strain_min_nm"] == pytest.approx(row.tool_wear_min * row.torque_nm)
    assert features[["type_L", "type_M", "type_H"]].sum(axis=1).eq(1).all()


def test_split_is_stratified_disjoint_and_seeded() -> None:
    frame = learnable_frame(1000)
    split = stratified_split(frame, seed=42, val_size=0.15, test_size=0.15)
    sizes = [len(split.frame_train), len(split.frame_val), len(split.frame_test)]
    assert sizes == [700, 150, 150]
    ids = [set(part["udi"]) for part in (split.frame_train, split.frame_val, split.frame_test)]
    assert not (ids[0] & ids[1]) and not (ids[0] & ids[2]) and not (ids[1] & ids[2])
    overall = frame["machine_failure"].mean()
    for part in (split.frame_train, split.frame_val, split.frame_test):
        assert part["machine_failure"].mean() == pytest.approx(overall, abs=0.02)
    again = stratified_split(frame, seed=42, val_size=0.15, test_size=0.15)
    assert again.frame_test["udi"].tolist() == split.frame_test["udi"].tolist()


def test_metrics_and_threshold() -> None:
    y = np.array([0, 0, 0, 1, 1])
    scores = np.array([0.1, 0.2, 0.7, 0.8, 0.9])
    metrics = binary_metrics(y, scores, 0.5)
    assert metrics["precision"] == pytest.approx(2 / 3)
    assert metrics["recall"] == 1.0
    assert metrics["roc_auc"] == 1.0
    assert confusion(y, scores, 0.5) == {"tn": 2, "fp": 1, "fn": 0, "tp": 2}
    assert best_f1_threshold(y, scores) == pytest.approx(0.8)
    assert best_f1_threshold(np.zeros(4), np.array([0.1, 0.2, 0.3, 0.4])) == 0.5


@pytest.fixture(scope="module")
def trained(tmp_path_factory: pytest.TempPathFactory):
    """Train once per module (training takes a few seconds)."""
    tmp_path = tmp_path_factory.mktemp("training")
    data_dir = tmp_path / "data"
    raw_dir = data_dir / "raw"
    raw_dir.mkdir(parents=True)
    frame = learnable_frame(800)
    # Write back in raw (published) column names so the normal loader path is used.
    from app.ml.data.schema import RAW_TO_INTERNAL

    frame.rename(columns={v: k for k, v in RAW_TO_INTERNAL.items()}).to_csv(
        raw_dir / "ai4i2020.csv", index=False
    )
    cfg = TrainConfig(
        data_dir=data_dir,
        models_dir=tmp_path / "models",
        tracking_uri=f"sqlite:///{tmp_path / 'mlruns' / 'mlflow.db'}",
        artifact_root=tmp_path / "mlruns" / "artifacts",
    )
    (tmp_path / "mlruns").mkdir()
    return cfg, run_training(cfg)


def test_training_end_to_end(trained) -> None:
    cfg, result = trained
    assert set(result.classifiers) == {"logistic_regression", "random_forest", "xgboost"}
    for metrics in result.classifiers.values():
        for key in ("precision", "recall", "f1", "accuracy", "roc_auc", "pr_auc"):
            assert 0.0 <= metrics["test"][key] <= 1.0
        cm = metrics["test_confusion"]
        assert sum(cm.values()) == result.split_sizes["test"]
    # Torque drives failures in this data, so the best model must beat chance clearly.
    best = result.classifiers[result.best_model]
    assert best["val"]["pr_auc"] == max(m["val"]["pr_auc"] for m in result.classifiers.values())
    assert best["test"]["roc_auc"] > 0.8
    assert "rnf" in result.failure_types and result.failure_types["rnf"].get("skipped") == 1.0
    assert 0.0 <= result.anomaly["roc_auc"] <= 1.0
    assert result.registered_version == "1"


def test_exports_and_registry(trained) -> None:
    import mlflow
    from mlflow.tracking import MlflowClient

    cfg, result = trained
    task_dir = cfg.models_dir / "machine_failure"
    assert (task_dir / "LATEST").read_text().strip() == "v1"
    metadata = json.loads((task_dir / "v1" / "metadata.json").read_text())
    assert metadata["dataset_version"] == result.dataset_version
    assert metadata["model_family"] == result.best_model
    assert metadata["features"] == list(FEATURE_COLUMNS)
    bundle = joblib.load(task_dir / "v1" / "model.joblib")
    scores = bundle["model"].predict_proba(build_features(learnable_frame(20)))[:, 1]
    assert scores.shape == (20,)
    for task in ("failure_types", "anomaly"):
        assert (cfg.models_dir / task / "v1" / "model.joblib").exists()
    assert (cfg.models_dir / "reports" / "comparison_v1.md").exists()

    mlflow.set_tracking_uri(cfg.tracking_uri)
    client = MlflowClient()
    champion = client.get_model_version_by_alias(REGISTERED_MODEL, "champion")
    assert str(champion.version) == "1"
    parent = client.get_run(result.parent_run_id)
    assert parent.data.tags["dataset_version"] == result.dataset_version
    assert parent.data.params["seed"] == "42"
    assert "total_seconds" in parent.data.metrics


def test_training_is_reproducible(trained) -> None:
    """Runs last in this module: it registers a second model version."""
    cfg, first = trained
    second = run_training(cfg)
    for name, metrics in first.classifiers.items():
        assert second.classifiers[name]["test"] == metrics["test"]
        assert second.classifiers[name]["threshold"] == metrics["threshold"]
    assert second.registered_version == "2"
