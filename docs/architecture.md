# MaintAI architecture

MaintAI is an industrial maintenance decision-support prototype. It receives simulated or field telemetry, stores readings, evaluates configured threshold markers, and presents equipment context in a main operations website. Recommendations are for qualified human review; the application does not control machinery or provide certified safety limits.

## One Compose stack, two websites

```text
Operator browser
  |-- http://localhost:5173 --> Main MaintAI website
  |                              Overview
  |                              Readings & reports
  |                              Data & EDA
  |                              RAG assistant
  |
  |-- http://localhost:8091 --> Separate simulator website
                                  | REST controls
                                  | SSE /api/v1/stream
                                  v
                            simulator-bridge
                            durable local retry queue
                                  | POST normalized readings
                                  v
                            MaintAI FastAPI :8000
                                  |-- threshold evaluation and report episode
                                  |-- PostgreSQL telemetry and report storage
                                  |-- SSE for other telemetry consumers
                                  |-- assistant retrieval and current-reading context
```

Docker Compose starts PostgreSQL, the backend, the main frontend, the separate simulator, and the simulator bridge. The browser link in the main app opens the simulator website in a new tab.

## Current behavior and boundaries

The simulator generates two assets with independent sensor values: a process fan gearbox and a centrifugal pump. Each asset can run or stop independently, change measurement point, adjust values, and ramp one parameter. It emits REST-readable snapshots and SSE events.

The bridge consumes simulator SSE events, removes simulator-only fields, and posts readings to `POST /api/v1/telemetry/readings`. It retries after connection failures and stores readings in a Docker volume while the MaintAI API is unavailable. The backend validates the request, stores it in PostgreSQL, evaluates configured threshold markers, and creates or updates one report for an active abnormal episode. The main website reads telemetry and reports from the backend. The RAG assistant combines current stored telemetry with the local maintenance guidance available in the repository.

The existing AI4I classification model is not applied to gearbox or pump readings: its features describe a different milling-machine dataset. Current telemetry anomaly handling is threshold-based. The report is a rule-based review draft; automatic email, approved work orders, and an equipment-specific failure-forecast model are not implemented in this stream path.

## Request flow

1. The simulator produces a timestamped reading for one asset.
2. Its SSE endpoint publishes the reading.
3. The simulator bridge normalizes the payload and queues it for delivery.
4. The bridge posts the reading to the MaintAI API.
5. Pydantic validation checks the request; the telemetry service stores it in PostgreSQL and calculates threshold hits.
6. An abnormal episode creates or updates a maintenance review report; normal readings can clear the active report when all latest measurement points are below thresholds.
7. The main UI shows recent readings and reports. The assistant retrieves available guidance and adds the latest telemetry context to its answer.

## Main services and ports

| Service | Host port | Purpose |
| --- | ---: | --- |
| `frontend` | 5173 | Main MaintAI website |
| `backend` | 8000 | REST API and MaintAI SSE |
| `simulator` | 8091 | Separate simulator website, REST API, and SSE |
| `simulator-bridge` | internal only | Forwards simulator events into the backend |
| `db` | internal only | PostgreSQL with pgvector |

Change host ports in `.env`. Compose services use their service names on the internal network (for example, `http://simulator:8000` and `http://backend:8000`).

## API and data

The simulator source and receiver use timestamped JSON readings. MaintAI validates the asset identity, measurement point, timestamp, source, parameters, and units. It persists each reading in `telemetry_readings`; threshold episode summaries and observations are persisted in `maintenance_reports`.

The MaintAI telemetry API is the integration contract for future field gateways as well as the simulator. The simulator can be replaced by a field gateway that posts the same schema to `POST /api/v1/telemetry/readings`.

## Future architecture

The source code separates data ingestion, ML inference, retrieval, assistant responses, and analytics so equipment-specific models, approved manuals/SOPs, human approval records, notifications, and outcome-based training can be added. Forecasting for the gearbox and pump requires suitable labeled time-series data and evaluation; the existing AI4I model is not a substitute.

See [docs/task-checklist.md](task-checklist.md) for the project's current implementation status.
