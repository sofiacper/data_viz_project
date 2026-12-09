
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px


# DASHBOARD BACKGROUND IMAGE

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] {
        background:
            linear-gradient(
                rgba(255, 255, 255, 0.65),
                rgba(255, 255, 255, 0.65)
            ),
            url("https://4kwallpapers.com/images/wallpapers/skyline-chicago-3840x2160-11209.jpg");

        background-size: cover;
        background-position: center 20%;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }
    /* Make all dashboard text black */
[data-testid="stAppViewContainer"] * {
    color: #000000 !important;
}
    </style>
    """,
    unsafe_allow_html=True
)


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


st.markdown(
    """
    <div style="
        background: rgba(255, 255, 255, 0.45);
        color: #000000;
        padding: 15px 20px;
        border-radius: 10px;
        border: 1px solid rgba(255, 255, 255, 0.35);
        backdrop-filter: blur(5px);
        font-size: 16px;
    ">
        Use the pages in the sidebar to explore the four analytical questions.
    </div>
    """,
    unsafe_allow_html=True
)


print("Number of categories:", crimes["category"].nunique())
print("Number of individual crime types:", crimes["primary_type"].nunique())

print("\nCategories:")
print(sorted(crimes["category"].unique()))

print("\nIndividual crime types:")
print(sorted(crimes["primary_type"].unique()))