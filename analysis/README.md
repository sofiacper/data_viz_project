# Chicago Crime Visual Analytics: analysis

**Data Visualization** · Master's in Biomedical Engineering and Biophysics (MEEB) · Faculdade de Ciências da Universidade de Lisboa (FCUL) · 2026/27

How reported crime in Chicago varies across time and the 77 community areas in **2025**, and how it relates to neighbourhood characteristics and short-term rental listings.

## Data

| ID | Dataset | How it is obtained |
|---|---|---|
| D1 | Chicago crimes, 2025 ([Chicago Data Portal `ijzp-q8t2`](https://data.cityofchicago.org/d/ijzp-q8t2)) | automatic (notebook 01) |
| D2 | CMAP Community Data Snapshots 2026, community areas ([CMAP Data Hub](https://datahub.cmap.illinois.gov/datasets/CMAPGIS::community-data-snapshots-2026/about)) | manual → `data/raw/cmap_cds_cca.csv` (in the repo) |
| D3 | Community-area boundaries ([Chicago Data Portal `igwz-8jzy`](https://data.cityofchicago.org/d/igwz-8jzy)) | automatic (notebook 01) |
| D4 | Inside Airbnb, Chicago detailed listings, September 2026 ([insideairbnb.com](https://insideairbnb.com/get-the-data/)) | manual → `data/raw/listings.csv` (in the repo) |

## Licences and attribution

| Data | Licence / terms |
|---|---|
| D1 Crimes, D3 Boundaries | [City of Chicago Data Portal Terms of Use](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html): free public use, "as is", no warranty. Applications must show the disclaimers below. |
| D2 CMAP | No licence stated on the CMAP Data Hub; indicators mainly from the U.S. Census Bureau's American Community Survey (public domain). Credit: Chicago Metropolitan Agency for Planning. |
| D4 Inside Airbnb | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit: Inside Airbnb (insideairbnb.com). Changes: filtered to active short-term listings and aggregated per community area. |

**City of Chicago disclaimer** (must be shown in the dashboard):

> This site provides applications using data that has been modified for use from its original source, www.cityofchicago.org, the official website of the City of Chicago. The City of Chicago makes no claims as to the content, accuracy, timeliness, or completeness of any of the data provided at this site. The data provided at this site is subject to change at any time. It is understood that the data provided at this site is being used at one's own risk.

**Chicago Police Department disclaimer** (crime data):

> These crimes may be based upon preliminary information supplied to the Police Department by the reporting parties that have not been verified. The preliminary crime classifications may be changed at a later date based upon additional investigation and there is always the possibility of mechanical or human error. Therefore, the Chicago Police Department does not guarantee (either expressed or implied) the accuracy, completeness, timeliness, or correct sequencing of the information and the information should not be used for comparison purposes over time. The Chicago Police Department will not be responsible for any error or omission, or for the use of, or the results obtained from the use of this information.

Full citations (with retrieval dates) are in notebook 01, section ii.

## Notebooks (run in order)

| Notebook | Reads | Writes |
|---|---|---|
| `01_project_framing_and_data_understanding.ipynb` | downloads into `data/raw/` | — (findings and decisions) |
| `02_data_preparation_and_integration.ipynb` | `data/raw/` | `data/processed/` (clean, dashboard-ready) |
| `03_exploration_of_answers.ipynb` | `data/processed/` | quick exploration of RQ1–RQ6 before the dashboard |

`chicago_helpers.py` holds the shared rules (paths, loaders, crime categories, area-name fixes, colours) used by the notebooks and the Streamlit app. Change a rule there, then re-run notebook 02.

## Processed files (`data/processed/`)

| File | One row per | Use |
|---|---|---|
| `crimes_clean.parquet` | crime in 2025 (237,873) | any new aggregation, filters |
| `crime_points.parquet` | crime with coordinates (id, latitude, longitude) | point maps: join to `crimes_clean` on `id` |
| `monthly_area_category.parquet` | month × area × category | RQ1 |
| `hour_weekday_category.parquet` | category × weekday × hour (default times excluded) | RQ2 |
| `area_category.parquet` | area × category (counts, rates, shares) | RQ3–RQ6 |
| `area_profile.parquet` | community area (77): name, size, population, 6 CMAP indicators, crime total and rate, Airbnb density | RQ3–RQ6 |
| `airbnb_listings.parquet` | active short-term listing | RQ6 maps |
| `community_areas.geojson` | area polygon (community_area, geometry) | every map |

Full column lists are in the data dictionary at the end of notebook 02. Every file has no missing values and no duplicates, and each value is stored in one file only: join on `id` or `community_area` when needed (examples in the data dictionary). Text columns are stored as pandas `category`: group with `observed=True`. For maps, simplify the polygons first: `polygons.simplify(0.0003)`.

## How to run

1. `pip install -r requirements.txt` (or `%pip install --force-reinstall -r requirements.txt` in a notebook, then restart the kernel).
2. Run notebooks 01 → 02 → 03. All raw files are in the repo (`data/raw/`), so everyone uses the same download of 03/11/2026 (the City keeps updating crime records).
3. To work only on notebook 03 or the dashboard, nothing needs to run: the processed files are in the repo.

## Rules

- `data/raw/` is never edited by hand; only notebooks 01 and 02 read it.
- Notebook 03 and the app read only `data/processed/`.
- Aggregate first, then plot.
- Rates are per 1,000 residents (ACS 2020–2024 population); results are area-level associations, not causal effects.
