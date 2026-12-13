"""Pieces shared by the pages."""

import streamlit as st

import filters
import metrics


def money(value: float) -> str:
    return f"${value / 1e6:.2f}M" if abs(value) >= 1e6 else f"${value:,.0f}"


def count(value: float) -> str:
    return f"{value:,.0f}"


def percent(value: float) -> str:
    return f"{value:.1%}"


def load():
    """Current and previous rows; stops the page if the filters leave nothing."""
    current, previous = filters.scoped()
    if current.empty:
        st.info("No orders match these filters.")
        st.stop()
    return current, previous


def _delta(now: float, before: float, is_rate: bool) -> str | None:
    if is_rate:
        return f"{(now - before) * 100:+.1f} pts"
    return f"{now / before - 1:+.1%}" if before else None


def kpis(cards: list, current, previous) -> None:
    """Cards of (summary key, label, formatter, lower_is_better)."""
    now = metrics.summary(current)
    before = None if previous is None or previous.empty else metrics.summary(previous)
    spark = metrics.buckets(current, *filters.focus())
    columns = st.columns(len(cards))
    for column, (key, label, fmt, lower_is_better) in zip(columns, cards, strict=True):
        delta = _delta(now[key], before[key], fmt is percent) if before else None
        column.metric(
            label, fmt(now[key]), delta,
            delta_color="inverse" if lower_is_better else "normal",
            delta_description="vs previous period" if delta else None,
            chart_data=spark[key].round(4).tolist() if len(spark) > 1 else None,
            chart_type="area", border=True,
        )


def panel(title: str):
    box = st.container(border=True, height="stretch")
    box.markdown(f"**{title}**")
    return box
