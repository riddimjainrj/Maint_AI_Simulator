"""Model definitions. Every model is seeded so a run is reproducible.

Class imbalance (3.4 % failures) is handled inside each model rather than by
resampling, so the validation and test sets keep the real class ratio:

- Logistic Regression and Random Forest: ``class_weight`` balanced.
- XGBoost: ``scale_pos_weight`` = negatives / positives in the training split.

The decision threshold is then tuned on the validation split (see ``evaluation``).
"""

from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

CLASSIFIERS = ("logistic_regression", "random_forest", "xgboost")


def positive_weight(y: np.ndarray) -> float:
    positives = int(np.sum(y))
    return float((len(y) - positives) / positives) if positives else 1.0


def make_classifier(name: str, y_train: np.ndarray, seed: int) -> tuple[Any, dict[str, Any]]:
    """Return an unfitted estimator and the hyperparameters to log."""
    if name == "logistic_regression":
        params = {"C": 1.0, "class_weight": "balanced", "max_iter": 2000}
        model = Pipeline(
            [
                ("scale", StandardScaler()),
                ("clf", LogisticRegression(random_state=seed, **params)),
            ]
        )
        return model, params
    if name == "random_forest":
        params = {
            "n_estimators": 300,
            "min_samples_leaf": 2,
            "class_weight": "balanced_subsample",
        }
        return RandomForestClassifier(random_state=seed, n_jobs=-1, **params), params
    if name == "xgboost":
        params = {
            "n_estimators": 400,
            "max_depth": 4,
            "learning_rate": 0.05,
            "subsample": 0.9,
            "colsample_bytree": 0.9,
            "scale_pos_weight": round(positive_weight(y_train), 4),
            "tree_method": "hist",
        }
        model = XGBClassifier(random_state=seed, n_jobs=1, eval_metric="aucpr", **params)
        return model, params
    raise ValueError(f"Unknown classifier '{name}'")


def make_isolation_forest(seed: int) -> tuple[IsolationForest, dict[str, Any]]:
    params = {"n_estimators": 300, "contamination": "auto", "max_samples": "auto"}
    return IsolationForest(random_state=seed, n_jobs=-1, **params), params
