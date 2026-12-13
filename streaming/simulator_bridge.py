"""Forward the standalone simulator's SSE events into the MaintAI telemetry API.

The bridge normalizes simulator events to the backend's strict telemetry schema and
keeps a durable local queue so readings survive a temporary backend outage.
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
from urllib.request import Request, urlopen

SIMULATOR_HOSTPORT = os.getenv("SIMULATOR_HOSTPORT", "")
MAINTAI_API_HOSTPORT = os.getenv("MAINTAI_API_HOSTPORT", "")
SIMULATOR_STREAM_URL = os.getenv(
    "SIMULATOR_STREAM_URL",
    (
        f"http://{SIMULATOR_HOSTPORT}/api/v1/stream"
        if SIMULATOR_HOSTPORT
        else "http://simulator:8000/api/v1/stream"
    ),
)
MAINTAI_API_URL = os.getenv(
    "MAINTAI_API_URL",
    (
        f"http://{MAINTAI_API_HOSTPORT}/api/v1/telemetry/readings"
        if MAINTAI_API_HOSTPORT
        else "http://backend:8000/api/v1/telemetry/readings"
    ),
)
SPOOL_PATH = Path(os.getenv("SIMULATOR_BRIDGE_SPOOL", "/var/lib/maintai/simulator-pending.jsonl"))


def log(message: str) -> None:
    print(f"[simulator-bridge] {message}", file=sys.stderr, flush=True)


def normalize(payload: dict[str, object]) -> dict[str, object]:
    """Keep only fields accepted by MaintAI's strict telemetry schema."""
    parameters = payload.get("parameters")
    if not isinstance(parameters, dict) or not parameters:
        raise ValueError("reading event is missing its parameters object")
    units = payload.get("units")
    source = payload.get("source")
    return {
        "asset_id": str(payload.get("asset_id") or ""),
        "asset_name": str(payload.get("asset_name") or ""),
        "site": str(payload.get("site") or ""),
        "location": str(payload.get("location") or "Unspecified measurement point"),
        "timestamp": str(payload.get("timestamp") or datetime.now(UTC).isoformat()),
        "source": source if source in ("simulation", "field") else "simulation",
        "parameters": parameters,
        "units": units if isinstance(units, dict) else {},
    }


def read_events() -> Iterator[dict[str, object]]:
    request = Request(SIMULATOR_STREAM_URL, headers={"Accept": "text/event-stream"})
    with urlopen(request, timeout=75) as response:
        event_name = "message"
        data: list[str] = []
        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
            if not line:
                if event_name == "telemetry" and data:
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
        ) as temp:
            for item in self.pending:
                temp.write(json.dumps(item, separators=(",", ":")) + "\n")
            temp_path = Path(temp.name)
        temp_path.replace(self.path)

    def add(self, item: dict[str, object]) -> None:
        self.pending.append(item)
        self.persist()

    def reject(self, item: dict[str, object], reason: str) -> None:
        rejected_path = self.path.with_name(f"{self.path.stem}-rejected.jsonl")
        with rejected_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"reason": reason, "reading": item}) + "\n")
        self.pending.pop(0)
        self.persist()
        log(f"MaintAI rejected a reading; saved it to {rejected_path}")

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
            reading = result.get("reading", {}) if isinstance(result, dict) else {}
            log(f"stored reading {reading.get('id', 'unknown')}")
        return True


def main() -> None:
    queue = DurableQueue(SPOOL_PATH)
    if queue.pending:
        log(f"loaded {len(queue.pending)} queued reading(s)")
    delay = 1.0
    while True:
        try:
            queue.flush()
            log(f"connecting to simulator at {SIMULATOR_STREAM_URL}")
            for event in read_events():
                try:
                    queue.add(normalize(event))
                    queue.flush()
                except (ValueError, TypeError) as error:
                    log(f"discarded invalid simulator event: {error}")
            delay = 1.0
        except KeyboardInterrupt:
            log("stopped")
            return
        except (OSError, json.JSONDecodeError) as error:
            log(f"simulator stream disconnected: {error}; retrying in {delay:.0f}s")
            time.sleep(delay)
            delay = min(delay * 2, 30.0)


if __name__ == "__main__":
    main()
