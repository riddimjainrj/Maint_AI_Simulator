# Datasets

Datasets are never committed. Each entry says where the data comes from and how to
reproduce `data/` exactly.

## AI4I 2020 Predictive Maintenance Dataset (primary)

| | |
| --- | --- |
| Source | UCI Machine Learning Repository, dataset 601: <https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset> |
| Citation | Matzka, S. (2020). *Explainable Artificial Intelligence for Predictive Maintenance Applications.* Third International Conference on Artificial Intelligence for Industries (AI4I 2020). |
| DOI | [10.24432/C5HS5C](https://doi.org/10.24432/C5HS5C) |
| Licence | CC BY 4.0 |
| File | `data/raw/ai4i2020.csv` (10,000 rows, 14 columns, 522,048 bytes, UTF-8 with BOM, CRLF line endings) |
| Version (SHA-256 of the CSV) | `dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e` |

### Fetch it

```bash
python scripts/download_ai4i.py              # from the repository root
# or, if UCI is blocked on your network, download the zip in a browser, then:
python scripts/download_ai4i.py --from-file ~/Downloads/ai4i+2020+predictive+maintenance+dataset.zip
```

The script checks the SHA-256 above, writes the CSV and a manifest
(`data/raw/ai4i2020.manifest.json`: source, retrieval time, hash, row count). The hash is
the *dataset version* that the API reports and that training runs log.

### Fields

| Raw column | Internal name | Meaning |
| --- | --- | --- |
| UDI | `udi` | Row id, 1–10000 |
| Product ID | `product_id` | Type letter plus serial number |
| Type | `type` | Product quality variant: L (low), M (medium), H (high). The file has 6000 / 2997 / 1003 rows, not the 50/30/20 split UCI's description states |
| Air temperature [K] | `air_temperature_k` | Random walk around 300 K |
| Process temperature [K] | `process_temperature_k` | Air temperature + 10 K plus noise |
| Rotational speed [rpm] | `rotational_speed_rpm` | Derived from a 2860 W power with noise |
| Torque [Nm] | `torque_nm` | Normally distributed around 40 Nm |
| Tool wear [min] | `tool_wear_min` | Minutes of tool use; H/M/L variants add 5/3/2 min per process |
| Machine failure | `machine_failure` | **Primary target**: 1 if any failure mode occurred |
| TWF, HDF, PWF, OSF, RNF | `twf` … `rnf` | **Secondary targets**: tool wear, heat dissipation, power, overstrain and random failure |

### Caveats that affect modelling

- **Synthetic.** UCI describes the data as synthetic industrial predictive-maintenance
  data. It does not identify a specific installed machine or OEM; results do not
  transfer to real equipment without validation on real data.
- **No timestamps.** UCI tags the dataset "Time-Series", but the file has no time column. Rows are independent observations, so time-series models and
  remaining-useful-life estimation are not possible with AI4I (C-MAPSS is the candidate
  for RUL later).
- **Heavy class imbalance.** 339 of 10,000 rows (3.39 %) are machine failures. By mode:
  TWF 46, HDF 115, PWF 95, OSF 98, RNF 19 (24 rows have more than one mode). These are
  counted from the file (`GET /api/v1/eda/failures`); UCI's prose gives different TWF and
  RNF counts, so trust the file.
- **Leakage.** `machine_failure` is (almost) the logical OR of the five failure-type
  flags. The flags must never be features for the machine-failure model.
- **Rule-generated failure modes.** Per the UCI description, HDF, PWF and OSF are
  deterministic rules on the sensor values (air/process temperature difference with
  speed, torque × angular speed as power, tool wear × torque by product type), TWF
  happens at 200–240 min of tool wear, and RNF is random (0.1 %). Features derived from
  the inputs (temperature difference, power, wear × torque) are legitimate and not
  leakage; the failure flags themselves are.
- **Label inconsistencies.** 18 rows have a failure-type flag but `machine_failure = 0`,
  and 9 rows have `machine_failure = 1` with no flag. Validation reports them as
  warnings; they are kept as published.

## Uploaded datasets

`POST /api/v1/datasets/upload` accepts CSVs with the same columns. Files that pass
validation are stored as `data/raw/uploads/<id>.csv`, where `<id>` is the first 16 hex
characters of the file's SHA-256.
