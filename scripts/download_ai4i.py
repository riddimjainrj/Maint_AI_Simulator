#!/usr/bin/env python3
"""Download the AI4I 2020 Predictive Maintenance dataset (UCI id 601) into data/raw/.

Usage (from the repository root):

    python scripts/download_ai4i.py                    # download from UCI
    python scripts/download_ai4i.py --from-file X.zip  # use a zip/CSV you already have

Writes ``data/raw/ai4i2020.csv`` and ``data/raw/ai4i2020.manifest.json`` recording the
source, the download time and the SHA-256 of the CSV. That hash is the *dataset version*
that training runs log. Both files are git-ignored: never commit data.

The script verifies the CSV against the hash documented in docs/datasets.md and stops
if it differs, so everyone on the team trains on byte-identical data. Pass
``--expected-sha256 ""`` to skip the check (for example for a deliberately different copy).

Standard library only, so it runs before the backend's dependencies are installed.
"""

import argparse
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

UCI_URL = (
    "https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip"
)
CSV_NAME = "ai4i2020.csv"
# SHA-256 of ai4i2020.csv as published by UCI (see docs/datasets.md).
EXPECTED_SHA256 = "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"
REPO_ROOT = Path(__file__).resolve().parents[1]


def extract_csv(payload: bytes) -> bytes:
    """Return the CSV bytes from a zip archive, or the payload itself if it is a CSV."""
    if not zipfile.is_zipfile(io.BytesIO(payload)):
        return payload
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise SystemExit(f"Expected exactly one CSV in the archive, found {names}")
        return archive.read(names[0])


def fetch(url: str, timeout: float = 60.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "maintai-dataset-fetch"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=UCI_URL)
    parser.add_argument("--from-file", type=Path, help="Local zip or CSV instead of downloading.")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data" / "raw")
    parser.add_argument("--expected-sha256", default=EXPECTED_SHA256)
    parser.add_argument("--force", action="store_true", help="Overwrite an existing CSV.")
    args = parser.parse_args(argv)

    out_csv = args.out_dir / CSV_NAME
    if out_csv.exists() and not args.force:
        print(f"{out_csv} already exists (use --force to replace it).")
        return 0

    if args.from_file:
        source = str(args.from_file)
        payload = args.from_file.read_bytes()
    else:
        source = args.url
        print(f"Downloading {args.url} ...")
        payload = fetch(args.url)

    csv_bytes = extract_csv(payload)
    digest = hashlib.sha256(csv_bytes).hexdigest()
    expected = args.expected_sha256
    if expected and digest != expected:
        print(
            f"SHA-256 mismatch: got {digest}, expected {expected}. The file differs from the "
            "documented version; not writing it.",
            file=sys.stderr,
        )
        return 1

    header = csv_bytes.split(b"\n", 1)[0].decode("utf-8-sig", "replace").strip()
    rows = csv_bytes.count(b"\n") - (0 if csv_bytes.endswith(b"\n") else -1) - 1
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_csv.write_bytes(csv_bytes)
    manifest = {
        "dataset": "AI4I 2020 Predictive Maintenance Dataset",
        "uci_id": 601,
        "source": source,
        "license": "CC BY 4.0",
        "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "file": CSV_NAME,
        "sha256": digest,
        "bytes": len(csv_bytes),
        "rows": rows,
        "header": header,
    }
    manifest_path = args.out_dir / "ai4i2020.manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {out_csv} ({rows} rows, sha256 {digest})")
    print(f"Wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
