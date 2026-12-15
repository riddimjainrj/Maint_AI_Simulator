"""Small, transparent trend projection and robust outlier helpers for telemetry."""

from __future__ import annotations

from collections.abc import Sequence


def linear_forecast(values: Sequence[float], steps: int = 6, min_points: int = 8) -> list[float]:
    """Project a short trend from the latest 24 samples using ordinary least squares."""
    if len(values) < min_points or steps < 1:
        return []
    sample = [float(value) for value in values[-24:]]
    count = len(sample)
    mean_x = (count - 1) / 2
    mean_y = sum(sample) / count
    denominator = sum((index - mean_x) ** 2 for index in range(count))
    slope = (
        sum((index - mean_x) * (value - mean_y) for index, value in enumerate(sample)) / denominator
        if denominator
        else 0.0
    )
    return [mean_y + slope * (count + step - mean_x) for step in range(steps)]


def latest_outliers(
    rows: Sequence[dict[str, float]], feature_names: Sequence[str], min_history: int = 6
) -> list[dict[str, float | str]]:
    """Flag latest values that are far from the preceding rolling median (MAD rule)."""
    if len(rows) < min_history + 1:
        return []
    result: list[dict[str, float | str]] = []
    for feature in feature_names:
        history = sorted(float(row[feature]) for row in rows[-13:-1] if feature in row)
        if len(history) < min_history or feature not in rows[-1]:
            continue
        middle = len(history) // 2
        median = history[middle] if len(history) % 2 else (history[middle - 1] + history[middle]) / 2
        deviations = sorted(abs(value - median) for value in history)
        mad_middle = len(deviations) // 2
        mad = deviations[mad_middle] if len(deviations) % 2 else (deviations[mad_middle - 1] + deviations[mad_middle]) / 2
        robust_scale = max(mad * 1.4826, abs(median) * 0.03, 0.1)
        current = float(rows[-1][feature])
        if abs(current - median) > 3.5 * robust_scale:
            result.append({"parameter": feature, "value": current, "baseline_median": median})
    return result
