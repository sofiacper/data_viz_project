
import io
import requests
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px


# ==================================================
# 1. CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Geographic_Patterns",
    page_icon="🗺️",
    layout="wide"
)

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "sofiacper/data_viz_project/"
    "crime_evolution_dash/analysis/data/processed/"
)


# ==================================================
# 2. LOAD DATA (CACHED)
# ==================================================

@st.cache_data(show_spinner="Loading geographical data...")
def load_parquet(filename):
    response = requests.get(
        BASE_URL + filename,
        timeout=60
    )
    response.raise_for_status()

    return pd.read_parquet(
        io.BytesIO(response.content)
    )


@st.cache_data(show_spinner="Loading map boundaries...")
def load_geojson():
    response = requests.get(
        BASE_URL + "community_areas.geojson",
        timeout=60
    )
    response.raise_for_status()

    return response.json()


area_profile = load_parquet("area_profile.parquet")
area_category = load_parquet("area_category.parquet")
geojson = load_geojson()


# ==================================================
# 3. PREPARE DATA
# ==================================================

area_profile = area_profile.copy()
area_category = area_category.copy()


required_profile = ["community_area", "crimes"]
required_category = ["community_area", "category", "n"]

if any(c not in area_profile.columns for c in required_profile):
    st.error("The area profile dataset does not have the expected columns.")
    st.stop()

if any(c not in area_category.columns for c in required_category):
    st.error("The area category dataset does not have the expected columns.")
    st.stop()


def clean_area_id(series):
    numeric = pd.to_numeric(series, errors="coerce")

    return numeric.map(
        lambda x: str(int(x)) if pd.notna(x) else None
    )


area_profile["community_area"] = clean_area_id(
    area_profile["community_area"]
)

area_category["community_area"] = clean_area_id(
    area_category["community_area"]
)

area_profile = area_profile.dropna(
    subset=["community_area"]
)

area_category = area_category.dropna(
    subset=["community_area", "category"]
)


# ==================================================
# 4. TITLE
# ==================================================

st.title("🗺️ Geospatial Location")

st.subheader("Where does crime occur across Chicago?")

st.write(
    """
    Explore the geographical distribution of crime across
    Chicago's community areas. Select one or two indicators
    to compare their spatial patterns using colour intensity.
    """
)

st.divider()


# ==================================================
# 5. CRIME CATEGORY FILTER
# ==================================================

st.subheader("1. Interactive geographical comparison")

st.write(
    """
    Choose one or two indicators to display on the map.
    The first indicator is represented in blue and the
    second in red. When both are selected, the colours mix.
    """
)

categories = sorted(
    area_category["category"].dropna().unique().tolist()
)

selected_category = st.selectbox(
    "Choose a crime category",
    ["All categories"] + categories,
    key="geo_crime_category"
)


# ==================================================
# 6. CACHED CRIME AGGREGATION
# ==================================================

@st.cache_data(show_spinner=False)
def get_crime_counts(data, category):
    if category == "All categories":
        filtered = data
    else:
        filtered = data[
            data["category"] == category
        ]

    result = (
        filtered.groupby("community_area")["n"]
        .sum()
        .rename("selected_crimes")
        .reset_index()
    )

    return result


crime_counts = get_crime_counts(
    area_category,
    selected_category
)

map_base = area_profile.merge(
    crime_counts,
    on="community_area",
    how="left"
)

map_base["selected_crimes"] = (
    map_base["selected_crimes"].fillna(0)
)


# ==================================================
# 7. AVAILABLE INDICATORS
# ==================================================

indicator_labels = {
    "selected_crimes": "Crime records",
    "rate_total": "Crime rate",
    "population": "Population",
    "median_income": "Median household income",
    "pct_no_high_school": "Population without high school education (%)",
    "pct_vacant_housing": "Vacant housing (%)",
    "airbnb_per_km2": "Airbnb listings per km²"
}

available_indicators = {}

for column, label in indicator_labels.items():

    if column in map_base.columns:

        if (
            column == "selected_crimes"
            or pd.api.types.is_numeric_dtype(map_base[column])
        ):
            available_indicators[label] = column


if not available_indicators:
    st.error("No suitable numerical indicators are available.")
    st.stop()


indicator_names = list(available_indicators.keys())


# ==================================================
# 8. DYNAMIC INDICATOR SELECTION
# ==================================================

if "show_second_indicator" not in st.session_state:
    st.session_state.show_second_indicator = False


if (
    "geo_first_indicator" not in st.session_state
    or st.session_state.geo_first_indicator not in indicator_names
):
    st.session_state.geo_first_indicator = indicator_names[0]


# Four columns: first indicator, plus, second indicator, remove
col1, col_plus, col2, col_remove = st.columns(
    [4, 0.6, 4, 0.6],
    vertical_alignment="bottom"
)


# First indicator - always visible
with col1:

    first_label = st.selectbox(
        "First indicator (blue)",
        indicator_names,
        key="geo_first_indicator"
    )


# Plus button - always visible
with col_plus:

    add_clicked = st.button(
        "+",
        key="add_geo_indicator",
        disabled=(
            st.session_state.show_second_indicator
            or len(indicator_names) < 2
        ),
        help="Add a second indicator"
    )


if add_clicked:

    second_options = [
        name for name in indicator_names
        if name != first_label
    ]

    st.session_state.show_second_indicator = True

    if second_options:
        st.session_state.geo_second_indicator = second_options[0]

    st.rerun()


# Second indicator - only appears after clicking +
if st.session_state.show_second_indicator:

    second_options = [
        name for name in indicator_names
        if name != first_label
    ]

    if not second_options:

        st.session_state.show_second_indicator = False
        st.rerun()


    if (
        "geo_second_indicator" not in st.session_state
        or st.session_state.geo_second_indicator not in second_options
    ):
        st.session_state.geo_second_indicator = second_options[0]


    with col2:

        second_label = st.selectbox(
            "Second indicator (red)",
            second_options,
            key="geo_second_indicator"
        )


    with col_remove:

        remove_clicked = st.button(
            "×",
            key="remove_geo_indicator",
            help="Remove second indicator"
        )


    if remove_clicked:

        st.session_state.show_second_indicator = False
        st.rerun()

else:

    second_label = None


# Get selected data columns
first_column = available_indicators[first_label]

if second_label is not None:
    second_column = available_indicators[second_label]
else:
    second_column = None


# ==================================================
# 9. FAST MAP DATA PREPARATION
# ==================================================

@st.cache_data(show_spinner=False)
def prepare_map_data(data, first_col, second_col):

    result = data.copy()

    # Convert indicators to numerical values
    result[first_col] = pd.to_numeric(
        result[first_col],
        errors="coerce"
    )

    if second_col is not None:

        result[second_col] = pd.to_numeric(
            result[second_col],
            errors="coerce"
        )

        result = result.dropna(
            subset=[first_col, second_col]
        )

    else:

        result = result.dropna(
            subset=[first_col]
        )

    if result.empty:
        return result

    # Normalise the first indicator
    first_values = result[first_col].to_numpy(dtype=float)

    first_min = np.nanmin(first_values)
    first_max = np.nanmax(first_values)

    if first_max == first_min:
        blue = np.full(len(result), 0.5)
    else:
        blue = (
            (first_values - first_min)
            / (first_max - first_min)
        )

    # Normalise the second indicator
    if second_col is not None:

        second_values = result[second_col].to_numpy(dtype=float)

        second_min = np.nanmin(second_values)
        second_max = np.nanmax(second_values)

        if second_max == second_min:
            red = np.full(len(result), 0.5)
        else:
            red = (
                (second_values - second_min)
                / (second_max - second_min)
            )

    else:

        red = np.zeros(len(result))


    # Calculate colours using vectorised operations
    if second_col is None:

        # White to blue
        r = 255 * (1 - blue)
        g = 255 * (1 - blue)
        b = np.full(len(result), 255)

    else:

        # Blue + red colour mixing
        # Low values in both = white
        # High blue only = blue
        # High red only = red
        # High values in both = purple

        r = 255 * (1 - blue * (1 - red))
        g = 255 * (1 - blue) * (1 - red)
        b = 255 * (1 - red * (1 - blue))


    # Convert RGB values into hexadecimal colours
    r = np.clip(r, 0, 255).astype(int)
    g = np.clip(g, 0, 255).astype(int)
    b = np.clip(b, 0, 255).astype(int)

    result["map_colour"] = [
        f"#{rv:02x}{gv:02x}{bv:02x}"
        for rv, gv, bv in zip(r, g, b)
    ]

    result["blue_intensity"] = blue
    result["red_intensity"] = red

    return result.reset_index(drop=True)


map_data = prepare_map_data(
    map_base,
    first_column,
    second_column
)


if map_data.empty:
    st.warning("There is no data available for the selected indicators.")
    st.stop()


# ==================================================
# 10. DISPLAY MAP - SINGLE TRACE
# ==================================================

# ==================================================
# 10. DISPLAY MAP + METHODOLOGICAL NOTES
# ==================================================

hover_columns = [
    "community_area",
    first_column
]

if second_column is not None:
    hover_columns.append(second_column)

if "area_name" in map_data.columns:
    hover_name = map_data["area_name"].fillna(
        map_data["community_area"]
    ).astype(str)
else:
    hover_name = map_data["community_area"].astype(str)


number_of_areas = len(map_data)

map_data["colour_index"] = np.arange(number_of_areas)

if number_of_areas == 1:
    colour_scale = [
        [0, map_data["map_colour"].iloc[0]],
        [1, map_data["map_colour"].iloc[0]]
    ]
else:
    colour_scale = [
        [
            i / (number_of_areas - 1),
            colour
        ]
        for i, colour in enumerate(map_data["map_colour"])
    ]


customdata = np.column_stack(
    [
        hover_name.to_numpy(),
        map_data["community_area"].astype(str).to_numpy(),
        map_data[first_column].to_numpy()
    ]
    + (
        [map_data[second_column].to_numpy()]
        if second_column is not None
        else []
    )
)


if second_column is not None:
    hover_template = (
        "<b>%{customdata[0]}</b><br>"
        "Community area: %{customdata[1]}<br>"
        f"{first_label}: %{{customdata[2]:,.2f}}<br>"
        f"{second_label}: %{{customdata[3]:,.2f}}"
        "<extra></extra>"
    )
else:
    hover_template = (
        "<b>%{customdata[0]}</b><br>"
        "Community area: %{customdata[1]}<br>"
        f"{first_label}: %{{customdata[2]:,.2f}}"
        "<extra></extra>"
    )


fig_map = go.Figure(
    go.Choroplethmap(
        geojson=geojson,
        locations=map_data["community_area"],
        z=map_data["colour_index"],
        featureidkey="properties.community_area",
        colorscale=colour_scale,
        zmin=0,
        zmax=max(number_of_areas - 1, 1),
        showscale=False,
        marker_line_width=0.7,
        marker_line_color="#555555",
        customdata=customdata,
        hovertemplate=hover_template
    )
)

fig_map.update_layout(
    title="Indicator intensity by Chicago community area",
    map=dict(
        style="carto-positron",
        center=dict(lat=41.8781, lon=-87.6298),
        zoom=9
    ),
    margin=dict(r=0, t=45, l=0, b=0),
    height=650
)


# Map and methodological notes side by side
map_col, notes_col = st.columns([5, 0.35])

with map_col:
    st.plotly_chart(
        fig_map,
        use_container_width=True,
        config={
            "scrollZoom": True,
            "displayModeBar": False,
            "responsive": True
        }
    )

with notes_col:
    st.markdown("###")
    st.button(
        "?",
        key="map_methodology_help",
        help="""
        **Methodological notes**

        - Community areas are the geographical unit.
        - Map values are aggregated, not individual crime locations.
        - Absolute crime counts can be influenced by population and area size.
        - Crime rates depend on their denominator.
        - Indicator values are normalised separately between 0 and 1.
        - Colour combinations reveal spatial patterns, not statistical
          correlation or causation.
        - Airbnb density represents accommodation concentration,
          not verified tourist numbers.
        - Crime and Airbnb datasets refer to different periods.
        """
    )

# ==================================================
# 11. MAP LEGEND
# ==================================================

st.markdown("**How to read the map**")

if second_column is None:

    st.markdown(
        '<div style="display:flex; align-items:center; gap:10px; '
        'margin-top:12px; margin-bottom:12px;">'
        '<span style="width:35px; height:18px; '
        'background:#f5f5ff; border:1px solid #999; '
        'display:inline-block;"></span>'
        '<span>Lower value</span>'
        '<span style="width:35px; height:18px; '
        'background:#0f46ff; display:inline-block; '
        'margin-left:18px;"></span>'
        '<span>Higher value</span>'
        '</div>',
        unsafe_allow_html=True
    )

    st.caption(
        f"Blue represents {first_label}. "
        "Darker blue indicates higher values."
    )

else:

    st.markdown(
        '<div style="display:flex; align-items:center; '
        'flex-wrap:wrap; gap:22px; margin-top:12px; '
        'margin-bottom:12px;">'
        '<span style="display:flex; align-items:center; gap:7px;">'
        '<span style="width:18px; height:18px; '
        'background:#0f46ff; border-radius:50%; '
        'display:inline-block;"></span>'
        'Blue = first indicator</span>'
        '<span style="display:flex; align-items:center; gap:7px;">'
        '<span style="width:18px; height:18px; '
        'background:#ff3030; border-radius:50%; '
        'display:inline-block;"></span>'
        'Red = second indicator</span>'
        '<span style="display:flex; align-items:center; gap:7px;">'
        '<span style="width:18px; height:18px; '
        'background:#800080; border-radius:50%; '
        'display:inline-block;"></span>'
        'Purple = combination of both</span>'
        '</div>',
        unsafe_allow_html=True
    )

    st.caption(
        f"Blue represents {first_label}; "
        f"red represents {second_label}. "
        "Purple areas have higher values in both indicators."
    )

st.caption(
    "Indicator values are normalised between 0 and 1 for colour display. "
    "This makes different units comparable visually, but does not calculate "
    "a statistical correlation."
)

st.caption(
    "The map uses community-area boundaries and aggregated values. "
    "It is not an individual incident heatmap."
)


# ==================================================
# 12. CRIME CATEGORIES BY LOCATION
# ==================================================

st.divider()

st.subheader("2. Crime categories by location")

selected_categories = st.multiselect(
    "Select crime categories to compare",
    categories,
    default=categories[:min(5, len(categories))],
    key="geo_category_comparison"
)


if selected_categories:

    category_data = area_category[
        area_category["category"].isin(selected_categories)
    ]

    if "area_name" in area_profile.columns:

        area_names = area_profile[
            ["community_area", "area_name"]
        ].drop_duplicates()

        category_data = category_data.merge(
            area_names,
            on="community_area",
            how="left"
        )

        location_column = "area_name"

    else:

        location_column = "community_area"


    category_grouped = (
        category_data.groupby(
            [location_column, "category"],
            as_index=False
        )["n"]
        .sum()
    )


    fig_categories = px.bar(
        category_grouped,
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


    st.plotly_chart(
        fig_categories,
        use_container_width=True,
        config={"displayModeBar": False}
    )

else:

    st.info("Select at least one crime category.")


# ==================================================
# 13. AIRBNB COMPARISON
# ==================================================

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

    airbnb_data["Airbnb concentration"] = np.where(
        airbnb_data["airbnb_per_km2"] > median_density,
        "Higher Airbnb density",
        "Lower or equal Airbnb density"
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
        )["n"]
        .sum()
    )


    grouped["share_pct"] = (
        grouped.groupby("Airbnb concentration")["n"]
        .transform(
            lambda x: x / x.sum() * 100
        )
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


    fig_airbnb.update_layout(
        xaxis_tickangle=-35
    )


    st.plotly_chart(
        fig_airbnb,
        use_container_width=True,
        config={"displayModeBar": False}
    )


    st.caption(
        "Areas are divided at the median Airbnb listing density. "
        "This is a descriptive comparison, not evidence that tourism "
        "causes crime. The crime and Airbnb datasets refer to different "
        "observation periods."
    )


