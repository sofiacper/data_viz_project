# Chicago Crime Visual Analytics: analysis

How reported crime in Chicago varies across time (2015–2025) and the 77 community areas, and how it relates to neighbourhood characteristics.

## Notebooks (run in order)

| Notebook | Brief sections | Reads | Writes |
|---|---|---|---|
| `01_project_framing_and_data_understanding.ipynb` | i–iv, data understanding | downloads into `data/raw/` | — |
| `02_data_preparation_and_integration.ipynb` | v | `data/raw/` | `data/processed/` (data contract) |
| `03_temporal_and_spatial_exploration.ipynb` | vi (RQ1–RQ3) | `data/processed/` | figures |
| `04_contextual_and_computational_analysis.ipynb` | vii (RQ4–RQ5) | `data/processed/` | `area_model_outputs.parquet` |
| `05_visual_analytics_design_and_findings.ipynb` | viii–x | notes from 03–04 | findings, app specification |

`chicago_helpers.py` holds the shared rules (paths, loaders, crime categories, area-name fixes, colours). It is used by the notebooks and the Streamlit app. Change a rule there, then re-run 02 onwards.

## How to run

1. `pip install -r requirements.txt` (or `%pip install --force-reinstall -r requirements.txt` in a notebook, then restart the kernel).
2. Two manual downloads:
   - CMAP Community Data Snapshots 2026, Chicago Community Areas table → `data/raw/cmap_cds_cca.csv`
   - *(only if RQ6 is kept)* Inside Airbnb Chicago detailed listings → `data/raw/listings.csv`
3. Run the notebooks 01 → 05. Everything else downloads automatically the first time.
4. Before submitting: `python merge_notebooks.py` builds the single `analysis.ipynb` the brief asks for.

## Rules

- `data/raw/` is never edited by hand; only Notebook 02 reads it.
- Notebooks 03–05 and the app read only `data/processed/`. File names and columns follow the data contract in the game plan; announce any change to the group.
- Aggregate first, then plot: never pass the 2.8 M incidents to a chart.
- Rates are per 1,000 residents per year; results are area-level associations, not causal effects.
