"""Shared helpers for the Chicago Crime Visual Analytics project.

Used by the notebooks and later by the Streamlit app, so the rules
(paths, crime categories, area-name fixes) live in ONE place: if a rule changes,
it changes everywhere, and the notebooks and dashboard can never disagree.

Loading data is one line per dataset:
    crimes = H.load_crimes()        # downloads missing years, then reads them
    areas  = H.load_boundaries()
    cmap   = H.load_cmap()
Each loader downloads into data/raw/ only if the file is not there yet.
"""
from __future__ import annotations

import re
import time                    
from pathlib import Path       # file paths that work on Windows, Mac and Linux (no "\\" vs "/" problems)

import numpy as np             
import pandas as pd           
import requests                # downloads files from the internet (HTTP requests)
import geopandas as gpd

# ============================================================
# 1. Paths and project constants
# ============================================================
# Folder that contains THIS file. All other paths are built from it, so the project works wherever it is copied 
ROOT = Path(__file__).resolve().parent
DATA_RAW = ROOT / "data" / "raw"              # original downloads, never edited by hand
DATA_PROCESSED = ROOT / "data" / "processed"  # cleaned / aggregated files made by notebook 02 (read by the dashboard)
FIGURES = ROOT / "figures"                    # exported images for the report / slides

# Create the three folders if they do not exist yet. parents=True also creates "data/"; exist_ok=True means "no error if the folder is already there".
for _p in (DATA_RAW, DATA_PROCESSED, FIGURES):
    _p.mkdir(parents=True, exist_ok=True)

YEAR_MIN, YEAR_MAX = 2015, 2025      
N_COMMUNITY_AREAS = 77               
CRS_WGS84 = "EPSG:4326"              # coordinate system of normal latitude/longitude (GPS); all source data uses it
CRS_METRIC = "EPSG:26916"            # UTM zone 16N: coordinates in METRES. Needed to measure areas (km²) and distances
                                    
CHICAGO_LATLON = (41.8781, -87.6298) # city centre: where maps are centred and where weather is downloaded for.
#Rough rectangle around the city. Any crime point outside it is a data-entry error (e.g. latitude 36.6 = Tennessee).
CHICAGO_BBOX = dict(lat_min=41.6, lat_max=42.1, lon_min=-88.0, lon_max=-87.4)

PORTAL = "https://data.cityofchicago.org"   # Chicago Data Portal (runs on the "Socrata" platform)
SOURCES = {                          # each portal dataset has a short id; it appears in its web address
    "crimes": "ijzp-q8t2",           # Crimes - 2001 to Present
    "boundaries": "igwz-8jzy",       # Boundaries - Community Areas
    "cta_stops": "8pix-ypme",        # CTA 'L' stops (station locations)
    "cta_ridership": "5neh-572f",    # CTA 'L' station entries, daily totals
}


# ============================================================
# 2. Downloading: one generic function
# ============================================================
def download(url: str, path: Path, params: dict | None = None, retries: int = 3) -> Path:
    """Save url -> path, unless path already exists. Streams to disk and retries on timeouts."""
    path = Path(path)                # accept a plain string too
    if path.exists():                # already downloaded -> do nothing. This "cache" makes re-runs fast and offline,
        return path                  
    # Download into a temporary ".part" file first and rename it only at the end. If the download breaks halfway, no incomplete file is left with the real name (which would otherwise be "already downloaded" next time).
    tmp = path.with_suffix(path.suffix + ".part")
    for attempt in range(1, retries + 1):        # try up to 3 times: the portal sometimes times out under load, so basically overcompensate XD
        try:
            # stream=True: receive the file piece by piece instead of holding ~100 MB in memory at once.
            # timeout=(30, 900): wait max 30 s to connect, max 15 min between pieces of data.
            with requests.get(url, params=params, stream=True, timeout=(30, 900)) as r:
                r.raise_for_status()             # turn HTTP errors (404 not found, 500 server error) into an exception
                with open(tmp, "wb") as f:       # "wb" = write binary (raw bytes, exactly as received)
                    for chunk in r.iter_content(chunk_size=1 << 20):   # 1 << 20 = 1,048,576 bytes = 1 MB per piece
                        f.write(chunk)
            tmp.replace(path)                    # download finished: give the file its real name
            return path
        except requests.RequestException as e:   # any network problem (timeout, connection reset, HTTP error)
            print(f"  {path.name}: attempt {attempt}/{retries} failed ({e.__class__.__name__})")
            time.sleep(10 * attempt)             # wait 10 s, then 20 s, then 30 s before retrying
    raise RuntimeError(f"Could not download {path.name}. Try again later or download it by hand.")

#Basically, web scrapping can be a pain depending on the website, so this function guarantees that the download is successful or raises an error after a few attempts. It also avoids re-downloading files that already exist, which is useful for large datasets. :))

def portal_csv(dataset: str, path: Path, **params) -> Path:
    """Download a Chicago Data Portal dataset (or a filtered part of it) as CSV."""
    # By default the portal API returns only 1,000 rows. A very high $limit gets everything in ONE request
    # (no paging: the old 50,000-row pages meant ~6 requests per year and 6 chances to time out).
    params.setdefault("$limit", 5_000_000)
    # "/resource/<id>.csv" is the portal's API address; params become "?$where=...&$limit=..." in the URL.
    return download(f"{PORTAL}/resource/{SOURCES[dataset]}.csv", path, params)


# ============================================================
# 3. Loaders: one per dataset
# ============================================================
def load_crimes(years=range(YEAR_MIN, YEAR_MAX + 1)) -> pd.DataFrame:
    """All crimes for the given years. One parquet file per year in data/raw/."""
    frames = []                                  # one table per year, glued together at the end
    for y in years:
        # Why PARQUET instead of CSV: ~5x smaller on disk, ~10x faster to read, and it stores column types
        # (dates, numbers, True/False), so not re-guessed from text every time (as pandas does).
        pq = DATA_RAW / f"crimes_{y}.parquet"
        if not pq.exists():
            print(f"{y}: downloading ...")
            # $where filters on the server, so we only download that year's rows.
            # "between ... and ..." includes both ends: 1 Jan 00:00:00 to 31 Dec 23:59:59.
            csv = portal_csv("crimes", DATA_RAW / f"crimes_{y}.csv",
                             **{"$where": f"date between '{y}-01-01T00:00:00' and '{y}-12-31T23:59:59'"})
            # low_memory=False: read the whole file before deciding column types (avoids "mixed types" warnings).
            pd.read_csv(csv, low_memory=False).to_parquet(pq, index=False)  
            csv.unlink()                         # delete the CSV: the parquet has the same data
        frames.append(pd.read_parquet(pq))
    crimes = snake_case_columns(pd.concat(frames, ignore_index=True))
    # The API gives dates as text "2015-01-31T13:45:00.000". Convert to real datetimes so we can extract
    # year/month/hour and sort by time. errors="coerce": unreadable values become NaT (missing) instead of crashing.
    crimes["date"] = pd.to_datetime(crimes["date"], format="ISO8601", errors="coerce")
    print(f"crimes: {len(crimes):,} rows, {crimes['date'].min():%Y-%m-%d} to {crimes['date'].max():%Y-%m-%d}")
    return crimes


def load_boundaries():
    """77 community-area polygons as a GeoDataFrame with `community_area` (int) and `area_name`."""
    path = download(f"{PORTAL}/api/views/{SOURCES['boundaries']}/rows.csv?accessType=DOWNLOAD",
                    DATA_RAW / "community_areas.csv")
    df = snake_case_columns(pd.read_csv(path))
    # Keep only what we need, with clear names: the area number (used to join with crimes), its name
    # (used to join with CMAP and Airbnb) and the geometry.
    areas = gpd.GeoDataFrame(
        {"community_area": pd.to_numeric(df["area_numbe"]).astype(int),
         "area_name": df["community"].str.title()},           # "LAKE VIEW" -> "Lake View" (nicer in charts)
        geometry=gpd.GeoSeries.from_wkt(df["the_geom"]),       # turn the WKT text into real shapes
        crs=CRS_WGS84,                                         # tell geopandas these are lat/lon coordinates
    ).sort_values("community_area", ignore_index=True)        # order 1..77, so we alwasy know which is which
    print(f"boundaries: {len(areas)} polygons")
    return areas


def load_cmap() -> pd.DataFrame:
    """CMAP Community Data Snapshots 2026, Chicago community areas table (manual download)."""
    path = DATA_RAW / "cmap_cds_cca.csv" #Downloaded by hand, easier.
    if not path.exists():
        raise FileNotFoundError(
            "Download the Chicago Community Areas (CCA) table from "
            "https://datahub.cmap.illinois.gov/datasets/CMAPGIS::community-data-snapshots-2026/about "
            "and save it as data/raw/cmap_cds_cca.csv")
    cmap = snake_case_columns(pd.read_csv(path, low_memory=False))
    # "geoid" is the community-area number (checked in Notebook 01), so CMAP joins by number, not by name.
    cmap = cmap.rename(columns={"geoid": "community_area"})
    print(f"cmap: {cmap.shape[0]} rows x {cmap.shape[1]} columns")
    return cmap


def load_weather() -> pd.DataFrame:
    """Daily Chicago weather (Open-Meteo archive, ERA5), 2015-2025."""
    # Open-Meteo is a free weather API (no account needed). Parameters:
    #  - models=era5: one consistent historical model for the whole period (a reanalysis: model + observations).
    #    (ERA5-Land was tried first, but it returns empty precipitation and snowfall.)
    #  - timezone=America/Chicago: days start at local midnight, like the crime dates
    #  - daily=...: the variables we want, one value per day
    path = download("https://archive-api.open-meteo.com/v1/archive", DATA_RAW / "weather_daily.csv", {
        "latitude": CHICAGO_LATLON[0], "longitude": CHICAGO_LATLON[1], "models": "era5",
        "start_date": f"{YEAR_MIN}-01-01", "end_date": f"{YEAR_MAX}-12-31",
        "timezone": "America/Chicago", "format": "csv",
        "daily": "temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum",
    })
    weather = pd.read_csv(path, skiprows=3) #skip first 3 rows of metadata, keep only the table
    weather.columns = [c.split(" (")[0] for c in weather.columns] #remove units from column names
    weather = weather.rename(columns={"time": "date"})       # same column name as in the crime data
    weather["date"] = pd.to_datetime(weather["date"])        
    print(f"weather: {len(weather):,} days")
    return weather


def load_cta():
    """(stops, daily_entries) for CTA 'L' stations."""
    stops = snake_case_columns(pd.read_csv(portal_csv("cta_stops", DATA_RAW / "cta_stops.csv")))
    # Daily entries per station: the full history starts in 2001, so filter on the server to our period only.
    rides = snake_case_columns(pd.read_csv(portal_csv(
        "cta_ridership", DATA_RAW / "cta_daily_entries.csv",
        **{"$where": f"date between '{YEAR_MIN}-01-01T00:00:00' and '{YEAR_MAX}-12-31T23:59:59'"})))
    rides["date"] = pd.to_datetime(rides["date"], format="ISO8601")
    # Stop coordinates come as text like "\n, \n(41.857908, -87.669147)": take the two numbers inside the brackets.
    stops[["latitude", "longitude"]] = stops["location"].str.extract(r"\(([-\d.]+),\s*([-\d.]+)\)").astype(float)
    print(f"cta: {stops['map_id'].nunique()} stations, {len(rides):,} station-days")
    return stops, rides                         


def load_airbnb() -> pd.DataFrame | None:
    """Inside Airbnb listings (manual download). Returns None if the file is not there."""
    path = DATA_RAW / "listings.csv"   # detailed listings file from insideairbnb.com, saved uncompressed
    if not path.exists():
        print("airbnb: not downloaded (optional) - skipped")
        return None
    listings = pd.read_csv(path, low_memory=False)
    # Price is stored as text like "$1,250.00". Remove "$" and "," with a regular expression ([$,] = either
    # character), then convert to a number.
    listings["price"] = pd.to_numeric(listings["price"].astype(str).str.replace(r"[$,]", "", regex=True),
                                      errors="coerce")
    print(f"airbnb: {len(listings):,} listings")
    return listings


# ============================================================
# 4. Small cleaning / checking helpers
# ============================================================
def snake_case_columns(df: pd.DataFrame) -> pd.DataFrame:
    """'Community Area' / 'COMMUNITY AREA' -> 'community_area'."""
    # Forcing one style (lower case, underscores) means the code works with either.
    df = df.copy()                               
    # For each name: strip spaces, lower case, replace every run of non-letters/digits with "_", trim "_" at the ends.
    df.columns = [re.sub(r"[^0-9a-z]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    return df


def missing_report(df: pd.DataFrame) -> pd.DataFrame:
    """Missing count / % and number of unique values per column."""
    return pd.DataFrame({
        "dtype": df.dtypes.astype(str),          
        "n_missing": df.isna().sum(),            
        "pct_missing": (100 * df.isna().mean()).round(2),  
        "n_unique": df.nunique(),            
    }).sort_values("pct_missing", ascending=False)   # most incomplete columns first


def out_of_bbox(lat: pd.Series, lon: pd.Series) -> pd.Series:
    """True where coordinates exist but fall outside Chicago's bounding box."""
    b = CHICAGO_BBOX
    # True when both latitude and longitude are inside the rectangle (between() includes the limits).
    inside = lat.between(b["lat_min"], b["lat_max"]) & lon.between(b["lon_min"], b["lon_max"])
    # Only flag rows that HAVE coordinates; missing coordinates are counted separately, not as "outside".
    return lat.notna() & lon.notna() & ~inside



# ============================================================
# 5. Crime types -> project categories (not official CPD categories)
# ============================================================
# Labels that mean the same thing but were written differently over the years.
# Left = old/variant label, right = label we use everywhere.
PRIMARY_TYPE_RENAMES = {
    "CRIM SEXUAL ASSAULT": "CRIMINAL SEXUAL ASSAULT",   # renamed by the city in 2019
    "NON - CRIMINAL": "NON-CRIMINAL",                   # spelling variants of the same label
    "NON-CRIMINAL (SUBJECT SPECIFIED)": "NON-CRIMINAL",
}

# ~33 primary types are too many to compare in charts, so we group them into 9 categories.
# This grouping is OUR analytical choice (document it as such), not an official police classification.
CRIME_CATEGORIES = {
    "Violence & person-related": ["HOMICIDE", "ASSAULT", "BATTERY", "ROBBERY", "CRIMINAL SEXUAL ASSAULT",
                                  "KIDNAPPING", "HUMAN TRAFFICKING", "INTIMIDATION", "STALKING", "SEX OFFENSE"],
    "Theft": ["THEFT"],                              # kept alone: by far the largest type, and central to the Airbnb question
    "Burglary & vehicle theft": ["BURGLARY", "MOTOR VEHICLE THEFT"],
    "Damage & trespass": ["CRIMINAL DAMAGE", "CRIMINAL TRESPASS", "ARSON"],
    "Drug offences": ["NARCOTICS", "OTHER NARCOTIC VIOLATION"],
    "Weapons": ["WEAPONS VIOLATION", "CONCEALED CARRY LICENSE VIOLATION"],
    "Fraud & deception": ["DECEPTIVE PRACTICE"],
    "Vice & licensing": ["PROSTITUTION", "OBSCENITY", "PUBLIC INDECENCY", "GAMBLING", "LIQUOR LAW VIOLATION"],
    "Public order & other": ["PUBLIC PEACE VIOLATION", "INTERFERENCE WITH PUBLIC OFFICER",
                             "OFFENSE INVOLVING CHILDREN", "OTHER OFFENSE", "NON-CRIMINAL", "RITUALISM"],
}
CATEGORY_ORDER = list(CRIME_CATEGORIES)          # fixed order of categories for legends and charts
# Reverse lookup {"THEFT": "Theft", "BURGLARY": "Burglary & vehicle theft", ...} so each type maps in one step.
_TYPE_TO_CATEGORY = {t: cat for cat, types in CRIME_CATEGORIES.items() for t in types}


def harmonise_primary_type(s: pd.Series) -> pd.Series:
    """Fix labels that were renamed or spelled differently over the years."""
    # "string" type, remove leading/trailing spaces, upper case, then apply the renames above.
    return s.astype("string").str.strip().str.upper().replace(PRIMARY_TYPE_RENAMES)


def categorise(primary_type: pd.Series) -> pd.Series:
    """Harmonised primary type -> project category ('UNMAPPED' if not in the table)."""
    # Harmonise first, then look each type up in the table. Types not in the table get NaN from .map(),
    # which we replace with "UNMAPPED" so they show up in counts instead of quietly disappearing.
    return harmonise_primary_type(primary_type).map(_TYPE_TO_CATEGORY).fillna("UNMAPPED")


# ============================================================
# 6. Time features
# ============================================================
def add_time_features(df: pd.DataFrame, col: str = "date") -> pd.DataFrame:
    """Calendar features + flags for default-looking timestamps (flagged, not removed)."""
    d = df[col]                                  # the datetime column; ".dt" gives access to its parts
    midnight = (d.dt.hour == 0) & (d.dt.minute == 0)        # exactly 00:00 (computed once, used 3 times below)
    noon = (d.dt.hour == 12) & (d.dt.minute == 0)           # exactly 12:00
    # .assign() returns a copy of the table with these extra columns added.
    return df.assign(
        year=d.dt.year, month=d.dt.month, hour=d.dt.hour,
        weekday=d.dt.dayofweek,                  # 0 = Monday ... 6 = Sunday (numbers sort correctly in charts)
        weekday_name=d.dt.day_name(),            # "Monday" ... (readable labels)
        is_weekend=d.dt.dayofweek >= 5,          # Saturday (5) or Sunday (6)
        year_month=d.dt.to_period("M").dt.to_timestamp(),   # first day of the month, e.g. 2020-03-01: for monthly series
        ts_midnight=midnight,
        ts_noon=noon,
        # 1st of the month AT 00:00: typical "date unknown, only the month is known" default.
        # (Just "day == 1" would flag ~3% of all records by pure chance.)
        ts_first_of_month=(d.dt.day == 1) & midnight,
        ts_suspicious=midnight | noon,           # any default-looking time -> exclude from hour-of-day charts
    )


# ============================================================
# 7. Community-area names (files spell them differently)
# ============================================================
# Known spelling differences between datasets. Left = variant (after normalising), right = official name.
AREA_NAME_ALIASES = {
    "OHARE": "O HARE", "LAKEVIEW": "LAKE VIEW", "MONTCLAIRE": "MONTCLARE",
    "WASHINGTON HEIGHT": "WASHINGTON HEIGHTS", "THE LOOP": "LOOP",
}


def normalise_area_name(s: pd.Series) -> pd.Series:
    """Make names comparable: 'O'Hare' / 'OHARE' / ' o hare ' -> 'O HARE'."""
    s = (s.astype("string").str.upper()
         .str.replace("'", " ", regex=False)               # apostrophe -> space ("O'HARE" -> "O HARE")
         .str.replace(r"[^A-Z0-9 ]", "", regex=True)       # drop any other punctuation
         .str.replace(r"\s+", " ", regex=True)             # collapse repeated spaces into one
         .str.strip())                                     # no spaces at the ends
    return s.replace(AREA_NAME_ALIASES)                    # then fix the known spelling differences


def match_area_names(names: pd.Series, areas: pd.DataFrame) -> pd.DataFrame:
    """Map names to community-area numbers using the boundaries table. NaN = needs an alias above."""
    # Dictionary {normalised official name: area number} built from the boundaries table.
    lookup = dict(zip(normalise_area_name(areas["area_name"]), areas["community_area"]))
    # For each input name: its original spelling and the area number found (NaN if no match).
    # .values drops the index so the two columns line up row by row.
    return pd.DataFrame({"name": names.values, "community_area": normalise_area_name(names).map(lookup).values})


# ============================================================
# 8. Rates and plot defaults
# ============================================================
def per_1000(count, population):
    """Count per 1,000 residents (NaN where population is missing or 0)."""
    # Raw counts mostly reflect how many people live in an area; dividing by population makes areas comparable.
    # .where(p > 0) turns 0 or negative populations into NaN, so we never divide by zero.
    pop = pd.to_numeric(population, errors="coerce").where(lambda p: p > 0)
    return 1000 * pd.to_numeric(count, errors="coerce") / pop


# One fixed colour per category, used in EVERY chart and in the dashboard, so "Theft" is always blue.
# Colours are from the Okabe-Ito palette, which stays distinguishable for colour-blind readers.
CATEGORY_COLORS = {
    "Violence & person-related": "#D55E00", "Theft": "#0072B2", "Burglary & vehicle theft": "#E69F00",
    "Damage & trespass": "#CC79A7", "Drug offences": "#009E73", "Weapons": "#882255",
    "Fraud & deception": "#56B4E9", "Vice & licensing": "#999933", "Public order & other": "#777777",
    "UNMAPPED": "#000000",
}
PLOTLY_TEMPLATE = "plotly_white"                 # clean white background for all Plotly charts
