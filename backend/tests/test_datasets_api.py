from pathlib import Path

from fastapi.testclient import TestClient

from app.ml.data.dataset import sha256_bytes, sha256_file
from tests.ai4i_factory import make_ai4i_frame, to_csv_bytes


def upload(client: TestClient, data: bytes, name: str = "data.csv"):
    return client.post("/api/v1/datasets/upload", files={"file": (name, data, "text/csv")})


def test_list_empty_when_nothing_downloaded(client: TestClient, data_dir: Path) -> None:
    response = client.get("/api/v1/datasets")
    assert response.status_code == 200
    assert response.json() == {"datasets": []}


def test_list_includes_ai4i_with_version_hash(client: TestClient, ai4i_csv: Path) -> None:
    datasets = client.get("/api/v1/datasets").json()["datasets"]
    assert datasets == [
        {
            "dataset_id": "ai4i2020",
            "source": "ai4i2020",
            "version": sha256_file(ai4i_csv),
            "size_bytes": ai4i_csv.stat().st_size,
        }
    ]


def test_upload_valid_csv_is_stored(client: TestClient, data_dir: Path) -> None:
    data = to_csv_bytes(make_ai4i_frame(rows=120))
    response = upload(client, data)
    assert response.status_code == 201
    body = response.json()
    assert body["report"]["valid"] is True
    assert body["report"]["row_count"] == 120
    dataset_id = body["dataset"]["dataset_id"]
    assert dataset_id == sha256_bytes(data)[:16]
    assert body["dataset"]["version"] == sha256_bytes(data)
    assert (data_dir / "raw" / "uploads" / f"{dataset_id}.csv").read_bytes() == data
    # The uploaded dataset is usable for EDA right away.
    summary = client.get("/api/v1/eda/summary", params={"dataset_id": dataset_id})
    assert summary.status_code == 200
    assert summary.json()["row_count"] == 120


def test_upload_invalid_csv_is_rejected_with_report(client: TestClient, data_dir: Path) -> None:
    frame = make_ai4i_frame(rows=30).drop(columns=["TWF"])
    response = upload(client, to_csv_bytes(frame))
    assert response.status_code == 422
    body = response.json()
    assert body["report"]["valid"] is False
    assert body["report"]["missing_columns"] == ["TWF"]
    assert not (data_dir / "raw" / "uploads").exists()


def test_upload_unparseable_file(client: TestClient) -> None:
    response = upload(client, b"")
    assert response.status_code == 422


def test_upload_too_large(client: TestClient, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    response = upload(client, b"x" * (1024 * 1024 + 10))
    assert response.status_code == 413


def test_upload_accepts_bom_and_crlf(client: TestClient) -> None:
    """The published AI4I file is UTF-8 with a BOM and CRLF line endings."""
    text = make_ai4i_frame(rows=40).to_csv(index=False, lineterminator="\r\n")
    response = upload(client, b"\xef\xbb\xbf" + text.encode())
    assert response.status_code == 201
    assert response.json()["report"]["missing_columns"] == []
