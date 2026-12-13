# MaintAI Signal Studio

A standalone live data simulator for two industrial assets. It continuously generates independent vibration and temperature readings, lets you raise one sensor at a time, and publishes telemetry through a REST API and Server-Sent Events (SSE). The simulator is a data source prototype; connect your own downstream ML, maintenance, or RAG application to its API.

## Run with Docker Compose

In PowerShell or Git Bash, go to the cloned repository folder first:

```sh
cd Maint_AI_Simulator
docker compose up -d --build
```

Open **http://localhost:8091**. To stop it, run `docker compose down` from that same folder. If port 8091 is occupied, copy `.env.example` to `.env` and change `SIMULATOR_PORT`.

## Run with Python

Requires Python 3.11 or newer.

```sh
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Git Bash:
# source .venv/Scripts/activate
python -m pip install -r requirements.txt
uvicorn app:app --reload --host 0.0.0.0 --port 8091
```

Open **http://localhost:8091**. The UI runs in the same service as the API.

## Included equipment

- C1 Process CT Fan-3 gearbox
- Cooling Water Pump P-201

Each machine has axial, vertical, and horizontal vibration plus bearing temperature. It runs independently, samples every two seconds, and has its own controls for starting/stopping, setting values, selecting a measurement point, and ramping a selected sensor. Use **Send snapshot** for one immediate reading without starting its continuous stream.

## API

Interactive API documentation is at **http://localhost:8091/docs**.

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Health check |
| `GET` | `/api/v1/sensors` | Sensor labels, units, limits, and thresholds |
| `GET` | `/api/v1/machines` | Assets and current simulator state |
| `PATCH` | `/api/v1/machines/{asset_id}` | Change values, ramp, location, or run state |
| `POST` | `/api/v1/machines/{asset_id}/snapshot` | Publish one reading immediately |
| `GET` | `/api/v1/readings?limit=100` | Query recent readings; optionally filter by `asset_id` |
| `GET` | `/api/v1/stream` | Subscribe to live telemetry using SSE |

Read the stream from a terminal with:

```sh
curl -N "http://localhost:8091/api/v1/stream?asset_id=P201-COOLING-WATER-PUMP"
```

Or from another browser application:

```js
const source = new EventSource('http://localhost:8091/api/v1/stream?asset_id=P201-COOLING-WATER-PUMP')
source.addEventListener('telemetry', (event) => {
  const reading = JSON.parse(event.data)
  console.log(reading.timestamp, reading.parameters, reading.abnormal)
})
```

The event payload includes a sequence, asset ID, measurement point, timestamp, parameter values and units, and threshold flags. SSE reconnects use event IDs. Set `CORS_ORIGINS` for the origin of your downstream browser application; the prototype defaults to `*` for local integration.

## Architecture

![MaintAI Signal Studio system architecture](docs/architecture.svg)

The editable Mermaid architecture, API details, and data flow are in [`docs/architecture.md`](docs/architecture.md).

## Prototype boundaries

Readings and simulator state are held in memory. The latest 10,000 readings are retained, and all history resets when the process restarts. This prototype does not persist data, run an ML model, create prescriptions, or send emails; it provides the live telemetry feed for those separate application components.
