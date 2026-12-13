"""Build small synthetic CSVs in the AI4I 2020 format for tests.

These rows are random and only mimic the *shape* of AI4I; tests never need the real
dataset (which is not committed and not downloaded in CI).
"""

import numpy as np
import pandas as pd

from app.ml.data.schema import REQUIRED_RAW_COLUMNS


def make_ai4i_frame(rows: int = 300, seed: int = 0, failure_rate: float = 0.1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    types = rng.choice(["L", "M", "H"], size=rows, p=[0.6, 0.3, 0.1])
    air = rng.normal(300, 2, rows).round(1)
    frame = pd.DataFrame(
        {
            "UDI": np.arange(1, rows + 1),
            "Product ID": [f"{t}{50000 + i}" for i, t in enumerate(types)],
            "Type": types,
            "Air temperature [K]": air,
            "Process temperature [K]": (air + 10 + rng.normal(0, 1, rows)).round(1),
            "Rotational speed [rpm]": rng.normal(1540, 180, rows).round().astype(int),
            "Torque [Nm]": rng.normal(40, 10, rows).clip(3, 76).round(1),
            "Tool wear [min]": rng.integers(0, 250, rows),
        }
    )
    codes = ("TWF", "HDF", "PWF", "OSF", "RNF")
    failure_types = {code: np.zeros(rows, dtype=int) for code in codes}
    failed = rng.random(rows) < failure_rate
    chosen = rng.choice(list(failure_types), size=rows)
    for i in np.flatnonzero(failed):
        failure_types[chosen[i]][i] = 1
    frame["Machine failure"] = failed.astype(int)
    for code, flags in failure_types.items():
        frame[code] = flags
    return frame[list(REQUIRED_RAW_COLUMNS)]


def to_csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode()
