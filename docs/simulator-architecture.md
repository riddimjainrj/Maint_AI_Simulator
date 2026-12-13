# MaintAI Simulator — System Architecture

## Scope

This is a standalone prototype data source. It simulates two industrial assets, keeps a
bounded in-memory history, and exposes REST and Server-Sent Events (SSE) APIs for other
applications. It does not depend on the MaintAI maintenance-analysis application or its
database.

## Runtime components

```mermaid
flowchart LR
    OP["Operator"] --> UI["Simulator UI<br/>HTML, CSS, JavaScript"]
    UI -->|"GET machine config and history"| API["FastAPI simulator API"]
    UI -->|"PATCH run state, ramp, location, values"| API
    UI -->|"POST one snapshot"| API
    API --> STATE["Per-machine runtime state<br/>values · ramp · run state · point"]
    WORKER["Background sampling loop<br/>every 2 seconds"] --> STATE
    WORKER -->|"one reading per running asset"| BUFFER["In-memory history<br/>10,000 reading capacity"]
    BUFFER --> API
    API -->|"SSE event queues"| SUB["External application(s)"]
    API -->|"GET recent readings"| SUB
    UI -. "SSE telemetry events" .-> API
```

## Reading lifecycle

```mermaid
sequenceDiagram
    actor Operator
    participant UI as Simulator UI
    participant API as FastAPI
    participant Runtime as Machine runtime state
    participant Worker as Sampling loop
    participant Buffer as History buffer
    participant Consumer as Downstream app

    Operator->>UI: Set values, choose one ramp parameter, start asset
    UI->>API: PATCH /api/v1/machines/{asset_id}
    API->>Runtime: Update only that asset's controls
    loop Every 2 seconds
        Worker->>Runtime: Advance running asset values with independent noise/ramp
        Worker->>Buffer: Store timestamped reading and threshold markers
        Buffer-->>UI: Publish telemetry event through SSE
        Buffer-->>Consumer: Publish telemetry event through SSE
    end
    Consumer->>API: GET /api/v1/readings?asset_id=...
    API-->>Consumer: Recent JSON readings
```

## API surface

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Liveness check |
| `GET` | `/api/v1/sensors` | Sensor definitions, markers, and sample interval |
| `GET` | `/api/v1/machines` | Machine configuration and current simulator state |
| `PATCH` | `/api/v1/machines/{asset_id}` | Start/stop, choose one ramp, change measurement point or set values |
| `POST` | `/api/v1/machines/{asset_id}/snapshot` | Publish a single reading immediately |
| `GET` | `/api/v1/readings` | Recent history; optional `asset_id` and `limit` filters |
| `GET` | `/api/v1/stream` | SSE event stream; optional `asset_id` filter |

Each SSE event is named `telemetry`; its JSON payload includes `sequence`, `asset_id`,
`asset_name`, `location`, `timestamp`, `parameters`, `units`, `abnormal`, and
`threshold_hits`. The numeric sequence is also the SSE event ID so browsers can resume
after a reconnect.

Example browser consumer:

```js
const source = new EventSource('http://localhost:8091/api/v1/stream?asset_id=P201-COOLING-WATER-PUMP')
source.addEventListener('telemetry', (event) => {
  const reading = JSON.parse(event.data)
  console.log(reading.timestamp, reading.parameters)
})
```

## Deployment topology

```mermaid
flowchart TB
    Browser["Browser"] -->|"HTTP :8091"| Container["Docker container<br/>FastAPI + static UI"]
    Consumer["Consumer service"] -->|"REST / SSE :8091"| Container
    Container --> Runtime["In-memory state and bounded event history"]
```

Run one container with Docker Compose. Its default host port is `8091`, which avoids the
MaintAI app's usual UI and API ports. The simulator state and history are intentionally
ephemeral; a container restart resets them. Add durable storage or a broker only when the
prototype needs persistence or multi-instance delivery.

## Extension points

- Add a machine entry in `EQUIPMENT` to register another simulated asset.
- Adjust `SENSORS` to add channels, engineering units, markers, and simulation behavior.
- Replace the in-memory history and subscriber queues with a durable database or message
  broker for long-term retention and multi-process deployments.
- Add authentication and restrict `CORS_ORIGINS` before exposing the API beyond a trusted
  prototype network.
