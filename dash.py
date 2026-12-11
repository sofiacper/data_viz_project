
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

# Page configuration
st.set_page_config(
    page_title="Chicago Crime Dashboard",
    layout="wide"
)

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


st.subheader("Explore the dashboard")

st.write(
    "Choose a question below to discover what the project investigates "
    "and which information you can explore."
)

with st.expander("1. How has crime changed from 2015 to 2025?"):
    st.markdown("""
<style>

/* Main expander container */
div[data-testid="stExpander"] {
    background: rgba(255, 255, 255, 0.13) !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 14px;
    margin-bottom: 14px;
    overflow: hidden;
}

/* Expander title */
div[data-testid="stExpander"] summary {
    background: rgba(255, 255, 255, 0.10) !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    padding: 16px;
    border-radius: 14px;
}

/* Text inside the title */
div[data-testid="stExpander"] summary p {
    color: black !important;
    font-weight: 600;
}

/* Expanded content */
div[data-testid="stExpander"] div[data-testid="stExpanderDetails"] {
    background: rgba(255, 255, 255, 0.13) !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    padding: 20px;
    border-radius: 0 0 14px 14px;
}

/* Text inside expanded content */
div[data-testid="stExpander"] div[data-testid="stMarkdownContainer"] p,
div[data-testid="stExpander"] div[data-testid="stMarkdownContainer"] li,
div[data-testid="stExpander"] div[data-testid="stMarkdownContainer"] strong {
    color: black !important;
}

</style>
""", unsafe_allow_html=True)
    st.markdown("""
    **Research question**

    How has crime evolved in Chicago over time, both overall and
    across different crime categories?

    **What can you explore?**
    - Changes in recorded crime over the years.
    - Differences between crime categories.
    - Which categories have increased or decreased.

    **How to interpret it**

    The analysis should distinguish changes in the number of recorded
    crimes from changes in crime rates. The time period depends on
    the years available in the dataset.
    """)

with st.expander("2. When does crime happen?"):
    st.markdown("""
    **Research question**

    Are crimes more common at certain hours, days of the week or months?
    Do these patterns differ by crime category?

    **What can you explore?**
    - Distribution of crimes by hour.
    - Differences between weekdays and weekends.
    - Monthly and seasonal patterns.
    - Temporal patterns for different crime categories.

    **How to interpret it**

    These patterns describe when crimes were recorded. They do not,
    by themselves, explain why crimes happen at those times.
    """)

with st.expander("3. How are poverty, unemployment and income related to crime?"):
    st.markdown("""
    **Research question**

    How do crime levels vary across Chicago community areas with
    different socioeconomic conditions?

    **What can you explore?**
    - Household income.
    - Unemployment.
    - Low-income households.
    - Education and housing indicators.
    - Associations between these indicators and crime.

    **Important distinction**

    The analysis identifies associations, not cause-and-effect
    relationships. A relationship between two indicators does not
    prove that one causes the other.
    """)

    st.markdown("#### How is poverty defined in this project?")

    st.write(
        "We use the percentage of households with annual income below "
        "$25,000 as a low-income indicator. This is a proxy for economic "
        "disadvantage, not an official poverty rate."
    )

    st.caption(
        "This measure does not account for household size or composition. "
        "It should therefore be interpreted as an approximate indicator."
    )

    st.page_link(
        "pages/3_Socioeconomic_Factors.py",
        label="Explore Socioeconomic Factors"
    )

with st.expander("4. Do crime patterns differ in more tourist-oriented areas?"):
    st.markdown("""
    **Research question**

    Are crime categories distributed differently in areas with
    higher concentrations of Airbnb accommodation?

    **What can you explore?**
    - Crime distribution across Chicago community areas.
    - Differences between crime categories by location.
    - Areas with higher and lower Airbnb listing density.

    **How to interpret it**

    Airbnb listing density is used as an indicator of accommodation
    concentration. It does not measure the actual number of tourists
    visiting an area, and it does not prove that tourism causes crime.
    """)

    st.page_link(
        "pages/6_Geospatial_Location.py",
        label="Explore Geospatial Location"
    )

st.divider()

st.caption(
    "The dashboard uses recorded crime data and area-level indicators. "
    "All results should be interpreted in light of the coverage and "
    "limitations of the underlying datasets."
)