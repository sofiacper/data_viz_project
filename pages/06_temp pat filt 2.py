
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


# ============================================================
# 1. PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Temporal Crime Heatmap",
    page_icon="🌡️",
    layout="wide"
)

st.title("Temporal Crime Heatmap Explorer")

st.markdown(
    """
    Explore how crime patterns vary throughout the year.
    Choose the temporal dimensions, crime groups and measure
    to investigate different patterns.
    """
)


# ============================================================
# 2. LOAD DATA
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "analysis" / "data" / "processed" / "crimes_clean.parquet"


@st.cache_data
def load_data(path):
    df = pd.read_parquet(path)

    df["date"] = pd.to_datetime(df["date"])

    df["month"] = df["date"].dt.month
    df["weekday"] = df["date"].dt.dayofweek
    df["hour"] = df["hour"].astype("Int64")

    return df


df = load_data(DATA_PATH)


# ============================================================
# 3. CONSTANTS
# ============================================================

MONTH_NAMES = [
    "January", "February", "March", "April",
    "May", "June", "July", "August",
    "September", "October", "November", "December"
]

WEEKDAY_NAMES = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday"
]

TEMPORAL_OPTIONS = {
    "Hour × Weekday": {
        "x": "hour",
        "y": "weekday",
        "x_title": "Hour of day",
        "y_title": "Day of week"
    },
    "Hour × Month": {
        "x": "hour",
        "y": "month",
        "x_title": "Hour of day",
        "y_title": "Month"
    },
    "Weekday × Month": {
        "x": "weekday",
        "y": "month",
        "x_title": "Day of week",
        "y_title": "Month"
    }
}


# ============================================================
# 4. FILTER CONTROLS
# ============================================================

st.markdown("""
<style>
/* Smaller, lighter filter labels */
div[data-testid="stSelectbox"] label,
div[data-testid="stMultiSelect"] label,
div[data-testid="stRadio"] label {
    font-size: 13px;
    font-weight: 500;
    color: #555;
}

/* Subtle selectbox and multiselect borders */
div[data-baseweb="select"] > div {
    min-height: 38px;
    border-radius: 6px;
    border: 1px solid #D9DDE3;
    box-shadow: none;
}

/* Cleaner expander */
div[data-testid="stExpander"] {
    border: 1px solid #E5E7EB;
    border-radius: 8px;
}

/* Slightly reduce spacing between elements */
div[data-testid="stVerticalBlock"] {
    gap: 0.7rem;
}
</style>
""", unsafe_allow_html=True)

st.markdown("### Explore crime patterns")

# Main filters
col1, col2 = st.columns(2)

with col1:
    temporal_choice = st.selectbox(
        "Temporal dimensions",
        options=list(TEMPORAL_OPTIONS.keys()),
        index=0
    )

with col2:
    measure = st.selectbox(
        "Measure",
        options=["Crime count", "Percentage"]
    )

# Secondary controls
col1, col2 = st.columns(2)

with col1:
    crime_mode = st.radio(
        "Explore",
        options=[
            "All crimes",
            "Crime categories",
            "Individual crime types"
        ],
        horizontal=True
    )

with col2:
    display_mode = st.selectbox(
        "Heatmap layout",
        options=[
            "Single heatmap",
            "Multiple heatmaps"
        ]
    )


# ============================================================
# 5. CRIME FILTERING
# ============================================================

filtered_df = df.copy()

selected_categories = []
selected_types = []

# Only show detailed crime filters when needed
with st.expander(
    "Refine crime selection",
    expanded=(crime_mode != "All crimes")
):

    if crime_mode == "Crime categories":

        categories = sorted(
            filtered_df["category"].dropna().unique()
        )

        selected_categories = st.multiselect(
            "Crime categories",
            options=categories,
            default=categories
        )

        filtered_df = filtered_df[
            filtered_df["category"].isin(selected_categories)
        ]

    elif crime_mode == "Individual crime types":

        available_types = sorted(
            filtered_df["primary_type"].dropna().unique()
        )

        selected_types = st.multiselect(
            "Individual crime types (maximum 6)",
            options=available_types,
            default=[]
        )

        if len(selected_types) > 6:
            st.warning("Please select a maximum of 6 crime types.")
            st.stop()

        filtered_df = filtered_df[
            filtered_df["primary_type"].isin(selected_types)
        ]


if filtered_df.empty:
    st.warning("No crime records match your selection.")
    st.stop()


# ============================================================
# 6. TEMPORAL FILTERING
# ============================================================

x_axis = TEMPORAL_OPTIONS[temporal_choice]["x"]
y_axis = TEMPORAL_OPTIONS[temporal_choice]["y"]

x_title = TEMPORAL_OPTIONS[temporal_choice]["x_title"]
y_title = TEMPORAL_OPTIONS[temporal_choice]["y_title"]


# Hourly combinations exclude suspicious timestamps.
if "hour" in [x_axis, y_axis]:

    suspicious_count = int(
        filtered_df["ts_suspicious"].fillna(False).sum()
    )

    filtered_df = filtered_df[
        ~filtered_df["ts_suspicious"].fillna(False)
    ]

    st.caption(
        f"{suspicious_count:,} records with suspicious default "
        "timestamps excluded from this hourly analysis."
    )


if filtered_df.empty:
    st.warning("No records remain after applying the timestamp filter.")
    st.stop()


# ============================================================
# 7. DISPLAY MODE
# ============================================================

split_by = None
series_selection = None

if display_mode == "Multiple heatmaps":

    if crime_mode == "All crimes":
        split_by = "category"

    elif crime_mode == "Crime categories":
        split_by = "category"

    else:
        split_by = "primary_type"

    series_selection = sorted(
        filtered_df[split_by].dropna().unique()
    )

    if len(series_selection) == 0:
        st.warning("No crime groups are available.")
        st.stop()


# ============================================================
# 8. PREPARE TEMPORAL LABELS
# ============================================================

working_df = filtered_df.copy()

if x_axis == "weekday":
    working_df["x_label"] = working_df["weekday"].map(
        dict(enumerate(WEEKDAY_NAMES))
    )
elif x_axis == "month":
    working_df["x_label"] = working_df["month"].map(
        lambda value: MONTH_NAMES[value - 1]
    )
else:
    working_df["x_label"] = working_df["hour"]

if y_axis == "weekday":
    working_df["y_label"] = working_df["weekday"].map(
        dict(enumerate(WEEKDAY_NAMES))
    )
elif y_axis == "month":
    working_df["y_label"] = working_df["month"].map(
        lambda value: MONTH_NAMES[value - 1]
    )
else:
    working_df["y_label"] = working_df["hour"]


# Define the complete axis order, including periods with zero crimes.
def get_axis_order(axis):
    if axis == "hour":
        return list(range(24))
    elif axis == "weekday":
        return WEEKDAY_NAMES
    else:
        return MONTH_NAMES


x_order = get_axis_order(x_axis)
y_order = get_axis_order(y_axis)


# ============================================================
# 9. AGGREGATE DATA
# ============================================================

group_columns = ["y_label", "x_label"]

if display_mode == "Multiple heatmaps":
    group_columns.append(split_by)

aggregated = (
    working_df
    .groupby(group_columns, observed=True)
    .size()
    .reset_index(name="Crime count")
)


# ============================================================
# 10. CONVERT COUNTS TO PERCENTAGES
# ============================================================

if measure == "Percentage":

    if display_mode == "Multiple heatmaps":

        denominator = (
            aggregated
            .groupby(split_by)["Crime count"]
            .transform("sum")
        )

    else:
        denominator = aggregated["Crime count"].sum()

    aggregated["Value"] = (
        aggregated["Crime count"] / denominator * 100
    )

    colorbar_title = "Percentage (%)"

else:

    aggregated["Value"] = aggregated["Crime count"]

    colorbar_title = "Number of crimes"


# ============================================================
# 11. CREATE COMPLETE HEATMAP GRID
# ============================================================

def create_heatmap_data(data, series=None):

    if series is not None:
        data = data[data[split_by] == series]

    pivot = data.pivot_table(
        index="y_label",
        columns="x_label",
        values="Value",
        aggfunc="sum",
        fill_value=0
    )

    pivot = pivot.reindex(
        index=y_order,
        columns=x_order,
        fill_value=0
    )

    return pivot


# ============================================================
# 12. CREATE VISUALIZATION
# ============================================================

if display_mode == "Single heatmap":

    matrix = create_heatmap_data(aggregated)

    fig = go.Figure(
        data=go.Heatmap(
            z=matrix.values,
            x=matrix.columns,
            y=matrix.index,
            colorscale="YlOrRd",
            colorbar=dict(title=colorbar_title),
            hovertemplate=(
                f"{x_title}: %{{x}}<br>"
                f"{y_title}: %{{y}}<br>"
                f"{colorbar_title}: %{{z:.2f}}"
                "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        xaxis_title=x_title,
        yaxis_title=y_title,
        height=600,
        margin=dict(l=80, r=40, t=40, b=80)
    )


else:

    # Number of heatmaps displayed in each row
    plots_per_row = 3

    number_of_plots = len(series_selection)

    number_of_rows = (
        number_of_plots + plots_per_row - 1
    ) // plots_per_row

    fig = make_subplots(
        rows=number_of_rows,
        cols=plots_per_row,
        subplot_titles=series_selection,
        shared_yaxes=True,
        horizontal_spacing=0.10,
        vertical_spacing=0.15
    )

    matrices = [
        create_heatmap_data(aggregated, series)
        for series in series_selection
    ]

    # Use one common colour range for fair comparison.
    common_max = max(
        float(matrix.values.max())
        for matrix in matrices
    )

    common_min = 0

    for index, (series, matrix) in enumerate(
        zip(series_selection, matrices),
        start=1
    ):

        # Calculate the position of each heatmap
        row = (index - 1) // plots_per_row + 1
        col = (index - 1) % plots_per_row + 1

        fig.add_trace(
            go.Heatmap(
                z=matrix.values,
                x=matrix.columns,
                y=matrix.index,
                colorscale="YlOrRd",
                zmin=common_min,
                zmax=common_max,
                showscale=(index == number_of_plots),
                colorbar=dict(title=colorbar_title),
                hovertemplate=(
                    f"<b>{series}</b><br>"
                    f"{x_title}: %{{x}}<br>"
                    f"{y_title}: %{{y}}<br>"
                    f"{colorbar_title}: %{{z:.2f}}"
                    "<extra></extra>"
                )
            ),
            row=row,
            col=col
        )

    fig.update_layout(
        height=450 * number_of_rows,
        showlegend=False,
        margin=dict(l=80, r=40, t=80, b=80)
    )

    fig.update_xaxes(title_text=x_title)

    fig.update_yaxes(
        title_text=y_title,
        showticklabels=True
    )

# ============================================================
# 14. SUMMARY METRICS
# ============================================================

st.markdown("---")
st.subheader("Summary")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Crime records analysed",
    f"{len(filtered_df):,}"
)

col2.metric(
    "Crime categories",
    filtered_df["category"].nunique()
)

col3.metric(
    "Crime types",
    filtered_df["primary_type"].nunique()
)

# ============================================================
# 13. DISPLAY
# ============================================================

st.plotly_chart(
    fig,
    use_container_width=True,
    config={
        "displayModeBar": True,
        "scrollZoom": True
    }
)




