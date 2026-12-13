
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Overview | Chicago Crime Dashboard",
    layout="wide"
)

# --------------------------------------------------
# DASHBOARD BACKGROUND
# --------------------------------------------------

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

    [data-testid="stAppViewContainer"] * {
        color: #000000 !important;
    }

    /* Expander styling */
    div[data-testid="stExpander"] {
        background: rgba(255, 255, 255, 0.13) !important;
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border: 1px solid rgba(255, 255, 255, 0.25);
        border-radius: 14px;
        margin-bottom: 14px;
        overflow: hidden;
    }

    div[data-testid="stExpander"] summary {
        background: rgba(255, 255, 255, 0.10) !important;
        padding: 16px;
        border-radius: 14px;
    }

    div[data-testid="stExpander"] summary p {
        color: black !important;
        font-weight: 600;
    }

    div[data-testid="stExpander"] div[data-testid="stExpanderDetails"] {
        background: rgba(255, 255, 255, 0.13) !important;
        padding: 20px;
        border-radius: 0 0 14px 14px;
    }

    div[data-testid="stExpander"] div[data-testid="stMarkdownContainer"] p,
    div[data-testid="stExpander"] div[data-testid="stMarkdownContainer"] li,
    div[data-testid="stExpander"] div[data-testid="stMarkdownContainer"] strong {
        color: black !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# --------------------------------------------------
# PROJECT PATHS AND DATA
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "analysis" / "data" / "processed"


@st.cache_data
def load_data():
    crimes = pd.read_parquet(DATA_DIR / "crimes_clean.parquet")
    monthly = pd.read_parquet(DATA_DIR / "monthly_area_category.parquet")
    return crimes, monthly


crimes, monthly = load_data()

# --------------------------------------------------
# DASHBOARD INTRODUCTION
# --------------------------------------------------

st.title("Chicago Crime Dashboard")

st.subheader("Crime patterns across Chicago in 2025")

st.write(
    "An interactive visual analysis of crime trends, temporal "
    "patterns, geographical distribution and socioeconomic factors."
)

# --------------------------------------------------
# BASIC INDICATORS
# --------------------------------------------------

col1, col2, col3 = st.columns(3)

col1.metric("Total crime records", f"{len(crimes):,}")
col2.metric("Community areas", crimes["community_area"].nunique())
col3.metric("Crime categories", crimes["category"].nunique())

st.divider()

# --------------------------------------------------
# EXPLORE THE DASHBOARD
# --------------------------------------------------

st.subheader("Explore the dashboard")

st.write(
    "Explore the research questions guiding this project "
    "and discover the interactive visualisations available."
)

# RQ1
with st.expander(
    "How much crime was recorded in 2025, of which types, "
    "and how did counts and composition change through the year?"
):
    st.markdown("""
    **Research question**

    How much crime was recorded in 2025, of which types, and how did
    counts and composition change through the year?

    **What can you explore?**
    - Total recorded crime during 2025.
    - Differences between crime categories.
    - Monthly changes in crime counts.
    - Changes in the composition of recorded crime throughout the year.

    **How to interpret it**

    Absolute counts represent the number of recorded incidents.
    Crime composition represents each category's share of the total.
    These are different measures and should not be confused.
    """)

    st.page_link(
        "pages/5_Temporal Patterns.py",
        label="Explore Crime Trends"
    )


# RQ2
with st.expander(
    "When are different types of crime most frequently recorded, "
    "and how do their temporal rhythms differ?"
):
    st.markdown("""
    **Research question**

    When are different types of crime most frequently recorded,
    and how do their temporal rhythms differ?

    **What can you explore?**
    - Distribution of crime across the 24 hours of the day.
    - Differences between weekdays and weekends.
    - Monthly patterns throughout 2025.
    - Comparison of temporal rhythms across crime categories.
    - Combined hour-by-weekday patterns.

    **How to interpret it**

    The charts describe when crimes were recorded.
    They do not necessarily establish the exact time an incident occurred.
    Some records with default-looking timestamps are excluded
    from the hourly analysis.
    """)

    st.page_link(
        "pages/5_Temporal Patterns.py",
        label="Explore Temporal Patterns"
    )


# RQ3
with st.expander(
    "Where are reported incidents concentrated, "
    "and are neighbourhood hotspots persistent through the year?"
):
    st.markdown("""
    **Research question**

    Where are reported incidents concentrated, and are neighbourhood
    hotspots persistent through the year?

    **What can you explore?**
    - Geographical distribution of reported crime.
    - Differences between Chicago community areas.
    - Spatial concentration of different crime categories.
    - Changes in geographical concentration across months.

    **How to interpret it**

    A hotspot represents an area with a relatively high concentration
    of recorded incidents. Counts and population-normalised rates
    measure different things.
    """)

    st.page_link(
        "pages/7_Geotemporal Patterns.py",
        label="Explore Geographic Patterns"
    )


# RQ4
with st.expander(
    "How are neighbourhood crime profiles associated "
    "with socioeconomic characteristics?"
):
    st.markdown("""
    **Research question**

    How are neighbourhood crime profiles associated with
    socioeconomic characteristics?

    **What can you explore?**
    - Household income.
    - Unemployment.
    - Low-income households.
    - Education and housing indicators.
    - Associations between socioeconomic indicators and crime profiles.
    - Differences between Chicago community areas.

    **How to interpret it**

    The analysis identifies associations, not cause-and-effect
    relationships. A relationship between two indicators does not
    prove that one causes the other.
    """)

    st.markdown("#### How is poverty defined in this project?")

    st.write(
        "The project uses the percentage of households with annual "
        "income below $25,000 as a low-income indicator. This is a "
        "proxy for economic disadvantage, not an official poverty rate."
    )

    st.caption(
        "This measure does not account for household size or composition."
    )

    st.page_link(
        "pages/4_Socioeconomic_Factors.py",
        label="Explore Socioeconomic Factors"
    )


# RQ5
with st.expander(
    "Do community areas form distinct groups according "
    "to their crime composition, and how do these groups compare?"
):
    st.markdown("""
    **Research question**

    Do community areas form distinct groups according to their crime
    composition, and how do these groups compare?

    **How to interpret it**

    Clusters represent similarities in crime profiles.
    They are analytical groupings and should not be interpreted
    as official neighbourhood classifications.
    """)

    st.info(
        "This research question does not currently have a dedicated "
        "interactive page in the dashboard."
    )


# RQ6
with st.expander(
    "Are areas with greater short-term rental listing density "
    "associated with different crime profiles?"
):
    st.markdown("""
    **Research question**

    Are areas with greater short-term rental listing density
    associated with different crime profiles?

    **What can you explore?**
    - Airbnb listing density across community areas.
    - Differences in crime profiles between areas.
    - Geographical patterns in short-term rental listings.

    **How to interpret it**

    Airbnb listing density is an indicator of accommodation
    concentration, not a direct measure of tourist numbers.
    An observed association does not establish that short-term
    rentals cause crime.
    """)

    st.page_link(
        "pages/3_Geographic_Patterns.py",
        label="Explore Geographic Patterns"
    )


# --------------------------------------------------
# METHODOLOGICAL NOTE
# --------------------------------------------------

st.divider()

st.caption(
    "The dashboard uses recorded crime data and area-level indicators. "
    "All results should be interpreted in light of the coverage "
    "and limitations of the underlying datasets."
)
