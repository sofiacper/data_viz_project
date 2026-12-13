
from pathlib import Path
import json
import calendar

import pandas as pd
import streamlit as st
import plotly.express as px


# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Geographical Temporal Patterns",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.title("Geographical Distribution of Temporal Patterns")

st.markdown(
    """
    Explore how the geographical distribution of recorded crime
    changes across different hours, weekdays, months and seasons.

    Select crime categories or individual crime types, choose a
    time period and compare the resulting geographical patterns.
    """
)


# ==================================================
# 2. PATHS AND DATA LOADING
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "analysis" / "data" / "processed"

CRIMES_PATH = DATA_DIR / "crimes_clean.parquet"
PROFILE_PATH = DATA_DIR / "area_profile.parquet"
GEOJSON_PATH = DATA_DIR / "community_areas.geojson"

FEATURE_ID_KEY = "properties.community_area"


@st.cache_data
def load_data():

    crimes = pd.read_parquet(CRIMES_PATH)
    profile = pd.read_parquet(PROFILE_PATH)

    with open(GEOJSON_PATH, encoding="utf-8") as f:
        geojson = json.load(f)

    # Convert data types
    crimes["date"] = pd.to_datetime(
        crimes["date"], errors="coerce"
    )

    crimes["community_area"] = pd.to_numeric(
        crimes["community_area"], errors="coerce"
    )

    crimes["hour"] = pd.to_numeric(
        crimes["hour"], errors="coerce"
    )

    profile["community_area"] = pd.to_numeric(
        profile["community_area"], errors="coerce"
    )

    profile["population"] = pd.to_numeric(
        profile["population"], errors="coerce"
    )

    crimes = crimes.dropna(
        subset=["date", "community_area"]
    ).copy()

    profile = profile.dropna(
        subset=["community_area"]
    ).copy()

    crimes["community_area"] = (
        crimes["community_area"].astype(int)
    )

    profile["community_area"] = (
        profile["community_area"].astype(int)
    )

    # Get community area identifiers from GeoJSON
    geojson_ids = sorted({
        int(feature["properties"]["community_area"])
        for feature in geojson["features"]
        if feature["properties"].get("community_area") is not None
    })

    # Keep only areas that can be represented on the map
    crimes = crimes[
        crimes["community_area"].isin(geojson_ids)
    ].copy()

    # Avoid duplicated population records
    profile = profile.drop_duplicates(
        subset=["community_area"]
    )

    return crimes, profile, geojson, geojson_ids


crimes, profile, geojson, geojson_ids = load_data()

# Keep 2025 records only
crimes = crimes[
    crimes["date"].dt.year == 2025
].copy()

if crimes.empty:
    st.error("No 2025 crime records were found.")
    st.stop()


ALL_CATEGORIES = sorted(
    crimes["category"].dropna().unique().tolist()
)

WEEKDAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday"
]

SEASONS = [
    "Winter",
    "Spring",
    "Summer",
    "Autumn"
]


def get_season(month):

    if month in [12, 1, 2]:
        return "Winter"
    elif month in [3, 4, 5]:
        return "Spring"
    elif month in [6, 7, 8]:
        return "Summer"
    else:
        return "Autumn"


# ==================================================
# 3. GENERAL FILTERS
# ==================================================


# ==================================================
# 3. GENERAL DATE FILTER
# ==================================================

st.sidebar.header("Filters")

date_scope = st.sidebar.selectbox(
    "Date scope",
    [
        "Whole year",
        "Selected months",
        "Custom date range"
    ],
    key="geo_date_scope"
)

filtered = crimes.copy()

if date_scope == "Selected months":

    available_months = sorted(
        filtered["date"].dt.month.unique().tolist()
    )

    selected_months_scope = st.sidebar.multiselect(
        "Select months",
        available_months,
        default=available_months,
        format_func=lambda x: calendar.month_name[x],
        key="geo_scope_months"
    )

    if not selected_months_scope:
        st.warning("Please select at least one month.")
        st.stop()

    filtered = filtered[
        filtered["date"].dt.month.isin(selected_months_scope)
    ]

elif date_scope == "Custom date range":

    min_date = crimes["date"].min().date()
    max_date = crimes["date"].max().date()

    date_range = st.sidebar.date_input(
        "Select date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        key="geo_custom_dates"
    )

    if len(date_range) == 2:

        start_date, end_date = date_range

        if start_date > end_date:
            st.sidebar.error(
                "The start date must be before the end date."
            )
            st.stop()

        filtered = filtered[
            filtered["date"].dt.date.between(
                start_date, end_date
            )
        ]


# ---------------------------------------------
# Crime category
# ---------------------------------------------

selected_categories = st.sidebar.multiselect(
    "Crime categories",
    ALL_CATEGORIES,
    default=ALL_CATEGORIES,
    key="geo_categories"
)

if not selected_categories:
    st.warning("Please select at least one crime category.")
    st.stop()

filtered = filtered[
    filtered["category"].isin(selected_categories)
]


# ---------------------------------------------
# Individual crime types
# ---------------------------------------------

if "primary_type" in filtered.columns:

    available_types = sorted(
        filtered["primary_type"].dropna().unique().tolist()
    )

    selected_types = st.sidebar.multiselect(
        "Individual crime types (optional)",
        available_types,
        default=[],
        help=(
            "Leave empty to include all crime types "
            "within the selected categories."
        ),
        key="geo_types"
    )

    if selected_types:
        filtered = filtered[
            filtered["primary_type"].isin(selected_types)
        ]


if filtered.empty:
    st.warning("No crimes match the selected filters.")
    st.stop()


# ==================================================
# 4. DISPLAY OPTIONS AND MAP MEASURE
# ==================================================

st.sidebar.divider()
st.sidebar.subheader("Map display")

display_mode = st.sidebar.radio(
    "Display option",
    [
        "Overall distribution",
        "Temporal comparison"
    ],
    key="geo_display_mode"
)

measure = st.sidebar.radio(
    "Map measure",
    [
        "Crime count",
        "Rate per 1,000 residents",
        "Percentage share"
    ],
    key="geo_measure"
)

if measure == "Crime count":
    value_col = "crime_count"
    colour_label = "Number of crimes"

elif measure == "Rate per 1,000 residents":
    value_col = "crime_rate"
    colour_label = "Crimes per 1,000 residents"

else:
    value_col = "crime_share"
    colour_label = "Share of selected crimes (%)"


# ==================================================
# 5. MAP DATA PREPARATION
# ==================================================

def prepare_map_data(data):

    # Count unique incidents in each community area
    counts = (
        data.groupby("community_area", as_index=False)
        .agg(crime_count=("id", "nunique"))
    )

    # Start with all mapped community areas
    area_data = pd.DataFrame({
        "community_area": geojson_ids
    })

    # Add population and area names
    profile_columns = ["community_area", "population"]

    if "area_name" in profile.columns:
        profile_columns.append("area_name")

    area_data = area_data.merge(
        profile[profile_columns],
        on="community_area",
        how="left"
    )

    area_data = area_data.merge(
        counts,
        on="community_area",
        how="left"
    )

    # Areas without recorded crimes receive zero
    area_data["crime_count"] = (
        area_data["crime_count"].fillna(0)
    )

    area_data["population"] = (
        area_data["population"].fillna(0)
    )

    # Calculate rate per 1,000 residents
    area_data["crime_rate"] = (
        area_data["crime_count"]
        .div(area_data["population"].where(
            area_data["population"] > 0
        ))
        * 1000
    ).fillna(0)

    # Calculate percentage share of selected crimes
    total_crimes = area_data["crime_count"].sum()

    if total_crimes > 0:
        area_data["crime_share"] = (
            area_data["crime_count"] / total_crimes * 100
        )
    else:
        area_data["crime_share"] = 0

    # Final value used to colour the map
    area_data["map_value"] = area_data[value_col]

    return area_data


# ==================================================
# 6. BUILD CHOROPLETH MAP
# ==================================================

def build_map(data, title, color_range=None):

    fig = px.choropleth_map(
        data,
        geojson=geojson,
        locations="community_area",
        featureidkey=FEATURE_ID_KEY,
        color="map_value",
        color_continuous_scale="YlOrRd",
        range_color=color_range,
        map_style="carto-positron",
        center={
            "lat": 41.8781,
            "lon": -87.6298
        },
        zoom=9,
        opacity=0.75,
        hover_data={
            "community_area": True,
            "crime_count": ":,.0f",
            "population": ":,.0f",
            "crime_rate": ":.2f",
            "crime_share": ":.2f",
            "map_value": False
        },
        labels={
            "community_area": "Community area",
            "crime_count": "Crime count",
            "population": "Population",
            "crime_rate": "Rate per 1,000 residents",
            "crime_share": "Percentage share (%)",
            "map_value": colour_label
        },
        title=title
    )

    fig.update_layout(
        height=440,
        margin=dict(l=0, r=0, t=45, b=0),
        coloraxis_colorbar=dict(
            title=colour_label
        )
    )

    return fig


# ==================================================
# 7. OVERALL DISTRIBUTION
# ==================================================

if display_mode == "Overall distribution":

    st.subheader("Overall geographical distribution")

    st.markdown(
        """
        This map aggregates all incidents matching the selected
        date period, categories and crime types.
        """
    )

    overall_map_data = prepare_map_data(filtered)

    colour_range = (
        0,
        max(overall_map_data["map_value"].max(), 1)
    )

    fig = build_map(
        overall_map_data,
        "Overall distribution of selected crimes",
        colour_range
    )

    total_incidents = filtered["id"].nunique()

    st.metric(
        "Recorded incidents represented",
        f"{total_incidents:,}"
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False}
    )


# ==================================================
# 8. TEMPORAL COMPARISON
# ==================================================

else:

    st.subheader("Temporal geographical comparison")

    st.markdown(
        """
        Each map represents the geographical distribution of the
        selected crimes during a different time period.

        All other filters remain the same across the maps.
        """
    )

    compare_by = st.sidebar.selectbox(
        "Compare maps by",
        [
            "Hour intervals",
            "Weekdays",
            "Months",
            "Seasons"
        ],
        key="geo_compare_by"
    )

    # Each item will contain a map title and the
    # crime records belonging to that time period.
    map_items = []

    comparison_universe = filtered.copy()

    # Reference map and weekday-average settings
    reference_universe = comparison_universe.copy()

    period_average_divisors = {}
    reference_average_divisor = None
    period_notes = {}


    # --------------------------------------------------
    # 8A. HOUR INTERVALS
    # --------------------------------------------------

    if compare_by == "Hour intervals":

        st.sidebar.markdown("**Hour interval settings**")

        start_hour = st.sidebar.selectbox(
            "Start hour",
            range(24),
            index=0,
            format_func=lambda x: f"{x:02d}:00",
            key="geo_hour_start"
        )

        end_hour = st.sidebar.selectbox(
            "End hour",
            range(1, 25),
            index=23,
            format_func=lambda x: (
                "24:00" if x == 24 else f"{x:02d}:00"
            ),
            key="geo_hour_end"
        )

        interval_hours = st.sidebar.number_input(
            "Interval length (hours)",
            min_value=1,
            max_value=24,
            value=3,
            step=1,
            key="geo_interval_length"
        )

        if start_hour >= end_hour:
            st.error(
                "The end hour must be later than the start hour."
            )
            st.stop()

        # Exclude suspicious or unavailable timestamps
        comparison_universe = comparison_universe[
            comparison_universe["hour"].between(0, 23)
        ].copy()

        if "ts_suspicious" in comparison_universe.columns:

            suspicious = (
                comparison_universe["ts_suspicious"]
                .fillna(False)
                .astype(str)
                .str.lower()
                .isin(["true", "1", "yes", "y"])
            )

            comparison_universe = comparison_universe[
                ~suspicious
            ].copy()

        # Apply the chosen start and end hours
        comparison_universe = comparison_universe[
            (comparison_universe["hour"] >= start_hour)
            & (comparison_universe["hour"] < end_hour)
        ].copy()

        # Build intervals
        for hour_start in range(
            start_hour, end_hour, int(interval_hours)
        ):

            hour_end = min(
                hour_start + int(interval_hours),
                end_hour
            )

            period_data = comparison_universe[
                (comparison_universe["hour"] >= hour_start)
                & (comparison_universe["hour"] < hour_end)
            ]

            label_end = (
                "24:00" if hour_end == 24
                else f"{hour_end:02d}:00"
            )

            period_label = (
                f"{hour_start:02d}:00 – {label_end}"
            )

            map_items.append(
                (period_label, period_data)
            )

        st.caption(
            "Hourly comparisons exclude records flagged as "
            "having suspicious timestamps."
        )



    # --------------------------------------------------
    # 8B. WEEKDAYS
    # --------------------------------------------------

    elif compare_by == "Weekdays":

        comparison_universe = comparison_universe.copy()

        comparison_universe["_weekday"] = (
            comparison_universe["date"].dt.dayofweek
        )

        comparison_universe["_month"] = (
            comparison_universe["date"].dt.month
        )

        weekday_mode = st.sidebar.radio(
            "Weekday comparison",
            [
                "Compare different weekdays",
                "Compare one weekday across months"
            ],
            key="geo_weekday_mode",
            help="""
            **Compare different weekdays:** Creates one map for each
            selected day. For example, all Mondays in the selected
            period are combined into one map.

            **Compare one weekday across months:** Select one day
            to compare all its occurrences across different months.

            Saturday and Sunday are treated as separate days.
            """
        )

        available_days = [
            day for day in WEEKDAYS
            if (
                comparison_universe["_weekday"]
                == WEEKDAYS.index(day)
            ).any()
        ]

        # ---------------------------------------------
        # OPTION 1: DIFFERENT WEEKDAYS
        # ---------------------------------------------

        if weekday_mode == "Compare different weekdays":

            selected_days = st.sidebar.multiselect(
                "Weekdays to compare",
                available_days,
                default=available_days,
                key="geo_compare_weekdays"
            )

            if not selected_days:
                st.warning("Select at least one weekday.")
                st.stop()

            for day in selected_days:

                day_number = WEEKDAYS.index(day)

                period_data = comparison_universe[
                    comparison_universe["_weekday"] == day_number
                ]

                map_items.append(
                    (day, period_data)
                )

        # ---------------------------------------------
        # OPTION 2: ONE WEEKDAY BY MONTH
        # ---------------------------------------------

        else:

            selected_day = st.sidebar.selectbox(
                "Select weekday",
                available_days,
                key="geo_monthly_weekday"
            )

            day_number = WEEKDAYS.index(selected_day)

            # Determine months included in the date scope
            if date_scope == "Whole year":
                months_to_compare = list(range(1, 13))

            elif date_scope == "Selected months":
                months_to_compare = selected_months_scope

            else:
                months_to_compare = sorted(
                    set(
                        pd.period_range(
                            pd.Timestamp(start_date),
                            pd.Timestamp(end_date),
                            freq="M"
                        ).month.tolist()
                    )
                )

            # Reference data: selected weekday across all dates
            reference_universe = comparison_universe[
                comparison_universe["_weekday"] == day_number
            ].copy()

            monthly_occurrences = {}

            for month in months_to_compare:

                month_start = pd.Timestamp(
                    year=2025, month=month, day=1
                )

                month_end = pd.Timestamp(
                    year=2025,
                    month=month,
                    day=calendar.monthrange(2025, month)[1]
                )

                # Respect custom date boundaries
                if date_scope == "Custom date range":

                    month_start = max(
                        month_start,
                        pd.Timestamp(start_date)
                    )

                    month_end = min(
                        month_end,
                        pd.Timestamp(end_date)
                    )

                if month_start > month_end:
                    continue

                calendar_days = pd.date_range(
                    month_start,
                    month_end,
                    freq="D"
                )

                occurrence_count = int(
                    (calendar_days.dayofweek == day_number).sum()
                )

                if occurrence_count > 0:
                    monthly_occurrences[month] = occurrence_count

            if not monthly_occurrences:
                st.warning(
                    "No occurrences of this weekday in the selected dates."
                )
                st.stop()

            # Average reference map divisor
            reference_average_divisor = sum(
                monthly_occurrences.values()
            )

            reference_total = reference_universe["id"].nunique()

            period_notes["Overall reference"] = (
                f"{reference_total:,} incidents across "
                f"{reference_average_divisor} {selected_day}s "
                f"· {reference_total / reference_average_divisor:,.1f} "
                f"average incidents per {selected_day}"
            )

            # Create one map per month
            for month, occurrence_count in monthly_occurrences.items():

                period_data = reference_universe[
                    reference_universe["date"].dt.month == month
                ].copy()

                period_label = (
                    f"{selected_day} — {calendar.month_name[month]}"
                )

                map_items.append(
                    (period_label, period_data)
                )

                period_average_divisors[period_label] = (
                    occurrence_count
                )

                monthly_total = period_data["id"].nunique()

                period_notes[period_label] = (
                    f"{monthly_total:,} incidents across "
                    f"{occurrence_count} {selected_day}s "
                    f"· {monthly_total / occurrence_count:,.1f} "
                    f"average incidents per {selected_day}"
                )

            # Update labels for average maps
            if measure == "Crime count":
                colour_label = "Average incidents per weekday"

            elif measure == "Rate per 1,000 residents":
                colour_label = (
                    "Average weekday incidents per 1,000 residents"
                )

            else:
                colour_label = "Share of selected weekday incidents (%)"

    

    # --------------------------------------------------
    # 8C. MONTHS
    # --------------------------------------------------

    elif compare_by == "Months":

        comparison_universe["_month"] = (
            comparison_universe["date"].dt.month
        )

        available_months = sorted(
            comparison_universe["_month"].unique().tolist()
        )

        for month in available_months:

            period_data = comparison_universe[
                comparison_universe["_month"] == month
            ]

            map_items.append(
                (calendar.month_name[month], period_data)
            )
    

    # --------------------------------------------------
    # 8D. SEASONS
    # --------------------------------------------------

    elif compare_by == "Seasons":

        comparison_universe["_season"] = (
            comparison_universe["date"].dt.month.map(get_season)
        )

        available_seasons = [
            season for season in SEASONS
            if season in comparison_universe["_season"].unique()
        ]

        selected_seasons = st.sidebar.multiselect(
            "Seasons to include",
            available_seasons,
            default=available_seasons,
            key="geo_compare_seasons"
        )

        if not selected_seasons:
            st.warning("Select at least one season.")
            st.stop()

        comparison_universe = comparison_universe[
            comparison_universe["_season"].isin(
                selected_seasons
            )
        ].copy()

        for season in selected_seasons:

            period_data = comparison_universe[
                comparison_universe["_season"] == season
            ]

            map_items.append(
                (season, period_data)
            )


    # --------------------------------------------------
    # 8E. CHECK THAT COMPARISON PERIODS EXIST
    # --------------------------------------------------

    if not map_items:
        st.warning("No comparison periods are available.")
        st.stop()

    include_reference = st.checkbox(
        "Include overall reference map",
        value=True,
        help=(
            "Adds a map showing all incidents across the "
            "selected comparison periods."
        ),
        key="geo_reference_map"
    )

    

    # --------------------------------------------------
    # 8F. PREPARE ALL MAPS
    # --------------------------------------------------

    prepared_maps = []


    def apply_weekday_average(map_data, occurrence_count):

        map_data = map_data.copy()

        # Average incident count per occurrence of the weekday
        map_data["crime_count"] = (
            map_data["crime_count"] / occurrence_count
        )

        # Average rate per 1,000 residents
        map_data["crime_rate"] = (
            map_data["crime_rate"] / occurrence_count
        )

        # Percentage share remains unchanged:
        # it already represents the distribution within that month.
        map_data["map_value"] = map_data[value_col]

        return map_data


    # Overall reference map
    if include_reference and len(map_items) > 1:

        reference_map_data = prepare_map_data(reference_universe)

        # For weekday-by-month comparisons, the reference is also
        # an average per occurrence of the selected weekday.
        if reference_average_divisor is not None:

            reference_map_data = apply_weekday_average(
                reference_map_data,
                reference_average_divisor
            )

        prepared_maps.append(
            (
                "Overall reference",
                reference_universe,
                reference_map_data
            )
        )

    elif include_reference and len(map_items) == 1:

        st.info(
            "Only one comparison period is selected. "
            "The reference map would be identical, so it has been omitted."
        )


    # Individual temporal maps
    for period_label, period_data in map_items:

        map_data = prepare_map_data(period_data)

        # Apply averaging only for weekday-by-month comparisons
        if period_label in period_average_divisors:

            map_data = apply_weekday_average(
                map_data,
                period_average_divisors[period_label]
            )

        prepared_maps.append(
            (
                period_label,
                period_data,
                map_data
            )
        )




    # --------------------------------------------------
    # 8G. SHARED COLOUR SCALE FOR TEMPORAL MAPS
    # --------------------------------------------------

    temporal_entries = [
        entry for entry in prepared_maps
        if entry[0] != "Overall reference"
    ]

    reference_entries = [
        entry for entry in prepared_maps
        if entry[0] == "Overall reference"
    ]

    if not temporal_entries:
        st.warning("No temporal maps are available.")
        st.stop()

    # For weekday averages, the reference is comparable
    # with the individual monthly maps.
    reference_comparable = (
        reference_average_divisor is not None
    )

    if reference_comparable:
        comparable_entries = temporal_entries + reference_entries
    else:
        comparable_entries = temporal_entries

    global_max = max(
        float(map_data["map_value"].max())
        for _, _, map_data in comparable_entries
    )

    shared_range = (
        0,
        max(global_max, 1)
    )

    # Separate reference scale for non-average comparisons
    reference_range = None

    if reference_entries and not reference_comparable:

        reference_max = float(
            reference_entries[0][2]["map_value"].max()
        )

        reference_range = (
            0,
            max(reference_max, 1)
        )

    elif reference_comparable:

        reference_range = shared_range

    
    # --------------------------------------------------
    # 8H. DISPLAY SMALL MULTIPLES (ALIGNED ROWS)
    # --------------------------------------------------

    st.markdown(
        f"**Comparison:** {compare_by}  "
        f"| **Measure:** {measure}"
    )

    st.caption(
        f"{len(map_items)} temporal periods selected. "
        "All temporal maps use the same colour scale."
    )

    # Display maps in pairs, creating a new row each time.
    # This keeps the maps aligned horizontally.

    for row_start in range(0, len(prepared_maps), 2):

        row_columns = st.columns(2)

        row_items = prepared_maps[row_start:row_start + 2]

        for column, (title, period_data, map_data) in zip(
            row_columns, row_items
        ):

            is_reference = title == "Overall reference"

            if is_reference:
                colour_range = reference_range
                map_title = "Overall reference"
            else:
                colour_range = shared_range
                map_title = title

            total_period_incidents = (
                period_data["id"].nunique()
            )

            fig = build_map(
                map_data,
                map_title,
                colour_range
            )

            # Remove internal Plotly title and use a fixed map height
            fig.update_layout(
                title=None,
                height=440,
                margin=dict(
                    l=0,
                    r=0,
                    t=0,
                    b=0
                )
            )

            with column:

                st.markdown(f"**{map_title}**")

                st.caption(
                    period_notes.get(
                        title,
                        f"{total_period_incidents:,} recorded incidents"
                    )
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=f"geo_map_{row_start}_{map_title}"
                )


# ==================================================
# 9. METHODOLOGICAL NOTE
# ==================================================

st.divider()

st.markdown(
    """
    **How to interpret these maps**

    - **Crime count:** Number of recorded incidents in each
      community area during the selected period.
    - **Rate per 1,000 residents:** Number of recorded incidents
      relative to the area's population.
    - **Percentage share:** Percentage of all selected incidents
      in the relevant period that occurred in each community area.

    Rates are calculated using the population values in the area
    profile dataset. They are not annualised for shorter periods.
    Percentage shares describe the geographical distribution of
    recorded incidents, not the percentage of residents affected.

    Hourly comparisons exclude records flagged as suspicious
    timestamps. These maps describe recorded crime patterns and
    should not be interpreted as evidence of causation.
    """
)
