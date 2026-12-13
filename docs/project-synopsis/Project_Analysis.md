# Project Analysis and Evidence Inventory

## Project reviewed

**Repository folder:** `outputs/ai4i-milling-maintenance/`  
**Target project name:** MaintAI: Agentic AI for Industrial Predictive Maintenance and Decision Intelligence.  
**Target scope:** Industry-agnostic simulator/field telemetry, live monitoring, forecasting, RAG/LLM recommendations, human approval, notification, and outcome feedback as described in the supplied diagrams. These are proposed capabilities.  
**Verified repository baseline:** Local Streamlit application for binary supervised classification on the UCI AI4I 2020 synthetic manufacturing dataset; the complete target platform is not implemented in this folder.

## Files inspected

| File | Evidence / purpose |
| --- | --- |
| `app.py` | Complete UI, dataset loader, validation, model configuration, split, metrics, prediction, thresholding, charts, and exception path. |
| `README.md` | Project purpose, dataset attribution, local Windows run instructions, target/features, and stated limitations. |
| `requirements.txt` | Declared library ranges: Streamlit, pandas, scikit-learn, Matplotlib. |
| `.gitignore` | Excludes virtual environment, Python cache, Streamlit local settings, and serialized model artifacts. |
| `data/ai4i2020.csv` | Bundled dataset (522,048 bytes, 10,000 rows, 14 columns). |

The project-local `.venv` is an installed environment, not application source, and was excluded from the source inventory. No other app folders were present beyond the bundled `data` directory. No tests, backend, database schema, migrations, API routes, authentication, RAG/manual corpus, email integration, container configuration, or CI workflow were found in this project folder.

## Application trace

1. Streamlit starts `app.py`, sets a wide page layout, and resolves the data path relative to the application file.
2. `load_data()` reads the CSV with pandas, checks for five model features plus `Machine failure`, and is decorated with `st.cache_data`.
3. `train_model()` makes a stratified 75%/25% train/holdout split (`random_state=42`), trains a 250-tree Random Forest (`min_samples_leaf=2`, `class_weight="balanced_subsample"`, `random_state=42`, `n_jobs=-1`), and is decorated with `st.cache_resource`.
4. Holdout accuracy, precision, recall, ROC AUC, and labels/predictions for the confusion matrix are computed.
5. The sidebar gives counts and selects either “Predict a condition” or “Dataset & model.”
6. Prediction view accepts five operating readings through bounded numeric widgets, calls `predict_proba`, compares the positive-class score with a selectable 0.05–0.95 threshold, and displays a review flag or no-flag result. It does not store the entered observation or prediction.
7. Overview view shows counts, failure fraction, precision and recall, failure labels, feature importance, and confusion matrix.
8. On any loading/training exception, the application reports the exception and stops.

## Data inventory

The CSV fields are `UDI`, `Product ID`, `Type`, `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, `Machine failure`, `TWF`, `HDF`, `PWF`, `OSF`, `RNF`. The app uses only the five readings as model features and `Machine failure` as the binary target. The IDs and five failure-mode flags are omitted from the model inputs. There is no persistent database: the CSV is the source and Streamlit caches are in-process.

The observed target count is 9,661 negative records (96.61%) and 339 positive failure-labeled records (3.39%). Observed reading ranges/medians are: air temperature 295.3–304.5 K / 300.1 K; process temperature 305.7–313.8 K / 310.1 K; speed 1,168–2,886 rpm / 1,503 rpm; torque 3.8–76.6 Nm / 40.1 Nm; tool wear 0–253 min / 108 min. Failure-mode counts in the CSV: TWF 46, HDF 115, PWF 95, OSF 98, RNF 19. Refer to UCI metadata for complete field semantics and the dataset citation.

## Reproduced evaluation

The deterministic recipe in `app.py` was reproduced with the project CSV: holdout 2,500 rows, 2,415 negative and 85 positive. Accuracy 0.9828; precision 0.8000; recall 0.6588; ROC AUC 0.9708367; confusion matrix `[[2401, 14], [29, 56]]` with labels ordered negative then positive. This is an analysis reproduction, not an automated test run. Scores are for a random holdout from synthetic data and do not establish generalization to future operation or physical equipment. The model score is explicitly not calibrated and is not a remaining-useful-life estimate.

## Technology and runtime evidence

- `requirements.txt`: `streamlit>=1.40,<2.0`; `pandas>=2.2,<3.0`; `scikit-learn>=1.5,<2.0`; `matplotlib>=3.8,<4.0`.
- Local project environment observed: Streamlit 1.68.0, pandas 2.3.3, scikit-learn 1.10.0, Matplotlib 3.11.2. These are observed installed versions, not lockfile pins.
- README describes a Windows Python virtual environment and `python -m streamlit run app.py`, normally at `http://localhost:8501`.
- No deployment, CI, container, or platform service configuration was found.

## Security, roles, storage, integrations

No authentication, authorization, secret management, database, external API client, network endpoint, telemetry receiver, durable prediction storage, RAG/vector index, LLM integration, email sender, or work-order workflow appears in inspected files. The intended audience is a learner or reviewer; no user roles are implemented. Data are local and synthetic. The README advises verification with qualified staff and the exact machine manual before real actions.

## Implemented versus planned

**Implemented:** CSV-based training, cached Random Forest, one-observation score, adjustable demo threshold, model/dataset overview, feature-importance chart, confusion matrix, synthetic-data and interpretation caveats.

**Not implemented (future roadmap):** continuous simulation or live sensor API; separate receiving application; streaming graph/history; multiple asset registry; temporal failure forecast or RUL; abnormal-event management; manuals/SOP ingestion; vector search/RAG; evidence-cited LLM prescriptive report; automatic mail; work order; human approval; production security and deployment.

## Verification limits

A local Streamlit process was started, but the connected browser tool could not reach `http://localhost:8501` (connection refused and later timeout); therefore no genuine screenshot is included and browser presentation was not visually verified. Source code, CSV, README, and dependency manifest were inspected. The repository has no automated test suite, and no tests are claimed as passed.

## Official references

1. UCI AI4I dataset record: https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset
2. Streamlit caching API: https://docs.streamlit.io/develop/api-reference/caching-and-state
3. pandas CSV reader: https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html
4. scikit-learn Random Forest: https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html
5. scikit-learn train/test split: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html
6. Matplotlib plot types: https://matplotlib.org/stable/plot_types/
