# Task checklist

Update this file in the same PR that completes, starts or blocks a task.
Owners: M1 = Member 1 (ML, @riddimjainrj), M2 = Member 2 (RAG/agents, @Ritwakar), M3 = Member 3 (platform, @Anurag058-jp).

## Completed

- [x] Phase 1 foundation: repository layout for a modular monolith (M3)
- [x] Backend skeleton: FastAPI, Pydantic settings from env vars, JSON structured logging, request IDs (M3)
- [x] Database layer: SQLAlchemy 2 engine/session, declarative base with naming conventions (M3)
- [x] Alembic set up; migration `0001` enables pgvector (M3)
- [x] `/health` (liveness) and `/ready` (database readiness, 503 when down) endpoints with pytest coverage (M3)
- [x] Frontend skeleton: React, TypeScript, Vite, Tailwind; status page that calls `/health` (M3)
- [x] `docker-compose.yml`: PostgreSQL 16 + pgvector and the backend (M3)
- [x] CI: backend lint, format check, migrations and tests on PostgreSQL; frontend lint and build (M3)
- [x] CODEOWNERS with all three members' handles (ml: @riddimjainrj; rag, agents: @Ritwakar; rest: @Anurag058-jp) (M3)
- [x] PR template, `.env.example`, `.gitignore` that excludes secrets, datasets and models (M3)
- [x] Dataset audit: AI4I 2020 source, licence, version hash, fields and caveats in `docs/datasets.md` (M1)
- [x] `scripts/download_ai4i.py`: fetch AI4I into `data/raw/` with hash check and manifest (M1, M3)
- [x] CSV upload and validation (schema, missing values, duplicates, ranges, label consistency) with a quality report: `POST /api/v1/datasets/upload` (M1, M3)
- [x] EDA endpoints from real data: `/api/v1/eda/{summary,correlations,distributions,failures}` (M1)
- [x] Frontend "Data and EDA" page: histograms, box plots, correlation heatmap, failure charts, CSV upload (M3)
- [x] Seeded, stratified training pipeline with leakage guard and class-imbalance handling (M1)
- [x] Logistic Regression, Random Forest, XGBoost for machine failure; per-mode failure-type classifier; Isolation Forest anomaly detection (M1)
- [x] Prediction API: `POST /api/v1/predictions`, `GET /api/v1/predictions/{id}`, `GET /api/v1/predictions/models`; versioned inference from exported bundles; `predictions` table (migration `0002`) (M1, M3)
- [x] MLflow experiment tracking, model registry (`maintai-machine-failure@champion`) and model comparison report; results in `docs/model-results.md` (M1)
- [x] Gearbox telemetry readings table and API with per-parameter threshold flags (M3)
- [x] Independent gearbox simulator UI with per-sensor controls, one-shot snapshots and continuous start/stop streaming (M3)
- [x] AssetCare SSE bridge into MaintAI with reconnect and a durable local queue (M3)
- [x] Live readings page with separate sensor columns, source, location and threshold status (M3)

## Pending

### Setup and process
- [ ] Require the CI checks and one code-owner review in the `main` branch protection rule (M3)
- [ ] Agree on coding conventions and branch naming; record in `CONTRIBUTING.md` (all)

### Week 1–2: data and skeleton
- [ ] Equipment registry and separate alert entities/migrations (telemetry readings storage is in place) (M3)
- [ ] Load validated AI4I rows into PostgreSQL tables (validation is done; storage waits for the equipment registry) (M1, M3)
- [ ] Baseline trend chart and equipment overview dashboard (M3)

### Weeks 3–5: predictive and prescriptive
- [ ] Feature engineering (M1)
- [ ] SHAP explanations exposed through the API (M1)
- [ ] Rule-based maintenance prioritisation in `app/analytics` (M3)

### Weeks 6–7: RAG and agent
- [ ] Curate or generate manuals/SOPs (label synthetic ones) (M2)
- [ ] Document ingestion, chunking and embeddings stored with pgvector (M2)
- [ ] Retrieval endpoint with source links and an evaluation set (M2)
- [ ] Bounded agent workflow with tools for lookup, prediction, retrieval and reporting (M2)
- [ ] Human approval flow and simulated work orders with audit history (M2, M3)

### Weeks 8–12: integration and delivery
- [ ] End-to-end connection from threshold flags into the RAG/agent workflow and dashboard pages for investigations and work orders (M3)
- [ ] Authentication and authorisation (M3)
- [ ] Monitoring, performance and security review (all)
- [ ] Deployment, documentation, demo script and viva preparation (all)

## Blocked

- [ ] Choice of LLM provider (API or local model) for the agent and RAG answers: needs a team decision and, for an API, a key and budget
