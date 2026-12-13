# app/ml

Owner: Member 1 (@riddimjainrj). Data contract, validation, EDA, training and (from
Phase 2 PR C) inference for the AI4I 2020 models.

| Module | Purpose |
| --- | --- |
| `data/schema.py` | AI4I column contract, primary and secondary targets, plausible ranges |
| `data/validation.py` | Quality report for a CSV; conversion to internal column names |
| `data/dataset.py` | Dataset ids, SHA-256 versioning, cached loading, upload storage |
| `data/eda.py` | Statistics, correlations, distributions, failure breakdowns |
| `training/features.py` | Model inputs, engineered features, leakage guard |
| `training/models.py` | Seeded model definitions and class-imbalance handling |
| `training/evaluation.py` | Metrics and validation-based threshold selection |
| `training/train.py` | The training pipeline, MLflow tracking, registry and export |
| `inference.py` | Load exported bundles by version and score one reading |

## Train

```bash
cd backend
pip install -e ".[dev,ml]"                # ml = MLflow, only needed for training
python ../scripts/download_ai4i.py         # if data/raw/ai4i2020.csv is missing
python -m app.ml.training.train            # about 20 s on a laptop CPU
mlflow ui --backend-store-uri sqlite:///../mlruns/mlflow.db   # http://localhost:5000
```

Options: `--seed`, `--dataset-id <uploaded id>`, `--tracking-uri`, `--models-dir`,
`--no-register`.

## What a run does

- **Split:** 70/15/15 train/validation/test, stratified on machine failure, seeded
  (default 42). The same seed and data give identical metrics.
- **Features:** the five sensor readings, the product type (one-hot) and three
  physics-based features computed from them: process − air temperature, mechanical power
  (torque × angular speed) and tool wear × torque. The failure-type flags and ids are
  never features; `assert_no_leakage` fails the run if one slips in.
- **Imbalance:** class weights (Logistic Regression, Random Forest) and
  `scale_pos_weight` (XGBoost). No resampling, so validation and test keep the real ratio.
- **Threshold:** each classifier's decision threshold maximises F1 on validation.
- **Model choice:** highest validation PR-AUC. The test split is only reported.
- **Secondary task:** one XGBoost per failure mode (multi-label). A mode with fewer than
  two training positives is skipped and recorded.
- **Anomaly detection:** an Isolation Forest fitted without labels. Its score ranks
  unusual rows and is not a failure probability; it is evaluated against machine failure
  only to see how well "unusual" lines up with "failed".

## Tracking and outputs

- **MLflow** (`MLFLOW_TRACKING_URI`, default `sqlite:///<repo>/mlruns/mlflow.db`):
  experiment `maintai-ai4i`, one parent run per invocation with a nested run per model.
  Logged: dataset id and SHA-256 version, git commit, seed, split sizes, hyperparameters,
  thresholds, validation and test metrics, test confusion matrices, fit time, total time,
  the models, and `comparison.md` / `comparison.json`.
- **Registry:** the best machine-failure model is registered as `maintai-machine-failure`
  and gets the `champion` alias.
- **Export for serving** (`MODELS_DIR`, default `<repo>/models`, git-ignored):
  `models/{machine_failure,failure_types,anomaly}/v<N>/model.joblib` plus
  `metadata.json` (features, threshold, metrics, dataset version, run id, library
  versions), a `LATEST` pointer per task, and `models/reports/comparison_v<N>.md`.
  `<N>` is the registered model version. Load bundles only with the scikit-learn and
  XGBoost versions recorded in their metadata.

## Serve

`POST /api/v1/predictions` scores one reading with the latest exported version
(`models/machine_failure/LATEST`) or the one named by `?model_version=v<N>`, and returns
the machine-failure probability and decision, the per-mode failure-type probabilities and
the anomaly score from the same version. Each result is stored in the `predictions` table
with the model version, MLflow run id and dataset version, and can be fetched with
`GET /api/v1/predictions/{id}`. `GET /api/v1/predictions/models` lists the versions.
Serving reads only the exported files; MLflow is not needed at runtime.

Results of the first run on the real dataset: [docs/model-results.md](../../../docs/model-results.md).
