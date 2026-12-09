

import io
import requests
import pandas as pd
import streamlit as st
import plotly.express as px

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Socioeconomic Factors",
    page_icon="📊",
    layout="wide"
)

# --------------------------------------------------
# DATA SOURCE
# --------------------------------------------------

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "sofiacper/data_viz_project/"
    "crime_evolution_dash/analysis/data/processed/"
)

@st.cache_data
def load_profile():
    url = BASE_URL + "area_profile.parquet"
    response = requests.get(url, timeout=60)
    response.raise_for_status()

    return pd.read_parquet(io.BytesIO(response.content))


# --------------------------------------------------
# PAGE TITLE
# --------------------------------------------------

st.title("📊 Socioeconomic Factors")
st.subheader("Understanding the relationship between crime and socioeconomic conditions in Chicago")

st.markdown(
    """
    This page explores how crime levels vary across Chicago's
    community areas in relation to socioeconomic conditions.

    The analysis focuses on income, education and housing indicators.
    It examines associations between variables rather than
    assuming that socioeconomic conditions cause crime.
    """
)

st.divider()

# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

try:
    profile = load_profile()

except Exception as error:
    st.error("Unable to load the socioeconomic dataset.")
    st.exception(error)
    st.stop()


# --------------------------------------------------
# DATA VALIDATION
# --------------------------------------------------

required_columns = [
    "community_area",
    "crimes",
    "median_income"
]

missing_columns = [
    col for col in required_columns
    if col not in profile.columns
]

if missing_columns:
    st.error(
        "Missing required columns: "
        + ", ".join(missing_columns)
    )
    st.stop()


numeric_columns = [
    "crimes",
    "median_income",
    "rate_total",
    "population",
    "pct_no_high_school",
    "pct_vacant_housing"
]

for col in numeric_columns:
    if col in profile.columns:
        profile[col] = pd.to_numeric(
            profile[col],
            errors="coerce"
        )


if "area_name" not in profile.columns:
    profile["area_name"] = (
        "Community Area "
        + profile["community_area"].astype(str)
    )


# --------------------------------------------------
# KEY INDICATORS
# --------------------------------------------------

st.subheader("1. Socioeconomic overview")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Community areas",
    profile["community_area"].nunique()
)

col2.metric(
    "Total recorded crimes",
    f"{profile['crimes'].sum():,.0f}"
)

col3.metric(
    "Average median household income",
    f"${profile['median_income'].mean():,.0f}"
)

st.caption(
    "Income is the average of the community-area median income values. "
    "It is not the median income of all Chicago households."
)

st.divider()


# --------------------------------------------------
# CRIME MEASURE SELECTION
# --------------------------------------------------

st.subheader("2. Crime and income")

crime_options = ["crimes"]

if "rate_total" in profile.columns:
    crime_options.append("rate_total")

crime_measure = st.radio(
    "Choose the crime measure",
    crime_options,
    format_func=lambda x: (
        "Total recorded crimes"
        if x == "crimes"
        else "Crime rate (source dataset)"
    ),
    horizontal=True
)


# --------------------------------------------------
# CRIME VS INCOME
# --------------------------------------------------

income_data = profile.dropna(
    subset=["median_income", crime_measure]
)

fig_income = px.scatter(
    income_data,
    x="median_income",
    y=crime_measure,
    hover_name="area_name",
    hover_data=["community_area"],
    labels={
        "median_income": "Median household income ($)",
        "crimes": "Number of recorded crimes",
        "rate_total": "Crime rate (source dataset)"
    },
    title="Crime and median household income by community area"
)

st.plotly_chart(
    fig_income,
    use_container_width=True
)

st.caption(
    "Each point represents one Chicago community area. "
    "The chart shows an association, not a causal relationship."
)


# --------------------------------------------------
# EDUCATION
# --------------------------------------------------

st.divider()
st.subheader("3. Crime and education")

if "pct_no_high_school" in profile.columns:

    education_data = profile.dropna(
        subset=["pct_no_high_school", crime_measure]
    )

    fig_education = px.scatter(
        education_data,
        x="pct_no_high_school",
        y=crime_measure,
        hover_name="area_name",
        hover_data=["community_area"],
        labels={
            "pct_no_high_school":
                "Residents without high school education (%)",
            "crimes": "Number of recorded crimes",
            "rate_total": "Crime rate (source dataset)"
        },
        title="Crime and educational attainment"
    )

    st.plotly_chart(
        fig_education,
        use_container_width=True
    )

else:
    st.info("Education indicator is not available in this dataset.")


# --------------------------------------------------
# HOUSING
# --------------------------------------------------

st.divider()
st.subheader("4. Crime and housing conditions")

if "pct_vacant_housing" in profile.columns:

    housing_data = profile.dropna(
        subset=["pct_vacant_housing", crime_measure]
    )

    fig_housing = px.scatter(
        housing_data,
        x="pct_vacant_housing",
        y=crime_measure,
        hover_name="area_name",
        hover_data=["community_area"],
        labels={
            "pct_vacant_housing": "Vacant housing (%)",
            "crimes": "Number of recorded crimes",
            "rate_total": "Crime rate (source dataset)"
        },
        title="Crime and vacant housing by community area"
    )

    st.plotly_chart(
        fig_housing,
        use_container_width=True
    )

else:
    st.info("Housing vacancy indicator is not available.")


# --------------------------------------------------
# CORRELATION MATRIX
# --------------------------------------------------

st.divider()
st.subheader("5. Socioeconomic correlation matrix")

correlation_candidates = [
    "crimes",
    "rate_total",
    "median_income",
    "population",
    "pct_no_high_school",
    "pct_vacant_housing"
]

available_columns = [
    col for col in correlation_candidates
    if col in profile.columns
]

correlation_data = profile[available_columns].apply(
    pd.to_numeric,
    errors="coerce"
)

correlation = correlation_data.corr(
    method="spearman"
)

fig_corr = px.imshow(
    correlation,
    text_auto=".2f",
    color_continuous_scale="RdBu_r",
    zmin=-1,
    zmax=1,
    aspect="auto",
    title="Spearman correlation between socioeconomic indicators"
)

st.plotly_chart(
    fig_corr,
    use_container_width=True
)

st.caption(
    "Spearman correlation measures the direction and strength "
    "of monotonic associations. Values range from -1 to +1."
)


# --------------------------------------------------
# POVERTY: DEFINITION AND LIMITATIONS
# --------------------------------------------------

st.divider()
st.subheader("6. How are we defining poverty?")

st.markdown(
    """
    ### Our approach to measuring poverty

    For this project, we distinguish between **official poverty**
    and **low-income conditions**.

    The socioeconomic source data includes:
    
    - `inc_lt_25k`: Number of households with annual income
      below $25,000.
    - `tot_hh`: Total number of households.

    Using these variables, we can calculate:

    **Percentage of households earning below $25,000**

    This indicator represents the proportion of households whose
    reported annual income is below the $25,000 threshold.

    ### What are we counting as poverty?

    We use households earning below $25,000 per year as a
    **low-income proxy** to identify areas with a greater
    concentration of economically disadvantaged households.

    However, this is NOT an official poverty measurement.

    The threshold does not account for household size,
    composition, regional cost of living or other factors
    used in official poverty calculations.

    ### Why does this distinction matter?

    A household earning below $25,000 is not automatically
    classified as living in official poverty.

    Equally, households earning above this threshold may
    still experience economic hardship.

    Therefore, throughout this project, this indicator should
    be interpreted as a measure of low-income concentration,
    rather than the percentage of people or households
    officially living in poverty.
    """
)

st.info(
    "Methodological decision: We use the percentage of "
    "households earning below $25,000 as a low-income proxy. "
    "We do not claim to measure the official poverty rate."
)


# --------------------------------------------------
# METHODOLOGICAL NOTES
# --------------------------------------------------

st.divider()
st.subheader("7. Methodological considerations")

st.markdown(
    """
    - The unit of analysis is the Chicago community area.
    - Crime counts represent absolute recorded incidents.
    - The source crime-rate variable is kept separate from absolute counts.
    - Median income is an area-level income indicator.
    - Education and housing indicators describe community-level conditions.
    - Correlation does not establish causation.
    - Area-level relationships cannot automatically be applied
      to individuals.
    - Recorded crime data may not represent every crime that occurred.
    """
)

with st.expander("View dataset information"):
    st.write("Available columns:")
    st.write(list(profile.columns))

    st.write("Dataset preview:")
    st.dataframe(profile.head(10))
