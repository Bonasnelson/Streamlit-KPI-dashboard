"""Sidebar filters, chart picks and the period they select."""

from functools import partial

import pandas as pd
import streamlit as st

import data
import metrics

LABELS = {"month": "Month", "region": "Region", "category": "Category", "product": "Product"}
SIDEBAR = {"region": data.REGIONS, "category": data.CATEGORIES, "channel": data.CHANNELS}
DEFAULT_PERIOD = (pd.Timestamp("2026-06-01").date(), data.END.date())


@st.cache_resource(show_spinner="Generating sample data...")
def orders() -> pd.DataFrame:
    return data.make_orders()


def picks() -> dict:
    return st.session_state.setdefault("picks", {})


def toggle(current: dict, dim: str, value: str | None) -> dict:
    """Picking the picked value again, or nothing, removes the pick."""
    result = dict(current)
    if value is None or result.get(dim) == value:
        result.pop(dim, None)
    else:
        result[dim] = value
    # A product belongs to one category, so it cannot outlive a change of category.
    if dim == "category":
        result.pop("product", None)
    return result


def _generation(name: str) -> int:
    return st.session_state.get(f"gen_{name}", 0)


def reset(name: str) -> None:
    """Give a widget a new key, which drops its own selection."""
    st.session_state[f"gen_{name}"] = _generation(name) + 1


def widget_key(name: str) -> str:
    return f"{name}_{_generation(name)}"


def _clicked(name: str, key: str, dim: str, labels: list) -> None:
    selected = st.session_state[key]["selection"]["selected"]
    value = labels[selected[0]["data_indices"][0]] if selected else None
    st.session_state["picks"] = toggle(picks(), dim, value)
    reset(name)


def chart(name: str, option: dict, dim: str, labels: list, height: int = 320) -> None:
    """A chart on which a click picks (or un-picks) a value of `dim`."""
    key = widget_key(name)
    st.echarts_chart(option, key=key, height=height,
                     on_select=partial(_clicked, name, key, dim, list(labels)))


def remove(dim: str) -> None:
    st.session_state["picks"] = toggle(picks(), dim, None)


def clear() -> None:
    st.session_state["picks"] = {}


def sidebar() -> None:
    with st.sidebar:
        st.date_input("Period", value=DEFAULT_PERIOD, min_value=data.START.date(),
                      max_value=data.END.date(), key="period", bind="query-params")
        for dim, options in SIDEBAR.items():
            st.multiselect(dim.title(), options, key=dim, placeholder="All",
                           bind="query-params")
        st.caption("Sample data. Click a bar to filter the other charts.")


def chips() -> None:
    if not picks():
        return
    with st.container(horizontal=True, vertical_alignment="center"):
        for dim, value in picks().items():
            st.button(f"{LABELS[dim]}: {value}  ✕", key=f"chip_{dim}",
                      on_click=remove, args=(dim,))
        st.button("Clear", type="tertiary", on_click=clear)


def active(skip: str | None = None) -> dict:
    """Dimension -> allowed values, combining the sidebar with the chart picks.

    `skip` leaves out the pick (not the sidebar choice) on one dimension.
    """
    result = {dim: list(st.session_state.get(dim, [])) for dim in SIDEBAR}
    for dim, value in picks().items():
        if dim not in ("month", skip):
            chosen = result.get(dim)
            result[dim] = [value] if not chosen or value in chosen else ["(none)"]
    return result


def period() -> tuple[pd.Timestamp, pd.Timestamp]:
    chosen = st.session_state.get("period") or DEFAULT_PERIOD
    start = pd.Timestamp(chosen[0])
    end = pd.Timestamp(chosen[1]) if len(chosen) > 1 else start
    return start, end


def focus() -> tuple[pd.Timestamp, pd.Timestamp]:
    """The period, narrowed to the picked month if there is one."""
    start, end = period()
    month = picks().get("month")
    if month:
        first = pd.Timestamp(f"{month}-01")
        last = first + pd.offsets.MonthEnd(0)
        if first <= end and last >= start:
            return max(start, first), min(end, last)
        remove("month")  # the period no longer contains it
    return start, end


def scoped(skip: str | None = None):
    """Orders for the focus period and the one before it, ignoring the `skip` filter."""
    rows = metrics.apply(orders(), active(skip))
    start, end = focus()
    before_start, before_end = metrics.previous_period(start, end)
    previous = None
    if before_start >= data.START:
        previous = metrics.between(rows, before_start, before_end)
    return metrics.between(rows, start, end), previous
