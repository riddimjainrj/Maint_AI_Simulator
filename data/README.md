# data/

Datasets are **not committed** to git (size and licensing). Only this README and
`.gitkeep` placeholders are tracked; `.gitignore` excludes everything else here.

| Folder | Contents |
| --- | --- |
| `raw/` | Original downloads, unmodified (e.g. public predictive-maintenance datasets). |
| `processed/` | Cleaned, validated and feature-engineered outputs produced by scripts. |
| `sample/` | Small extracts for local demos and tests. Still not committed by default; share via the team drive or regenerate with a script. |

Document each dataset you use (source URL, licence, download date, how to fetch it)
in `docs/datasets.md` when it is added, so anyone can reproduce the folder.
