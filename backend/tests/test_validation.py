import numpy as np
import pandas as pd

from app.ml.data.schema import NUMERIC_FEATURES, REQUIRED_RAW_COLUMNS
from app.ml.data.validation import to_internal, validate_dataframe
from tests.ai4i_factory import make_ai4i_frame


def codes(report) -> set[str]:
    return {issue.code for issue in report.issues}


def test_clean_frame_is_valid() -> None:
    frame = make_ai4i_frame()
    report = validate_dataframe(frame)
    assert report.valid
    assert report.row_count == len(frame)
    assert report.missing_columns == [] and report.extra_columns == []
    assert sum(report.missing_values.values()) == 0
    assert report.duplicate_rows == 0
    assert report.label_consistency is not None
    assert report.label_consistency.failure_without_type == 0


def test_missing_and_extra_columns() -> None:
    frame = make_ai4i_frame().drop(columns=["Torque [Nm]"]).assign(Extra=1)
    report = validate_dataframe(frame)
    assert not report.valid
    assert report.missing_columns == ["Torque [Nm]"]
    assert report.extra_columns == ["Extra"]
    assert {"missing_columns", "extra_columns"} <= codes(report)


def test_missing_values_are_errors() -> None:
    frame = make_ai4i_frame()
    frame.loc[[0, 5], "Air temperature [K]"] = np.nan
    report = validate_dataframe(frame)
    assert not report.valid
    assert report.missing_values["Air temperature [K]"] == 2


def test_duplicates_are_warnings() -> None:
    frame = make_ai4i_frame(rows=50)
    frame = pd.concat([frame, frame.iloc[[0, 1]]], ignore_index=True)
    report = validate_dataframe(frame)
    assert report.valid
    assert report.duplicate_rows == 2
    assert report.duplicate_ids == 4
    assert {"duplicate_rows", "duplicate_ids"} <= codes(report)


def test_invalid_categories_flags_and_numbers() -> None:
    frame = make_ai4i_frame(rows=50).astype({"Torque [Nm]": object})
    frame.loc[0, "Type"] = "X"
    frame.loc[1, "TWF"] = 2
    frame.loc[2, "Torque [Nm]"] = "abc"
    report = validate_dataframe(frame)
    assert not report.valid
    assert report.invalid_values == {"Type": 1, "TWF": 1, "Torque [Nm]": 1}


def test_out_of_range_catches_unit_mistakes() -> None:
    frame = make_ai4i_frame(rows=50)
    frame.loc[0, "Air temperature [K]"] = 25.0  # Celsius, not Kelvin
    report = validate_dataframe(frame)
    assert not report.valid
    assert report.out_of_range == {"Air temperature [K]": 1}


def test_label_inconsistency_is_reported_not_fixed() -> None:
    frame = make_ai4i_frame(rows=50, failure_rate=0.0)
    frame.loc[0, "RNF"] = 1  # failure type without machine failure, as in real AI4I
    frame.loc[1, "Machine failure"] = 1  # failure without a type
    report = validate_dataframe(frame)
    assert report.valid
    assert report.label_consistency.type_without_failure == 1
    assert report.label_consistency.failure_without_type == 1
    assert "label_inconsistency" in codes(report)


def test_empty_frame() -> None:
    report = validate_dataframe(pd.DataFrame(columns=list(REQUIRED_RAW_COLUMNS)))
    assert not report.valid
    assert "empty" in codes(report)


def test_to_internal_renames_and_types() -> None:
    internal = to_internal(make_ai4i_frame(rows=20))
    assert "torque_nm" in internal.columns and "machine_failure" in internal.columns
    for column in NUMERIC_FEATURES:
        assert internal[column].dtype == float
    assert internal["machine_failure"].dtype.kind == "i"
