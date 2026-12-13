"""The dataset download script, exercised offline with --from-file."""

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

from tests.ai4i_factory import make_ai4i_frame, to_csv_bytes

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "download_ai4i.py"


def load_script():
    spec = importlib.util.spec_from_file_location("download_ai4i", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_extracts_zip_and_writes_manifest(tmp_path: Path) -> None:
    script = load_script()
    csv_bytes = to_csv_bytes(make_ai4i_frame(rows=25))
    archive = tmp_path / "ai4i.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("ai4i2020.csv", csv_bytes)
    digest = hashlib.sha256(csv_bytes).hexdigest()
    out = tmp_path / "raw"

    code = script.main(
        ["--from-file", str(archive), "--out-dir", str(out), "--expected-sha256", digest]
    )

    assert code == 0
    assert (out / "ai4i2020.csv").read_bytes() == csv_bytes
    manifest = json.loads((out / "ai4i2020.manifest.json").read_text())
    assert manifest["sha256"] == digest
    assert manifest["rows"] == 25
    assert manifest["uci_id"] == 601


def test_hash_mismatch_writes_nothing(tmp_path: Path) -> None:
    script = load_script()
    source = tmp_path / "ai4i2020.csv"
    source.write_bytes(to_csv_bytes(make_ai4i_frame(rows=5)))
    out = tmp_path / "raw"
    code = script.main(
        ["--from-file", str(source), "--out-dir", str(out), "--expected-sha256", "0" * 64]
    )
    assert code == 1
    assert not (out / "ai4i2020.csv").exists()
