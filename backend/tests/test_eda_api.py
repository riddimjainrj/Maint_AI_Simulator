from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.ml.data.schema import NUMERIC_FEATURES


def test_eda_404_when_dataset_missing(client: TestClient, data_dir: Path) -> None:
    response = client.get("/api/v1/eda/summary")
    assert response.status_code == 404
    assert "download_ai4i.py" in response.json()["detail"]


@pytest.mark.parametrize("dataset_id", ["../etc/passwd", "nope", "ABCDEF0123456789"])
def test_eda_rejects_unknown_ids(client: TestClient, ai4i_csv: Path, dataset_id: str) -> None:
    response = client.get("/api/v1/eda/summary", params={"dataset_id": dataset_id})
    assert response.status_code == 404


def test_summary_matches_pandas(client: TestClient, ai4i_csv: Path) -> None:
    raw = pd.read_csv(ai4i_csv)
    body = client.get("/api/v1/eda/summary").json()
    assert body["row_count"] == len(raw)
    assert body["machine_failure_count"] == int(raw["Machine failure"].sum())
    assert body["has_timestamps"] is False
    assert sum(body["product_type_counts"].values()) == len(raw)
    torque = next(f for f in body["features"] if f["feature"] == "torque_nm")
    assert torque["mean"] == pytest.approx(raw["Torque [Nm]"].mean(), abs=1e-6)
    assert torque["median"] == pytest.approx(raw["Torque [Nm]"].median(), abs=1e-6)


def test_correlations_are_symmetric(client: TestClient, ai4i_csv: Path) -> None:
    for method in ("pearson", "spearman"):
        body = client.get("/api/v1/eda/correlations", params={"method": method}).json()
        matrix = body["matrix"]
        n = len(body["columns"])
        assert len(matrix) == n
        for i in range(n):
            assert matrix[i][i] == pytest.approx(1.0)
            for j in range(n):
                assert matrix[i][j] == pytest.approx(matrix[j][i])
    assert client.get("/api/v1/eda/correlations", params={"method": "x"}).status_code == 422


def test_distributions_cover_every_row(client: TestClient, ai4i_csv: Path) -> None:
    rows = len(pd.read_csv(ai4i_csv))
    body = client.get("/api/v1/eda/distributions", params={"bins": 12}).json()
    assert [f["feature"] for f in body["features"]] == list(NUMERIC_FEATURES)
    for feature in body["features"]:
        assert len(feature["bin_edges"]) == 13
        assert sum(feature["counts_no_failure"]) + sum(feature["counts_failure"]) == rows
        box = feature["box_no_failure"]
        assert box["whisker_low"] <= box["q1"] <= box["median"] <= box["q3"] <= box["whisker_high"]
    assert client.get("/api/v1/eda/distributions", params={"bins": 1}).status_code == 422


def test_failure_breakdown(client: TestClient, ai4i_csv: Path) -> None:
    raw = pd.read_csv(ai4i_csv)
    body = client.get("/api/v1/eda/failures").json()
    assert body["machine_failure_count"] == int(raw["Machine failure"].sum())
    counts = {t["code"]: t["count"] for t in body["failure_types"]}
    assert counts == {c: int(raw[c].sum()) for c in ("TWF", "HDF", "PWF", "OSF", "RNF")}
    assert sum(p["rows"] for p in body["by_product_type"]) == len(raw)
    assert body["failure_without_type"] == 0
