"""Standalone two-machine streaming simulator and REST/SSE API."""

from __future__ import annotations

import asyncio
import json
import math
import os
import random
import sys
from collections import deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

SAMPLE_INTERVAL_SECONDS = 2
HISTORY_SIZE = 10_000
QUEUE_SIZE = 256

SENSORS = {
    "axial": {"label": "Axial vibration", "unit": "mm/s", "normal": 2.44, "min": 0.0, "max": 15.0, "step": 0.05, "threshold": 7.0, "drift": 0.18, "noise": 0.08},
    "vertical": {"label": "Vertical vibration", "unit": "mm/s", "normal": 2.96, "min": 0.0, "max": 15.0, "step": 0.05, "threshold": 7.0, "drift": 0.16, "noise": 0.08},
    "horizontal": {"label": "Horizontal vibration", "unit": "mm/s", "normal": 3.47, "min": 0.0, "max": 15.0, "step": 0.05, "threshold": 7.0, "drift": 0.20, "noise": 0.08},
    "temperature": {"label": "Bearing temperature", "unit": "°C", "normal": 51.53, "min": 20.0, "max": 120.0, "step": 0.1, "threshold": 80.0, "drift": 0.7, "noise": 0.25},
}

EQUIPMENT = [
    {
        "asset_id": "C1-PROCESS-CT-FAN-3-GEARBOX",
        "asset_name": "C1 Process CT Fan-3 · Gearbox",
        "equipment_type": "Fan gearbox",
        "tag": "GBX-001",
        "site": "JSW VJNR COREX-1&2",
        "locations": ["C1-PROCESS CT FAN-3 GB IP DE", "C1-PROCESS CT FAN-3 GB OP DE"],
        "offset": {"axial": 0.0, "vertical": 0.0, "horizontal": 0.0, "temperature": 0.0},
    },
    {
        "asset_id": "P201-COOLING-WATER-PUMP",
        "asset_name": "Cooling Water Pump P-201",
        "equipment_type": "Centrifugal pump",
        "tag": "PMP-002",
        "site": "JSW VJNR COREX-1&2",
        "locations": ["P-201 Motor Drive-end DE", "P-201 Pump Non-drive-end NDE"],
        "offset": {"axial": 0.38, "vertical": -0.22, "horizontal": 0.2, "temperature": 1.6},
    },
]


class MachineRuntime:
    def __init__(self, config: dict[str, object]):
        self.config = config
        offset = config["offset"]
        self.default_values = {key: float(sensor["normal"]) + float(offset.get(key, 0.0)) for key, sensor in SENSORS.items()}
        self.values = dict(self.default_values)
        self.location = config["locations"][0]
        self.ramp_parameter: str | None = None
        self.running = False
        self.sent_count = 0


class MachineUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    running: bool | None = None
    ramp_parameter: str | None = None
    location: str | None = None
    parameters: dict[str, float] | None = Field(default=None, max_length=len(SENSORS))

    @field_validator("parameters")
    @classmethod
    def validate_parameters(cls, values: dict[str, float] | None) -> dict[str, float] | None:
        if values is None:
            return values
        for key, value in values.items():
            if key not in SENSORS:
                raise ValueError(f"Unknown sensor {key!r}")
            if not math.isfinite(value) or not SENSORS[key]["min"] <= value <= SENSORS[key]["max"]:
                raise ValueError(f"{key} must be within its configured sensor range")
        return values


machines = {item["asset_id"]: MachineRuntime(item) for item in EQUIPMENT}
history: deque[dict[str, object]] = deque(maxlen=HISTORY_SIZE)
subscribers: set[asyncio.Queue[dict[str, object]]] = set()
state_lock = asyncio.Lock()
next_sequence = 0
simulation_task: asyncio.Task[None] | None = None
forwarding_task: asyncio.Task[None] | None = None
forward_queue: asyncio.Queue[dict[str, object]] = asyncio.Queue(maxsize=10_000)
maintai_api_url = os.getenv("MAINTAI_API_URL", "").strip().rstrip("/")
maintai_api_hostport = os.getenv("MAINTAI_API_HOSTPORT", "").strip()
if not maintai_api_url and maintai_api_hostport:
    maintai_api_url = f"http://{maintai_api_hostport}"


def _post_to_maintai(reading: dict[str, object]) -> None:
    """Forward a simulator reading to MaintAI when deployed with Render."""
    payload = {
        key: reading[key]
        for key in ("asset_id", "asset_name", "site", "location", "timestamp", "source", "parameters", "units")
    }
    request = Request(
        f"{maintai_api_url}/api/v1/telemetry/readings",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        response.read()


async def _forward_readings() -> None:
    """Retry temporary API failures without blocking live simulator events."""
    while True:
        reading = await forward_queue.get()
        try:
            await asyncio.to_thread(_post_to_maintai, reading)
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:300]
            print(f"[simulator-forwarder] MaintAI returned HTTP {error.code}: {detail}", file=sys.stderr, flush=True)
            if error.code >= 500:
                await asyncio.sleep(2)
                await forward_queue.put(reading)
        except OSError as error:
            print(f"[simulator-forwarder] MaintAI unavailable; retrying: {error}", file=sys.stderr, flush=True)
            await asyncio.sleep(2)
            await forward_queue.put(reading)
        finally:
            forward_queue.task_done()


def _machine_payload(machine: MachineRuntime) -> dict[str, object]:
    return {
        **{key: value for key, value in machine.config.items() if key != "offset"},
        "parameters": dict(machine.values),
        "default_parameters": dict(machine.default_values),
        "units": {key: sensor["unit"] for key, sensor in SENSORS.items()},
        "running": machine.running,
        "ramp_parameter": machine.ramp_parameter,
        "location": machine.location,
        "sent_count": machine.sent_count,
    }


def _make_reading(machine: MachineRuntime) -> dict[str, object]:
    parameters = dict(machine.values)
    hits = [
        {"parameter": key, "value": value, "threshold": SENSORS[key]["threshold"], "unit": SENSORS[key]["unit"]}
        for key, value in parameters.items()
        if value >= SENSORS[key]["threshold"]
    ]
    return {
        "asset_id": machine.config["asset_id"],
        "asset_name": machine.config["asset_name"],
        "equipment_type": machine.config["equipment_type"],
        "site": machine.config["site"],
        "location": machine.location,
        "timestamp": datetime.now(UTC).isoformat(),
        "source": "simulation",
        "parameters": parameters,
        "units": {key: sensor["unit"] for key, sensor in SENSORS.items()},
        "abnormal": bool(hits),
        "threshold_hits": hits,
    }


async def _publish(machine: MachineRuntime) -> dict[str, object]:
    global next_sequence
    reading = _make_reading(machine)
    async with state_lock:
        next_sequence += 1
        reading["sequence"] = next_sequence
        history.append(reading)
        machine.sent_count += 1
        for queue in tuple(subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            queue.put_nowait(reading)
    if maintai_api_url:
        try:
            forward_queue.put_nowait(reading)
        except asyncio.QueueFull:
            print("[simulator-forwarder] queue full; dropped one reading", file=sys.stderr, flush=True)
    return reading


async def _simulation_loop() -> None:
    while True:
        await asyncio.sleep(SAMPLE_INTERVAL_SECONDS)
        for machine in tuple(machines.values()):
            async with state_lock:
                if not machine.running:
                    continue
                for key, sensor in SENSORS.items():
                    drift = float(sensor["drift"]) if machine.ramp_parameter == key else 0.0
                    noise = (random.random() - 0.5) * float(sensor["noise"])
                    machine.values[key] = max(
                        float(sensor["min"]),
                        min(float(sensor["max"]), machine.values[key] + drift + noise),
                    )
            await _publish(machine)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global simulation_task, forwarding_task
    simulation_task = asyncio.create_task(_simulation_loop())
    if maintai_api_url:
        forwarding_task = asyncio.create_task(_forward_readings())
    yield
    simulation_task.cancel()
    try:
        await simulation_task
    except asyncio.CancelledError:
        pass
    if forwarding_task is not None:
        forwarding_task.cancel()
        try:
            await forwarding_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="MaintAI Two-Machine Simulator API", version="1.0.0", lifespan=lifespan)
allowed_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "maintai-simulator", "version": "1.0.0"}


@app.get("/api/v1/sensors")
def list_sensors() -> dict[str, object]:
    return {"sensors": SENSORS, "sample_interval_seconds": SAMPLE_INTERVAL_SECONDS}


@app.get("/api/v1/machines")
async def list_machines() -> dict[str, object]:
    async with state_lock:
        result = [_machine_payload(machine) for machine in machines.values()]
    return {"machines": result, "count": len(result)}


@app.patch("/api/v1/machines/{asset_id}")
async def update_machine(asset_id: str, update: MachineUpdate) -> dict[str, object]:
    machine = machines.get(asset_id)
    if machine is None:
        raise HTTPException(status_code=404, detail="Unknown simulator equipment")
    async with state_lock:
        if update.running is not None:
            machine.running = update.running
        if update.ramp_parameter is not None:
            if update.ramp_parameter not in SENSORS and update.ramp_parameter != "none":
                raise HTTPException(status_code=422, detail="ramp_parameter must be a sensor name or 'none'")
            machine.ramp_parameter = None if update.ramp_parameter == "none" else update.ramp_parameter
        if update.location is not None:
            if update.location not in machine.config["locations"]:
                raise HTTPException(status_code=422, detail="Measurement point is not configured for this asset")
            machine.location = update.location
        if update.parameters is not None:
            machine.values.update(update.parameters)
        result = _machine_payload(machine)
    return result


@app.post("/api/v1/machines/{asset_id}/snapshot")
async def send_snapshot(asset_id: str) -> dict[str, object]:
    machine = machines.get(asset_id)
    if machine is None:
        raise HTTPException(status_code=404, detail="Unknown simulator equipment")
    return await _publish(machine)


@app.get("/api/v1/readings")
async def get_readings(
    asset_id: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> dict[str, object]:
    async with state_lock:
        rows = [item for item in history if asset_id is None or item["asset_id"] == asset_id]
        total_count = len(rows)

    rows = rows[-limit:]
    return {"readings": rows, "count": len(rows), "total_count": total_count, "buffer_capacity": HISTORY_SIZE}


async def _event_stream(asset_id: str | None, after_sequence: int):
    queue: asyncio.Queue[dict[str, object]] = asyncio.Queue(maxsize=QUEUE_SIZE)
    async with state_lock:
        subscribers.add(queue)
        backlog = [
            item for item in history
            if int(item["sequence"]) > after_sequence and (asset_id is None or item["asset_id"] == asset_id)
        ]
    try:
        yield "retry: 2000\n\n"
        for reading in backlog:
            seq = int(reading["sequence"])
            yield f"id: {seq}\nevent: telemetry\ndata: {json.dumps(reading)}\n\n"
        while True:
            reading = await queue.get()
            if asset_id is not None and reading["asset_id"] != asset_id:
                continue
            seq = int(reading["sequence"])
            yield f"id: {seq}\nevent: telemetry\ndata: {json.dumps(reading)}\n\n"
    finally:
        async with state_lock:
            subscribers.discard(queue)


@app.get("/api/v1/stream")
async def stream_readings(
    asset_id: Annotated[str | None, Query(max_length=64)] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID", max_length=32)] = None,
) -> StreamingResponse:
    try:
        after_sequence = int(last_event_id) if last_event_id else next_sequence
    except ValueError:
        after_sequence = next_sequence
    return StreamingResponse(
        _event_stream(asset_id, after_sequence),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
