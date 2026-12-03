"""Pure pandas helpers for the dashboard (no Streamlit), so they can be unit tested.

The exports hold sums and counts, never averages, so every ratio here is computed
after filtering and summing: sum(total_score) / sum(scored_inspections), and so on.
"""

from __future__ import annotations

import pandas as pd


def _ratio(num: float, den: float) -> float | None:
    return float(num) / float(den) if den else None


def add_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Add avg_score, share_a and (when available) critical_rate to summed rows."""
    out = df.copy()
    out["avg_score"] = out["total_score"] / out["scored_inspections"].where(
        out["scored_inspections"] > 0
    )
    out["share_a"] = out["grade_a_inspections"] / out["graded_inspections"].where(
        out["graded_inspections"] > 0
    )
    if "inspections_with_critical" in out:
        out["critical_rate"] = out["inspections_with_critical"] / out["inspections"].where(
            out["inspections"] > 0
        )
    return out


def filter_rows(df: pd.DataFrame, boroughs: list[str], years: tuple[int, int]) -> pd.DataFrame:
    mask = df["year"].between(years[0], years[1])
    if boroughs:
        mask &= df["borough"].isin(boroughs)
    return df[mask]


def kpis(monthly: pd.DataFrame) -> dict[str, float | None]:
    """Headline numbers from (filtered) export_monthly_borough rows."""
    total = monthly.sum(numeric_only=True)
    return {
        "inspections": int(total.get("inspections", 0)),
        "avg_score": _ratio(total.get("total_score", 0), total.get("scored_inspections", 0)),
        "share_a": _ratio(total.get("grade_a_inspections", 0), total.get("graded_inspections", 0)),
        "critical_rate": _ratio(
            total.get("inspections_with_critical", 0), total.get("inspections", 0)
        ),
    }


def default_start_year(monthly: pd.DataFrame, min_share: float = 0.25) -> int:
    """First year with at least `min_share` of the busiest year's inspections.

    The source keeps about three years of history per restaurant, so early years
    hold only a handful of inspections and would distort trends.
    """
    per_year = monthly.groupby("year")["inspections"].sum()
    return int(per_year[per_year >= min_share * per_year.max()].index.min())


def monthly_trend(monthly: pd.DataFrame, by_borough: bool = False) -> pd.DataFrame:
    keys = ["year_month", "borough"] if by_borough else ["year_month"]
    summed = monthly.groupby(keys, as_index=False).sum(numeric_only=True)
    return add_ratios(summed).sort_values(keys)


def borough_comparison(monthly: pd.DataFrame) -> pd.DataFrame:
    summed = monthly.groupby("borough", as_index=False).sum(numeric_only=True)
    summed = summed[summed["borough"] != "Unknown"]
    return add_ratios(summed).sort_values("avg_score")


def cuisine_ranking(cuisine: pd.DataFrame, min_inspections: int) -> pd.DataFrame:
    """Cuisines ranked by average score (lower is better), with a sample-size floor."""
    summed = cuisine.groupby("cuisine", as_index=False).sum(numeric_only=True)
    summed = summed[(summed["inspections"] >= min_inspections) & (summed["cuisine"] != "Unknown")]
    ranked = add_ratios(summed).dropna(subset=["avg_score"])
    return ranked.sort_values(["avg_score", "cuisine"]).reset_index(drop=True)


def top_violations(violations: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    keys = ["violation_code", "violation_description", "is_critical"]
    summed = violations.groupby(keys, as_index=False, dropna=False)["citations"].sum()
    return summed.sort_values("citations", ascending=False).head(n).reset_index(drop=True)


def search_restaurants(restaurants: pd.DataFrame, query: str, limit: int = 50) -> pd.DataFrame:
    """Case-insensitive substring match on the restaurant name (plain text, not regex)."""
    query = query.strip()
    if not query:
        return restaurants.iloc[0:0]
    hits = restaurants[
        restaurants["restaurant_name"].str.contains(query, case=False, regex=False, na=False)
    ]
    return hits.sort_values(["restaurant_name", "borough"]).head(limit)
