
from pathlib import Path
import calendar

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# 1. PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Geotemporal Patterns",
    page_icon="🕒",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "analysis" / "data" / "processed"

px.defaults.template = "plotly_white"


# ============================================================
# 2. PROJECT CATEGORIES AND COLOURS
# ============================================================

CATEGORY_COLORS = {
    "Violence & person-related": "#D55E00",
    "Theft": "#0072B2",
    "Burglary & vehicle theft": "#E69F00",
    "Damage & trespass": "#CC79A7",
    "Drug offences": "#009E73",
    "Weapons": "#882255",
    "Fraud & deception": "#56B4E9",
    "Vice & licensing": "#999933",
    "Public order & other": "#777777",
    "UNMAPPED": "#000000",
}

CATEGORY_ORDER = [
    "Violence & person-related",
    "Theft",
    "Burglary & vehicle theft",
    "Damage & trespass",
    "Drug offences",
    "Weapons",
    "Fraud & deception",
    "Vice & licensing",
    "Public order & other",
]

WEEKDAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

WEEKDAY_SHORT = [
    "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"
]

MONTH_NAMES = {
    month: calendar.month_name[month]
    for month in range(1, 13)
}


# ============================================================
# 3. LOAD PROCESSED DATA
# ============================================================

@st.cache_data(show_spinner="Loading temporal data...")
def load_temporal_data():

    crimes = pd.read_parquet(
        DATA_DIR / "crimes_clean.parquet"
    )

    hour_weekday = pd.read_parquet(
        DATA_DIR / "hour_weekday_category.parquet"
    )

    crimes["date"] = pd.to_datetime(
        crimes["date"],
        errors="coerce"
    )

    crimes = crimes.dropna(
        subset=["date", "category"]
    ).copy()

    crimes = crimes[
        crimes["date"].dt.year == 2025
    ].copy()

    for column in ["month", "hour", "weekday"]:
        crimes[column] = pd.to_numeric(
            crimes[column],
            errors="coerce"
        )

    hour_weekday["n"] = pd.to_numeric(
        hour_weekday["n"],
        errors="coerce"
    )

    return crimes, hour_weekday


@st.cache_data(show_spinner="Loading geographical data...")
def load_map_data():

    crimes = pd.read_parquet(
        DATA_DIR / "crimes_clean.parquet"
    )

    points = pd.read_parquet(
        DATA_DIR / "crime_points.parquet"
    )

    crimes["date"] = pd.to_datetime(
        crimes["date"],
        errors="coerce"
    )

    points["latitude"] = pd.to_numeric(
        points["latitude"],
        errors="coerce"
    )

    points["longitude"] = pd.to_numeric(
        points["longitude"],
        errors="coerce"
    )

    # Coordinates are stored separately from crime information.
    # Join using the original incident ID.

    map_data = points.merge(
        crimes[
            [
                "id",
                "date",
                "month",
                "hour",
                "weekday",
                "category",
                "community_area",
                "ts_suspicious",
            ]
        ],
        on="id",
        how="inner"
    )

    map_data = map_data.dropna(
        subset=["latitude", "longitude", "date"]
    ).copy()

    return map_data


crimes, hour_weekday = load_temporal_data()

categories = [
    category
    for category in CATEGORY_ORDER
    if category in crimes["category"].unique()
]

categories += sorted(
    set(crimes["category"].dropna().unique()) - set(categories)
)


# ============================================================
# 4. PAGE INTRODUCTION
# ============================================================

st.title("🕒 Geotemporal Patterns")

st.subheader(
    "When are different types of crime most frequently recorded, "
    "and how do their temporal rhythms differ?"
)

st.write(
    """
    Explore how different crime categories are distributed throughout
    the day, across the week and over the year.

    Compare their temporal rhythms, identify periods with more recorded
    incidents and investigate how these patterns are distributed
    geographically across Chicago.
    """
)

st.caption(
    "The analysis covers reported crime records from 2025. "
    "Use the filters and chart controls to investigate the patterns."
)

st.divider()


# ============================================================
# 5. SHARED CATEGORY SELECTION
# ============================================================

st.subheader("Select crime categories")

selected_categories = st.multiselect(
    "Choose the categories you want to compare",
    options=categories,
    default=categories,
    key="geotemporal_categories"
)

if not selected_categories:
    st.info("Select at least one crime category to explore.")
    st.stop()


selected_colour_map = {
    category: CATEGORY_COLORS.get(category, "#777777")
    for category in selected_categories
}


# ============================================================
# 6. INTERACTIVE GEOGRAPHICAL MAP
# ============================================================

st.divider()

st.subheader("1. Interactive geographical crime map")

st.write(
    """
    Explore where crimes occurred during different periods.
    The map uses the same category selection as the temporal charts.
    """
)

with st.expander("Map filters", expanded=True):

    map_col1, map_col2, map_col3 = st.columns(3)

    with map_col1:

        map_month = st.selectbox(
            "Month",
            options=[0] + list(range(1, 13)),
            format_func=lambda value: (
                "All months"
                if value == 0
                else MONTH_NAMES[value]
            ),
            key="geotemporal_map_month"
        )

    with map_col2:

        map_weekday = st.selectbox(
            "Day of the week",
            options=["All days"] + WEEKDAY_NAMES,
            key="geotemporal_map_weekday"
        )

    with map_col3:

        map_hours = st.slider(
            "Hour range",
            min_value=0,
            max_value=23,
            value=(0, 23),
            key="geotemporal_map_hours"
        )


map_type_col, map_info_col = st.columns([3, 2])

with map_type_col:

    map_type = st.radio(
        "Map visualisation",
        options=[
            "Individual points",
            "Density heatmap"
        ],
        horizontal=True,
        key="geotemporal_map_type"
    )

with map_info_col:

    st.caption(
        "Switch between individual reported incidents and "
        "their spatial concentration."
    )


@st.cache_data(show_spinner="Preparing map...")
def get_filtered_map_data(
    selected_categories,
    selected_month,
    selected_weekday,
    selected_hours
):

    data = load_map_data().copy()

    data = data[
        data["category"].isin(selected_categories)
    ]

    if selected_month != 0:
        data = data[
            data["month"] == selected_month
        ]

    if selected_weekday != "All days":
        weekday_number = WEEKDAY_NAMES.index(
            selected_weekday
        )

        data = data[
            data["weekday"] == weekday_number
        ]

    hour_min, hour_max = selected_hours

    if hour_min != 0 or hour_max != 23:

        # Default-looking timestamps are not reliable for
        # hour-of-day filtering.

        data = data[
            ~data["ts_suspicious"].fillna(False).astype(bool)
        ]

        data = data[
            data["hour"].between(hour_min, hour_max)
        ]

    return data


map_data = get_filtered_map_data(
    selected_categories,
    map_month,
    map_weekday,
    map_hours
)


map_count_col, map_category_col = st.columns(2)

with map_count_col:

    st.metric(
        "Incidents with geographical coordinates",
        f"{len(map_data):,}"
    )

with map_category_col:

    st.metric(
        "Categories selected",
        len(selected_categories)
    )


if map_data.empty:

    st.warning(
        "No geographical records match the selected filters."
    )

else:

    if map_type == "Individual points":

        fig_map = go.Figure()

        # One trace per category makes the map legend interactive.

        for category in selected_categories:

            category_data = map_data[
                map_data["category"] == category
            ]

            if category_data.empty:
                continue

            fig_map.add_trace(
                go.Scattermap(
                    lat=category_data["latitude"],
                    lon=category_data["longitude"],

                    mode="markers",

                    name=category,

                    marker=dict(
                        size=5,
                        color=CATEGORY_COLORS.get(
                            category,
                            "#777777"
                        ),
                        opacity=0.55
                    ),

                    customdata=category_data[
                        [
                            "date",
                            "hour",
                            "community_area"
                        ]
                    ].to_numpy(),

                    hovertemplate=(
                        f"<b>{category}</b><br>"
                        "Date: %{customdata[0]}<br>"
                        "Hour: %{customdata[1]}:00<br>"
                        "Community area: %{customdata[2]}"
                        "<extra></extra>"
                    )
                )
            )

        map_title = "Individual crime locations"

    else:

        fig_map = go.Figure()

        fig_map.add_trace(
            go.Densitymap(
                lat=map_data["latitude"],
                lon=map_data["longitude"],

                radius=18,

                colorscale=[
                    [0, "#f7fbff"],
                    [0.25, "#9ecae1"],
                    [0.5, "#4292c6"],
                    [0.75, "#08519c"],
                    [1, "#08306b"]
                ],

                showscale=True,

                colorbar=dict(
                    title="Density"
                ),

                name="Crime density"
            )
        )

        map_title = "Crime concentration heatmap"


    fig_map.update_layout(

        title=map_title,

        map=dict(
            style="carto-positron",
            center=dict(
                lat=41.8781,
                lon=-87.6298
            ),
            zoom=9
        ),

        height=620,

        margin=dict(
            r=0,
            t=45,
            l=0,
            b=0
        ),

        legend=dict(
            title="Crime category"
        )
    )


    map_display_col, map_notes_col = st.columns(
        [5, 0.35]
    )

    with map_display_col:

        st.plotly_chart(
            fig_map,
            use_container_width=True,
            config={
                "scrollZoom": True,
                "displayModeBar": False,
                "responsive": True
            }
        )

    with map_notes_col:

        st.markdown("###")

        st.button(
            "?",
            key="geotemporal_map_help",
            help="""
            **Methodological notes**

            - Each point represents a reported crime with available
              geographical coordinates.
            - Coordinates are approximate and shifted to block level
              for privacy protection.
            - Around 1% of crime records do not have coordinates
              and cannot be displayed.
            - The heatmap represents spatial concentration,
              not crime risk or a population-normalised rate.
            - The map is a complementary geographical exploration
              tool; the temporal charts answer RQ2 directly.
            - When a restricted hour range is selected, records
              with default-looking timestamps are excluded.
            """
        )


if map_type == "Individual points":

    st.caption(
        "Each point represents one reported incident. "
        "Colours identify the selected crime categories."
    )

else:

    st.caption(
        "Darker areas indicate a higher concentration of mapped "
        "crime locations. This is not a normalised crime rate."
    )


st.caption(
    "Source: Chicago Data Portal, 2025. "
    "Coordinates are approximate and are not exact incident addresses."
)


# ============================================================
# 7. HOURLY PATTERNS
# ============================================================

st.divider()

st.subheader("2. Hourly patterns")

st.write(
    """
    Compare the daily rhythm of different crime categories.
    Each line represents the distribution of one category
    across the 24 hours of the day.
    """
)

hourly_measure = st.radio(
    "What would you like to compare?",
    options=[
        "Absolute counts",
        "Percentage within each category"
    ],
    horizontal=True,
    key="hourly_measure"
)


hourly_data = hour_weekday[
    hour_weekday["category"].isin(selected_categories)
].copy()


hourly_grouped = (
    hourly_data
    .groupby(
        ["category", "hour"],
        observed=True
    )["n"]
    .sum()
    .reset_index()
)


# Complete all 24 hours for every selected category.

hour_grid = pd.MultiIndex.from_product(
    [
        selected_categories,
        range(24)
    ],
    names=["category", "hour"]
).to_frame(index=False)


hourly_plot = hour_grid.merge(
    hourly_grouped,
    on=["category", "hour"],
    how="left"
)

hourly_plot["n"] = hourly_plot["n"].fillna(0)


if hourly_measure == "Percentage within each category":

    hourly_plot["value"] = (
        100
        * hourly_plot["n"]
        / hourly_plot.groupby(
            "category",
            observed=True
        )["n"].transform("sum").replace(0, np.nan)
    )

    hourly_plot["value"] = hourly_plot["value"].fillna(0)

    hourly_y_title = "Share of category records (%)"

else:

    hourly_plot["value"] = hourly_plot["n"]

    hourly_y_title = "Number of crime records"


fig_hourly = px.line(
    hourly_plot,

    x="hour",
    y="value",

    color="category",

    markers=True,

    color_discrete_map=selected_colour_map,

    category_orders={
        "category": selected_categories
    },

    labels={
        "hour": "Hour of day",
        "value": hourly_y_title,
        "category": "Crime category"
    },

    hover_data={
        "n": ":,",
        "value": ":.2f"
    },

    title="Daily rhythm by crime category"
)


fig_hourly.update_layout(
    height=470,
    hovermode="x unified",
    legend_title="Crime category",
    margin=dict(
        l=20,
        r=20,
        t=60,
        b=20
    )
)

fig_hourly.update_xaxes(
    tickmode="linear",
    tick0=0,
    dtick=1,
    title="Hour of day"
)


hour_chart_col, hour_notes_col = st.columns(
    [5, 0.35]
)

with hour_chart_col:

    st.plotly_chart(
        fig_hourly,
        use_container_width=True,
        config={"displayModeBar": False}
    )

with hour_notes_col:

    st.markdown("###")

    st.button(
        "?",
        key="hourly_notes",
        help="""
        **Methodological notes**

        - The source is hour_weekday_category.parquet.
        - Records flagged with default-looking timestamps
          (00:00 or 12:00) are excluded from this dataset.
        - Absolute counts show the number of records in each hour.
        - Percentages are calculated within each crime category.
        - Percentages compare the shape of the daily rhythm,
          not the total volume of different categories.
        """
    )


# Peak hour table

peak_hour = (
    hourly_plot
    .loc[
        hourly_plot.groupby(
            "category",
            observed=True
        )["value"].idxmax()
    ][
        ["category", "hour", "value"]
    ]
    .sort_values("category")
    .reset_index(drop=True)
)

peak_hour = peak_hour.rename(
    columns={
        "category": "Crime category",
        "hour": "Peak hour",
        "value": "Value at peak"
    }
)

peak_hour["Peak hour"] = peak_hour["Peak hour"].map(
    lambda hour: f"{int(hour):02d}:00"
)

st.markdown("**Peak hour for each selected category**")

st.dataframe(
    peak_hour,
    use_container_width=True,
    hide_index=True
)

st.caption(
    "The peak identifies the hour with the highest value under "
    "the selected measure. It is not an explanation of why crimes occur."
)


# ============================================================
# 8. WEEKLY PATTERNS
# ============================================================

st.divider()

st.subheader("3. Weekly patterns")

st.write(
    """
    Explore how crime categories differ across the seven days
    of the week. The average per occurrence of each weekday
    accounts for the fact that 2025 does not contain exactly
    the same number of every weekday.
    """
)

weekly_measure = st.radio(
    "Weekly measure",
    options=[
        "Average records per weekday occurrence",
        "Percentage within each category"
    ],
    horizontal=True,
    key="weekly_measure"
)


weekly_data = hour_weekday[
    hour_weekday["category"].isin(selected_categories)
].copy()


weekly_grouped = (
    weekly_data
    .groupby(
        ["category", "weekday"],
        observed=True
    )["n"]
    .sum()
    .reset_index()
)


weekday_grid = pd.MultiIndex.from_product(
    [
        selected_categories,
        range(7)
    ],
    names=["category", "weekday"]
).to_frame(index=False)


weekly_plot = weekday_grid.merge(
    weekly_grouped,
    on=["category", "weekday"],
    how="left"
)

weekly_plot["n"] = weekly_plot["n"].fillna(0)


# Count the number of each weekday in 2025.

weekday_occurrences = (
    pd.date_range(
        "2025-01-01",
        "2026-01-01",
        inclusive="left",
        freq="D"
    )
    .dayofweek
    .value_counts()
    .to_dict()
)


if weekly_measure == "Average records per weekday occurrence":

    weekly_plot["value"] = weekly_plot.apply(
        lambda row: (
            row["n"] / weekday_occurrences[int(row["weekday"])]
        ),
        axis=1
    )

    weekly_y_title = "Average records per weekday occurrence"

else:

    weekly_plot["value"] = (
        100
        * weekly_plot["n"]
        / weekly_plot.groupby(
            "category",
            observed=True
        )["n"].transform("sum").replace(0, np.nan)
    )

    weekly_plot["value"] = weekly_plot["value"].fillna(0)

    weekly_y_title = "Share of category records (%)"


weekly_plot["weekday_name"] = weekly_plot["weekday"].map(
    dict(enumerate(WEEKDAY_NAMES))
)


fig_weekly = px.line(
    weekly_plot,

    x="weekday",
    y="value",

    color="category",

    markers=True,

    color_discrete_map=selected_colour_map,

    category_orders={
        "category": selected_categories
    },

    labels={
        "weekday": "Day of the week",
        "value": weekly_y_title,
        "category": "Crime category"
    },

    hover_data={
        "n": ":,",
        "weekday_name": True,
        "value": ":.2f"
    },

    title="Weekly rhythm by crime category"
)


fig_weekly.update_layout(
    height=470,
    hovermode="x unified",
    legend_title="Crime category"
)

fig_weekly.update_xaxes(
    tickmode="array",
    tickvals=list(range(7)),
    ticktext=WEEKDAY_SHORT,
    title="Day of the week"
)


weekly_chart_col, weekly_notes_col = st.columns(
    [5, 0.35]
)

with weekly_chart_col:

    st.plotly_chart(
        fig_weekly,
        use_container_width=True,
        config={"displayModeBar": False}
    )

with weekly_notes_col:

    st.markdown("###")

    st.button(
        "?",
        key="weekly_notes",
        help="""
        **Methodological notes**

        - Weekday numbers follow Monday = 0 through Sunday = 6.
        - Average records divide each weekday total by the number
          of times that weekday occurred in 2025.
        - Percentages show each weekday's share of the category's
          records across the year.
        - The average measure is useful for comparing typical
          weekday volume without the 52/53-day difference.
        - These are descriptive patterns, not causal explanations.
        """
    )


st.caption(
    "Average records per weekday occurrence adjusts for the number "
    "of Mondays, Tuesdays, etc. in 2025."
)


# ============================================================
# 9. MONTHLY PATTERNS
# ============================================================

st.divider()

st.subheader("4. Monthly patterns")

st.write(
    """
    Compare how the number of recorded crimes changes throughout
    the year for each selected category.
    """
)

monthly_measure = st.radio(
    "Monthly measure",
    options=[
        "Absolute counts",
        "Average records per day",
        "Percentage within each category"
    ],
    horizontal=True,
    key="monthly_measure"
)


monthly_data = crimes[
    crimes["category"].isin(selected_categories)
].copy()


monthly_grouped = (
    monthly_data
    .groupby(
        ["category", "month"],
        observed=True
    )
    .size()
    .reset_index(name="n")
)


month_grid = pd.MultiIndex.from_product(
    [
        selected_categories,
        range(1, 13)
    ],
    names=["category", "month"]
).to_frame(index=False)


monthly_plot = month_grid.merge(
    monthly_grouped,
    on=["category", "month"],
    how="left"
)

monthly_plot["n"] = monthly_plot["n"].fillna(0)


days_per_month = {
    month: calendar.monthrange(2025, month)[1]
    for month in range(1, 13)
}


if monthly_measure == "Absolute counts":

    monthly_plot["value"] = monthly_plot["n"]

    monthly_y_title = "Crime records"

elif monthly_measure == "Average records per day":

    monthly_plot["value"] = monthly_plot.apply(
        lambda row: (
            row["n"] / days_per_month[int(row["month"])]
        ),
        axis=1
    )

    monthly_y_title = "Average records per day"

else:

    monthly_plot["value"] = (
        100
        * monthly_plot["n"]
        / monthly_plot.groupby(
            "category",
            observed=True
        )["n"].transform("sum").replace(0, np.nan)
    )

    monthly_plot["value"] = monthly_plot["value"].fillna(0)

    monthly_y_title = "Share of category records (%)"


monthly_plot["month_name"] = monthly_plot["month"].map(
    MONTH_NAMES
)


fig_monthly = px.line(
    monthly_plot,

    x="month",
    y="value",

    color="category",

    markers=True,

    color_discrete_map=selected_colour_map,

    category_orders={
        "category": selected_categories
    },

    labels={
        "month": "Month",
        "value": monthly_y_title,
        "category": "Crime category"
    },

    hover_data={
        "n": ":,",
        "month_name": True,
        "value": ":.2f"
    },

    title="Monthly rhythm by crime category"
)


fig_monthly.update_layout(
    height=470,
    hovermode="x unified",
    legend_title="Crime category"
)

fig_monthly.update_xaxes(
    tickmode="array",
    tickvals=list(range(1, 13)),
    ticktext=[
        calendar.month_abbr[m]
        for m in range(1, 13)
    ],
    title="Month"
)


monthly_chart_col, monthly_notes_col = st.columns(
    [5, 0.35]
)

with monthly_chart_col:

    st.plotly_chart(
        fig_monthly,
        use_container_width=True,
        config={"displayModeBar": False}
    )

with monthly_notes_col:

    st.markdown("###")

    st.button(
        "?",
        key="monthly_notes",
        help="""
        **Methodological notes**

        - The monthly chart uses all valid date records in 2025.
        - Absolute counts show the total number of recorded incidents.
        - Average records per day divides the monthly total by
          the number of calendar days in that month.
        - Percentages show each month's share of the category's
          annual total.
        - The average-per-day measure accounts for different
          month lengths.
        - One year of data cannot establish recurring seasonality
          or long-term trends.
        """
    )


# ============================================================
# 10. HOUR × WEEKDAY HEATMAP
# ============================================================

st.divider()

st.subheader("5. Hour × weekday patterns")

st.write(
    """
    Explore how the combination of hour and weekday differs
    between crime categories. Select a category to investigate
    its temporal rhythm in more detail.
    """
)


heatmap_category = st.selectbox(
    "Choose a crime category for the heatmap",
    options=selected_categories,
    key="heatmap_category"
)


heatmap_measure = st.radio(
    "Heatmap measure",
    options=[
        "Crime counts",
        "Percentage within category"
    ],
    horizontal=True,
    key="heatmap_measure"
)


heat_data = hour_weekday[
    hour_weekday["category"] == heatmap_category
].copy()


heat_matrix = (
    heat_data
    .pivot_table(
        index="weekday",
        columns="hour",
        values="n",
        aggfunc="sum",
        fill_value=0,
        observed=True
    )
    .reindex(
        index=range(7),
        columns=range(24),
        fill_value=0
    )
)


if heatmap_measure == "Percentage within category":

    total = heat_matrix.to_numpy().sum()

    if total > 0:
        heat_matrix = heat_matrix / total * 100

    heat_colourbar = "Share of category records (%)"

else:

    heat_colourbar = "Crime records"


fig_heatmap = go.Figure(
    data=go.Heatmap(
        z=heat_matrix.to_numpy(),

        x=list(range(24)),

        y=WEEKDAY_SHORT,

        colorscale="Blues",

        colorbar=dict(
            title=heat_colourbar
        ),

        hovertemplate=(
            "Day: %{y}<br>"
            "Hour: %{x}:00<br>"
            "Value: %{z:.2f}"
            "<extra></extra>"
        )
    )
)


fig_heatmap.update_layout(
    title=f"Temporal distribution: {heatmap_category}",

    xaxis_title="Hour of day",

    yaxis_title="Day of the week",

    height=430,

    margin=dict(
        l=20,
        r=20,
        t=60,
        b=20
    )
)

fig_heatmap.update_xaxes(
    tickmode="linear",
    tick0=0,
    dtick=1
)


heatmap_col, heatmap_notes_col = st.columns(
    [5, 0.35]
)

with heatmap_col:

    st.plotly_chart(
        fig_heatmap,
        use_container_width=True,
        config={"displayModeBar": False}
    )

with heatmap_notes_col:

    st.markdown("###")

    st.button(
        "?",
        key="heatmap_notes",
        help="""
        **Methodological notes**

        - The heatmap uses hour_weekday_category.parquet.
        - Default-looking timestamps (00:00 and 12:00)
          have already been excluded during data preparation.
        - Each cell represents one weekday and one hour.
        - Crime counts show absolute records in each combination.
        - Percentages represent the share of the category's
          valid-time records in each combination.
        - The heatmap describes recorded incidents, not
          the probability of crime occurring.
        """
    )


# ============================================================
# 11. FINAL METHODOLOGICAL NOTES
# ============================================================

st.divider()

with st.expander("Methodological notes and data limitations"):

    st.markdown(
        """
        **Data coverage**

        - The analysis covers reported crime incidents in Chicago
          during 2025.
        - Crime categories follow the project's analytical grouping
          of the original crime types.
        - These groups are analytical choices, not official
          Chicago Police Department classifications.

        **Time-of-day analysis**

        - The hourly and weekday-hour charts use
          `hour_weekday_category.parquet`.
        - This dataset excludes records with default-looking
          timestamps at 00:00 and 12:00.
        - The excluded records remain in the full crime dataset
          and in analyses that do not require a reliable time of day.

        **Comparing categories**

        - Absolute counts describe the volume of recorded incidents.
        - Percentages within a category describe its temporal shape.
        - Categories with different total volumes should not be
          compared using percentages as if they were counts.
        - Weekly averages account for the number of occurrences
          of each weekday in 2025.
        - Monthly averages account for different month lengths.

        **Geographical map**

        - The map uses crimes with available geographical coordinates.
        - Coordinates are shifted to block level for privacy.
        - Crimes without coordinates are not displayed.
        - Heatmap intensity represents spatial concentration,
          not a population-normalised crime rate.

        **Interpretation**

        - The charts describe when crimes were recorded.
        - They do not necessarily identify the exact time
          when every incident occurred.
        - Recorded crime patterns may reflect reporting practices
          and other measurement limitations.
        - The dataset covers one year only, so it cannot establish
          long-term trends or recurring seasonal patterns.
        - Observed patterns do not establish causal relationships.
        """
    )


st.caption(
    "Sources: Chicago Data Portal, 2025 crime records. "
    "Processed datasets: crimes_clean.parquet, "
    "hour_weekday_category.parquet and crime_points.parquet."
)
