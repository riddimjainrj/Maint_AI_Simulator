"""Forward AssetCare's server-sent events into the MaintAI telemetry API.

This bridge uses only the Python standard library. It keeps an on-disk queue so
readings are retained while MaintAI is briefly offline, then retries on reconnect.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

ASSETCARE_STREAM_URL = os.getenv("ASSETCARE_STREAM_URL", "http://localhost:4317/api/stream")
MAINTAI_API_URL = os.getenv(
    "MAINTAI_API_URL", "http://localhost:8000/api/v1/telemetry/readings"
)
ASSET_ID = os.getenv("ASSET_ID", "C1-PROCESS-CT-FAN-3-GEARBOX")
ASSET_NAME = os.getenv("ASSET_NAME", "C1-PROCESS CT FAN-3 · Gearbox")
SITE = os.getenv("ASSET_SITE", "JSW VJNR COREX-1&2")
SPOOL_PATH = Path(
    os.getenv("MAINTAI_BRIDGE_SPOOL", str(Path.home() / ".maintai" / "assetcare-pending.jsonl"))
)
UNITS = {"axial": "mm/s", "vertical": "mm/s", "horizontal": "mm/s", "temperature": "°C"}


def log(message: str) -> None:
    print(f"[assetcare-bridge] {message}", file=sys.stderr, flush=True)


def normalize(payload: dict[str, object]) -> dict[str, object]:
    """Map the AssetCare camelCase event to MaintAI's validated API schema."""
    parameters = payload.get("parameters")
    if not isinstance(parameters, dict) or not parameters:
        raise ValueError("reading event is missing its parameters object")
    return {
        "asset_id": str(payload.get("assetId") or ASSET_ID),
        "asset_name": str(payload.get("assetName") or ASSET_NAME),
        "site": str(payload.get("site") or SITE),
        "location": str(payload.get("location") or "Unspecified measurement point"),
        "timestamp": str(payload.get("timestamp") or datetime.now(UTC).isoformat()),
        "source": "simulation" if payload.get("source") == "simulation" else "field",
        "parameters": parameters,
        "units": payload.get("units") if isinstance(payload.get("units"), dict) else UNITS,
    }


def read_events() -> Iterator[dict[str, object]]:
    asset_query = quote(ASSET_ID, safe="")
    separator = "&" if "?" in ASSETCARE_STREAM_URL else "?"
    request = Request(
        f"{ASSETCARE_STREAM_URL}{separator}assetId={asset_query}",
        headers={"Accept": "text/event-stream"},
    )
    with urlopen(request, timeout=75) as response:
        event_name = "message"
        data: list[str] = []
        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
            if not line:
                if event_name == "reading" and data:
                    event = json.loads("\n".join(data))
                    if isinstance(event, dict):
                        yield event
                event_name = "message"
                data = []
            elif line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())


class DurableQueue:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.pending: list[dict[str, object]] = []
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    record = json.loads(line)
                    if isinstance(record, dict):
                        self.pending.append(record)
                except json.JSONDecodeError:
                    log("ignored one malformed line in the local queue")

    def persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=self.path.parent, delete=False
        ) as temp_file:
            for item in self.pending:
                temp_file.write(json.dumps(item, separators=(",", ":")) + "\n")
            temp_path = Path(temp_file.name)
        temp_path.replace(self.path)

    def add(self, item: dict[str, object]) -> None:
        self.pending.append(item)
        self.persist()

    def reject(self, item: dict[str, object], reason: str) -> None:
        dead_letter_path = self.path.with_name(f"{self.path.stem}-rejected.jsonl")
        with dead_letter_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"reason": reason, "reading": item}) + "\n")
        self.pending.pop(0)
        self.persist()
        log(f"MaintAI rejected a reading; saved it to {dead_letter_path}")

    def flush(self) -> bool:
        while self.pending:
            item = self.pending[0]
            request = Request(
                MAINTAI_API_URL,
                data=json.dumps(item).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=10) as response:
                    result = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")
                if 400 <= error.code < 500:
                    self.reject(item, f"HTTP {error.code}: {body[:500]}")
                    continue
                log(f"MaintAI returned HTTP {error.code}; queued {len(self.pending)} reading(s)")
                return False
            except (OSError, json.JSONDecodeError) as error:
                log(f"MaintAI is unavailable; queued {len(self.pending)} reading(s): {error}")
                return False
            self.pending.pop(0)
            self.persist()
            hits = result.get("threshold_hits", []) if isinstance(result, dict) else []
            reading_id = result.get("id", "") if isinstance(result, dict) else "unknown"
            log(f"stored reading {reading_id}; abnormal={bool(hits)}")
        return True


def main() -> None:
    queue = DurableQueue(SPOOL_PATH)
    if queue.pending:
        log(f"loaded {len(queue.pending)} queued reading(s)")
    delay = 1.0
    while True:
        try:
            queue.flush()
            log(f"connecting to AssetCare at {ASSETCARE_STREAM_URL}")
            for event in read_events():
                try:
                    queue.add(normalize(event))
                    queue.flush()
                except (ValueError, TypeError) as error:
                    log(f"discarded invalid AssetCare event: {error}")
            delay = 1.0
        except KeyboardInterrupt:
            log("stopped")
            return
        except (OSError, json.JSONDecodeError) as error:
            log(f"AssetCare stream disconnected: {error}; retrying in {delay:.0f}s")
            time.sleep(delay)
            delay = min(delay * 2, 30.0)


if __name__ == "__main__":
    main()
