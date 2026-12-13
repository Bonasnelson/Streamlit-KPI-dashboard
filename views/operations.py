import pandas as pd
import streamlit as st

import charts
import filters
import ui


def trends() -> None:
    start, end = filters.focus()
    by = "date" if (end - start).days < 62 else "month"
    grouped = current.groupby(by, observed=True)
    days = grouped["delivery_days"].mean()
    on_time = (1 - grouped["late"].mean()) * 100
    labels = [f"{pd.Timestamp(str(x)):{'%d %b' if by == 'date' else '%b %Y'}}"
              for x in days.index]
    left, right = st.columns(2)
    with left, ui.panel("Average delivery days"):
        st.echarts_chart(charts.lines(labels, {"Days": days}), key="days", height=280)
    with right, ui.panel("Delivered on time (%)"):
        st.echarts_chart(charts.lines(labels, {"On time": on_time}), key="on_time",
                         height=280)


def by_region() -> None:
    rows, _ = filters.scoped(skip="region")
    grouped = rows.groupby("region", observed=True)
    left, right = st.columns(2)
    for column, name, title, values, color in [
        (left, "ops_days", "Delivery days by region",
         grouped["delivery_days"].mean(), charts.BLUE),
        (right, "ops_late", "Late orders by region",
         grouped["late"].sum(), charts.RED),
    ]:
        with column, ui.panel(title):
            values = values.sort_values(ascending=False)
            labels = [str(label) for label in values.index]
            option = charts.ranked(labels, values, filters.picks().get("region"), color)
            filters.chart(name, option, "region", labels, height=240)


current, previous = ui.load()
ui.kpis([("delivery_days", "Delivery days", lambda v: f"{v:.2f}", True),
         ("on_time_rate", "On-time rate", ui.percent, False),
         ("late", "Late orders", ui.count, True),
         ("return_rate", "Return rate", ui.percent, True)], current, previous)
trends()
by_region()
st.caption("An order is late when delivery takes more than 5 days.")
