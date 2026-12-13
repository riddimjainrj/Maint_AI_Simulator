# MaintAI project knowledge

## Project purpose and workflow

MaintAI is a prototype industrial predictive-maintenance and decision-support application. A separate simulator produces sensor readings for a process fan gearbox and a cooling-water pump. The simulator sends readings through its API and the simulator bridge to the MaintAI FastAPI telemetry endpoint. The backend validates readings, saves them in PostgreSQL, evaluates configured threshold markers, and creates or updates a review report for abnormal readings. The frontend reads the stored telemetry for status, history, charts, and the equipment assistant. A real deployment would replace the simulator source with an approved plant gateway or field-sensor connector.

## Application components and technology

The main user interface is React and TypeScript. The API is Python with FastAPI, SQLAlchemy, and Alembic. PostgreSQL stores readings and maintenance reports; Docker Compose runs the API, database, frontend, simulator, and streaming bridge. The simulator is a separate FastAPI application that streams synthetic readings. The bridge forwards simulator events to MaintAI and keeps a local retry spool for events waiting to be delivered. The current equipment telemetry path is time-series storage and threshold evaluation; it is not connected to an industrial PLC or real field sensors.

## Simulator assets and sensor parameters

The simulator has a C1 Process CT Fan-3 gearbox and a P-201 cooling-water pump. Current parameters include axial vibration, vertical vibration, horizontal vibration, and bearing temperature. The simulator starts in a normal state and can raise individual parameters. Readings contain an asset identifier, asset name, timestamp, location, source, parameter values, and units. The simulator source is labelled simulation; future gateway readings can be labelled field.

## Telemetry storage, history, and alerts

The telemetry endpoint is POST /api/v1/telemetry/readings. Readings are persisted in the telemetry_readings table and exposed by GET /api/v1/telemetry/readings and the server-sent event endpoint GET /api/v1/telemetry/stream. The database stores the reading timestamp, asset and location, source, parameter values, units, and threshold hits. Prototype thresholds are configuration markers for axial, vertical, and horizontal vibration and temperature; they are not certified OEM operating limits. An abnormal sample creates or updates a maintenance review draft. The draft provides suggested checks, requires qualified human approval, and does not automatically authorize work or send an email.

## Equipment assistant and retrieval

The RAG equipment assistant is POST /api/v1/assistant/chat. It retrieves relevant passages from Markdown files under backend/app/rag/knowledge, adds the latest stored telemetry context, and sends the question and context to the configured OpenAI-compatible chat endpoint. If the hosted LLM is not configured or fails, the API returns a local retrieval fallback. Answers are decision support: they must not invent OEM limits, diagnose a failure as certain, or substitute for approved site procedures and qualified review. The current local retriever is keyword based; vector embeddings and semantic retrieval are not yet implemented.

## Data and EDA boundaries

Data and EDA currently also contains analysis for the AI4I 2020 predictive-maintenance CSV. That dataset describes a different milling-machine use case and is separate from simulator telemetry. Do not use its features or labels as if they were pump or fan-gearbox training data. Simulator telemetry is stored continuously in PostgreSQL and can be analyzed from the persisted readings. The current ML training path uses validated tabular datasets; an equipment-specific failure-forecast model requires labelled historical readings and repair/failure outcomes for that equipment.

## Relevant API routes

GET /health and GET /ready expose service health. POST /api/v1/telemetry/readings ingests sensor readings. GET /api/v1/telemetry/readings returns stored readings. GET /api/v1/telemetry/reports lists threshold review drafts. GET /api/v1/telemetry/thresholds returns prototype threshold markers. POST /api/v1/assistant/chat answers a question using local knowledge and current telemetry. GET /api/v1/telemetry/stream exposes readings as server-sent events. Simulator control and stream routes belong to the separate simulator service.
