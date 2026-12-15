"""Column contract for the AI4I 2020 Predictive Maintenance dataset (UCI id 601).

The raw CSV uses human-readable headers with units (``Air temperature [K]``). Inside
MaintAI every column is renamed to a snake_case identifier so code never depends on
bracket-and-space spelling.

AI4I 2020 is **synthetic** industrial predictive-maintenance data. It does not specify a
named machine or OEM, has one row per observation and **no timestamps**, so it cannot
train a time-series or remaining-useful-life model.
"""

from typing import Final

# Raw header -> internal name, in the dataset's column order.
RAW_TO_INTERNAL: Final[dict[str, str]] = {
    "UDI": "udi",
    "Product ID": "product_id",
    "Type": "type",
    "Air temperature [K]": "air_temperature_k",
    "Process temperature [K]": "process_temperature_k",
    "Rotational speed [rpm]": "rotational_speed_rpm",
    "Torque [Nm]": "torque_nm",
    "Tool wear [min]": "tool_wear_min",
    "Machine failure": "machine_failure",
    "TWF": "twf",
    "HDF": "hdf",
    "PWF": "pwf",
    "OSF": "osf",
    "RNF": "rnf",
}
REQUIRED_RAW_COLUMNS: Final[tuple[str, ...]] = tuple(RAW_TO_INTERNAL)

ID_COLUMNS: Final[tuple[str, ...]] = ("udi", "product_id")
CATEGORICAL_FEATURES: Final[tuple[str, ...]] = ("type",)
PRODUCT_TYPES: Final[tuple[str, ...]] = ("L", "M", "H")  # low / medium / high quality variant

NUMERIC_FEATURES: Final[tuple[str, ...]] = (
    "air_temperature_k",
    "process_temperature_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
)

# Primary target.
TARGET: Final[str] = "machine_failure"

# Secondary targets: the five failure modes. They are *labels*, never features for the
# primary target, because ``machine_failure`` is (almost) their logical OR: using them as
# inputs would leak the answer.
FAILURE_TYPES: Final[tuple[str, ...]] = ("twf", "hdf", "pwf", "osf", "rnf")
FAILURE_TYPE_NAMES: Final[dict[str, str]] = {
    "twf": "Tool wear failure",
    "hdf": "Heat dissipation failure",
    "pwf": "Power failure",
    "osf": "Overstrain failure",
    "rnf": "Random failure",
}
BINARY_COLUMNS: Final[tuple[str, ...]] = (TARGET, *FAILURE_TYPES)

# Physically plausible bounds used by validation (inclusive). Generous on purpose: they
# catch unit mistakes (Celsius instead of Kelvin) and corrupt values, not outliers.
PLAUSIBLE_RANGES: Final[dict[str, tuple[float, float]]] = {
    "air_temperature_k": (250.0, 350.0),
    "process_temperature_k": (250.0, 400.0),
    "rotational_speed_rpm": (0.0, 5000.0),
    "torque_nm": (0.0, 200.0),
    "tool_wear_min": (0.0, 500.0),
}

UNITS: Final[dict[str, str]] = {
    "air_temperature_k": "K",
    "process_temperature_k": "K",
    "rotational_speed_rpm": "rpm",
    "torque_nm": "Nm",
    "tool_wear_min": "min",
}
