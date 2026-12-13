# Model results

Every number here comes from an actual training run; re-run
`python -m app.ml.training.train` to reproduce it (see `backend/app/ml/README.md`).

## Run of 2026-12-04

| | |
| --- | --- |
| Dataset | AI4I 2020, version `dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e` |
| Split | 7000 / 1500 / 1500 (train / validation / test), stratified, seed 42 |
| Environment | Python 3.13, scikit-learn 1.9.1, XGBoost 3.4.1, MLflow 3.18.0, CPU |
| Reproducibility | A second run with the same seed gave identical metrics and thresholds (only fit times differ) |

### Machine failure (primary target), test split

Thresholds were tuned on validation (best F1). The model is chosen by validation PR-AUC.

| Model | Threshold | Precision | Recall | F1 | Accuracy | ROC-AUC | PR-AUC | Val PR-AUC | TP | FP | FN | TN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Logistic Regression | 0.857 | 0.382 | 0.569 | 0.457 | 0.9540 | 0.948 | 0.461 | 0.353 | 29 | 47 | 22 | 1402 |
| **Random Forest** (selected) | 0.549 | 0.978 | 0.882 | 0.928 | 0.9953 | 0.972 | 0.931 | 0.845 | 45 | 1 | 6 | 1448 |
| XGBoost | 0.658 | 0.885 | 0.902 | 0.893 | 0.9927 | 0.989 | 0.941 | 0.818 | 46 | 6 | 5 | 1443 |

The test set has 51 failures in 1500 rows. Accuracy is not informative here: predicting
"no failure" for every row would already score 0.966.

Random Forest was selected because it had the best validation PR-AUC (0.845 vs 0.818).
XGBoost is slightly higher on test PR-AUC (0.941 vs 0.931) and recall, so the two are
close. With 51 test positives, a difference of one or two rows moves these numbers by
about 0.02. The linear model is much weaker because the failure rules are non-linear
thresholds (for example HDF needs a small temperature difference *and* a low speed).

### Failure types (secondary), XGBoost per mode, test split

| Mode | Test positives | Precision | Recall | F1 | PR-AUC |
| --- | --- | --- | --- | --- | --- |
| TWF | 5 | 0.026 | 0.600 | 0.051 | 0.048 |
| HDF | 21 | 1.000 | 1.000 | 1.000 | 1.000 |
| PWF | 11 | 0.917 | 1.000 | 0.957 | 1.000 |
| OSF | 15 | 1.000 | 0.867 | 0.929 | 1.000 |
| RNF | 1 | 0.003 | 1.000 | 0.006 | 0.023 |
| Macro average | | 0.589 | 0.893 | 0.588 | |

HDF, PWF and OSF are deterministic rules on the inputs, and the engineered features
expose them almost directly. TWF happens at a random point between 200 and 240 min of
tool wear, and RNF is random by construction (0.1 %), so they cannot be predicted well
from these inputs. Their numbers rest on 5 and 1 test rows.

### Anomaly detection, Isolation Forest (unsupervised)

Flagging the most anomalous 3.39 % of test rows (the training failure rate) gives
precision 0.304 and recall 0.275 against machine failure. ROC-AUC is 0.839 and PR-AUC is
0.256. Unusual operating points are related to failures, but far less sharply than the
supervised models: anomaly scores are a complement for unseen conditions, not a
replacement for the classifier.
