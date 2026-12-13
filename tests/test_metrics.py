import pandas as pd
import pytest

import charts
import data
import filters
import metrics

T = pd.Timestamp


@pytest.fixture(scope="module")
def orders():
    return data.make_orders(rows=20_000)


def test_sample_data_is_repeatable_and_in_range(orders):
    pd.testing.assert_frame_equal(orders, data.make_orders(rows=20_000))
    assert orders["date"].min() >= data.START and orders["date"].max() <= data.END
    assert orders["date"].is_monotonic_increasing
    pairs = orders[["category", "product"]].drop_duplicates()
    assert all(p in [x[0] for x in data.CATALOG[c]] for c, p in pairs.to_numpy())


def test_apply_ignores_empty_filters(orders):
    rows = metrics.apply(orders, {"region": ["North"], "category": []})
    assert set(rows["region"]) == {"North"}
    assert rows["category"].nunique() == len(data.CATEGORIES)


def test_previous_period_keeps_whole_months():
    assert metrics.previous_period(T("2026-06-01"), T("2026-11-30")) == (
        T("2025-12-01"), T("2026-05-31"))
    assert metrics.previous_period(T("2026-03-01"), T("2026-03-31")) == (
        T("2026-02-01"), T("2026-02-28"))


def test_previous_period_keeps_day_count():
    assert metrics.previous_period(T("2026-03-10"), T("2026-03-19")) == (
        T("2026-02-28"), T("2026-03-09"))


def test_bridge_adds_up(orders):
    current = metrics.between(orders, T("2026-06-01"), T("2026-11-30"))
    previous = metrics.between(orders, T("2025-12-01"), T("2026-05-31"))
    before, steps, now = metrics.bridge(current, previous, "category")
    assert before + sum(change for _, change in steps) == pytest.approx(now)


def test_buckets_cover_the_period_without_gaps(orders):
    start, end = T("2026-11-01"), T("2026-11-30")
    spark = metrics.buckets(metrics.between(orders, start, end), start, end)
    assert len(spark) == 30
    assert spark["orders"].sum() == len(metrics.between(orders, start, end))


def test_summary_of_nothing_is_zero(orders):
    assert metrics.summary(orders.iloc[:0])["aov"] == 0


def test_full_months_drops_partial_ones():
    assert metrics.full_months(T("2026-06-15"), T("2026-08-31")) == ["2026-07", "2026-08"]


def test_targets_round_trip(orders, tmp_path):
    path = tmp_path / "targets.csv"
    defaults = data.default_targets(orders)
    edited = defaults.copy()
    edited.loc["2026-07", "East"] = 123_000
    data.save_targets(edited, path)
    assert data.load_targets(defaults, path).loc["2026-07", "East"] == 123_000


def test_toggle_picks_and_unpicks():
    picks = filters.toggle({}, "category", "Home")
    picks = filters.toggle(picks, "product", "Kettle")
    assert picks == {"category": "Home", "product": "Kettle"}
    assert filters.toggle(picks, "category", "Home") == {}
    assert filters.toggle(picks, "product", None) == {"category": "Home"}


def test_waterfall_bars_join_up():
    option = charts.waterfall(100, [("a", 20), ("b", -50)], 70)
    base, bars = (series["data"] for series in option["series"])
    assert base == [0, 100, 70, 0]
    assert [bar["value"] for bar in bars] == [100, 20, 50, 70]
