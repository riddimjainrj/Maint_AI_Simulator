"""Schema and quality validation for AI4I-format CSV data.

``validate_dataframe`` never raises on bad data: it returns a :class:`QualityReport`
listing every problem it found, so callers (the upload endpoint, the training
pipeline) decide what to do. ``to_internal`` converts a frame that passed validation
into the typed, snake_case frame the rest of the ML code uses.
"""

from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

from app.ml.data.schema import (
    BINARY_COLUMNS,
    FAILURE_TYPES,
    NUMERIC_FEATURES,
    PLAUSIBLE_RANGES,
    PRODUCT_TYPES,
    RAW_TO_INTERNAL,
    REQUIRED_RAW_COLUMNS,
    TARGET,
)

_INTERNAL_TO_RAW = {internal: raw for raw, internal in RAW_TO_INTERNAL.items()}


class ValidationIssue(BaseModel):
    severity: Literal["error", "warning"]
    code: str
    message: str
    column: str | None = None
    count: int | None = None


class LabelConsistency(BaseModel):
    """AI4I is known to contain rows whose labels disagree; we report, never 'fix', them."""

    failure_without_type: int = Field(
        description="Rows with machine_failure=1 but no failure-type flag set."
    )
    type_without_failure: int = Field(
        description="Rows with at least one failure-type flag but machine_failure=0."
    )


class QualityReport(BaseModel):
    valid: bool = Field(description="False when any issue has severity 'error'.")
    row_count: int
    column_count: int
    missing_columns: list[str]
    extra_columns: list[str]
    missing_values: dict[str, int] = Field(description="Missing cells per required column.")
    duplicate_rows: int
    duplicate_ids: int = Field(description="Rows whose UDI appears more than once.")
    invalid_values: dict[str, int] = Field(
        description="Unparseable numbers, unknown product types or non-0/1 flags per column."
    )
    out_of_range: dict[str, int] = Field(description="Values outside plausible physical bounds.")
    label_consistency: LabelConsistency | None = None
    issues: list[ValidationIssue]


def _non_null_invalid(original: pd.Series, coerced: pd.Series) -> pd.Series:
    """Cells that had a value but could not be converted."""
    return original.notna() & coerced.isna()


def validate_dataframe(raw: pd.DataFrame) -> QualityReport:
    """Validate a frame read from an AI4I-format CSV (raw headers)."""
    issues: list[ValidationIssue] = []
    columns = [str(c) for c in raw.columns]
    missing_columns = [c for c in REQUIRED_RAW_COLUMNS if c not in columns]
    extra_columns = [c for c in columns if c not in REQUIRED_RAW_COLUMNS]

    if missing_columns:
        issues.append(
            ValidationIssue(
                severity="error",
                code="missing_columns",
                message="Required columns are missing: " + ", ".join(missing_columns),
                count=len(missing_columns),
            )
        )
    if extra_columns:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="extra_columns",
                message="Unexpected columns will be ignored: " + ", ".join(extra_columns),
                count=len(extra_columns),
            )
        )
    if raw.empty:
        issues.append(
            ValidationIssue(severity="error", code="empty", message="The file has no rows.")
        )

    present = [c for c in REQUIRED_RAW_COLUMNS if c in columns]
    missing_values = {c: int(raw[c].isna().sum()) for c in present}
    for column, count in missing_values.items():
        if count:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="missing_values",
                    column=column,
                    count=count,
                    message=f"{count} missing value(s) in '{column}'.",
                )
            )

    duplicate_rows = int(raw.duplicated().sum()) if not raw.empty else 0
    if duplicate_rows:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="duplicate_rows",
                count=duplicate_rows,
                message=f"{duplicate_rows} fully duplicated row(s).",
            )
        )
    duplicate_ids = 0
    if "UDI" in columns:
        duplicate_ids = int(raw["UDI"].dropna().duplicated(keep=False).sum())
        if duplicate_ids:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="duplicate_ids",
                    column="UDI",
                    count=duplicate_ids,
                    message=f"{duplicate_ids} row(s) share a UDI with another row.",
                )
            )

    invalid_values: dict[str, int] = {}
    out_of_range: dict[str, int] = {}
    coerced: dict[str, pd.Series] = {}

    for internal in (*NUMERIC_FEATURES, *BINARY_COLUMNS):
        column = _INTERNAL_TO_RAW[internal]
        if column not in columns:
            continue
        values = pd.to_numeric(raw[column], errors="coerce")
        bad = _non_null_invalid(raw[column], values)
        if internal in BINARY_COLUMNS:
            bad |= values.notna() & ~values.isin([0, 1])
        elif internal in PLAUSIBLE_RANGES:
            low, high = PLAUSIBLE_RANGES[internal]
            outside = int((values.notna() & ~values.between(low, high)).sum())
            if outside:
                out_of_range[column] = outside
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="out_of_range",
                        column=column,
                        count=outside,
                        message=f"{outside} value(s) in '{column}' outside [{low:g}, {high:g}].",
                    )
                )
        if int(bad.sum()):
            invalid_values[column] = int(bad.sum())
            expected = "0 or 1" if internal in BINARY_COLUMNS else "a number"
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="invalid_values",
                    column=column,
                    count=int(bad.sum()),
                    message=f"{int(bad.sum())} value(s) in '{column}' are not {expected}.",
                )
            )
        coerced[internal] = values.where(~bad)

    if "Type" in columns:
        bad_type = raw["Type"].notna() & ~raw["Type"].astype(str).str.strip().isin(PRODUCT_TYPES)
        if int(bad_type.sum()):
            invalid_values["Type"] = int(bad_type.sum())
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="invalid_values",
                    column="Type",
                    count=int(bad_type.sum()),
                    message=(
                        f"{int(bad_type.sum())} value(s) in 'Type' are not one of "
                        + "/".join(PRODUCT_TYPES)
                        + "."
                    ),
                )
            )

    label_consistency = None
    if all(c in coerced for c in BINARY_COLUMNS):
        target = coerced[TARGET]
        any_type = pd.concat([coerced[c] for c in FAILURE_TYPES], axis=1).max(axis=1)
        label_consistency = LabelConsistency(
            failure_without_type=int(((target == 1) & (any_type == 0)).sum()),
            type_without_failure=int(((target == 0) & (any_type == 1)).sum()),
        )
        inconsistent = (
            label_consistency.failure_without_type + label_consistency.type_without_failure
        )
        if inconsistent:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="label_inconsistency",
                    count=inconsistent,
                    message=(
                        f"{label_consistency.failure_without_type} failure row(s) have no "
                        f"failure type and {label_consistency.type_without_failure} row(s) "
                        "have a failure type without 'Machine failure'. Known property of "
                        "AI4I 2020; kept as-is."
                    ),
                )
            )

    return QualityReport(
        valid=not any(issue.severity == "error" for issue in issues),
        row_count=len(raw),
        column_count=len(columns),
        missing_columns=missing_columns,
        extra_columns=extra_columns,
        missing_values=missing_values,
        duplicate_rows=duplicate_rows,
        duplicate_ids=duplicate_ids,
        invalid_values=invalid_values,
        out_of_range=out_of_range,
        label_consistency=label_consistency,
        issues=issues,
    )


def to_internal(raw: pd.DataFrame) -> pd.DataFrame:
    """Rename to internal column names and cast types. Call only on validated data."""
    frame = raw.loc[:, list(REQUIRED_RAW_COLUMNS)].rename(columns=RAW_TO_INTERNAL)
    frame["type"] = frame["type"].astype(str).str.strip()
    frame["product_id"] = frame["product_id"].astype(str)
    for column in NUMERIC_FEATURES:
        frame[column] = pd.to_numeric(frame[column]).astype(float)
    for column in (*BINARY_COLUMNS, "udi"):
        frame[column] = pd.to_numeric(frame[column]).astype(int)
    return frame.reset_index(drop=True)
