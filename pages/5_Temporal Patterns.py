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
    page_title="Crime Trends",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.title("Crime Trends")
st.write(
    "Explore how recorded crime changes over time and compare temporal "
    "patterns across days, months and hours."
)
st.caption(
    "Each section has its own filters beside the chart. "
    "Use the 'Show filters' switch to hide them and give the chart the full width."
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

ALL_CATEGORIES = sorted(df["category"].dropna().unique().tolist())
ALL_TYPES = sorted(df["primary_type"].dropna().unique().tolist())
MONTH_OPTIONS = [str(m) for m in sorted(df["date_only"].dt.to_period("M").unique())]
PERIOD_OPTIONS = ["Full year", "Select a month", "Custom date range"]


# ============================================================
# 3. SESSION STATE
#    Filters live beside each chart and can be hidden. Streamlit drops the
#    state of widgets that are not rendered, so we (a) keep every filter key
#    alive by re-assigning it each run and (b) always read filter values from
#    st.session_state rather than from widget return values.
# ============================================================
for _key in list(st.session_state.keys()):
    if _key.startswith(("ln_", "hm_")):
        st.session_state[_key] = st.session_state[_key]

for _prefix in ("ln", "hm"):
    for _key, _value in {
        f"{_prefix}_show": True,
        f"{_prefix}_period": "Full year",
        f"{_prefix}_month": MONTH_OPTIONS[0],
        f"{_prefix}_start": min_date,
        f"{_prefix}_end": max_date,
        f"{_prefix}_total": True,
        f"{_prefix}_cats": [],
        f"{_prefix}_types": [],
    }.items():
        st.session_state.setdefault(_key, _value)

for _key, _value in {
    "ln_resolution": "Weekly",
    "ln_measure": "Absolute counts",
    "ln_layout": "Combined lines",
    "ln_yscale": "Shared scale",
    "hm_sync": True,
    "hm_dims": "Hour × Weekday",
    "hm_measure": "Crime count",
    "hm_layout": "Single heatmap",
    "hm_scale": "Shared scale",
    "hm_level": "Total crime",
}.items():
    st.session_state.setdefault(_key, _value)


# ============================================================
# 4. HELPERS: SELECTION, FILTER WIDGETS, SERIES
# ============================================================
def read_selection(prefix: str) -> dict:
    """Read the current time period and crime selection from session state."""
    s = st.session_state
    period = s[f"{prefix}_period"]
    if period == "Full year":
        start, end = min_date, max_date
    elif period == "Select a month":
        p = pd.Period(s[f"{prefix}_month"], freq="M")
        start, end = p.start_time.date(), p.end_time.date()
    else:
        start, end = s[f"{prefix}_start"], s[f"{prefix}_end"]
        if start > end:
            start, end = end, start
    return {
        "start": start,
        "end": end,
        "total": bool(s[f"{prefix}_total"]),
        "cats": [c for c in s[f"{prefix}_cats"] if c in ALL_CATEGORIES],
        "types": [t for t in s[f"{prefix}_types"] if t in ALL_TYPES],
    }


def read_heatmap_selection() -> dict:
    """Heatmaps use exactly one crime-selection level."""
    base = read_selection("hm")
    level = st.session_state["hm_level"]

    base["total"] = level == "Total crime"
    base["cats"] = (
        st.session_state["hm_cats"]
        if level == "Crime categories"
        else []
    )
    base["types"] = (
        st.session_state["hm_types"]
        if level == "Individual crime types"
        else []
    )

    return base

def filter_dates(sel: dict):
    start_ts = pd.Timestamp(sel["start"])
    end_ts = pd.Timestamp(sel["end"]) + pd.Timedelta(days=1)
    data = df[(df["date"] >= start_ts) & (df["date"] < end_ts)]
    return data, start_ts, end_ts


def build_series(data: pd.DataFrame, sel: dict) -> list:
    """One entry per selected series. Total, categories and types can be mixed;
    a record may therefore appear in several series (e.g. total and its category)."""
    series, used = [], set()
    if sel["total"]:
        series.append({"label": "Total crime", "level": "total", "data": data})
        used.add("Total crime")
    for category in sel["cats"]:
        label = category if category not in used else f"{category} (category)"
        used.add(label)
        series.append({
            "label": label, "level": "category",
            "data": data[data["category"] == category],
        })
    for crime_type in sel["types"]:
        label = crime_type if crime_type not in used else f"{crime_type} (type)"
        used.add(label)
        series.append({
            "label": label, "level": "type",
            "data": data[data["primary_type"] == crime_type],
        })
    return series


def union_data(data: pd.DataFrame, sel: dict) -> pd.DataFrame:
    """Each record once, if it matches ANY selected series (no double counting)."""
    if sel["total"]:
        return data
    mask = data["category"].isin(sel["cats"]) | data["primary_type"].isin(sel["types"])
    return data[mask]

def render_selection_filters(
    prefix: str,
    include_crime: bool = True
) -> None:
    """Time period + optional crime selection widgets."""

    st.selectbox(
        "Time period",
        PERIOD_OPTIONS,
        key=f"{prefix}_period"
    )

    period = st.session_state[f"{prefix}_period"]

    if period == "Select a month":
        st.selectbox(
            "Month",
            MONTH_OPTIONS,
            format_func=lambda value: pd.Period(value).strftime("%B %Y"),
            key=f"{prefix}_month",
        )

    elif period == "Custom date range":
        st.date_input(
            "Start date",
            min_value=min_date,
            max_value=max_date,
            key=f"{prefix}_start",
        )

        st.date_input(
            "End date",
            min_value=min_date,
            max_value=max_date,
            key=f"{prefix}_end",
        )

        if st.session_state[f"{prefix}_start"] > st.session_state[f"{prefix}_end"]:
            st.warning("Start date is after end date; the dates are swapped.")

    # This must be OUTSIDE the custom date range condition
    if include_crime:
        st.markdown("**Crime selection**")

        st.checkbox("Total crime", key=f"{prefix}_total")

        st.multiselect(
            "Crime categories",
            ALL_CATEGORIES,
            key=f"{prefix}_cats"
        )

        st.multiselect(
            "Individual crime types",
            ALL_TYPES,
            key=f"{prefix}_types"
        )

def section_columns(prefix: str):
    """Filter column (or None when hidden) + chart column."""
    show = st.toggle("Show filters", key=f"{prefix}_show")
    if show:
        filter_col, chart_col = st.columns([1, 3], gap="large")
        return filter_col, chart_col
    return None, st.container()


# ============================================================
# 5. LINE CHART — TEMPORAL EVOLUTION
# ============================================================
st.header("1. Crime evolution over time")

ln_sel = read_selection("ln")
ln_date_data, start_ts, end_ts = filter_dates(ln_sel)
ln_series = build_series(ln_date_data, ln_sel)
series_names = [item["label"] for item in ln_series]
ln_levels = {item["level"] for item in ln_series}

# "Relative share" only makes sense when series do not overlap:
# a single level (only categories, or only types) and no total.
# Relative share is available whenever total crime is NOT selected
# and at least one category or individual crime type is selected.
share_ok = (
    not ln_sel["total"]
    and bool(ln_sel["cats"] or ln_sel["types"])
)
measure_options = ["Absolute counts", "Normalized pattern"]
if share_ok:
    measure_options.insert(1, "Relative share")
if st.session_state["ln_measure"] not in measure_options:
    st.session_state["ln_measure"] = "Absolute counts"

ln_filter_col, ln_chart_col = section_columns("ln")

if ln_filter_col is not None:
    with ln_filter_col:
        st.subheader("Filters")
        render_selection_filters("ln")

        st.divider()
        st.markdown("**Chart settings**")
        st.selectbox(
            "Time resolution", ["Weekly", "Daily", "Hourly"], key="ln_resolution",
            help="Weekly suits the full year, daily shorter periods, hourly detailed patterns.",
        )
        st.selectbox(
            "Measure", measure_options, key="ln_measure",
            help=(
                "Absolute counts: records per period. "
                "Relative share: each series' share of all selected records in that period "
                "(only when selecting a single level, without total, since levels overlap). "
                "Normalized pattern: each series scaled to its own total."
            ),
        )
        if len(series_names) > 1:
            st.radio(
                "Layout", ["Combined lines", "Small multiples"],
                horizontal=True, key="ln_layout",
            )
            if st.session_state["ln_layout"] == "Small multiples":
                st.radio(
                    "Small-multiple y-axis", ["Shared scale", "Independent scales"],
                    horizontal=True, key="ln_yscale",
                )

resolution = st.session_state["ln_resolution"]
measure = st.session_state["ln_measure"]
display_mode = st.session_state["ln_layout"] if len(series_names) > 1 else "Combined lines"
y_scale = st.session_state["ln_yscale"] if display_mode == "Small multiples" else "Shared scale"

with ln_chart_col:
    if not ln_series:
        st.info(
            "Nothing selected. Tick 'Total crime' or choose at least one "
            "category or crime type in the filters."
        )
    else:
        chart_source = pd.concat(
            [item["data"].assign(Series=item["label"]) for item in ln_series],
            ignore_index=True,
        )
        filtered_total = len(union_data(ln_date_data, ln_sel))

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
            union_all = union_data(ln_date_data, ln_sel)
            excluded_count = int(union_all["ts_suspicious"].sum())
            chart_data = chart_source.loc[~chart_source["ts_suspicious"]].copy()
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
            plot_df = complete_grid.merge(grouped, on=["period_start", "Series"], how="left")
            plot_df["Count"] = plot_df["Count"].fillna(0)
            plot_df = plot_df.sort_values(["Series", "period_start"]).reset_index(drop=True)

            if measure == "Absolute counts":
                plot_df["Value"] = plot_df["Count"]
                y_axis_title = "Crime records per time period"
            elif measure == "Relative share":

                # Calculate the total number of crimes in each time period.
                # This denominator includes ALL crimes, not just selected series.
                denominator_data = ln_date_data.copy()

                if resolution == "Weekly":
                    denominator_data["period_start"] = (
                        denominator_data["date"].dt.to_period("W-SUN").dt.start_time
                    )

                elif resolution == "Daily":
                    denominator_data["period_start"] = (
                        denominator_data["date"].dt.normalize()
                    )

                else:
                    denominator_data = denominator_data[
                        ~denominator_data["ts_suspicious"]
                    ].copy()

                    denominator_data = denominator_data.dropna(subset=["hour"])
                    denominator_data = denominator_data[
                        denominator_data["hour"].between(0, 23)
                    ].copy()

                    denominator_data["period_start"] = (
                        denominator_data["date"].dt.floor("h")
                    )

                total_per_period = (
                    denominator_data.groupby("period_start")
                    .size()
                    .rename("All crimes")
                    .reset_index()
                )

                plot_df = plot_df.merge(
                    total_per_period,
                    on="period_start",
                    how="left"
                )

                plot_df["Value"] = (
                    plot_df["Count"]
                    .div(plot_df["All crimes"].replace(0, pd.NA))
                    .mul(100)
                    .fillna(0)
                )

                y_axis_title = "Share of all recorded crimes (%)"
            else:
                totals_per_series = plot_df.groupby("Series")["Count"].transform("sum")
                plot_df["Value"] = (
                    plot_df["Count"]
                    .div(totals_per_series.where(totals_per_series != 0))
                    .mul(100).fillna(0)
                )
                y_axis_title = "Share of each series across the selected period (%)"

            metric1, metric2, metric3 = st.columns(3)
            metric1.metric("Unique records in selection", f"{filtered_total:,}")
            metric2.metric("Series displayed", len(series_names))
            if resolution == "Hourly":
                metric3.metric("Records excluded from hourly chart", f"{excluded_count:,}")
            else:
                metric3.metric("Time periods displayed", len(period_values))

            if len(ln_levels) > 1 or "total" in ln_levels and len(ln_levels) > 1:
                st.caption(
                    "Selected levels overlap (a type belongs to its category, which belongs "
                    "to the total), so a record can count in more than one series."
                )
            if (
                "total" in ln_levels and len(ln_levels) > 1
                and measure == "Absolute counts" and display_mode == "Combined lines"
            ):
                st.caption(
                    "Total crime is much larger than individual series, which can flatten "
                    "the other lines. Try 'Normalized pattern' or 'Small multiples' with "
                    "independent scales."
                )
            if resolution == "Hourly" and excluded_count > 0:
                st.caption(
                    f"{excluded_count:,} selected records with flagged timestamps are excluded "
                    "from the hourly chart. They remain included in the record count."
                )
            elif resolution == "Weekly":
                st.caption(
                    "Weeks run from Monday to Sunday. The first and last weeks may contain "
                    "only part of the selected date range."
                )

            # Permanent colours: assigned once, independently of selection order
            category_palette = px.colors.qualitative.Safe
            type_palette = px.colors.qualitative.Dark24

            colour_map = {"Total crime": "#333333"}

            for i, category in enumerate(ALL_CATEGORIES):
                colour_map[category] = category_palette[i % len(category_palette)]

            for i, crime_type in enumerate(ALL_TYPES):
                colour_map[crime_type] = type_palette[i % len(type_palette)]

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
                    line_fig.for_each_yaxis(
                        lambda axis: axis.update(matches="y", showticklabels=True, title_text=y_axis_title)
                    )
                else:
                    line_fig.for_each_yaxis(
                        lambda axis: axis.update(matches=None, showticklabels=True, title_text=y_axis_title)
                    )
                line_fig.for_each_annotation(
                    lambda annotation: annotation.update(text=annotation.text.split("=")[-1])
                )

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
                    f"{ln_sel['start']}_{ln_sel['end']}_"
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
# 6. HEATMAPS — TEMPORAL PATTERNS
# ============================================================
st.divider()
st.header("2. Temporal heatmaps")

hm_sync = st.session_state["hm_sync"]

# Read the heatmap's own crime selection
hm_sel = read_heatmap_selection()

# Optionally synchronise only the date range with the line chart
if hm_sync:
    hm_sel["start"] = ln_sel["start"]
    hm_sel["end"] = ln_sel["end"]

hm_date_data, _, _ = filter_dates(hm_sel)
hm_series = build_series(hm_date_data, hm_sel)

hm_filter_col, hm_chart_col = section_columns("hm")

if hm_filter_col is not None:
    with hm_filter_col:
        st.subheader("Filters")
        st.checkbox(
            "Use the same time period as the line chart",
            key="hm_sync",
        )

        if not st.session_state["hm_sync"]:
            render_selection_filters("hm", include_crime=False)

        st.divider()
        st.markdown("**Crime selection**")

        st.selectbox(
            "Crime level",
            ["Total crime", "Crime categories", "Individual crime types"],
            key="hm_level",
        )

        if st.session_state["hm_level"] == "Crime categories":
            st.multiselect(
                "Choose crime categories",
                ALL_CATEGORIES,
                key="hm_cats",
            )

        elif st.session_state["hm_level"] == "Individual crime types":
            st.multiselect(
                "Choose individual crime types",
                ALL_TYPES,
                key="hm_types",
            )

        st.divider()
        st.markdown("**Heatmap settings**")
        st.selectbox("Temporal dimensions", list(TEMPORAL_OPTIONS.keys()), key="hm_dims")
        st.selectbox("Measure", ["Crime count", "Percentage"], key="hm_measure")
        st.radio(
            "Layout", ["Single heatmap", "Multiple heatmaps"], key="hm_layout",
            help=(
                "Single: all selected records together, each counted once. "
                "Multiple: one heatmap per selected series."
            ),
        )
        if st.session_state["hm_layout"] == "Multiple heatmaps":
            st.radio(
                "Colour scale", ["Shared scale", "Independent scales"],
                horizontal=True, key="hm_scale",
                help="Shared makes volumes comparable; independent makes each pattern readable.",
            )

temporal_choice = st.session_state["hm_dims"]
heatmap_measure = st.session_state["hm_measure"]
multiple = st.session_state["hm_layout"] == "Multiple heatmaps"
independent_scale = multiple and st.session_state["hm_scale"] == "Independent scales"


def axis_labels(frame: pd.DataFrame, axis_name: str) -> pd.Series:
    if axis_name == "weekday":
        return frame["weekday"].map(dict(enumerate(WEEKDAY_NAMES)))
    if axis_name == "month":
        return frame["month"].map(lambda value: MONTH_NAMES[int(value) - 1])
    return frame["hour"].astype(int)


def axis_order(axis_name: str) -> list:
    if axis_name == "hour":
        return list(range(24))
    if axis_name == "weekday":
        return WEEKDAY_NAMES
    return MONTH_NAMES


def drop_flagged_hours(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame[~frame["ts_suspicious"]]
    frame = frame.dropna(subset=["hour"])
    return frame[frame["hour"].between(0, 23)].copy()


with hm_chart_col:
    if not hm_series:
        st.info(
            "Nothing selected. Tick 'Total crime' or choose at least one "
            "category or crime type in the filters."
        )
    else:
        cfg = TEMPORAL_OPTIONS[temporal_choice]
        x_axis, y_axis = cfg["x"], cfg["y"]
        x_title, y_title = cfg["x_title"], cfg["y_title"]
        needs_hour = "hour" in (x_axis, y_axis)

        union_all = union_data(hm_date_data, hm_sel)
        if multiple:
            source = pd.concat(
                [item["data"].assign(Series=item["label"]) for item in hm_series],
                ignore_index=True,
            )
        else:
            source = union_all.copy()

        summary_data = union_all
        if needs_hour:
            flagged = int(union_all["ts_suspicious"].sum())
            source = drop_flagged_hours(source)
            summary_data = drop_flagged_hours(union_all)
            if flagged > 0:
                st.caption(
                    f"{flagged:,} records with flagged/default timestamps "
                    "are excluded from this hourly heatmap."
                )

        if source.empty:
            st.info("No records remain after excluding unavailable or flagged hourly timestamps.")
        else:
            source["x_label"] = axis_labels(source, x_axis)
            source["y_label"] = axis_labels(source, y_axis)
            x_order, y_order = axis_order(x_axis), axis_order(y_axis)

            group_columns = ["y_label", "x_label"] + (["Series"] if multiple else [])
            aggregated = (
                source.groupby(group_columns, observed=True)
                .size().reset_index(name="Crime count")
            )

            if heatmap_measure == "Percentage":
                if multiple:
                    denominator = aggregated.groupby("Series")["Crime count"].transform("sum")
                else:
                    denominator = aggregated["Crime count"].sum()
                aggregated["Value"] = aggregated["Crime count"] / denominator * 100
                colorbar_title = "Percentage (%)"
            else:
                aggregated["Value"] = aggregated["Crime count"]
                colorbar_title = "Number of crimes"

            def create_heatmap_matrix(data, series=None):
                if series is not None:
                    data = data[data["Series"] == series]
                pivot = data.pivot_table(
                    index="y_label", columns="x_label", values="Value",
                    aggfunc="sum", fill_value=0,
                )
                return pivot.reindex(index=y_order, columns=x_order, fill_value=0)

            if not multiple:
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
                heatmap_series = [item["label"] for item in hm_series]
                matrices = [create_heatmap_matrix(aggregated, name) for name in heatmap_series]
                plots_per_row = 3
                number_of_plots = len(heatmap_series)
                number_of_rows = (number_of_plots + plots_per_row - 1) // plots_per_row
                heatmap_fig = make_subplots(
                    rows=number_of_rows, cols=plots_per_row,
                    subplot_titles=heatmap_series, shared_yaxes=True,
                    horizontal_spacing=0.10, vertical_spacing=0.12,
                )
                common_max = max(1.0, max(float(m.values.max()) for m in matrices))
                for index, (series, matrix) in enumerate(zip(heatmap_series, matrices), start=1):
                    row = (index - 1) // plots_per_row + 1
                    col = (index - 1) % plots_per_row + 1
                    show_scale = (not independent_scale) and index == number_of_plots
                    heatmap_fig.add_trace(
                        go.Heatmap(
                            z=matrix.values, x=matrix.columns, y=matrix.index,
                            colorscale="YlOrRd", zmin=0,
                            zmax=None if independent_scale else common_max,
                            showscale=show_scale,
                            colorbar=dict(title=colorbar_title) if show_scale else None,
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
                if independent_scale:
                    st.caption(
                        "Each heatmap has its own colour scale (hover for exact values), "
                        "so colours are not comparable between heatmaps."
                    )

            st.plotly_chart(
                heatmap_fig, use_container_width=True,
                config={"displayModeBar": True, "scrollZoom": True, "displaylogo": False},
            )

            summary1, summary2, summary3 = st.columns(3)
            summary1.metric("Unique crime records in heatmap", f"{len(summary_data):,}")
            summary2.metric("Categories", int(summary_data["category"].nunique()))
            summary3.metric("Crime types", int(summary_data["primary_type"].nunique()))


# ============================================================
# 7. INTERPRETATION NOTE
# ============================================================
st.caption(
    "Note: These visualisations describe recorded crime patterns in the selected dataset. "
    "They do not establish why crime occurs."
)
