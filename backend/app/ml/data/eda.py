"""Exploratory data analysis computed from a loaded (internal-format) dataset.

All functions are pure: they take a validated frame from ``load_dataset`` and return
Pydantic models that the API serves as JSON and the frontend draws as charts. Nothing
here is precomputed or hard-coded; every number comes from the data passed in.
"""

from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.ml.data.schema import (
    FAILURE_TYPE_NAMES,
    FAILURE_TYPES,
    NUMERIC_FEATURES,
    PRODUCT_TYPES,
    TARGET,
    UNITS,
)

CorrelationMethod = Literal["pearson", "spearman"]


class FeatureStats(BaseModel):
    feature: str
    unit: str
    count: int
    mean: float
    std: float
    min: float
    p25: float
    median: float
    p75: float
    max: float
    skewness: float


class DatasetSummary(BaseModel):
    row_count: int
    machine_failure_count: int
    machine_failure_rate: float
    product_type_counts: dict[str, int]
    has_timestamps: bool
    features: list[FeatureStats]


class CorrelationMatrix(BaseModel):
    method: CorrelationMethod
    columns: list[str]
    matrix: list[list[float]]


class BoxStats(BaseModel):
    """Tukey box plot: whiskers at the most extreme points within 1.5 IQR of the box."""

    count: int
    q1: float
    median: float
    q3: float
    whisker_low: float
    whisker_high: float
    outlier_count: int
    mean: float


class FeatureDistribution(BaseModel):
    feature: str
    unit: str
    bin_edges: list[float]
    counts_no_failure: list[int]
    counts_failure: list[int]
    box_no_failure: BoxStats
    box_failure: BoxStats | None


class Distributions(BaseModel):
    bins: int
    features: list[FeatureDistribution]


class FailureTypeBreakdown(BaseModel):
    code: str
    name: str
    count: int
    rate: float
    share_of_failures: float


class ProductTypeBreakdown(BaseModel):
    product_type: str
    rows: int
    failures: int
    failure_rate: float


class FailureBreakdown(BaseModel):
    row_count: int
    machine_failure_count: int
    machine_failure_rate: float
    failure_types: list[FailureTypeBreakdown]
    by_product_type: list[ProductTypeBreakdown]
    rows_with_multiple_failure_types: int
    failure_without_type: int
    type_without_failure: int


def _f(value: float) -> float:
    """Round for JSON and turn NaN (e.g. std of one value) into 0.0."""
    return 0.0 if value is None or not np.isfinite(value) else round(float(value), 6)


def summary(frame: pd.DataFrame) -> DatasetSummary:
    features = []
    for column in NUMERIC_FEATURES:
        series = frame[column]
        quantiles = series.quantile([0.25, 0.5, 0.75])
        features.append(
            FeatureStats(
                feature=column,
                unit=UNITS[column],
                count=int(series.count()),
                mean=_f(series.mean()),
                std=_f(series.std()),
                min=_f(series.min()),
                p25=_f(quantiles[0.25]),
                median=_f(quantiles[0.5]),
                p75=_f(quantiles[0.75]),
                max=_f(series.max()),
                skewness=_f(series.skew()),
            )
        )
    type_counts = frame["type"].value_counts()
    failures = int(frame[TARGET].sum())
    return DatasetSummary(
        row_count=len(frame),
        machine_failure_count=failures,
        machine_failure_rate=_f(failures / len(frame)) if len(frame) else 0.0,
        product_type_counts={t: int(type_counts.get(t, 0)) for t in PRODUCT_TYPES},
        has_timestamps=False,
        features=features,
    )


def correlations(frame: pd.DataFrame, method: CorrelationMethod = "pearson") -> CorrelationMatrix:
    columns = [*NUMERIC_FEATURES, TARGET, *FAILURE_TYPES]
    matrix = frame[columns].astype(float).corr(method=method)
    return CorrelationMatrix(
        method=method,
        columns=columns,
        matrix=[[_f(v) for v in row] for row in matrix.to_numpy()],
    )


def box_stats(series: pd.Series) -> BoxStats:
    values = series.dropna().to_numpy(dtype=float)
    q1, median, q3 = np.percentile(values, [25, 50, 75])
    iqr = q3 - q1
    low_fence, high_fence = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = values[(values >= low_fence) & (values <= high_fence)]
    return BoxStats(
        count=int(values.size),
        q1=_f(q1),
        median=_f(median),
        q3=_f(q3),
        whisker_low=_f(inside.min()),
        whisker_high=_f(inside.max()),
        outlier_count=int(values.size - inside.size),
        mean=_f(values.mean()),
    )


def distributions(frame: pd.DataFrame, bins: int = 30) -> Distributions:
    failed = frame[TARGET] == 1
    features = []
    for column in NUMERIC_FEATURES:
        values = frame[column].to_numpy(dtype=float)
        edges = np.histogram_bin_edges(values, bins=bins)
        counts_ok, _ = np.histogram(values[~failed.to_numpy()], bins=edges)
        counts_fail, _ = np.histogram(values[failed.to_numpy()], bins=edges)
        features.append(
            FeatureDistribution(
                feature=column,
                unit=UNITS[column],
                bin_edges=[_f(e) for e in edges],
                counts_no_failure=[int(c) for c in counts_ok],
                counts_failure=[int(c) for c in counts_fail],
                box_no_failure=box_stats(frame.loc[~failed, column]),
                box_failure=box_stats(frame.loc[failed, column]) if failed.any() else None,
            )
        )
    return Distributions(bins=bins, features=features)


def failure_breakdown(frame: pd.DataFrame) -> FailureBreakdown:
    rows = len(frame)
    failures = int(frame[TARGET].sum())
    type_flags = frame[list(FAILURE_TYPES)]
    any_type = type_flags.max(axis=1)
    types = []
    for code in FAILURE_TYPES:
        count = int(frame[code].sum())
        types.append(
            FailureTypeBreakdown(
                code=code.upper(),
                name=FAILURE_TYPE_NAMES[code],
                count=count,
                rate=_f(count / rows) if rows else 0.0,
                share_of_failures=_f(count / failures) if failures else 0.0,
            )
        )
    by_type = []
    for product_type in PRODUCT_TYPES:
        subset = frame[frame["type"] == product_type]
        sub_failures = int(subset[TARGET].sum())
        by_type.append(
            ProductTypeBreakdown(
                product_type=product_type,
                rows=len(subset),
                failures=sub_failures,
                failure_rate=_f(sub_failures / len(subset)) if len(subset) else 0.0,
            )
        )
    return FailureBreakdown(
        row_count=rows,
        machine_failure_count=failures,
        machine_failure_rate=_f(failures / rows) if rows else 0.0,
        failure_types=types,
        by_product_type=by_type,
        rows_with_multiple_failure_types=int((type_flags.sum(axis=1) > 1).sum()),
        failure_without_type=int(((frame[TARGET] == 1) & (any_type == 0)).sum()),
        type_without_failure=int(((frame[TARGET] == 0) & (any_type == 1)).sum()),
    )
