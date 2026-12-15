# MaintAI

**Industrial predictive maintenance and decision-intelligence prototype.**

This repository runs the main MaintAI application and a separate equipment simulator website from one Docker Compose stack. The simulator streams synthetic readings to the MaintAI backend; the main application validates and stores those readings, checks configured thresholds, displays history and review reports, and provides a retrieval-grounded equipment assistant.

The application is a decision-support prototype. It does not control machinery or replace qualified maintenance review.

## Main application and simulator

The main MaintAI website has four work areas:

- **Overview**: plant and equipment snapshot.
- **Readings & reports**: persisted telemetry, threshold markers, and review episodes.
- **Data & EDA**: dataset inspection and exploratory analysis.
- **RAG assistant**: questions grounded in available maintenance guidance and current stored readings.

The simulator is a separate website with controls for three assets: a process fan gearbox, a centrifugal cooling-water pump, and an AI4I-shaped generic manufacturing process machine. The rotating assets stream three-axis vibration and bearing temperature. The AI4I profile streams air temperature, process temperature, rotational speed, torque, and tool wear using the AI4I units and feature names. Each asset can stream independently over REST and Server-Sent Events (SSE).

## Data flow

```text
Simulator website (:8091)
        | REST controls and live SSE telemetry
        v
Simulator bridge (internal Compose service, durable retry queue)
        | POST /api/v1/telemetry/readings
        v
MaintAI FastAPI (:8000) -> PostgreSQL
        | readings, threshold hits, reports and assistant context
        v
Main MaintAI website (:5173)
```

The bridge normalizes simulator events to the backend schema. If the backend is temporarily unavailable, it queues received readings on a Docker volume and retries delivery.

For the AI4I profile, MaintAI trains a Random Forest classifier from the public AI4I 2020 labeled dataset during the backend Docker image build. During streaming, the backend projects the latest AI4I sensor history six samples ahead, scores the projected states with that classifier, checks the dataset's documented failure conditions, and flags statistical outliers. An elevated model score or projected failure condition creates or updates one maintenance review report for that asset. The dashboard signal graph shows the observed series, six-sample linear projection, outlier markers, and configured review markers. The classifier's score is a dataset-based indicator, not a calibrated real-world probability or a time-to-failure estimate.

## Technology stack

| Component | Technology |
| --- | --- |
| Main frontend | React, TypeScript, Vite, Tailwind CSS |
| Main API | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Persistence | PostgreSQL 16 with pgvector |
| Simulator | Python, FastAPI, HTML, CSS, JavaScript |
| Streaming | Server-Sent Events (SSE), REST |
| ML | pandas, scikit-learn, XGBoost, MLflow |
| Packaging and CI | Docker Compose, GitHub Actions |

## Run the complete stack

Requirements: Git and Docker Desktop with Docker Compose v2.

In Git Bash:

```bash
git clone https://github.com/riddimjainrj/Maint_AI_Simulator.git
cd Maint_AI_Simulator
docker compose up -d --build
```

Wait for the containers to become healthy, then open:

| Site | Address |
| --- | --- |
| Main MaintAI application | http://localhost:5173 |
| Separate simulator website | http://localhost:8091 |
| Backend API documentation | http://localhost:8000/docs |

In the main app, use the **Open simulator** link to launch the simulator in a separate browser tab. Start either simulator asset to send live readings into the main app. Review them under **Readings & reports** or ask the **RAG assistant** about the stored condition.

Useful commands:

```bash
docker compose ps
docker compose logs -f simulator-bridge
docker compose down
```

The database and bridge retry queue persist in Docker volumes when you run `docker compose down`. `docker compose down -v` also removes those volumes and deletes stored telemetry and queued readings.

To change host ports, copy `.env.example` to `.env` and edit `FRONTEND_PORT`, `BACKEND_PORT`, or `SIMULATOR_PORT`. The default simulator host port is 8091.

## Deploy on Render

The root [`render.yaml`](render.yaml) Blueprint defines the frontend, backend API, simulator, and PostgreSQL database. It builds the Dockerfiles from this GitHub repository; it does not run `docker compose` on Render. The frontend proxies API calls to the backend. On Render's free web plans, the frontend and simulator reach the backend through its public HTTPS URL because free services cannot receive private-network requests. The simulator forwards readings directly, so no separate worker is needed. The local Docker Compose stack continues to use the simulator bridge service.

1. Push this repository to GitHub.
2. In Render, choose **New** → **Blueprint**, connect this repository, and select the branch containing `render.yaml`.
3. Review the services and plans before applying. The frontend, backend, simulator, and database are set to free plans for prototype testing.
4. When prompted, enter `LLM_API_KEY` in Render. Keep the key in Render's environment settings; never commit `.env`.
5. Wait for all services to deploy. Open the `maintai-frontend` URL, then use **Open simulator** to open the separate simulator site.

The database migration enables `pgvector`; Render Postgres supports that extension. Free Render Postgres expires after 30 days, and free web services can spin down when idle, so this setup is for a prototype and does not guarantee uninterrupted streaming or permanent history. Keep the simulator page active while demonstrating the stream, and export important data before the free database expires.

## Python development

The main API and frontend can also run locally; see [docs/local-development.md](docs/local-development.md). The standalone simulator service source is in `simulator/`. For one-command local use with all services connected, use Docker Compose from the repository root.

## API

Interactive API documentation: http://localhost:8000/docs.

| Method and route | Purpose |
| --- | --- |
| `GET /api/v1/health` | Health check |
| `GET /api/v1/telemetry/readings` | Query recent readings |
| `POST /api/v1/telemetry/readings` | Validate and store a reading; evaluate thresholds and update its review report |
| `GET /api/v1/telemetry/stream` | Subscribe to committed MaintAI readings using SSE |
| `GET /api/v1/telemetry/reports` | List active and cleared threshold reports |
| `GET /api/v1/telemetry/thresholds` | Read the configured prototype threshold markers |
| `POST /api/v1/assistant/chat` | Retrieve maintenance guidance and answer with current telemetry context |

The simulator's API documentation is at http://localhost:8091/docs. Its event stream is at `GET /api/v1/stream`; the internal bridge subscribes to it and forwards events to MaintAI.

## Current prototype boundaries

The gearbox and pump readings are checked against their configured threshold markers; the AI4I classifier does not score those rotating-equipment signals because their sensor features differ. The AI4I profile is a generic synthetic manufacturing process profile based on UCI AI4I 2020, not a named OEM machine. AI4I has labeled rows but no timestamps, so the classifier learns a failure label; its six-sample forecast is built from the simulator's live time series. This supports an early review alert in the prototype, not a validated RUL estimate or a guarantee that maintenance will prevent a failure. The current telemetry report is a review draft with suggested checks; it does not automatically generate an LLM prescription or send email. The RAG assistant retrieves from guidance under `backend/app/rag/knowledge/` using local keyword search, then can use an OpenAI-compatible API to generate answers.

The Render backend image downloads the canonical AI4I CSV from UCI, verifies its published SHA-256, stores the CSV for the Data & EDA page, trains a Random Forest, and packages the exported model bundle into the image. A successful backend image build therefore requires outbound access to the UCI dataset URL. The full experiment-tracking workflow remains available separately with `python -m app.ml.training.train` from the backend folder.

To enable Groq answer generation, copy `.env.example` to `.env`, add your Groq API key to `LLM_API_KEY`, and keep `LLM_BASE_URL=https://api.groq.com/openai/v1` and `LLM_MODEL=openai/gpt-oss-120b` (or choose a model enabled for your Groq account). Compose reads `.env`, not `.env.example`. After saving `.env`, run `docker compose up -d --force-recreate backend`. Keep the key only in `.env` or deployment secrets; never commit it. If no key is configured or the provider is unavailable, the assistant falls back to local retrieval. Recommendations remain decision support and require qualified human review.

The simulator holds its current values and recent events in memory, so those reset when its container restarts. MaintAI telemetry is persisted in PostgreSQL. The simulator bridge has its own durable queue for readings waiting to be delivered.

## Repository layout

```text
backend/       MaintAI API, database models, telemetry, ML, and RAG
frontend/      Main MaintAI four-page website
simulator/     Separate two-asset simulator website and API
streaming/     Simulator-to-MaintAI durable bridge
docs/          Architecture, development, and project documentation
data/          Local datasets (not committed)
models/        Locally trained model bundles (not committed)
```
