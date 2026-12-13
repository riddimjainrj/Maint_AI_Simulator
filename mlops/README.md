# mlops/

Experiment tracking uses **MLflow** (agreed by the team in Phase 2). The training code
lives in `backend/app/ml/training/` and logs to a local SQLite store at
`mlruns/mlflow.db` by default (git-ignored), so no server is needed. Set
`MLFLOW_TRACKING_URI` to an MLflow server URL to share runs across the team.

Browse runs: `mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db` from the
repository root. See `backend/app/ml/README.md` for what each run records.

Deployment, monitoring and retraining pipelines go here in later phases.
