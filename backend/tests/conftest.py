"""Shared fixtures.

Tests run against SQLite by default so they need no external services. Set
``TEST_DATABASE_URL`` to run them against PostgreSQL instead (CI does this).
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.database.session import get_engine, get_session_factory


def _clear_caches() -> None:
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()


@pytest.fixture(autouse=True)
def test_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("LOG_JSON", "true")
    monkeypatch.setenv("DATABASE_URL", os.getenv("TEST_DATABASE_URL", "sqlite+pysqlite://"))
    # Never touch the repository's data/ folder from tests.
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    _clear_caches()
    yield
    _clear_caches()


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """The DATA_DIR used by the app in tests (created empty)."""
    path = tmp_path / "data"
    path.mkdir(exist_ok=True)
    return path


@pytest.fixture
def ai4i_csv(data_dir: Path) -> Path:
    """A synthetic AI4I-format file at the location of the real dataset."""
    from tests.ai4i_factory import make_ai4i_frame

    path = data_dir / "raw" / "ai4i2020.csv"
    path.parent.mkdir(parents=True)
    make_ai4i_frame().to_csv(path, index=False)
    return path
