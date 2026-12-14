# Chicago Crime Visual Analytics

**Beyond the Hotspots: Exploring the Temporal and Neighbourhood Dynamics of Reported Crime in Chicago**

**Data Visualization**, Master's in Biomedical Engineering and Biophysics (MEEB), Faculdade de Ciências da Universidade de Lisboa (FCUL), 2026/27
Sofia Pereira (56652), Diana (57524), Laura (55302)

How do reported crime patterns vary across time and Chicago's 77 community areas in **2025**, and how do these patterns relate to neighbourhood characteristics and short-term rental (Airbnb) listings?

The project has two parts: an **analysis notebook** (from the raw data to the explanation of every chart of the dashboard) and an interactive **Streamlit dashboard**.

---

## Research questions

| ID | Question |
|---|---|
| RQ1 | How much crime was recorded in 2025, of which types, and how did counts and composition change through the year? |
| RQ2 | When are different types of crime most frequently recorded, and how do their temporal rhythms differ? |
| RQ3 | Where are reported incidents concentrated, and are neighbourhood hotspots persistent through the year? |
| RQ4 | How are neighbourhood crime profiles associated with socioeconomic characteristics? |
| RQ5 | Are areas with greater short-term rental listing density associated with different crime profiles? |

---

## How to run

### 1. Install the packages (once)

You need Python 3.10, 3.11 or 3.12 (the project uses numpy 1.x, which does not install on newer versions). In a terminal, from the project folder (`data_viz_project/`):

```bash
pip install -r analysis/requirements.txt
```

(With Anaconda, activate your environment first, e.g. `conda activate base`, so the packages go into the Python you will use.)

### 2. Open the dashboard

From the project folder:

```bash
streamlit run Overview.py
```

The dashboard opens in your browser at `http://localhost:8501`, with its pages listed in the left sidebar. Stop it with `Ctrl + C` in the terminal. An internet connection is needed (some pages read their data from this GitHub repository, and the maps load their background tiles online).

### 3. Open the notebook

```bash
jupyter notebook analysis/chicago_crime_analysis.ipynb
```

(or open the file in VS Code) and run all cells (*Restart & Run All*). The notebook works offline: all raw data is in the repository.

| Part | Sections |
|---|---|
| **Part 1. Data understanding and preparation** | i. topic and motivation; ii. data sources, licences and data acquisition; iii. analytical questions; iv. data understanding (data-quality diagnostics); v. data preparation and integration (the files the dashboard reads) |
| **Part 2. Analysis and dashboard** | vi. exploratory visual analysis of each question; vii. computational analysis; viii. visualization development (every chart of the dashboard explained); ix. key findings and limitations; x. transition to the dashboard |

---

## Project structure

```
data_viz_project/
├── Overview.py                         dashboard home page
├── pages/                              the other dashboard pages
└── analysis/
    ├── chicago_crime_analysis.ipynb    the analysis notebook
    ├── chicago_helpers.py              paths, data loaders, crime categories and colours
    ├── requirements.txt
    └── data/
        ├── raw/                        original downloads (never edited by hand)
        └── processed/                  clean files written by the notebook and read by the dashboard
```

---

## Data

All raw files are included in `analysis/data/raw/`. If you need to get them again, these are the sources:

| ID | Dataset | File in `analysis/data/raw/` | Where to get it |
|---|---|---|---|
| D1 | Chicago crimes, 2025 | `crimes_2025.parquet` | [Chicago Data Portal, Crimes - 2001 to Present (`ijzp-q8t2`)](https://data.cityofchicago.org/d/ijzp-q8t2): filter *Date* to 2025, export as CSV (we saved it as parquet: ~5× smaller) |
| D2 | CMAP Community Data Snapshots 2026, community areas | `cmap_cds_cca.csv` | [CMAP Data Hub](https://datahub.cmap.illinois.gov/datasets/CMAPGIS::community-data-snapshots-2026/about): Chicago community areas (CCA) table |
| D3 | Community-area boundaries | `community_areas.csv` | [Chicago Data Portal, Boundaries - Community Areas (`igwz-8jzy`)](https://data.cityofchicago.org/d/igwz-8jzy): export as CSV |
| D4 | Inside Airbnb, Chicago detailed listings (19-20 September 2026) | `listings.csv` | [Inside Airbnb, Get the Data](https://insideairbnb.com/get-the-data/): Chicago, detailed `listings.csv.gz`, uncompressed |

The crime, CMAP and boundary files were downloaded on 03/11/2026. The City keeps updating crime records, so a new download would give slightly different numbers. The processed files are described column by column in the data dictionary of the notebook (end of section v).

### Licences and attribution

| Data | Licence / terms |
|---|---|
| D1 Crimes, D3 Boundaries | [City of Chicago Data Portal Terms of Use](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html): free public use, "as is", no warranty; applications using the data must show the City's disclaimer. |
| D2 CMAP | No licence stated on the CMAP Data Hub; indicators mainly from the U.S. Census Bureau's American Community Survey (public domain). Credit: Chicago Metropolitan Agency for Planning. |
| D4 Inside Airbnb | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit: Inside Airbnb (insideairbnb.com). Changes: filtered to active short-term listings and aggregated per community area. |

The wording of the City of Chicago and Chicago Police Department disclaimers and the full citations, with retrieval dates, are in the notebook (section ii).

---

## Notes

- Rates are per 1,000 residents (ACS 2020-2024 population).
- Results describe **reported** crime, not all crime, and are area-level associations, not causal effects.
