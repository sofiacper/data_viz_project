
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px



# Page configuration
st.set_page_config(
    page_title="Chicago Crime Dashboard",
    page_icon="📊",
    layout="wide"
)

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "analysis" / "data" / "processed"

# Load prepared data
@st.cache_data
def load_data():
    crimes = pd.read_parquet(DATA_DIR / "crimes_clean.parquet")
    monthly = pd.read_parquet(DATA_DIR / "monthly_area_category.parquet")
    return crimes, monthly

crimes, monthly = load_data()

# Dashboard title
st.title("Chicago Crime Dashboard")
st.subheader("Crime patterns across Chicago in 2025")

st.write(
    "An interactive visual analysis of crime trends, "
    "temporal patterns, socioeconomic factors and location."
)

# Basic indicators
col1, col2, col3 = st.columns(3)

col1.metric("Total crime records", f"{len(crimes):,}")
col2.metric("Community areas", crimes["community_area"].nunique())
col3.metric("Crime categories", crimes["category"].nunique())

st.divider()

st.info(
    "Use the pages in the sidebar to explore the four analytical questions."
)

print("Number of categories:", crimes["category"].nunique())
print("Number of individual crime types:", crimes["primary_type"].nunique())

print("\nCategories:")
print(sorted(crimes["category"].unique()))

print("\nIndividual crime types:")
print(sorted(crimes["primary_type"].unique()))