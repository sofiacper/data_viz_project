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
    page_title="Crime Trends & Temporal Analysis",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",  # The sidebar can be shown/hidden by the user.
)

st.title("Crime Trends & Temporal Analysis")
st.write(
    "Explore how recorded crime changes over time and compare temporal "
    "patterns across days, months and hours."
)
st.caption(
    "Open the Filters panel on the left to change the selections. "
    "The line chart appears first, followed by the heatmap analysis."
)


# ============================================================
# 2. LOAD DATA
# ============================================================
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "analysis" / "data" / "processed" / "crimes_clean.parquet"


@st.cache_data
def load_data(path: Path) -> pd.DataFrame:
    data = pd.read_parquet(path)
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data = data.dropna(subset=["date"]).copy()
    data = data[data["date"].dt.year == 2025].copy()
    data["date_only"] = data["date"].dt.normalize()
    data["hour"] = pd.to_numeric(data["hour"], errors="coerce")
    data["ts_suspicious"] = data["ts_suspicious"].fillna(False).astype(bool)
    return data


df = load_data(DATA_PATH)

if df.empty:
    st.error("No 2025 crime records were found in the processed dataset.")
    st.stop()

min_date = df["date_only"].min().date()
max_date = df["date_only"].max().date()

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
WEEKDAY_NAMES = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
]

TEMPORAL_OPTIONS = {
    "Hour × Weekday": {
        "x": "hour", "y": "weekday",
        "x_title": "Hour of day", "y_title": "Day of week",
    },
    "Hour × Month": {
        "x": "hour", "y": "month",
        "x_title": "Hour of day", "y_title": "Month",
    },
    "Weekday × Month": {
        "x": "weekday", "y": "month",
        "x_title": "Day of week", "y_title": "Month",
    },
}


# ============================================================
# 3. SHARED FILTERS — COLLAPSIBLE STREAMLIT SIDEBAR
# ============================================================
with st.sidebar:
    st.header("Filters")

    st.subheader("Time period")
    period_choice = st.selectbox(
        "Time period",
        ["Full year", "Select a month", "Custom date range"],
        key="period_choice",
    )

    if period_choice == "Full year":
        start_date, end_date = min_date, max_date
    elif period_choice == "Select a month":
        available_months = sorted(df["date_only"].dt.to_period("M").unique())
        month_options = [str(month) for month in available_months]
        selected_month = st.selectbox(
            "Month",
            month_options,
            format_func=lambda value: pd.Period(value).strftime("%B %Y"),
            key="selected_month",
        )
        month_period = pd.Period(selected_month, freq="M")
        start_date = month_period.start_time.date()
        end_date = month_period.end_time.date()
    else:
        date_col1, date_col2 = st.columns(2)
        with date_col1:
            start_date = st.date_input(
                "Start date", value=min_date, min_value=min_date,
                max_value=max_date, key="start_date",
            )
        with date_col2:
            end_date = st.date_input(
                "End date", value=max_date, min_value=min_date,
                max_value=max_date, key="end_date",
            )

    if start_date > end_date:
        st.warning("The start date is after the end date; the dates have been swapped.")
        start_date, end_date = end_date, start_date

    start_ts = pd.Timestamp(start_date)
    end_ts = pd.Timestamp(end_date) + pd.Timedelta(days=1)
    date_filtered = df[(df["date"] >= start_ts) & (df["date"] < end_ts)].copy()

    st.divider()
    st.subheader("Crime selection")
    explore_mode = st.selectbox(
        "What would you like to explore?",
        ["Total crime", "Crime categories", "Individual crime types"],
        key="explore_mode",
    )

    available_categories = sorted(date_filtered["category"].dropna().unique().tolist())
    selected_categories = []
    selected_types = []

    if explore_mode == "Crime categories":
        selected_categories = st.multiselect(
            "Choose crime categories",
            available_categories,
            default=available_categories,
            key="shared_categories",
        )
        selected_data = date_filtered[
            date_filtered["category"].isin(selected_categories)
        ].copy()
        selected_data["Series"] = selected_data["category"]
        series_names = selected_categories

    elif explore_mode == "Individual crime types":
        type_categories = st.multiselect(
            "Limit to categories",
            available_categories,
            default=available_categories,
            key="type_categories",
        )
        category_data = date_filtered[
            date_filtered["category"].isin(type_categories)
        ].copy()
        available_types = sorted(category_data["primary_type"].dropna().unique().tolist())
        selected_types = st.multiselect(
            "Choose individual crime types (no selection limit)",
            available_types,
            default=available_types,
            key="shared_crime_types",
            help="You can select more than six types. A large selection may create many heatmaps.",
        )
        selected_data = category_data[
            category_data["primary_type"].isin(selected_types)
        ].copy()
        selected_data["Series"] = selected_data["primary_type"]
        series_names = selected_types

    else:
        selected_data = date_filtered.copy()
        selected_data["Series"] = "Total crime"
        series_names = ["Total crime"]

    st.divider()
    st.subheader("Line chart settings")
    resolution = st.selectbox(
        "Time resolution", ["Weekly", "Daily", "Hourly"], index=0,
        key="trend_resolution",
        help="Weekly is useful for the full year, daily for shorter periods, and hourly for detailed patterns.",
    )

    trend_measure_options = ["Absolute counts", "Normalized pattern"]
    if len(series_names) > 1:
        trend_measure_options.insert(1, "Relative share")
    measure = st.selectbox(
        "Line chart measure", trend_measure_options,
        key="trend_measure",
        help=(
            "Absolute counts: number of records in each period. "
            "Relative share: each series' share of all selected records in that period. "
            "Normalized pattern: each series is scaled to its own total."
        ),
    )
    display_mode = "Combined lines"
    y_scale = "Shared scale"
    if len(series_names) > 1:
        display_mode = st.radio(
            "Line chart layout", ["Combined lines", "Small multiples"],
            horizontal=True, key="trend_display_mode",
        )
        if display_mode == "Small multiples":
            y_scale = st.radio(
                "Small-multiple y-axis", ["Shared scale", "Independent scales"],
                horizontal=True, key="trend_y_scale",
            )

    st.divider()
    st.subheader("Heatmap settings")
    temporal_choice = st.selectbox(
        "Temporal dimensions", list(TEMPORAL_OPTIONS.keys()),
        index=0, key="heatmap_dimensions",
    )
    heatmap_measure = st.selectbox(
        "Heatmap measure", ["Crime count", "Percentage"],
        key="heatmap_measure",
    )
    heatmap_layout = st.radio(
        "Heatmap layout", ["Single heatmap", "Multiple heatmaps"],
        key="heatmap_layout",
    )

    heatmap_split_by = "primary_type" if explore_mode == "Individual crime types" else "category"
    heatmap_options = sorted(selected_data[heatmap_split_by].dropna().unique().tolist())
    if heatmap_layout == "Multiple heatmaps":
        selected_heatmaps = st.multiselect(
            "Heatmaps to display (no limit)",
            heatmap_options,
            default=heatmap_options,
            key="selected_heatmaps",
            help="Select as many heatmaps as you need. The chart grows vertically as more are added.",
        )
    else:
        selected_heatmaps = []


# ============================================================
# 4. LINE CHART — TEMPORAL EVOLUTION
# ============================================================
st.header("1. Crime evolution over time")
st.caption("The line chart uses the shared date and crime selections from the Filters panel.")

if selected_data.empty or not series_names:
    st.info("No crime records match the current crime selection. Choose at least one category or crime type in the Filters panel.")
else:
    chart_source = selected_data.copy()
    filtered_total = len(chart_source)

    if resolution == "Weekly":
        chart_data = chart_source.copy()
        chart_data["period_start"] = chart_data["date"].dt.to_period("W-SUN").dt.start_time
        first_period = start_ts.to_period("W-SUN").start_time
        last_period = (end_ts - pd.Timedelta(nanoseconds=1)).to_period("W-SUN").start_time
        period_values = list(pd.date_range(start=first_period, end=last_period, freq="7D"))
        excluded_count = 0
        x_axis_title = "Week starting"
    elif resolution == "Daily":
        chart_data = chart_source.copy()
        chart_data["period_start"] = chart_data["date"].dt.normalize()
        period_values = list(pd.date_range(
            start=start_ts.normalize(),
            end=(end_ts - pd.Timedelta(nanoseconds=1)).normalize(),
            freq="D",
        ))
        excluded_count = 0
        x_axis_title = "Date"
    else:
        suspicious_mask = chart_source["ts_suspicious"].fillna(False).astype(bool)
        excluded_count = int(suspicious_mask.sum())
        chart_data = chart_source.loc[~suspicious_mask].copy()
        chart_data = chart_data.dropna(subset=["hour"])
        chart_data = chart_data[chart_data["hour"].between(0, 23)].copy()
        chart_data["period_start"] = chart_data["date"].dt.floor("h")
        first_hour = start_ts.floor("h")
        last_hour = (end_ts - pd.Timedelta(hours=1)).floor("h")
        period_values = list(pd.date_range(start=first_hour, end=last_hour, freq="h"))
        x_axis_title = "Date and hour"

    if chart_data.empty:
        st.info("No records remain for the selected line-chart resolution.")
    else:
        grouped = (
            chart_data.groupby(["period_start", "Series"], observed=True)
            .size().reset_index(name="Count")
        )
        complete_grid = pd.MultiIndex.from_product(
            [period_values, series_names], names=["period_start", "Series"]
        ).to_frame(index=False)
        plot_df = complete_grid.merge(
            grouped, on=["period_start", "Series"], how="left"
        )
        plot_df["Count"] = plot_df["Count"].fillna(0)
        plot_df = plot_df.sort_values(["Series", "period_start"]).reset_index(drop=True)

        if measure == "Absolute counts":
            plot_df["Value"] = plot_df["Count"]
            y_axis_title = "Crime records per time period"
        elif measure == "Relative share":
            totals_per_period = plot_df.groupby("period_start")["Count"].transform("sum")
            plot_df["Value"] = (
                plot_df["Count"]
                .div(totals_per_period.where(totals_per_period != 0))
                .mul(100).fillna(0)
            )
            y_axis_title = "Share of selected records (%)"
        else:
            totals_per_series = plot_df.groupby("Series")["Count"].transform("sum")
            plot_df["Value"] = (
                plot_df["Count"]
                .div(totals_per_series.where(totals_per_series != 0))
                .mul(100).fillna(0)
            )
            y_axis_title = "Share of each series across the selected period (%)"

        metric1, metric2, metric3 = st.columns(3)
        metric1.metric("Total records in selection", f"{filtered_total:,}")
        metric2.metric("Series displayed", len(series_names))
        if resolution == "Hourly":
            metric3.metric("Records excluded from hourly chart", f"{excluded_count:,}")
        else:
            metric3.metric("Time periods displayed", len(period_values))

        if resolution == "Hourly" and excluded_count > 0:
            st.caption(
                f"{excluded_count:,} selected records with flagged timestamps are excluded "
                "from the hourly chart. They remain included in the total record count."
            )
        elif resolution == "Weekly":
            st.caption("Weeks run from Monday to Sunday. The first and last weeks may contain only part of the selected date range.")

        colour_sequence = px.colors.qualitative.Safe
        colour_map = {
            name: colour_sequence[i % len(colour_sequence)]
            for i, name in enumerate(series_names)
        }

        if display_mode == "Combined lines":
            line_fig = px.line(
                plot_df, x="period_start", y="Value", color="Series", markers=True,
                category_orders={"Series": series_names}, color_discrete_map=colour_map,
                labels={
                    "period_start": x_axis_title,
                    "Value": y_axis_title,
                    "Series": "Crime series",
                },
                hover_data={"Count": ":,", "Value": ":.2f", "Series": True, "period_start": True},
            )
        else:
            line_fig = px.line(
                plot_df, x="period_start", y="Value", color="Series",
                facet_col="Series", facet_col_wrap=3, markers=True,
                category_orders={"Series": series_names}, color_discrete_map=colour_map,
                facet_col_spacing=0.08, facet_row_spacing=0.12,
                labels={
                    "period_start": x_axis_title,
                    "Value": y_axis_title,
                    "Series": "",
                },
                hover_data={"Count": ":,", "Value": ":.2f", "Series": False, "period_start": True},
                height=max(450, 320 * ((len(series_names) + 2) // 3)),
            )
            if y_scale == "Shared scale":
                line_fig.for_each_yaxis(lambda axis: axis.update(matches="y", showticklabels=True, title_text=y_axis_title))
            else:
                line_fig.for_each_yaxis(lambda axis: axis.update(matches=None, showticklabels=True, title_text=y_axis_title))
            line_fig.for_each_annotation(lambda annotation: annotation.update(text=annotation.text.split("=")[-1]))

        if resolution == "Weekly":
            line_fig.update_xaxes(title_text="Week", tickformat="%d %b", nticks=8, tickangle=0)
        elif resolution == "Daily":
            line_fig.update_xaxes(title_text="Date", tickformat="%d %b", nticks=10, tickangle=0)
        else:
            line_fig.update_xaxes(title_text="Date and hour", tickformat="%d %b, %H:%M", nticks=8, tickangle=0)

        line_fig.update_yaxes(title=y_axis_title, showgrid=True, gridcolor="rgba(128,128,128,0.18)")
        if measure in ["Relative share", "Normalized pattern"]:
            line_fig.update_yaxes(rangemode="tozero")
        line_fig.update_layout(
            height=680 if display_mode == "Combined lines" else line_fig.layout.height,
            hovermode="closest", legend_title_text="Crime series",
            margin=dict(l=45, r=25, t=45, b=65), template="plotly",
            uirevision=(
                f"{start_date}_{end_date}_{explore_mode}_"
                f"{','.join(series_names)}_{resolution}_{measure}"
            ),
        )
        st.plotly_chart(
            line_fig, use_container_width=True,
            config={
                "displayModeBar": True, "displaylogo": False,
                "scrollZoom": False, "responsive": True,
                "modeBarButtonsToRemove": ["lasso2d", "select2d"],
            },
        )


# ============================================================
# 5. HEATMAPS — TEMPORAL PATTERNS
# ============================================================
st.divider()
st.header("2. Temporal heatmaps")
st.caption("The heatmaps use the same date and crime selections as the line chart.")

if selected_data.empty:
    st.info("No crime records match the current filters, so heatmaps cannot be displayed.")
elif heatmap_layout == "Multiple heatmaps" and not selected_heatmaps:
    st.info("Select at least one heatmap group in the Filters panel.")
else:
    heatmap_config = TEMPORAL_OPTIONS[temporal_choice]
    x_axis = heatmap_config["x"]
    y_axis = heatmap_config["y"]
    x_title = heatmap_config["x_title"]
    y_title = heatmap_config["y_title"]

    heatmap_data = selected_data.copy()
    suspicious_count_heatmap = 0
    if "hour" in [x_axis, y_axis]:
        suspicious_count_heatmap = int(heatmap_data["ts_suspicious"].fillna(False).sum())
        heatmap_data = heatmap_data[~heatmap_data["ts_suspicious"].fillna(False)].copy()
        heatmap_data = heatmap_data.dropna(subset=["hour"])
        heatmap_data = heatmap_data[heatmap_data["hour"].between(0, 23)].copy()

    if suspicious_count_heatmap > 0:
        st.caption(
            f"{suspicious_count_heatmap:,} records with flagged/default timestamps "
            "are excluded from this hourly heatmap."
        )

    if heatmap_data.empty:
        st.info("No records remain after excluding unavailable or flagged hourly timestamps.")
    else:
        if x_axis == "weekday":
            heatmap_data["x_label"] = heatmap_data["weekday"].map(dict(enumerate(WEEKDAY_NAMES)))
        elif x_axis == "month":
            heatmap_data["x_label"] = heatmap_data["month"].map(lambda value: MONTH_NAMES[int(value) - 1])
        else:
            heatmap_data["x_label"] = heatmap_data["hour"].astype(int)

        if y_axis == "weekday":
            heatmap_data["y_label"] = heatmap_data["weekday"].map(dict(enumerate(WEEKDAY_NAMES)))
        elif y_axis == "month":
            heatmap_data["y_label"] = heatmap_data["month"].map(lambda value: MONTH_NAMES[int(value) - 1])
        else:
            heatmap_data["y_label"] = heatmap_data["hour"].astype(int)

        def axis_order(axis_name):
            if axis_name == "hour":
                return list(range(24))
            if axis_name == "weekday":
                return WEEKDAY_NAMES
            return MONTH_NAMES

        x_order = axis_order(x_axis)
        y_order = axis_order(y_axis)
        split_by = heatmap_split_by if heatmap_layout == "Multiple heatmaps" else None
        group_columns = ["y_label", "x_label"]
        if split_by:
            group_columns.append(split_by)

        aggregated = (
            heatmap_data.groupby(group_columns, observed=True)
            .size().reset_index(name="Crime count")
        )

        if heatmap_measure == "Percentage":
            if split_by:
                denominator = aggregated.groupby(split_by)["Crime count"].transform("sum")
            else:
                denominator = aggregated["Crime count"].sum()
            aggregated["Value"] = aggregated["Crime count"] / denominator * 100
            colorbar_title = "Percentage (%)"
        else:
            aggregated["Value"] = aggregated["Crime count"]
            colorbar_title = "Number of crimes"

        def create_heatmap_matrix(data, series=None):
            if series is not None:
                data = data[data[split_by] == series]
            pivot = data.pivot_table(
                index="y_label", columns="x_label", values="Value",
                aggfunc="sum", fill_value=0,
            )
            return pivot.reindex(index=y_order, columns=x_order, fill_value=0)

        if heatmap_layout == "Single heatmap":
            matrix = create_heatmap_matrix(aggregated)
            heatmap_fig = go.Figure(
                data=go.Heatmap(
                    z=matrix.values, x=matrix.columns, y=matrix.index,
                    colorscale="YlOrRd", colorbar=dict(title=colorbar_title),
                    hovertemplate=(
                        f"{x_title}: %{{x}}<br>{y_title}: %{{y}}<br>"
                        f"{colorbar_title}: %{{z:.2f}}<extra></extra>"
                    ),
                )
            )
            heatmap_fig.update_layout(
                xaxis_title=x_title, yaxis_title=y_title, height=600,
                margin=dict(l=80, r=40, t=40, b=80),
            )
        else:
            heatmap_series = [name for name in selected_heatmaps if name in heatmap_options]
            matrices = [create_heatmap_matrix(aggregated, name) for name in heatmap_series]
            plots_per_row = 3
            number_of_plots = len(heatmap_series)
            number_of_rows = (number_of_plots + plots_per_row - 1) // plots_per_row
            heatmap_fig = make_subplots(
                rows=number_of_rows, cols=plots_per_row,
                subplot_titles=heatmap_series, shared_yaxes=True,
                horizontal_spacing=0.10, vertical_spacing=0.12,
            )
            common_max = max(1.0, max(float(matrix.values.max()) for matrix in matrices))
            for index, (series, matrix) in enumerate(zip(heatmap_series, matrices), start=1):
                row = (index - 1) // plots_per_row + 1
                col = (index - 1) % plots_per_row + 1
                heatmap_fig.add_trace(
                    go.Heatmap(
                        z=matrix.values, x=matrix.columns, y=matrix.index,
                        colorscale="YlOrRd", zmin=0, zmax=common_max,
                        showscale=(index == number_of_plots),
                        colorbar=dict(title=colorbar_title) if index == number_of_plots else None,
                        hovertemplate=(
                            f"<b>{series}</b><br>{x_title}: %{{x}}<br>"
                            f"{y_title}: %{{y}}<br>{colorbar_title}: %{{z:.2f}}"
                            "<extra></extra>"
                        ),
                    ),
                    row=row, col=col,
                )
            heatmap_fig.update_layout(
                height=max(450, 390 * number_of_rows),
                showlegend=False, margin=dict(l=80, r=40, t=80, b=80),
            )
            heatmap_fig.update_xaxes(title_text=x_title)
            heatmap_fig.update_yaxes(title_text=y_title, showticklabels=True)

        st.plotly_chart(
            heatmap_fig, use_container_width=True,
            config={"displayModeBar": True, "scrollZoom": True, "displaylogo": False},
        )

        summary1, summary2, summary3 = st.columns(3)
        summary1.metric("Crime records in heatmap", f"{len(heatmap_data):,}")
        summary2.metric("Categories", int(heatmap_data["category"].nunique()))
        summary3.metric("Crime types", int(heatmap_data["primary_type"].nunique()))


# ============================================================
# 6. INTERPRETATION NOTE
# ============================================================
st.caption(
    "Note: These visualisations describe recorded crime patterns in the selected dataset. "
    "They do not establish why crime occurs."
)
