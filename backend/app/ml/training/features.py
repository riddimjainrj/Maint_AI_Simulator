"""Feature construction shared by training and (later) inference.

Inputs are only the five sensor readings and the product type. The failure-type flags
(TWF, HDF, PWF, OSF, RNF) are labels and are never features: ``machine_failure`` is
(almost) their logical OR, so using them would leak the answer. ``assert_no_leakage``
enforces that.

Engineered features follow the physics described for AI4I (temperature difference,
mechanical power, tool wear × torque). They are computed from the inputs alone, so they
are available at prediction time and are not leakage.
"""

import math
from typing import Final

import pandas as pd

from app.ml.data.schema import FAILURE_TYPES, ID_COLUMNS, NUMERIC_FEATURES, PRODUCT_TYPES, TARGET

ENGINEERED_FEATURES: Final[tuple[str, ...]] = (
    "temp_diff_k",  # process - air temperature
    "power_w",  # torque [Nm] × angular speed [rad/s]
    "strain_min_nm",  # tool wear [min] × torque [Nm]
)
TYPE_FEATURES: Final[tuple[str, ...]] = tuple(f"type_{t}" for t in PRODUCT_TYPES)
FEATURE_COLUMNS: Final[tuple[str, ...]] = (*NUMERIC_FEATURES, *ENGINEERED_FEATURES, *TYPE_FEATURES)

FORBIDDEN_FEATURES: Final[frozenset[str]] = frozenset({TARGET, *FAILURE_TYPES, *ID_COLUMNS})


class LeakageError(ValueError):
    pass


def assert_no_leakage(columns: list[str] | tuple[str, ...] | pd.Index) -> None:
    leaked = sorted(FORBIDDEN_FEATURES.intersection(map(str, columns)))
    if leaked:
        raise LeakageError(f"Label or id columns must not be features: {leaked}")


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Return the model input matrix (columns in ``FEATURE_COLUMNS`` order)."""
    features = frame.loc[:, list(NUMERIC_FEATURES)].astype(float).copy()
    features["temp_diff_k"] = features["process_temperature_k"] - features["air_temperature_k"]
    angular_speed = features["rotational_speed_rpm"] * 2 * math.pi / 60  # rad/s
    features["power_w"] = features["torque_nm"] * angular_speed
    features["strain_min_nm"] = features["tool_wear_min"] * features["torque_nm"]
    for product_type in PRODUCT_TYPES:
        features[f"type_{product_type}"] = (frame["type"] == product_type).astype(float)
    features = features.loc[:, list(FEATURE_COLUMNS)]
    assert_no_leakage(features.columns)
    return features
