"""NYC restaurant inspections dashboard.

Reads the weekly Gold exports (Parquet + status.json) published to the `data` branch
by .github/workflows/pipeline.yml. No Databricks credentials are needed or used.

Run locally:  streamlit run app/streamlit_app.py
Use local files instead of GitHub:  DATA_DIR=exports streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import io
import json
import os
import urllib.request
from pathlib import Path

import metrics
import pandas as pd
import plotly.express as px
import streamlit as st

REPO = "fan0729/restaurant-inspections-de"
DATA_URL = os.getenv("DATA_URL", f"https://raw.githubusercontent.com/{REPO}/data/data")
DATA_DIR = os.getenv("DATA_DIR")
ACCENT = "#2563eb"
BOROUGH_ORDER = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island", "Unknown"]

st.set_page_config(page_title="NYC Restaurant Inspections", page_icon="🍽️", layout="wide")


def _read_bytes(name: str) -> bytes:
    if DATA_DIR:
        return (Path(DATA_DIR) / name).read_bytes()
    with urllib.request.urlopen(f"{DATA_URL}/{name}", timeout=30) as resp:  # noqa: S310
        return resp.read()


@st.cache_data(ttl=3600, show_spinner="Loading the latest weekly export...")
def load() -> tuple[dict, dict[str, pd.DataFrame]]:
    status = json.loads(_read_bytes("status.json"))
    tables = {
        name: pd.read_parquet(io.BytesIO(_read_bytes(f"export_{name}.parquet")))
        for name in ("monthly_borough", "cuisine_yearly", "violations_yearly", "restaurants")
    }
    return status, tables


def pct(x: float | None) -> str:
    return "–" if x is None else f"{x:.1%}"


def num(x: float | None, fmt: str = "{:.1f}") -> str:
    return "–" if x is None else fmt.format(x)


try:
    status, t = load()
except Exception as exc:  # network or missing files: show a readable message
    st.error(f"Could not load the data export ({exc}). Try again in a minute.")
    st.stop()

monthly, cuisine, violations, restaurants = (
    t["monthly_borough"],
    t["cuisine_yearly"],
    t["violations_yearly"],
    t["restaurants"],
)

# ---- Sidebar filters ---------------------------------------------------------------
st.sidebar.header("Filters")
boroughs_present = [b for b in BOROUGH_ORDER if b in set(monthly["borough"])]
boroughs = st.sidebar.multiselect("Borough", boroughs_present, placeholder="All boroughs")
min_year, max_year = int(monthly["year"].min()), int(monthly["year"].max())
years = st.sidebar.slider(
    "Inspection year",
    min_year,
    max_year,
    (metrics.default_start_year(monthly), max_year),
    help="Earlier years are sparse: the source keeps about 3 years of history per restaurant.",
)
st.sidebar.caption(
    "Lower scores are better: a score is the sum of penalty points. "
    "A = 0–13 points, B = 14–27, C = 28+."
)

m = metrics.filter_rows(monthly, boroughs, years)
c = metrics.filter_rows(cuisine, boroughs, years)
v = metrics.filter_rows(violations, boroughs, years)

# ---- Header and KPIs -----------------------------------------------------------------
st.title("NYC Restaurant Inspections")
refreshed = pd.Timestamp(status["last_refreshed_at"])
st.caption(
    f"Data last refreshed **{refreshed:%b %d, %Y %H:%M} UTC** · "
    f"[pipeline run]({status.get('run_url') or f'https://github.com/{REPO}/actions'}) · "
    f"source: NYC DOHMH via NYC Open Data"
)

k = metrics.kpis(m)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Inspections", f"{k['inspections']:,}")
c2.metric("Average score", num(k["avg_score"]), help="Mean penalty points; lower is better.")
c3.metric("Graded A", pct(k["share_a"]), help="Share of A among inspections graded A, B or C.")
c4.metric(
    "Critical violation",
    pct(k["critical_rate"]),
    help="Share of inspections that cited at least one critical violation.",
)

if k["inspections"] == 0:
    st.info("No inspections match these filters.")
    st.stop()

tab_trend, tab_boro, tab_cuisine, tab_viol, tab_lookup = st.tabs(
    ["Trend", "Boroughs", "Cuisines", "Top violations", "Restaurant lookup"]
)

# ---- Trend ---------------------------------------------------------------------------
with tab_trend:
    split = st.toggle("Split by borough", value=False)
    trend = metrics.monthly_trend(m, by_borough=split)
    fig = px.line(
        trend,
        x="year_month",
        y="avg_score",
        color="borough" if split else None,
        category_orders={"borough": BOROUGH_ORDER},
        markers=not split,
        labels={"year_month": "Month", "avg_score": "Average score", "borough": "Borough"},
        hover_data={"inspections": ":,"},
        color_discrete_sequence=[ACCENT] if not split else None,
    )
    fig.update_layout(height=420, margin=dict(t=20, l=0, r=0, b=0), hovermode="x unified")
    st.plotly_chart(fig, width="stretch")
    st.caption("Average inspection score per month (lower is better).")

# ---- Boroughs ------------------------------------------------------------------------
with tab_boro:
    b = metrics.borough_comparison(m)
    col_a, col_b = st.columns(2)
    for col, field, title, fmt in (
        (col_a, "avg_score", "Average score (lower is better)", ".1f"),
        (col_b, "share_a", "Share graded A", ".0%"),
    ):
        fig = px.bar(
            b,
            x=field,
            y="borough",
            orientation="h",
            text_auto=fmt,
            labels={field: title, "borough": ""},
            color_discrete_sequence=[ACCENT],
        )
        fig.update_layout(height=320, margin=dict(t=30, l=0, r=0, b=0), title=title)
        fig.update_yaxes(categoryorder="array", categoryarray=list(b["borough"])[::-1])
        fig.update_xaxes(title=None, tickformat=fmt)
        col.plotly_chart(fig, width="stretch")
    st.dataframe(
        b[["borough", "inspections", "avg_score", "share_a", "critical_rate"]],
        hide_index=True,
        width="stretch",
        column_config={
            "borough": "Borough",
            "inspections": st.column_config.NumberColumn("Inspections", format="localized"),
            "avg_score": st.column_config.NumberColumn("Avg score", format="%.1f"),
            "share_a": st.column_config.NumberColumn("Graded A", format="percent"),
            "critical_rate": st.column_config.NumberColumn("With critical", format="percent"),
        },
    )

# ---- Cuisines ------------------------------------------------------------------------
with tab_cuisine:
    min_n = st.slider(
        "Minimum inspections per cuisine",
        50,
        2000,
        300,
        step=50,
        help="Hides cuisines with too few inspections for a fair comparison.",
    )
    ranked = metrics.cuisine_ranking(c, min_n)
    if ranked.empty:
        st.info("No cuisine has that many inspections under the current filters.")
    else:
        n_show = min(15, len(ranked))
        best, worst = ranked.head(n_show), ranked.tail(n_show).iloc[::-1]
        x_max = float(ranked["avg_score"].max()) * 1.15  # same scale on both charts
        col_a, col_b = st.columns(2)
        for col, data, title in (
            (col_a, best, f"Best {n_show} (lowest average score)"),
            (col_b, worst, f"Worst {n_show} (highest average score)"),
        ):
            fig = px.bar(
                data,
                x="avg_score",
                y="cuisine",
                orientation="h",
                text_auto=".1f",
                hover_data={"inspections": ":,", "share_a": ":.0%"},
                labels={"avg_score": "Average score", "cuisine": "", "share_a": "Graded A"},
                color_discrete_sequence=[ACCENT],
            )
            fig.update_yaxes(categoryorder="array", categoryarray=list(data["cuisine"])[::-1])
            fig.update_layout(height=480, margin=dict(t=30, l=0, r=0, b=0), title=title)
            fig.update_xaxes(range=[0, x_max])
            col.plotly_chart(fig, width="stretch")
        st.caption(f"{len(ranked)} cuisines with at least {min_n:,} inspections.")

# ---- Top violations ------------------------------------------------------------------
with tab_viol:
    top = metrics.top_violations(v, n=10)
    top["label"] = top["violation_code"] + (top["is_critical"].map({True: " ⚠", False: ""}))
    fig = px.bar(
        top,
        x="citations",
        y="label",
        orientation="h",
        text_auto=",",
        hover_data={"violation_description": True, "label": False},
        labels={"citations": "Times cited", "label": ""},
        color_discrete_sequence=[ACCENT],
    )
    fig.update_yaxes(categoryorder="total ascending")
    fig.update_layout(height=420, margin=dict(t=20, l=0, r=0, b=0))
    st.plotly_chart(fig, width="stretch")
    st.caption("⚠ marks a critical violation. Hover a bar for the full description.")
    st.dataframe(
        top[["violation_code", "violation_description", "is_critical", "citations"]],
        hide_index=True,
        width="stretch",
        column_config={
            "violation_code": "Code",
            "violation_description": st.column_config.TextColumn("Description", width="large"),
            "is_critical": "Critical",
            "citations": st.column_config.NumberColumn("Times cited", format="localized"),
        },
    )

# ---- Restaurant lookup ---------------------------------------------------------------
with tab_lookup:
    query = st.text_input("Restaurant name", placeholder="e.g. pizza")
    pool = restaurants[restaurants["borough"].isin(boroughs)] if boroughs else restaurants
    hits = metrics.search_restaurants(pool, query)
    if query.strip() and hits.empty:
        st.info("No restaurant matches that name.")
    elif not hits.empty:
        hits = hits.assign(address=(hits["building"].fillna("") + " " + hits["street"].fillna("")))
        st.dataframe(
            hits[
                [
                    "restaurant_name",
                    "cuisine",
                    "borough",
                    "address",
                    "zipcode",
                    "current_grade",
                    "latest_score",
                    "last_inspection_date",
                    "inspection_count",
                ]
            ],
            hide_index=True,
            width="stretch",
            column_config={
                "restaurant_name": "Name",
                "cuisine": "Cuisine",
                "borough": "Borough",
                "address": "Address",
                "zipcode": "Zip",
                "current_grade": "Current grade",
                "latest_score": "Latest score",
                "last_inspection_date": "Last inspection",
                "inspection_count": "Inspections",
            },
        )
        st.caption(
            f"Showing up to 50 matches. Borough filter applies; year filter does not. "
            f"{len(pool):,} active restaurants searched."
        )

st.divider()
st.caption(
    f"Built from the weekly Gold exports of [{REPO}](https://github.com/{REPO}) · "
    f"[dbt docs](https://fan0729.github.io/restaurant-inspections-de/) · "
    "Grades N, Z and P (pending or interim) are excluded from 'Graded A'."
)
