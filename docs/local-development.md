# Running MaintAI locally

Step-by-step setup to run and test everything on your own machine. Commands are shown
for **Windows (PowerShell)** and **macOS / Linux (bash)**. Run them from the folder
named in each step.

There are three ways to run MaintAI:

- **Quick start (no Docker):** the backend uses a local SQLite file. This is enough for
  the EDA page, training and the prediction API.
- **Full app in Docker (recommended for the prototype):** PostgreSQL, the API, and the
  production-built web UI start together with Compose.
- **Full stack development:** PostgreSQL with pgvector in Docker and the API/UI running on
  your machine for hot reload.

## 1. Prerequisites

| Tool | Version | Check |
| --- | --- | --- |
| Python | 3.11 or newer (3.12 recommended) | `py --version` (Windows) / `python3 --version` |
| Node.js and npm | Node 20.19+ or 22.12+ (local frontend development only) | `node --version` |
| Git | any recent | `git --version` |
| Docker Desktop | only for the full stack | `docker --version` |

On Windows, if activating a virtual environment fails with "running scripts is disabled",
run this once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Fastest start: full app with Docker

From the repository root, create the environment file and start the stack:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
```

Then open <http://localhost:5173>. The API docs are at <http://localhost:8000/docs>.
Compose starts PostgreSQL, applies database migrations in the backend container, and serves
the built React app through Nginx. The UI's `/api`, `/health`, and `/ready` requests are
proxied to the backend over the private Compose network. Stop the stack with
`docker compose down` to keep its database volume.

If a host port is already in use, set `FRONTEND_PORT` or `BACKEND_PORT` in `.env` before
starting. The internal service ports and Nginx-to-API connection stay the same.

## 2. Clone

```bash
git clone https://github.com/Anurag058-jp/MaintAI.git
cd MaintAI
```

## 3. Backend: install

Windows:

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,ml]"
```

macOS / Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,ml]"
```

`ml` installs MLflow, which only training needs. Keep this terminal open with the
virtual environment active for the next steps. Run `.venv\Scripts\Activate.ps1` or
`source .venv/bin/activate` again in any new terminal.

## 4. Database

### Option A: SQLite (quick start, no Docker)

From `backend/`:

```powershell
# Windows
Set-Content -Path .env -Value "DATABASE_URL=sqlite:///./maintai.db" -Encoding ascii
alembic upgrade head
```

```bash
# macOS / Linux
echo "DATABASE_URL=sqlite:///./maintai.db" > .env
alembic upgrade head
```

This creates `backend/maintai.db`, which is git-ignored. The backend reads `.env` from
the folder it runs in, which is `backend/`.

### Option B: PostgreSQL in Docker for local source development

From the repository root:

```powershell
Copy-Item .env.example .env      # Windows; on macOS/Linux: cp .env.example .env
docker compose -f docker-compose.yml -f docker-compose.host-db.yml up -d db
```

Then copy the root `.env` into `backend/.env` (`Copy-Item .env backend\.env` or
`cp .env backend/.env`). Make sure `POSTGRES_PASSWORD` and the password inside
`DATABASE_URL` match. `docker-compose.host-db.yml` publishes PostgreSQL only on
`127.0.0.1`; if its default host port is unavailable, change `POSTGRES_PORT` and the
localhost port in `DATABASE_URL` in `.env`. Then run `alembic upgrade head` from `backend/`.

## 5. Dataset (AI4I 2020)

If you already downloaded the file from UCI, point the script at it. It accepts the
`.csv` or the `.zip`, checks the SHA-256, and copies it to `data/raw/` (git-ignored).
Run it from `backend/` with the virtual environment active:

```powershell
# Windows
python ..\scripts\download_ai4i.py --from-file "$HOME\Downloads\ai4i2020.csv"
```

```bash
# macOS / Linux
python ../scripts/download_ai4i.py --from-file ~/Downloads/ai4i2020.csv
```

Without a local copy, `python ../scripts/download_ai4i.py` downloads it from UCI. Some
networks block UCI; in that case download the zip in a browser from
<https://archive.ics.uci.edu/dataset/601> and use `--from-file`.

Expected output: `Wrote ...ai4i2020.csv (10000 rows, sha256 dc6630cd...)`.

## 6. Train the models

From `backend/`:

```bash
python -m app.ml.training.train
```

This takes about 20 seconds on a laptop CPU. It prints the model comparison table,
registers the best model in MLflow and exports the models to `models/` (git-ignored).
Re-running it creates a new version (`v2`, `v3`, ...). With the same seed and data, the
metrics are identical.

To browse runs, open a second terminal in `backend/`, activate the venv and run
`mlflow ui --backend-store-uri sqlite:///../mlruns/mlflow.db`, then go to
<http://localhost:5000>.

## 7. Start the backend

From `backend/`:

```bash
uvicorn app.main:app --reload
```

Checks:

- <http://localhost:8000/health> returns `{"status":"ok",...}`.
- <http://localhost:8000/ready> returns `"ready"` once the database is reachable.
- <http://localhost:8000/docs> shows the interactive API docs.

## 8. Start the frontend

In a new terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The **Status** tab calls the backend. The
**Data and EDA** tab (<http://localhost:5173/#eda>) shows the statistics, histograms, box
plots, correlation heatmap and failure charts computed from the dataset. It also lets you
upload another AI4I-format CSV, which is validated and listed in the dataset selector.

## 9. Make a prediction

The easiest way is <http://localhost:8000/docs>: open `POST /api/v1/predictions`, click
**Try it out**, keep the example body and click **Execute**.

From a terminal:

```powershell
# Windows PowerShell
$body = @{ product_type = "L"; air_temperature_k = 302.1; process_temperature_k = 310.6;
           rotational_speed_rpm = 1350; torque_nm = 62.4; tool_wear_min = 210 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/predictions `
  -ContentType "application/json" -Body $body
```

```bash
# macOS / Linux (on Windows use curl.exe, since "curl" is an alias in PowerShell)
curl -X POST http://localhost:8000/api/v1/predictions -H "Content-Type: application/json" \
  -d '{"product_type":"L","air_temperature_k":302.1,"process_temperature_k":310.6,"rotational_speed_rpm":1350,"torque_nm":62.4,"tool_wear_min":210}'
```

The response has:

- `machine_failure`: the probability, the decision threshold and `predicted`.
- `failure_types`: each failure mode's probability and decision.
- `anomaly`: the Isolation Forest score.
- `model`: the version, MLflow run id and dataset version.
- `id`: fetch the result again with `GET /api/v1/predictions/{id}`.

Other useful calls:

- `GET /api/v1/predictions/models` lists the model versions.
- `?model_version=v1` on the POST pins a version.
- Temperatures must be in kelvin and the product type must be `L`, `M` or `H`; anything
  else returns 422.

## 10. Tests and checks (same as CI)

Backend, from `backend/` with the venv active:

```bash
ruff check .
ruff format --check .
pytest
```

The tests use their own temporary SQLite databases and small synthetic data. They need
neither the real dataset nor a running server, and take about a minute. To run them
against PostgreSQL too, set `TEST_DATABASE_URL` first, for example
`$env:TEST_DATABASE_URL="postgresql+psycopg://maintai:<password>@localhost:5432/maintai"`
in PowerShell or `export TEST_DATABASE_URL=...` in bash.

Frontend, from `frontend/`:

```bash
npm run lint
npm run build
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| EDA page says the dataset is not available | Run step 5, then refresh. |
| Prediction returns 503 "No trained 'machine_failure' model" | Run step 6. |
| `/ready` returns 503 | The database is not reachable. Check `backend/.env` and, for Docker, `docker compose ps`. |
| Frontend shows "Backend unreachable" | Start the backend (step 7) on port 8000. |
| `Activate.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Port 8000 or 5173 in use | `uvicorn app.main:app --reload --port 8001` and set `VITE_DEV_PROXY_TARGET=http://localhost:8001` in `frontend/.env` |
