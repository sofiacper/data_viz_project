
import io
import requests
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(
    page_title="Socioeconomic Factors",
    page_icon="📊",
    layout="wide"
)

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "sofiacper/data_viz_project/"
    "crime_evolution_dash/analysis/data/processed/"
)

CMAP_URL = (
    "https://raw.githubusercontent.com/"
    "sofiacper/data_viz_project/"
    "crime_evolution_dash/analysis/data/raw/cmap_cds_cca.csv"
)


@st.cache_data
def load_data():
    response = requests.get(
        BASE_URL + "area_profile.parquet",
        timeout=60
    )
    response.raise_for_status()

    profile = pd.read_parquet(
        io.BytesIO(response.content)
    )

    response = requests.get(CMAP_URL, timeout=60)
    response.raise_for_status()

    cmap = pd.read_csv(
        io.BytesIO(response.content),
        encoding="utf-8-sig"
    )

    return profile, cmap


st.title("📊 Socioeconomic Factors")

st.write(
    "Explore how crime levels vary across Chicago community areas "
    "with different socioeconomic conditions."
)

st.caption(
    "Use the selectors to change the variables displayed in the chart. "
    "Each bubble represents one community area."
)

try:
    profile, cmap = load_data()

except Exception as error:
    st.error("Unable to load the socioeconomic datasets.")
    st.exception(error)
    st.stop()


# Prepare join identifiers
profile["community_area"] = pd.to_numeric(
    profile["community_area"],
    errors="coerce"
)

cmap["GEOID"] = pd.to_numeric(
    cmap["GEOID"],
    errors="coerce"
)

# Keep only the CMAP fields needed for this page
cmap_columns = [
    "GEOID",
    "UNEMP",
    "IN_LBFRC",
    "INC_LT_25K",
    "TOT_HH"
]

cmap = cmap[cmap_columns].copy()

# Merge the socioeconomic indicators by community area
data = profile.merge(
    cmap,
    left_on="community_area",
    right_on="GEOID",
    how="left"
)

# Calculate unemployment percentage
data["unemployment_pct"] = (
    data["UNEMP"] / data["IN_LBFRC"] * 100
).where(data["IN_LBFRC"] > 0)

# Calculate the low-income household percentage
data["low_income_pct"] = (
    data["INC_LT_25K"] / data["TOT_HH"] * 100
).where(data["TOT_HH"] > 0)


# Friendly names for the chart
indicators = {
    "crimes": "Total recorded crimes",
    "rate_total": "Crime rate (source dataset)",
    "median_income": "Median household income ($)",
    "unemployment_pct": "Unemployment (%)",
    "low_income_pct": "Households earning below $25,000 (%)",
    "pct_no_high_school": "Residents without high school education (%)",
    "pct_vacant_housing": "Vacant housing (%)",
    "airbnb_per_km2": "Airbnb listings per km²",
    "population": "Population"
}

available = {
    label: column
    for column, label in indicators.items()
    if column in data.columns
    and data[column].notna().any()
}

if "area_name" not in data.columns:
    data["area_name"] = (
        "Community Area "
        + data["community_area"].astype(str)
    )


st.divider()
st.subheader("Explore socioeconomic relationships")

col1, col2, col3 = st.columns(3)

with col1:
    x_label = st.selectbox(
        "Horizontal axis",
        list(available.keys()),
        index=(
            list(available.keys()).index("Median household income ($)")
            if "Median household income ($)" in available
            else 0
        )
    )

with col2:
    y_label = st.selectbox(
        "Vertical axis",
        list(available.keys()),
        index=(
            list(available.keys()).index("Total recorded crimes")
            if "Total recorded crimes" in available
            else 0
        )
    )

with col3:
    color_label = st.selectbox(
        "Bubble colour",
        list(available.keys()),
        index=(
            list(available.keys()).index(
                "Households earning below $25,000 (%)"
            )
            if "Households earning below $25,000 (%)" in available
            else 0
        )
    )


x_col = available[x_label]
y_col = available[y_label]
color_col = available[color_label]

chart_data = data.dropna(
    subset=[x_col, y_col, color_col, "population"]
).copy()

if chart_data.empty:
    st.warning(
        "There is not enough complete data to display this combination."
    )
else:
    fig = px.scatter(
        chart_data,
        x=x_col,
        y=y_col,
        size="population",
        color=color_col,
        hover_name="area_name",
        hover_data={
            "community_area": True,
            x_col: ":,.2f",
            y_col: ":,.2f",
            color_col: ":,.2f",
            "population": ":,.0f"
        },
        size_max=48,
        color_continuous_scale="Viridis",
        labels={
            x_col: x_label,
            y_col: y_label,
            color_col: color_label,
            "population": "Population"
        },
        title=f"{y_label} compared with {x_label}"
    )

    fig.update_layout(
        height=650,
        margin=dict(l=20, r=20, t=60, b=20)
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.caption(
        "Bubble size represents community-area population. "
        "Bubble colour represents the selected indicator."
    )

    if len(chart_data) >= 3:
        correlation = chart_data[[x_col, y_col]].corr(
            method="spearman"
        ).iloc[0, 1]

        st.metric(
            "Spearman correlation between selected axes",
            f"{correlation:.2f}"
        )

        st.caption(
            "This coefficient describes the strength and direction "
            "of an association. It does not establish causation."
        )


st.divider()

with st.expander("How are we defining poverty?"):
    st.markdown("""
    **Low-income household indicator**

    We calculate the percentage of households with annual income
    below $25,000 in each community area.

    This is used as a proxy for low-income conditions, not as an
    official poverty rate.

    **Limitations**
    - It does not account for household size or composition.
    - It does not consider differences in local living costs.
    - It does not mean that every household below the threshold
      is officially classified as living in poverty.
    """)

with st.expander("Definitions and methodology"):
    st.markdown("""
    - **Total recorded crimes:** number of crime records in the dataset.
    - **Crime rate:** the rate supplied in the prepared project dataset.
      Its interpretation depends on the source denominator.
    - **Median household income:** median income for each community area.
    - **Unemployment:** unemployed people as a percentage of the labour force.
    - **Low-income households:** percentage of households earning below
      $25,000 annually.
    - **Population:** used to determine bubble size.

    The socioeconomic indicators are area-level measures. They do not
    describe every individual living in an area.

    Relationships in this chart are descriptive associations and
    should not be interpreted as evidence of causation.
    """)