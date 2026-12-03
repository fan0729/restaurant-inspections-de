import pandas as pd
import pytest

from app import metrics


@pytest.fixture
def monthly() -> pd.DataFrame:
    return pd.DataFrame(
        [
            # year_month, year, borough, insp, scored, total_score, graded, grade_a, crit_insp
            ("2025-01", 2025, "Queens", 10, 10, 100, 8, 6, 5),
            ("2025-01", 2025, "Bronx", 30, 20, 400, 10, 5, 15),
            ("2026-02", 2026, "Queens", 20, 10, 150, 10, 10, 4),
            ("2019-05", 2019, "Unknown", 1, 1, 9, 1, 1, 0),
        ],
        columns=[
            "year_month",
            "year",
            "borough",
            "inspections",
            "scored_inspections",
            "total_score",
            "graded_inspections",
            "grade_a_inspections",
            "inspections_with_critical",
        ],
    )


def test_kpis_are_weighted_by_sums_not_averaged(monthly):
    k = metrics.kpis(metrics.filter_rows(monthly, [], (2025, 2026)))
    assert k["inspections"] == 60
    assert k["avg_score"] == pytest.approx(650 / 40)  # not the mean of 10, 20, 15
    assert k["share_a"] == pytest.approx(21 / 28)
    assert k["critical_rate"] == pytest.approx(24 / 60)


def test_kpis_handle_empty_selection(monthly):
    k = metrics.kpis(metrics.filter_rows(monthly, ["Brooklyn"], (2025, 2026)))
    assert k == {"inspections": 0, "avg_score": None, "share_a": None, "critical_rate": None}


def test_filter_by_borough(monthly):
    rows = metrics.filter_rows(monthly, ["Queens"], (2000, 2030))
    assert set(rows["borough"]) == {"Queens"}


def test_default_start_year_skips_sparse_history(monthly):
    assert metrics.default_start_year(monthly) == 2025


def test_borough_comparison_drops_unknown_and_sorts(monthly):
    out = metrics.borough_comparison(monthly)
    assert list(out["borough"]) == ["Queens", "Bronx"]  # 250/20=12.5, 400/20=20


def test_cuisine_ranking_applies_min_sample():
    df = pd.DataFrame(
        {
            "cuisine": ["Thai", "Thai", "Pizza", "Unknown"],
            "inspections": [60, 50, 20, 500],
            "scored_inspections": [60, 50, 20, 500],
            "total_score": [600, 500, 100, 1000],
            "graded_inspections": [10, 10, 5, 50],
            "grade_a_inspections": [5, 5, 5, 50],
        }
    )
    ranked = metrics.cuisine_ranking(df, min_inspections=100)
    assert list(ranked["cuisine"]) == ["Thai"]
    assert ranked.loc[0, "avg_score"] == pytest.approx(10.0)


def test_search_is_case_insensitive_and_literal():
    df = pd.DataFrame({"restaurant_name": ["Joe's Pizza", "PIZZA HUT", "A.B Cafe"], "borough": ""})
    assert len(metrics.search_restaurants(df, "pizza")) == 2
    assert len(metrics.search_restaurants(df, "A.B")) == 1  # '.' is not a regex wildcard
    assert metrics.search_restaurants(df, "  ").empty


def test_top_violations_sums_across_years():
    df = pd.DataFrame(
        {
            "violation_code": ["10F", "10F", "04L"],
            "violation_description": ["Surfaces", "Surfaces", "Mice"],
            "is_critical": [False, False, True],
            "citations": [5, 7, 9],
        }
    )
    top = metrics.top_violations(df, n=1)
    assert top.loc[0, "violation_code"] == "10F" and top.loc[0, "citations"] == 12
