# Simulator-to-MaintAI stream bridge

The unified Docker Compose stack starts this bridge automatically. It reads Server-Sent Events (SSE) from the separate simulator site and posts normalized telemetry to the MaintAI API.

## Data flow

```text
simulator website / SSE
  -> simulator-bridge (normalization and durable retry queue)
  -> POST http://backend:8000/api/v1/telemetry/readings
  -> PostgreSQL -> main MaintAI website
```

The bridge uses Python's standard library. It reconnects after stream failures. If MaintAI is offline, received readings are retained in the `simulator_bridge_data` Docker volume and retried. Client-error responses are saved to a rejected-readings file in that volume for inspection. Delivery is at-least-once: a network interruption after the API commits a reading but before the bridge receives the response can result in a duplicate.

## Run with Docker Compose

From the repository root:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f simulator-bridge
```

Open the simulator at http://localhost:8091 and start one of its assets. The main MaintAI website is at http://localhost:5173. The bridge is private to the Compose network; it reaches the services as `simulator:8000` and `backend:8000`.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `SIMULATOR_STREAM_URL` | `http://simulator:8000/api/v1/stream` | Simulator SSE endpoint on the Compose network |
| `MAINTAI_API_URL` | `http://backend:8000/api/v1/telemetry/readings` | MaintAI ingestion endpoint |
| `SIMULATOR_BRIDGE_SPOOL` | `/var/lib/maintai/simulator-pending.jsonl` | Pending-reading queue in the mounted volume |

The simulator's threshold values are demonstration markers, not verified site or OEM limits. Threshold reports are rule-based review drafts.
