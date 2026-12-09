
import io
import requests
import pandas as pd
import streamlit as st
import plotly.express as px

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Geospatial Location",
    page_icon="🗺️",
    layout="wide"
)


BASE_URL = (
    "https://raw.githubusercontent.com/"
    "sofiacper/data_viz_project/"
    "crime_evolution_dash/analysis/data/processed/"
)


@st.cache_data
def load_parquet(filename):
    response = requests.get(BASE_URL + filename, timeout=60)
    response.raise_for_status()
    return pd.read_parquet(io.BytesIO(response.content))


@st.cache_data
def load_geojson():
    response = requests.get(
        BASE_URL + "community_areas.geojson",
        timeout=60
    )
    response.raise_for_status()
    return response.json()


# Load datasets
area_profile = load_parquet("area_profile.parquet")
area_category = load_parquet("area_category.parquet")
geojson = load_geojson()

# --------------------------------------------------
# TITLE
# --------------------------------------------------
st.title("🗺️ Geospatial Location")
st.subheader("Where does crime occur across Chicago?")

st.write(
    """
    This page explores the geographical distribution of crime
    across Chicago's community areas, including differences
    between crime categories and Airbnb listing concentration.
    """
)

st.divider()

# --------------------------------------------------
# CHECK DATA
# --------------------------------------------------

required_profile = ["community_area", "crimes"]
required_category = ["community_area", "category", "n"]

if any(col not in area_profile.columns for col in required_profile):
    st.error("The area profile dataset does not have the expected columns.")
    st.stop()

if any(col not in area_category.columns for col in required_category):
    st.error("The area category dataset does not have the expected columns.")
    st.stop()


area_profile["community_area"] = pd.to_numeric(
    area_profile["community_area"], errors="coerce"
).astype("Int64").astype("string")

area_category["community_area"] = pd.to_numeric(
    area_category["community_area"], errors="coerce"
).astype("Int64").astype("string")


# --------------------------------------------------
# MAP
# --------------------------------------------------

st.subheader("1. Crime distribution by community area")

map_options = ["crimes"]

if "rate_total" in area_profile.columns:
    map_options.append("rate_total")

map_measure = st.radio(
    "Choose the measure displayed on the map",
    map_options,
    format_func=lambda x: (
        "Total crime records" if x == "crimes"
        else "Crime rate"
    ),
    horizontal=True
)

map_data = area_profile.dropna(
    subset=["community_area", map_measure]
).copy()

map_data["community_area"] = (
    map_data["community_area"].astype(int).astype(str)
)

fig_map = px.choropleth_map(
    map_data,
    geojson=geojson,
    locations="community_area",
    featureidkey="properties.community_area",
    color=map_measure,
    hover_name="area_name" if "area_name" in map_data.columns else None,
    hover_data=["community_area", map_measure],
    color_continuous_scale="YlOrRd",
    map_style="carto-positron",
    zoom=9,
    center={"lat": 41.8781, "lon": -87.6298},
    opacity=0.65,
    labels={
        "crimes": "Crime records",
        "rate_total": "Crime rate"
    },
    title="Crime by Chicago community area"
)

fig_map.update_layout(
    margin={"r": 0, "t": 45, "l": 0, "b": 0},
    height=650
)

st.plotly_chart(fig_map, use_container_width=True)

st.caption(
    "The map uses community-area boundaries. "
    "It is not an individual incident heatmap."
)

# --------------------------------------------------
# CRIME CATEGORIES
# --------------------------------------------------

st.divider()
st.subheader("2. Crime categories by location")

categories = sorted(
    area_category["category"].dropna().unique()
)

selected_categories = st.multiselect(
    "Select crime categories",
    categories,
    default=categories[:min(5, len(categories))]
)

if selected_categories:
    category_data = area_category[
        area_category["category"].isin(selected_categories)
    ].copy()

    category_data["community_area"] = (
        category_data["community_area"].astype(int).astype(str)
    )

    if "area_name" in area_profile.columns:
        category_data = category_data.merge(
            area_profile[["community_area", "area_name"]],
            on="community_area",
            how="left"
        )
        location_column = "area_name"
    else:
        location_column = "community_area"

    fig_categories = px.bar(
        category_data,
        x=location_column,
        y="n",
        color="category",
        barmode="stack",
        labels={
            "n": "Number of crime records",
            "category": "Crime category"
        },
        title="Crime categories across community areas"
    )

    fig_categories.update_layout(
        xaxis_title="Community area",
        yaxis_title="Crime records",
        xaxis_tickangle=-45
    )

    st.plotly_chart(fig_categories, use_container_width=True)
else:
    st.info("Select at least one crime category.")

# --------------------------------------------------
# AIRBNB COMPARISON
# --------------------------------------------------

st.divider()
st.subheader("3. Crime patterns and Airbnb concentration")

if "airbnb_per_km2" not in area_profile.columns:
    st.warning(
        "The prepared area profile does not contain Airbnb density."
    )
else:
    st.write(
        """
        Airbnb listing density is used as a proxy for the concentration
        of visitor accommodation. It does not measure the actual number
        of tourists visiting each community area.
        """
    )

    airbnb_data = area_profile[
        ["community_area", "airbnb_per_km2"]
    ].dropna().copy()

    median_density = airbnb_data["airbnb_per_km2"].median()

    airbnb_data["Airbnb concentration"] = (
        airbnb_data["airbnb_per_km2"].apply(
            lambda x: (
                "Higher Airbnb density"
                if x > median_density
                else "Lower or equal Airbnb density"
            )
        )
    )

    comparison = area_category.merge(
        airbnb_data[
            ["community_area", "Airbnb concentration"]
        ],
        on="community_area",
        how="inner"
    )

    grouped = (
        comparison.groupby(
            ["Airbnb concentration", "category"],
            as_index=False
        )["n"].sum()
    )

    grouped["share_pct"] = (
        grouped.groupby("Airbnb concentration")["n"]
        .transform(lambda x: x / x.sum() * 100)
    )

    fig_airbnb = px.bar(
        grouped,
        x="category",
        y="share_pct",
        color="Airbnb concentration",
        barmode="group",
        labels={
            "category": "Crime category",
            "share_pct": "Share of recorded crimes (%)"
        },
        title="Crime category distribution by Airbnb density"
    )

    fig_airbnb.update_layout(xaxis_tickangle=-35)

    st.plotly_chart(fig_airbnb, use_container_width=True)

    st.caption(
        "Areas are divided at the median Airbnb listing density. "
        "This is a descriptive comparison, not evidence that tourism "
        "causes crime. The crime and Airbnb datasets refer to different "
        "observation periods."
    )

# --------------------------------------------------
# METHODOLOGICAL NOTES
# --------------------------------------------------

st.divider()
st.subheader("4. Methodological notes")

st.markdown(
    """
    - Community areas are used as the geographical unit.
    - The map displays aggregated values, not individual crime locations.
    - Absolute counts can be influenced by population and area size.
    - Crime rates should be interpreted according to their denominator.
    - Airbnb density represents accommodation concentration, not
      verified tourist numbers.
    - The Airbnb and crime datasets do not represent the same
      observation period.
    - Differences between groups are descriptive and do not establish
      causation.
    """
)

with st.expander("View available dataset columns"):
    st.write("Area profile:", list(area_profile.columns))
    st.write("Area category:", list(area_category.columns))
