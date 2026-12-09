
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px


# ---------------------------------------------------------
# PAGE SETUP
# ---------------------------------------------------------

st.set_page_config(
    page_title="Crime Trends & Temporal Analysis",
    page_icon="📈",
    layout="wide",
)


# ---------------------------------------------------------
# DATA
# ---------------------------------------------------------

DATA_PATH = (
    Path(__file__).resolve().parents[1]
    / "analysis"
    / "data"
    / "processed"
    / "crimes_clean.parquet"
)


@st.cache_data
def load_data():
    df = pd.read_parquet(DATA_PATH)

    df["date"] = pd.to_datetime(
        df["date"], errors="coerce"
    )

    df = df.dropna(subset=["date"]).copy()

    df = df[df["date"].dt.year == 2025].copy()

    df["date_only"] = df["date"].dt.normalize()
    df["hour"] = pd.to_numeric(
        df["hour"], errors="coerce"
    )

    return df


df = load_data()


# ---------------------------------------------------------
# PAGE INTRODUCTION
# ---------------------------------------------------------

st.title("Crime Trends & Temporal Analysis")

st.write(
    "Explore how recorded crime changes over time, compare crime "
    "categories, and examine differences in temporal patterns."
)

st.caption(
    "Use the filters in the sidebar to select the crime records "
    "you want to explore. You can zoom, pan and reset the chart "
    "using the Plotly toolbar."
)


min_date = df["date_only"].min().date()
max_date = df["date_only"].max().date()


# ---------------------------------------------------------
# SIDEBAR FILTERS
# ---------------------------------------------------------

with st.sidebar:

    st.title("Chart filters")

    st.subheader("1. Time period")

    period_choice = st.selectbox(
        "Time period",
        [
            "Full year",
            "Select a month",
            "Custom date range",
        ],
    )

    if period_choice == "Full year":

        start_date = min_date
        end_date = max_date

    elif period_choice == "Select a month":

        available_months = sorted(
            df["date_only"].dt.to_period("M").unique()
        )

        month_options = [
            str(month) for month in available_months
        ]

        selected_month = st.selectbox(
            "Month",
            month_options,
            format_func=lambda x: pd.Period(x).strftime("%B %Y"),
        )

        month_period = pd.Period(
            selected_month, freq="M"
        )

        start_date = month_period.start_time.date()
        end_date = month_period.end_time.date()

    else:

        start_date = st.date_input(
            "Start date",
            value=min_date,
            min_value=min_date,
            max_value=max_date,
        )

        end_date = st.date_input(
            "End date",
            value=max_date,
            min_value=min_date,
            max_value=max_date,
        )

    if start_date > end_date:

        st.warning(
            "The start date must be before the end date."
        )

        start_date, end_date = end_date, start_date

    start_ts = pd.Timestamp(start_date)

    end_ts = (
        pd.Timestamp(end_date)
        + pd.Timedelta(days=1)
    )

    date_filtered = df[
        (df["date"] >= start_ts)
        & (df["date"] < end_ts)
    ].copy()

    st.divider()

    st.subheader("2. Crime selection")

    explore_mode = st.selectbox(
        "What would you like to explore?",
        [
            "Total crime",
            "Crime categories",
            "Individual crime types",
        ],
    )

    available_categories = sorted(
        date_filtered["category"]
        .dropna()
        .unique()
        .tolist()
    )

    plot_data = date_filtered.copy()
    series_names = []
    selection_note = None

    if explore_mode == "Total crime":

        plot_data["Series"] = "Total crime"
        series_names = ["Total crime"]

    elif explore_mode == "Crime categories":

        selected_categories = st.multiselect(
            "Choose crime categories",
            available_categories,
            default=available_categories,
        )

        if selected_categories:

            plot_data = date_filtered[
                date_filtered["category"].isin(
                    selected_categories
                )
            ].copy()

            plot_data["Series"] = plot_data["category"]
            series_names = selected_categories

        else:

            plot_data = date_filtered.iloc[0:0].copy()
            series_names = []

            selection_note = (
                "Select at least one crime category."
            )

    else:

        selected_categories = st.multiselect(
            "Choose categories",
            available_categories,
            default=available_categories,
            key="individual_type_categories",
        )

        if selected_categories:

            category_data = date_filtered[
                date_filtered["category"].isin(
                    selected_categories
                )
            ].copy()

            available_types = sorted(
                category_data["primary_type"]
                .dropna()
                .unique()
                .tolist()
            )

            previous_types = st.session_state.get(
                "individual_crime_types",
                [],
            )

            valid_previous_types = [
                crime_type
                for crime_type in previous_types
                if crime_type in available_types
            ]

            selected_types = st.multiselect(
                "Choose individual crime types",
                available_types,
                default=valid_previous_types,
                key="individual_crime_types",
            )

            if selected_types:

                plot_data = category_data[
                    category_data["primary_type"].isin(
                        selected_types
                    )
                ].copy()

                plot_data["Series"] = plot_data["primary_type"]
                series_names = selected_types

            else:

                plot_data = category_data.iloc[0:0].copy()
                series_names = []

                selection_note = (
                    "Select at least one individual crime type."
                )

        else:

            plot_data = date_filtered.iloc[0:0].copy()
            series_names = []

            selection_note = (
                "Select at least one category first."
            )

    if selection_note:
        st.info(selection_note)

    st.divider()

    st.subheader("3. Chart configuration")

    resolution = st.selectbox(
        "Time resolution",
        [
            "Weekly",
            "Daily",
            "Hourly",
        ],
        index=0,
        help=(
            "Weekly is useful for the full year, daily for "
            "shorter periods, and hourly for examining "
            "specific days."
        ),
    )

    measure_options = [
        "Absolute counts",
        "Normalized pattern",
    ]

    if len(series_names) > 1:
        measure_options.insert(1, "Relative share")

    measure = st.selectbox(
        "What should the chart show?",
        measure_options,
        help=(
            "Absolute counts: number of crime records in each period.\n\n"
            "Relative share: percentage contributed by each selected "
            "series within each time period.\n\n"
            "Normalized pattern: each series is expressed as a "
            "percentage of its own total across the selected period."
        ),
    )


# ---------------------------------------------------------
# PREPARE THE DATA
# ---------------------------------------------------------

filtered_total = len(plot_data)

chart_source = plot_data.copy()


if resolution == "Weekly":

    chart_data = chart_source.copy()

    chart_data["period_start"] = (
        chart_data["date"]
        .dt.to_period("W-SUN")
        .dt.start_time
    )

    first_period = (
        start_ts.to_period("W-SUN").start_time
    )

    last_period = (
        (end_ts - pd.Timedelta(nanoseconds=1))
        .to_period("W-SUN").start_time
    )

    period_values = list(
        pd.date_range(
            start=first_period,
            end=last_period,
            freq="7D",
        )
    )

    excluded_count = 0
    x_axis_title = "Week starting"


elif resolution == "Daily":

    chart_data = chart_source.copy()

    chart_data["period_start"] = (
        chart_data["date"].dt.normalize()
    )

    period_values = list(
        pd.date_range(
            start=start_ts.normalize(),
            end=(
                end_ts - pd.Timedelta(nanoseconds=1)
            ).normalize(),
            freq="D",
        )
    )

    excluded_count = 0
    x_axis_title = "Date"


else:

    suspicious_mask = (
        chart_source["ts_suspicious"]
        .fillna(False)
        .astype(bool)
    )

    excluded_count = int(suspicious_mask.sum())

    chart_data = chart_source.loc[
        ~suspicious_mask
    ].copy()

    chart_data = chart_data.dropna(
        subset=["hour"]
    )

    chart_data = chart_data[
        chart_data["hour"].between(0, 23)
    ].copy()

    chart_data["period_start"] = (
        chart_data["date"].dt.floor("h")
    )

    first_hour = start_ts.floor("h")

    last_hour = (
        end_ts - pd.Timedelta(hours=1)
    ).floor("h")

    period_values = list(
        pd.date_range(
            start=first_hour,
            end=last_hour,
            freq="h",
        )
    )

    x_axis_title = "Date and hour"


# ---------------------------------------------------------
# AGGREGATE AND COMPLETE THE TIME SERIES
# ---------------------------------------------------------

grouped = (
    chart_data.groupby(
        ["period_start", "Series"],
        observed=True,
    )
    .size()
    .reset_index(name="Count")
)


complete_grid = pd.MultiIndex.from_product(
    [
        period_values,
        series_names,
    ],
    names=[
        "period_start",
        "Series",
    ],
).to_frame(index=False)


plot_df = complete_grid.merge(
    grouped,
    on=[
        "period_start",
        "Series",
    ],
    how="left",
)

plot_df["Count"] = plot_df["Count"].fillna(0)

plot_df = plot_df.sort_values(
    ["Series", "period_start"]
).reset_index(drop=True)


# ---------------------------------------------------------
# CALCULATE THE SELECTED MEASURE
# ---------------------------------------------------------

if measure == "Absolute counts":

    plot_df["Value"] = plot_df["Count"]

    y_axis_title = "Crime records per time period"


elif measure == "Relative share":

    totals_per_period = (
        plot_df.groupby("period_start")["Count"]
        .transform("sum")
    )

    plot_df["Value"] = (
        plot_df["Count"]
        .div(totals_per_period.where(totals_per_period != 0))
        .mul(100)
        .fillna(0)
    )

    y_axis_title = "Share of selected records (%)"


else:

    totals_per_series = (
        plot_df.groupby("Series")["Count"]
        .transform("sum")
    )

    plot_df["Value"] = (
        plot_df["Count"]
        .div(totals_per_series.where(totals_per_series != 0))
        .mul(100)
        .fillna(0)
    )

    y_axis_title = (
        "Share of each series across the selected period (%)"
    )


# ---------------------------------------------------------
# RESULTS AND METRICS
# ---------------------------------------------------------

st.subheader("Results")

metric1, metric2, metric3 = st.columns(3)

with metric1:
    st.metric(
        "Total records in selection",
        f"{filtered_total:,}",
    )

with metric2:
    st.metric(
        "Series displayed",
        len(series_names),
    )

with metric3:

    if resolution == "Hourly":

        st.metric(
            "Records excluded from hourly chart",
            f"{excluded_count:,}",
        )

    else:

        st.metric(
            "Time periods displayed",
            len(period_values),
        )


if resolution == "Hourly" and excluded_count > 0:

    st.caption(
        f"{excluded_count:,} selected records with flagged "
        "timestamps are excluded from the hourly chart. "
        "They remain included in the total record count."
    )


if resolution == "Weekly":

    st.caption(
        "Weeks run from Monday to Sunday. The first and last "
        "weeks may contain only part of the selected date range."
    )


# ---------------------------------------------------------
# DRAW THE COMBINED LINE CHART
# ---------------------------------------------------------

st.subheader("Crime patterns over time")

if not series_names:

    st.info("Select crime categories or crime types in the sidebar.")

elif chart_data.empty or plot_df.empty:

    st.info(
        "There are no records available for the selected filters."
    )

else:

    colour_sequence = px.colors.qualitative.Safe

    colour_map = {
        name: colour_sequence[i % len(colour_sequence)]
        for i, name in enumerate(series_names)
    }

    fig = px.line(
        plot_df,
        x="period_start",
        y="Value",
        color="Series",
        line_group="Series",
        markers=True,
        category_orders={
            "Series": series_names
        },
        color_discrete_map=colour_map,
        labels={
            "period_start": x_axis_title,
            "Value": y_axis_title,
            "Series": "Crime series",
        },
        hover_data={
            "Count": ":,",
            "Value": ":.2f",
            "Series": True,
            "period_start": True,
        },
    )

    fig.update_traces(
        visible=True,
        connectgaps=False,
    )

    if resolution == "Weekly":

        fig.update_xaxes(
            title_text="Week",
            tickformat="%d %b",
            nticks=8,
            tickangle=0,
        )

    elif resolution == "Daily":

        fig.update_xaxes(
            title_text="Date",
            tickformat="%d %b",
            nticks=10,
            tickangle=0,
        )

    else:

        fig.update_xaxes(
            title_text="Date and hour",
            tickformat="%d %b, %H:%M",
            nticks=8,
            tickangle=0,
        )

    fig.update_yaxes(
        title_text=y_axis_title,
        showgrid=True,
        gridcolor="rgba(128,128,128,0.18)",
        rangemode="tozero",
    )

    fig.update_layout(
        height=650,
        hovermode="closest",
        legend_title_text="Crime series",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
        margin=dict(
            l=55,
            r=25,
            t=80,
            b=65,
        ),
        template="plotly",
    )

    st.plotly_chart(
        fig,
        width="stretch",
        config={
            "displayModeBar": True,
            "displaylogo": False,
            "scrollZoom": False,
            "responsive": True,
            "modeBarButtonsToRemove": [
                "lasso2d",
                "select2d",
            ],
        },
    )


# ---------------------------------------------------------
# FINAL NOTE
# ---------------------------------------------------------

st.caption(
    "Note: These visualisations describe recorded crime patterns "
    "in the selected dataset. They do not establish why crime occurs."
)
