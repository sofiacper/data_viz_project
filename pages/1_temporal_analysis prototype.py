
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

st.title("RQ2 — Temporal Analysis")
st.subheader("When are different types of crime most frequently recorded?")

st.write(
    "Explore how crime patterns vary by hour of the day, "
    "weekday and crime category."
)

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "analysis" / "data" / "processed"

# Load prepared data
@st.cache_data
def load_data():
    hourly = pd.read_parquet(
        DATA_DIR / "hour_weekday_category.parquet"
    )
    return hourly

hourly = load_data()

# Weekday labels
weekday_names = {
    0: "Monday",
    1: "Tuesday",
    2: "Wednesday",
    3: "Thursday",
    4: "Friday",
    5: "Saturday",
    6: "Sunday"
}

hourly["weekday_name"] = hourly["weekday"].map(weekday_names)

# Category selector
categories = sorted(hourly["category"].unique())

selected_category = st.selectbox(
    "Select a crime category",
    ["All categories"] + categories
)

# Filter data
if selected_category == "All categories":
    filtered = hourly.copy()
else:
    filtered = hourly[
        hourly["category"] == selected_category
    ].copy()

# Key indicators
total_records = filtered["n"].sum()

peak_hour = (
    filtered.groupby("hour")["n"]
    .sum()
    .idxmax()
)

peak_day = (
    filtered.groupby("weekday_name")["n"]
    .sum()
    .idxmax()
)

col1, col2, col3 = st.columns(3)

col1.metric("Recorded crimes", f"{total_records:,}")
col2.metric("Busiest hour", f"{peak_hour}:00")
col3.metric("Busiest weekday", peak_day)

st.divider()

# Chart 1 — Weekday x hour heatmap
st.subheader("1. Crime distribution by weekday and hour")

heatmap_data = (
    filtered.groupby(["weekday", "hour"])["n"]
    .sum()
    .reset_index()
)

heatmap_pivot = heatmap_data.pivot(
    index="weekday",
    columns="hour",
    values="n"
).reindex(range(7)).fillna(0)

fig_heatmap = px.imshow(
    heatmap_pivot,
    labels={
        "x": "Hour of day",
        "y": "Weekday",
        "color": "Crime records"
    },
    x=list(range(24)),
    y=list(weekday_names.values()),
    aspect="auto",
    color_continuous_scale="YlOrRd",
    title="Crime frequency across weekdays and hours"
)

st.plotly_chart(
    fig_heatmap,
    use_container_width=True
)

st.caption(
    "Each cell represents the number of recorded crimes "
    "for a particular weekday and hour."
)

st.divider()

# Chart 2 — Daily rhythm by crime category
st.subheader("2. Hourly crime patterns")

daily_rhythm = (
    filtered.groupby(["hour", "category"])["n"]
    .sum()
    .reset_index()
)

fig_rhythm = px.line(
    daily_rhythm,
    x="hour",
    y="n",
    color="category",
    markers=True,
    labels={
        "hour": "Hour of day",
        "n": "Number of crimes",
        "category": "Crime category"
    },
    title="Hourly crime frequency by category"
)

fig_rhythm.update_layout(
    xaxis=dict(
        tickmode="linear",
        dtick=1,
        title="Hour of day"
    ),
    yaxis_title="Number of crimes"
)

st.plotly_chart(
    fig_rhythm,
    use_container_width=True
)

st.divider()

# Chart 3 — Weekly distribution
st.subheader("3. Weekly crime distribution")

weekly = (
    filtered.groupby(["weekday", "weekday_name", "category"])["n"]
    .sum()
    .reset_index()
)

weekly["share_pct"] = (
    weekly["n"]
    / weekly.groupby("category")["n"].transform("sum")
    * 100
)

fig_weekly = px.bar(
    weekly,
    x="weekday_name",
    y="share_pct",
    color="category",
    barmode="group",
    category_orders={
        "weekday_name": list(weekday_names.values())
    },
    labels={
        "weekday_name": "Weekday",
        "share_pct": "Share of weekly records (%)",
        "category": "Crime category"
    },
    title="Distribution of crimes across weekdays"
)

st.plotly_chart(
    fig_weekly,
    use_container_width=True
)

st.caption(
    "Percentages show how each category's weekly records "
    "are distributed across the seven days."
)
