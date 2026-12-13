"""Prediction API: request schema, model loading, versioned inference and persistence."""

import os
import shutil
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

pytest.importorskip("mlflow")

from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_engine  # noqa: E402
from app.ml import inference  # noqa: E402
from app.ml.data.schema import RAW_TO_INTERNAL  # noqa: E402
from app.ml.training.train import TrainConfig, run_training  # noqa: E402
from tests.test_training import learnable_frame  # noqa: E402

READING = {
    "asset_id": "mill-07",
    "product_type": "L",
    "air_temperature_k": 300.0,
    "process_temperature_k": 310.0,
    "rotational_speed_rpm": 1500,
    "torque_nm": 40.0,
    "tool_wear_min": 100,
}


@pytest.fixture(scope="module")
def models_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Real training output (small synthetic data) so serving is tested against it."""
    root = tmp_path_factory.mktemp("serving")
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    learnable_frame(800).rename(columns={v: k for k, v in RAW_TO_INTERNAL.items()}).to_csv(
        raw / "ai4i2020.csv", index=False
    )
    (root / "mlruns").mkdir()
    cfg = TrainConfig(
        data_dir=root / "data",
        models_dir=root / "models",
        tracking_uri=f"sqlite:///{root / 'mlruns' / 'mlflow.db'}",
        artifact_root=root / "mlruns" / "artifacts",
    )
    run_training(cfg)
    # A second exported version that only has the machine-failure bundle.
    task_dir = cfg.models_dir / "machine_failure"
    shutil.copytree(task_dir / "v1", task_dir / "v2")
    return cfg.models_dir


@pytest.fixture
def api(models_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("MODELS_DIR", str(models_dir))
    if not os.getenv("TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    get_settings.cache_clear()
    get_engine.cache_clear()
    Base.metadata.create_all(get_engine())
    inference.clear_cache()
    from app.main import create_app

    with TestClient(create_app()) as client:
        yield client


def post(client: TestClient, body: dict, **params):
    return client.post("/api/v1/predictions", json=body, params=params)


# --- schema -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"product_type": "X"},
        {"air_temperature_k": 27.0},  # Celsius by mistake
        {"rotational_speed_rpm": -5},
        {"torque_nm": None},
        {"unexpected": 1},
    ],
)
def test_invalid_requests_are_rejected(api: TestClient, change: dict) -> None:
    assert post(api, {**READING, **change}).status_code == 422


def test_missing_field_is_rejected(api: TestClient) -> None:
    body = {k: v for k, v in READING.items() if k != "tool_wear_min"}
    assert post(api, body).status_code == 422


def test_invalid_version_format(api: TestClient) -> None:
    assert post(api, READING, model_version="latest").status_code == 422


# --- loading ------------------------------------------------------------------------


def test_lists_versions(api: TestClient) -> None:
    body = api.get("/api/v1/predictions/models").json()
    assert body == {"latest": "v1", "versions": ["v1", "v2"]}


def test_latest_version_and_bundle_loading(models_dir: Path) -> None:
    assert inference.latest_version(models_dir) == "v1"
    bundle = inference.load_bundle(models_dir, inference.MACHINE_FAILURE, "v1")
    assert bundle.metadata["task"] == "machine_failure"
    assert 0 < bundle.payload["threshold"] < 1
    with pytest.raises(inference.ModelNotAvailableError):
        inference.load_bundle(models_dir, inference.MACHINE_FAILURE, "v9")
    with pytest.raises(inference.ModelNotAvailableError):
        inference.load_bundle(models_dir, inference.MACHINE_FAILURE, "../v1")


def test_503_when_no_model_trained(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, api: TestClient
) -> None:
    monkeypatch.setenv("MODELS_DIR", str(tmp_path / "empty"))
    get_settings.cache_clear()
    response = post(api, READING)
    assert response.status_code == 503
    assert "app.ml.training.train" in response.json()["detail"]
    assert api.get("/api/v1/predictions/models").json() == {"latest": None, "versions": []}


def test_404_for_unknown_version(api: TestClient) -> None:
    assert post(api, READING, model_version="v42").status_code == 404


# --- inference ----------------------------------------------------------------------


def test_prediction_matches_the_model_directly(api: TestClient, models_dir: Path) -> None:
    response = post(api, READING)
    assert response.status_code == 201
    body = response.json()
    assert body["model"]["version"] == "v1"
    assert body["model"]["name"] == "maintai-machine-failure"
    assert len(body["model"]["dataset_version"]) == 64

    frame = pd.DataFrame([{**READING, "type": READING["product_type"]}])
    expected = inference.predict(models_dir, frame)
    mf = body["machine_failure"]
    assert mf["probability"] == pytest.approx(expected.failure_probability)
    assert mf["predicted"] == (mf["probability"] >= mf["threshold"])
    anomaly = body["anomaly"]
    assert anomaly["is_anomaly"] == (anomaly["score"] >= anomaly["threshold"])
    codes = [t["code"] for t in body["failure_types"]]
    assert codes and set(codes) <= {"TWF", "HDF", "PWF", "OSF", "RNF"}


def test_high_risk_reading_scores_higher(api: TestClient) -> None:
    """In the synthetic training data, failures happen at high torque."""
    low = post(api, {**READING, "torque_nm": 30.0}).json()["machine_failure"]["probability"]
    high = post(api, {**READING, "torque_nm": 70.0}).json()["machine_failure"]["probability"]
    assert high > low


def test_explicit_version(api: TestClient) -> None:
    body = post(api, READING, model_version="v2").json()
    assert body["model"]["version"] == "v2"
    # v2 was exported without the secondary models.
    assert body["failure_types"] is None and body["anomaly"] is None


def test_prediction_is_stored_and_retrievable(api: TestClient) -> None:
    created = post(api, READING).json()
    fetched = api.get(f"/api/v1/predictions/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == created
    assert fetched.json()["inputs"]["torque_nm"] == 40.0


def test_unknown_prediction_id(api: TestClient) -> None:
    assert api.get("/api/v1/predictions/does-not-exist").status_code == 404
