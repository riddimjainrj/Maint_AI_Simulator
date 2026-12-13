# MaintAI backend

FastAPI service for MaintAI. See the [root README](../README.md) for full setup.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head              # needs PostgreSQL running (docker compose up -d db)
uvicorn app.main:app --reload     # http://localhost:8000/docs
pytest                            # uses SQLite, no database needed
ruff check . && ruff format --check .
```

## Layout

| Path | Purpose |
| --- | --- |
| `app/api` | Routers only. `/health` and `/ready` at the root; domain endpoints under `/api/v1`. |
| `app/core` | Settings (env vars), structured JSON logging, middleware. |
| `app/database` | SQLAlchemy engine, session dependency, declarative base. |
| `app/models` | ORM models (import each one in `app/models/__init__.py` for Alembic). |
| `app/schemas` | Pydantic request/response models. |
| `app/services` | Business logic that ties the other modules together. |
| `app/ml` | Anomaly detection, fault classification, RUL (Member 1, @riddimjainrj). |
| `app/rag` | Document ingestion, embeddings (pgvector), retrieval (Member 2, @Ritwakar). |
| `app/agents` | Maintenance agent workflow (Member 2, @Ritwakar). |
| `app/analytics` | Prescriptive prioritisation and KPIs. |
| `alembic` | Database migrations. |

New migration: `alembic revision --autogenerate -m "describe change"`, then review the generated file.
