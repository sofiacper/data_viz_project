"""Shared helpers for the Chicago Crime Visual Analytics notebook: paths, data loaders,
cleaning rules, crime categories and colours, kept in one place."""
import re
from pathlib import Path

import pandas as pd
import geopandas as gpd
import plotly.graph_objects as go
import plotly.io as pio

# ============================================================
# 1. Paths and constants
# ============================================================
ROOT = Path(__file__).resolve().parent
DATA_RAW = ROOT / "data" / "raw"                # original downloads, never edited by hand
DATA_PROCESSED = ROOT / "data" / "processed"    # files written by the notebook and read by the dashboard
DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

YEAR = 2025                    # analysis period: the last complete year
CRS_WGS84 = "EPSG:4326"        # latitude/longitude, used by all source data
CRS_METRIC = "EPSG:26916"      # UTM zone 16N (metres), to measure areas in km²
CHICAGO_BBOX = dict(lat_min=41.6, lat_max=42.1, lon_min=-88.0, lon_max=-87.4)   # points outside are errors

SOURCES = {
    "crimes_2025.parquet": "https://data.cityofchicago.org/d/ijzp-q8t2 (Crimes - 2001 to Present, filtered to 2025, saved as parquet)",
    "cmap_cds_cca.csv": "https://datahub.cmap.illinois.gov/datasets/CMAPGIS::community-data-snapshots-2026/about (Chicago community areas table)",
    "community_areas.csv": "https://data.cityofchicago.org/d/igwz-8jzy (Boundaries - Community Areas, CSV export)",
    "listings.csv": "https://insideairbnb.com/get-the-data/ (Chicago, detailed listings, uncompressed)",
}


def raw_file(name):
    """Path of a raw file, with a clear error (and the source link) if it is missing."""
    path = DATA_RAW / name
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Download it from {SOURCES[name]} and save it as data/raw/{name}")
    return path


# ============================================================
# 2. Loaders
# ============================================================
def load_crimes():
    """All reported crimes in 2025 (D1)."""
    crimes = snake_case_columns(pd.read_parquet(raw_file("crimes_2025.parquet")))
    crimes["date"] = pd.to_datetime(crimes["date"], format="ISO8601", errors="coerce")
    print(f"crimes: {len(crimes):,} rows, {crimes['date'].min():%Y-%m-%d} to {crimes['date'].max():%Y-%m-%d}")
    return crimes


def load_boundaries():
    """The 77 community-area polygons (D3), with `community_area` (int) and `area_name`."""
    df = snake_case_columns(pd.read_csv(raw_file("community_areas.csv")))
    areas = gpd.GeoDataFrame(
        {"community_area": pd.to_numeric(df["area_numbe"]).astype(int),
         "area_name": df["community"].str.title()},          # "LAKE VIEW" -> "Lake View"
        geometry=gpd.GeoSeries.from_wkt(df["the_geom"]),
        crs=CRS_WGS84,
    ).sort_values("community_area", ignore_index=True)
    print(f"boundaries: {len(areas)} polygons")
    return areas


def load_cmap():
    """CMAP Community Data Snapshots 2026, Chicago community areas table (D2)."""
    cmap = snake_case_columns(pd.read_csv(raw_file("cmap_cds_cca.csv"), low_memory=False))
    cmap = cmap.rename(columns={"geoid": "community_area"})    # geoid is the community-area number (section v.G)
    print(f"cmap: {cmap.shape[0]} rows x {cmap.shape[1]} columns")
    return cmap


def load_airbnb():
    """Inside Airbnb listings, Chicago, detailed file (D4)."""
    listings = pd.read_csv(raw_file("listings.csv"), low_memory=False)
    # Price is text like "$1,250.00": remove "$" and "," and convert to a number
    listings["price"] = pd.to_numeric(listings["price"].astype(str).str.replace(r"[$,]", "", regex=True),
                                      errors="coerce")
    print(f"airbnb: {len(listings):,} listings")
    return listings


# ============================================================
# 3. Cleaning and checking
# ============================================================
def snake_case_columns(df):
    """'Community Area' -> 'community_area'."""
    df = df.copy()
    df.columns = [re.sub(r"[^0-9a-z]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    return df


def missing_report(df):
    """Missing values (count and %) and number of unique values per column."""
    return pd.DataFrame({
        "dtype": df.dtypes.astype(str),
        "n_missing": df.isna().sum(),
        "pct_missing": (100 * df.isna().mean()).round(2),
        "n_unique": df.nunique(),
    }).sort_values("pct_missing", ascending=False)


def out_of_bbox(lat, lon):
    """True where coordinates exist but fall outside Chicago's bounding box."""
    b = CHICAGO_BBOX
    inside = lat.between(b["lat_min"], b["lat_max"]) & lon.between(b["lon_min"], b["lon_max"])
    return lat.notna() & lon.notna() & ~inside


# ============================================================
# 4. Crime types -> project categories (our own grouping, not an official one)
# ============================================================
CRIME_CATEGORIES = {
    "Violence & person-related": ["HOMICIDE", "ASSAULT", "BATTERY", "ROBBERY", "CRIMINAL SEXUAL ASSAULT",
                                  "KIDNAPPING", "HUMAN TRAFFICKING", "INTIMIDATION", "STALKING", "SEX OFFENSE"],
    "Theft": ["THEFT"],
    "Burglary & vehicle theft": ["BURGLARY", "MOTOR VEHICLE THEFT"],
    "Damage & trespass": ["CRIMINAL DAMAGE", "CRIMINAL TRESPASS", "ARSON"],
    "Drug offences": ["NARCOTICS", "OTHER NARCOTIC VIOLATION"],
    "Weapons": ["WEAPONS VIOLATION", "CONCEALED CARRY LICENSE VIOLATION"],
    "Fraud & deception": ["DECEPTIVE PRACTICE"],
    "Vice & licensing": ["PROSTITUTION", "OBSCENITY", "PUBLIC INDECENCY", "GAMBLING", "LIQUOR LAW VIOLATION"],
    "Public order & other": ["PUBLIC PEACE VIOLATION", "INTERFERENCE WITH PUBLIC OFFICER",
                             "OFFENSE INVOLVING CHILDREN", "OTHER OFFENSE", "NON-CRIMINAL", "RITUALISM"],
}
CATEGORY_ORDER = list(CRIME_CATEGORIES)
_TYPE_TO_CATEGORY = {t: cat for cat, types in CRIME_CATEGORIES.items() for t in types}


def harmonise_primary_type(s):
    """Crime-type labels in upper case and without stray spaces."""
    return s.astype("string").str.strip().str.upper()


def categorise(primary_type):
    """Crime type -> project category ('UNMAPPED' if the type is not in CRIME_CATEGORIES)."""
    return harmonise_primary_type(primary_type).map(_TYPE_TO_CATEGORY).fillna("UNMAPPED")


# ============================================================
# 5. Time features
# ============================================================
def add_time_features(df, col="date"):
    """Month, hour, weekday (0 = Monday) and flags for default-looking times (flagged, not removed)."""
    d = df[col]
    midnight = (d.dt.hour == 0) & (d.dt.minute == 0)
    noon = (d.dt.hour == 12) & (d.dt.minute == 0)
    return df.assign(
        month=d.dt.month, hour=d.dt.hour, weekday=d.dt.dayofweek,
        ts_midnight=midnight,
        ts_noon=noon,
        ts_first_of_month=(d.dt.day == 1) & midnight,     # only the month is known
        ts_suspicious=midnight | noon,                    # left out of hour-of-day charts
    )


# ============================================================
# 6. Community-area names (spelled differently in each file)
# ============================================================
AREA_NAME_ALIASES = {
    "OHARE": "O HARE", "LAKEVIEW": "LAKE VIEW", "MONTCLAIRE": "MONTCLARE",
    "WASHINGTON HEIGHT": "WASHINGTON HEIGHTS", "THE LOOP": "LOOP",
}


def normalise_area_name(s):
    """Comparable names: "O'Hare" / "OHARE" / " o hare " -> "O HARE"."""
    s = (s.astype("string").str.upper()
         .str.replace("'", " ", regex=False)
         .str.replace(r"[^A-Z0-9 ]", "", regex=True)
         .str.replace(r"\s+", " ", regex=True)
         .str.strip())
    return s.replace(AREA_NAME_ALIASES)


# ============================================================
# 7. Colours
# ============================================================
# One colour per category (Okabe-Ito palette, readable by colour-blind readers)
CATEGORY_COLORS = {
    "Violence & person-related": "#D55E00", "Theft": "#0072B2", "Burglary & vehicle theft": "#E69F00",
    "Damage & trespass": "#CC79A7", "Drug offences": "#009E73", "Weapons": "#882255",
    "Fraud & deception": "#56B4E9", "Vice & licensing": "#999933", "Public order & other": "#777777",
    "UNMAPPED": "#000000",
}

# FCUL colours: the blue of the Ciências ULisboa logo and a light -> dark gradient
FCUL_BLUE = "#0c4da2"
FCUL_BLUES = ["#f2f6fc", "#a9c6ea", "#6f9edb", "#3d7cc9", "#0c4da2", "#072f66"]

pio.templates["fcul"] = go.layout.Template(
    layout=dict(colorway=[FCUL_BLUE, "#a9c6ea", "#072f66", "#6f9edb", "#3d7cc9"],
                colorscale=dict(sequential=FCUL_BLUES),
                title=dict(font=dict(color="#072f66", size=17)),
                font=dict(family="Helvetica, Arial, sans-serif")))
PLOTLY_TEMPLATE = "plotly_white+fcul"
