"""Train, evaluate and track the AI4I models.

Usage (from ``backend/``, after ``pip install -e ".[dev,ml]"`` and fetching the data)::

    python -m app.ml.training.train                 # AI4I, seed 42
    python -m app.ml.training.train --seed 7 --dataset-id <uploaded id>
    mlflow ui --backend-store-uri sqlite:///../mlruns/mlflow.db   # browse runs

One invocation trains three separate things on one seeded, stratified
train/validation/test split (70/15/15):

1. **Machine failure (primary)**: Logistic Regression, Random Forest and XGBoost. Each
   model's decision threshold is chosen on validation (best F1); the best model is the
   one with the highest validation PR-AUC. Test metrics are reported for every model but
   never used to choose anything.
2. **Failure types (secondary)**: one XGBoost classifier per failure mode
   (TWF, HDF, PWF, OSF, RNF), multi-label, same features and split.
3. **Anomaly detection**: an Isolation Forest fitted without labels. It produces an
   anomaly score, not a failure probability; labels are used only to evaluate it.

Everything is logged to MLflow (dataset version, params, metrics, fit time, confusion
matrices, models, comparison table). The best machine-failure model is registered as
``maintai-machine-failure`` with the alias ``champion``, and all three bundles are
exported to ``models/<task>/v<N>/`` for the API to serve.
"""

import argparse
import json
import platform
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import mlflow
import mlflow.sklearn
import mlflow.xgboost
import numpy as np
import pandas as pd
import sklearn
import xgboost
from mlflow.tracking import MlflowClient
from sklearn.model_selection import train_test_split

from app.core.config import get_settings
from app.ml.data.dataset import DEFAULT_DATASET_ID, dataset_info, load_dataset
from app.ml.data.schema import FAILURE_TYPES, TARGET
from app.ml.training.evaluation import best_f1_threshold, binary_metrics, confusion
from app.ml.training.features import FEATURE_COLUMNS, assert_no_leakage, build_features
from app.ml.training.models import (
    CLASSIFIERS,
    make_classifier,
    make_isolation_forest,
    positive_weight,
)

EXPERIMENT = "maintai-ai4i"
REGISTERED_MODEL = "maintai-machine-failure"
CHAMPION_ALIAS = "champion"
SELECTION_METRIC = "val_pr_auc"
# MLflow saves sklearn models with skops, which refuses tree internals unless trusted.
# We trust them here because this process created the models it logs.
TRUSTED_TREE_TYPES = ["sklearn.tree._tree.Tree"]


@dataclass
class TrainConfig:
    data_dir: Path
    models_dir: Path
    tracking_uri: str
    artifact_root: Path
    dataset_id: str = DEFAULT_DATASET_ID
    seed: int = 42
    val_size: float = 0.15
    test_size: float = 0.15
    register: bool = True


@dataclass
class Split:
    x_train: pd.DataFrame
    x_val: pd.DataFrame
    x_test: pd.DataFrame
    frame_train: pd.DataFrame
    frame_val: pd.DataFrame
    frame_test: pd.DataFrame


@dataclass
class TrainResult:
    dataset_version: str
    parent_run_id: str
    split_sizes: dict[str, int]
    classifiers: dict[str, dict[str, Any]] = field(default_factory=dict)
    best_model: str = ""
    registered_version: str | None = None
    failure_types: dict[str, dict[str, float]] = field(default_factory=dict)
    anomaly: dict[str, float] = field(default_factory=dict)
    exported: dict[str, str] = field(default_factory=dict)


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def stratified_split(frame: pd.DataFrame, seed: int, val_size: float, test_size: float) -> Split:
    """70/15/15 by default, stratified on machine failure so each part keeps ~3.4 %."""
    idx = np.arange(len(frame))
    y = frame[TARGET].to_numpy()
    idx_trainval, idx_test = train_test_split(
        idx, test_size=test_size, stratify=y, random_state=seed
    )
    idx_train, idx_val = train_test_split(
        idx_trainval,
        test_size=val_size / (1 - test_size),
        stratify=y[idx_trainval],
        random_state=seed,
    )
    features = build_features(frame)
    parts = [np.sort(i) for i in (idx_train, idx_val, idx_test)]
    return Split(
        *(features.iloc[i].reset_index(drop=True) for i in parts),
        *(frame.iloc[i].reset_index(drop=True) for i in parts),
    )


def _round(metrics: dict[str, float]) -> dict[str, float]:
    return {k: round(v, 4) for k, v in metrics.items()}


def _prefixed(prefix: str, metrics: dict[str, float]) -> dict[str, float]:
    return {f"{prefix}_{k}": v for k, v in metrics.items() if not np.isnan(v)}


def _train_classifiers(split: Split, cfg: TrainConfig, result: TrainResult) -> dict[str, Any]:
    y_train = split.frame_train[TARGET].to_numpy()
    y_val = split.frame_val[TARGET].to_numpy()
    y_test = split.frame_test[TARGET].to_numpy()
    fitted: dict[str, Any] = {}

    for name in CLASSIFIERS:
        model, params = make_classifier(name, y_train, cfg.seed)
        with mlflow.start_run(run_name=name, nested=True) as run:
            mlflow.set_tags({"task": "machine_failure", "model_family": name})
            mlflow.log_params({**params, "imbalance_handling": "class weights"})
            started = time.perf_counter()
            model.fit(split.x_train, y_train)
            fit_seconds = time.perf_counter() - started

            val_scores = model.predict_proba(split.x_val)[:, 1]
            test_scores = model.predict_proba(split.x_test)[:, 1]
            threshold = best_f1_threshold(y_val, val_scores)
            val = binary_metrics(y_val, val_scores, threshold)
            test = binary_metrics(y_test, test_scores, threshold)
            test_default = binary_metrics(y_test, test_scores, 0.5)
            cm = confusion(y_test, test_scores, threshold)

            mlflow.log_param("decision_threshold", round(threshold, 6))
            mlflow.log_metrics(
                {
                    **_prefixed("val", val),
                    **_prefixed("test", test),
                    **_prefixed("test_at_0.5", test_default),
                    "fit_seconds": fit_seconds,
                    **{f"test_cm_{k}": v for k, v in cm.items()},
                }
            )
            mlflow.log_dict(
                {"threshold": threshold, "labels": [0, 1], "test": cm},
                "confusion_matrix.json",
            )
            example = split.x_train.head(5)
            if name == "xgboost":
                logged = mlflow.xgboost.log_model(model, name="model", input_example=example)
            else:
                logged = mlflow.sklearn.log_model(
                    model,
                    name="model",
                    input_example=example,
                    skops_trusted_types=TRUSTED_TREE_TYPES,
                )

            fitted[name] = model
            result.classifiers[name] = {
                "run_id": run.info.run_id,
                "model_uri": logged.model_uri,
                "threshold": round(threshold, 6),
                "fit_seconds": round(fit_seconds, 3),
                "val": _round(val),
                "test": _round(test),
                "test_at_0.5": _round(test_default),
                "test_confusion": cm,
                "params": params,
            }
    result.best_model = max(CLASSIFIERS, key=lambda n: result.classifiers[n]["val"]["pr_auc"])
    return fitted


def _train_failure_types(split: Split, cfg: TrainConfig, result: TrainResult) -> dict[str, Any]:
    """Secondary task: one binary XGBoost per failure mode (multi-label)."""
    bundle: dict[str, Any] = {"models": {}, "thresholds": {}}
    with mlflow.start_run(run_name="failure_types_xgboost", nested=True) as run:
        mlflow.set_tags({"task": "failure_types", "model_family": "xgboost"})
        started = time.perf_counter()
        for code in FAILURE_TYPES:
            y_train = split.frame_train[code].to_numpy()
            y_val = split.frame_val[code].to_numpy()
            y_test = split.frame_test[code].to_numpy()
            if y_train.sum() < 2:
                # Too rare in this dataset to learn; recorded instead of silently dropped.
                mlflow.set_tag(f"{code}_skipped", "fewer than 2 positives in training split")
                result.failure_types[code] = {"skipped": 1.0, "support": int(y_test.sum())}
                continue
            model, params = make_classifier("xgboost", y_train, cfg.seed)
            model.fit(split.x_train, y_train)
            val_scores = model.predict_proba(split.x_val)[:, 1]
            test_scores = model.predict_proba(split.x_test)[:, 1]
            threshold = best_f1_threshold(y_val, val_scores)
            test = binary_metrics(y_test, test_scores, threshold)
            cm = confusion(y_test, test_scores, threshold)
            mlflow.log_param(f"{code}_scale_pos_weight", params["scale_pos_weight"])
            mlflow.log_param(f"{code}_threshold", round(threshold, 6))
            mlflow.log_metrics(_prefixed(f"test_{code}", test))
            mlflow.log_metric(f"test_{code}_support", int(y_test.sum()))
            bundle["models"][code] = model
            bundle["thresholds"][code] = threshold
            result.failure_types[code] = {
                **_round(test),
                "support": int(y_test.sum()),
                "threshold": round(threshold, 6),
                **{f"cm_{k}": v for k, v in cm.items()},
            }
        trained = [c for c in FAILURE_TYPES if c in bundle["models"]]
        macro = {
            m: float(np.mean([result.failure_types[c][m] for c in trained])) if trained else 0.0
            for m in ("precision", "recall", "f1")
        }
        mlflow.log_metrics(_prefixed("test_macro", macro))
        mlflow.log_metric("fit_seconds", time.perf_counter() - started)
        mlflow.log_dict(result.failure_types, "failure_type_metrics.json")
        result.failure_types["macro"] = _round(macro)
        bundle["run_id"] = run.info.run_id
    return bundle


def _train_anomaly(split: Split, cfg: TrainConfig, result: TrainResult) -> dict[str, Any]:
    """Unsupervised Isolation Forest; labels are used only for evaluation."""
    model, params = make_isolation_forest(cfg.seed)
    y_train = split.frame_train[TARGET].to_numpy()
    y_test = split.frame_test[TARGET].to_numpy()
    with mlflow.start_run(run_name="isolation_forest", nested=True) as run:
        mlflow.set_tags({"task": "anomaly_detection", "model_family": "isolation_forest"})
        mlflow.log_params({**params, "fitted_on": "all training rows, labels unused"})
        started = time.perf_counter()
        model.fit(split.x_train)
        fit_seconds = time.perf_counter() - started
        # Higher = more anomalous.
        train_scores = -model.score_samples(split.x_train)
        test_scores = -model.score_samples(split.x_test)
        # Flag the same share of rows as the training failure rate.
        flag_rate = float(y_train.mean())
        threshold = float(np.quantile(train_scores, 1 - flag_rate))
        test = binary_metrics(y_test, test_scores, threshold)
        mlflow.log_param("flag_rate", round(flag_rate, 6))
        mlflow.log_param("score_threshold", round(threshold, 6))
        mlflow.log_metrics({**_prefixed("test", test), "fit_seconds": fit_seconds})
        mlflow.sklearn.log_model(
            model,
            name="model",
            input_example=split.x_train.head(5),
            skops_trusted_types=TRUSTED_TREE_TYPES,
        )
        result.anomaly = {**_round(test), "flag_rate": round(flag_rate, 4)}
    return {"model": model, "threshold": threshold, "run_id": run.info.run_id}


def comparison_markdown(result: TrainResult) -> str:
    lines = [
        f"# Model comparison (dataset version `{result.dataset_version[:12]}`)",
        "",
        f"Split sizes: {result.split_sizes}. Best model by {SELECTION_METRIC}: "
        f"**{result.best_model}**.",
        "",
        "## Machine failure (test split, threshold tuned on validation)",
        "",
        "| Model | Threshold | Precision | Recall | F1 | Accuracy | ROC-AUC | PR-AUC "
        "| Val PR-AUC | TP | FP | FN | TN | Fit s |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, r in result.classifiers.items():
        t, cm = r["test"], r["test_confusion"]
        lines.append(
            f"| {name} | {r['threshold']:.3f} | {t['precision']:.3f} | {t['recall']:.3f} "
            f"| {t['f1']:.3f} | {t['accuracy']:.4f} | {t['roc_auc']:.3f} | {t['pr_auc']:.3f} "
            f"| {r['val']['pr_auc']:.3f} | {cm['tp']} | {cm['fp']} | {cm['fn']} | {cm['tn']} "
            f"| {r['fit_seconds']:.2f} |"
        )
    lines += [
        "",
        "## Failure types (XGBoost per mode, test split)",
        "",
        "| Mode | Support | Precision | Recall | F1 | PR-AUC |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for code in FAILURE_TYPES:
        r = result.failure_types[code]
        if "skipped" in r:
            lines.append(f"| {code.upper()} | {r['support']} | skipped: too few positives | | | |")
            continue
        lines.append(
            f"| {code.upper()} | {r['support']} | {r['precision']:.3f} | {r['recall']:.3f} "
            f"| {r['f1']:.3f} | {r['pr_auc']:.3f} |"
        )
    macro = result.failure_types["macro"]
    lines.append(
        f"| macro | | {macro['precision']:.3f} | {macro['recall']:.3f} | {macro['f1']:.3f} | |"
    )
    a = result.anomaly
    lines += [
        "",
        "## Anomaly detection (Isolation Forest, unsupervised)",
        "",
        "Scores rank rows by how unusual they are; they are not failure probabilities. "
        f"Flagging the top {a['flag_rate']:.2%} of scores on the test split gives precision "
        f"{a['precision']:.3f} and recall {a['recall']:.3f} against machine failure "
        f"(ROC-AUC {a['roc_auc']:.3f}, PR-AUC {a['pr_auc']:.3f}).",
        "",
    ]
    return "\n".join(lines)


def _export(
    task: str,
    version: str,
    payload: dict[str, Any],
    metadata: dict[str, Any],
    models_dir: Path,
) -> Path:
    target = models_dir / task / f"v{version}"
    target.mkdir(parents=True, exist_ok=True)
    joblib.dump(payload, target / "model.joblib")
    (target / "metadata.json").write_text(json.dumps(metadata, indent=2, default=str) + "\n")
    (models_dir / task / "LATEST").write_text(f"v{version}\n")
    return target


def run_training(cfg: TrainConfig) -> TrainResult:
    frame = load_dataset(cfg.data_dir, cfg.dataset_id)
    info = dataset_info(cfg.data_dir, cfg.dataset_id)
    split = stratified_split(frame, cfg.seed, cfg.val_size, cfg.test_size)
    assert_no_leakage(split.x_train.columns)

    mlflow.set_tracking_uri(cfg.tracking_uri)
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        cfg.artifact_root.mkdir(parents=True, exist_ok=True)
        mlflow.create_experiment(EXPERIMENT, artifact_location=cfg.artifact_root.as_uri())
    mlflow.set_experiment(EXPERIMENT)

    sizes = {"train": len(split.x_train), "val": len(split.x_val), "test": len(split.x_test)}
    trained_at = datetime.now(UTC).isoformat(timespec="seconds")
    started = time.perf_counter()
    with mlflow.start_run(run_name=f"ai4i-seed{cfg.seed}") as parent:
        result = TrainResult(
            dataset_version=info.version, parent_run_id=parent.info.run_id, split_sizes=sizes
        )
        mlflow.set_tags(
            {
                "dataset_id": cfg.dataset_id,
                "dataset_version": info.version,
                "git_commit": _git_commit(),
            }
        )
        mlflow.log_params(
            {
                "seed": cfg.seed,
                "val_size": cfg.val_size,
                "test_size": cfg.test_size,
                "features": ",".join(FEATURE_COLUMNS),
                "n_train": sizes["train"],
                "n_val": sizes["val"],
                "n_test": sizes["test"],
                "train_positive_rate": round(float(split.frame_train[TARGET].mean()), 6),
                "train_scale_pos_weight": round(
                    positive_weight(split.frame_train[TARGET].to_numpy()), 4
                ),
            }
        )
        mlflow.log_dict(info.__dict__ | {"path": str(info.path)}, "dataset.json")

        fitted = _train_classifiers(split, cfg, result)
        failure_bundle = _train_failure_types(split, cfg, result)
        anomaly_bundle = _train_anomaly(split, cfg, result)

        best = result.classifiers[result.best_model]
        mlflow.set_tag("best_model", result.best_model)
        mlflow.log_metrics(
            {
                "best_val_pr_auc": best["val"]["pr_auc"],
                "best_test_pr_auc": best["test"]["pr_auc"],
                "best_test_f1": best["test"]["f1"],
                "total_seconds": time.perf_counter() - started,
            }
        )
        markdown = comparison_markdown(result)
        mlflow.log_text(markdown, "comparison.md")
        mlflow.log_dict(
            {
                "classifiers": result.classifiers,
                "failure_types": result.failure_types,
                "anomaly": result.anomaly,
            },
            "comparison.json",
        )

        version = trained_at.replace("-", "").replace(":", "").replace("+0000", "Z")
        if cfg.register:
            registered = mlflow.register_model(best["model_uri"], REGISTERED_MODEL)
            MlflowClient().set_registered_model_alias(
                REGISTERED_MODEL, CHAMPION_ALIAS, registered.version
            )
            result.registered_version = str(registered.version)
            version = result.registered_version

        common = {
            "trained_at": trained_at,
            "dataset_id": cfg.dataset_id,
            "dataset_version": info.version,
            "seed": cfg.seed,
            "features": list(FEATURE_COLUMNS),
            "parent_run_id": parent.info.run_id,
            "mlflow_tracking_uri": cfg.tracking_uri,
            "git_commit": _git_commit(),
            "library_versions": {
                "python": platform.python_version(),
                "scikit-learn": sklearn.__version__,
                "xgboost": xgboost.__version__,
            },
        }
        exports = {
            "machine_failure": (
                {"model": fitted[result.best_model], "threshold": best["threshold"]},
                {
                    **common,
                    "task": "machine_failure",
                    "model_family": result.best_model,
                    "registered_model": REGISTERED_MODEL if cfg.register else None,
                    "registered_version": result.registered_version,
                    "run_id": best["run_id"],
                    "threshold": best["threshold"],
                    "selection_metric": SELECTION_METRIC,
                    "metrics": {"val": best["val"], "test": best["test"]},
                },
            ),
            "failure_types": (
                {"models": failure_bundle["models"], "thresholds": failure_bundle["thresholds"]},
                {
                    **common,
                    "task": "failure_types",
                    "model_family": "xgboost",
                    "run_id": failure_bundle["run_id"],
                    "labels": list(FAILURE_TYPES),
                    "thresholds": failure_bundle["thresholds"],
                    "metrics": result.failure_types,
                },
            ),
            "anomaly": (
                {"model": anomaly_bundle["model"], "threshold": anomaly_bundle["threshold"]},
                {
                    **common,
                    "task": "anomaly_detection",
                    "model_family": "isolation_forest",
                    "run_id": anomaly_bundle["run_id"],
                    "score_threshold": anomaly_bundle["threshold"],
                    "score_meaning": "higher = more anomalous; not a failure probability",
                    "metrics": result.anomaly,
                },
            ),
        }
        for task, (payload, metadata) in exports.items():
            path = _export(task, version, payload, metadata, cfg.models_dir)
            result.exported[task] = str(path)
        reports = cfg.models_dir / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        (reports / f"comparison_v{version}.md").write_text(markdown)
    return result


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Train and track the MaintAI AI4I models.")
    parser.add_argument("--dataset-id", default=DEFAULT_DATASET_ID)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--tracking-uri", default=settings.mlflow_tracking_uri)
    parser.add_argument("--models-dir", type=Path, default=settings.models_dir)
    parser.add_argument("--no-register", action="store_true", help="Skip the model registry.")
    args = parser.parse_args(argv)

    result = run_training(
        TrainConfig(
            data_dir=settings.data_dir,
            models_dir=args.models_dir,
            tracking_uri=args.tracking_uri,
            artifact_root=settings.mlflow_artifact_root,
            dataset_id=args.dataset_id,
            seed=args.seed,
            register=not args.no_register,
        )
    )
    print(comparison_markdown(result))
    print(f"MLflow parent run: {result.parent_run_id}")
    if result.registered_version:
        print(f"Registered {REGISTERED_MODEL} v{result.registered_version} as @{CHAMPION_ALIAS}")
    for task, path in result.exported.items():
        print(f"Exported {task}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
