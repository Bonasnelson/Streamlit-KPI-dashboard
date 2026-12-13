import streamlit as st

import charts
import filters
import metrics
import ui


def top_products() -> None:
    current, _ = filters.scoped(skip="product")
    with ui.panel("Top 8 products by units"):
        totals = metrics.totals(current, "product", "units").head(8)
        labels = [str(label) for label in totals.index]
        option = charts.ranked(labels, totals, filters.picks().get("product"))
        filters.chart("top", option, "product", labels)


def falling_products() -> None:
    current, previous = filters.scoped(skip="product")
    with ui.panel("Largest revenue falls since the previous period"):
        if previous is None:
            st.caption("There is no earlier data to compare with.")
            return
        now = current.groupby("product", observed=True)["revenue"].sum()
        before = previous.groupby("product", observed=True)["revenue"].sum()
        falls = now.sub(before, fill_value=0).sort_values()
        falls = -falls[falls < 0].head(8)
        if falls.empty:
            st.caption("No product lost revenue.")
            return
        labels = [str(label) for label in falls.index]
        option = charts.ranked(labels, falls, filters.picks().get("product"), color=charts.RED)
        filters.chart("falling", option, "product", labels)


def return_rates() -> None:
    current, _ = filters.scoped(skip="category")
    with ui.panel("Return rate by category (%)"):
        rates = current.groupby("category", observed=True)["returned"].mean() * 100
        rates = rates.sort_values(ascending=False)
        labels = [str(label) for label in rates.index]
        option = charts.ranked(labels, rates, filters.picks().get("category"))
        filters.chart("returns", option, "category", labels, height=240)


current, previous = ui.load()
ui.kpis([("units", "Units sold", ui.count, False),
         ("customers", "Active customers", ui.count, False),
         ("aov", "Average order", ui.money, False),
         ("return_rate", "Return rate", ui.percent, True)], current, previous)
left, right = st.columns(2)
with left:
    top_products()
with right:
    falling_products()
return_rates()
