import pandas as pd
import streamlit as st

import charts
import data
import filters
import metrics
import ui


@st.cache_resource
def default_targets() -> pd.DataFrame:
    return data.default_targets(filters.orders())


def month_name(code: str) -> str:
    return pd.Timestamp(f"{code}-01").strftime("%b %Y")


def trend() -> None:
    start, end = filters.period()
    month = filters.picks().get("month")
    if month:
        start, end = filters.focus()
    rows = metrics.between(metrics.apply(filters.orders(), filters.active()), start, end)
    with ui.panel(f"Daily revenue, {month_name(month)}" if month
                  else "Monthly revenue by channel (click a month)"):
        by = "date" if month else "month"
        table = rows.pivot_table(index=by, columns="channel", values="revenue",
                                 aggfunc="sum", observed=True, fill_value=0)
        series = {str(channel): table[channel].tolist() for channel in table.columns}
        if month:
            st.button(":material/arrow_back: All months", type="tertiary",
                      on_click=filters.remove, args=("month",))
            labels = [f"{day:%d %b}" for day in table.index]
            st.echarts_chart(charts.stacked(labels, series, clickable=False),
                             key="daily", height=320)
        else:
            codes = [str(code) for code in table.index]
            filters.chart("trend", charts.stacked([month_name(c) for c in codes], series),
                          "month", codes)


def categories() -> None:
    category = filters.picks().get("category")
    dim = "product" if category else "category"
    current, _ = filters.scoped(skip=dim)
    with ui.panel(f"{category} products" if category
                  else "Revenue by category (click to drill down)"):
        if category:
            st.button(":material/arrow_back: All categories", type="tertiary",
                      on_click=filters.remove, args=("category",))
        totals = metrics.totals(current, dim)
        labels = [str(label) for label in totals.index]
        option = charts.ranked(labels, totals, filters.picks().get(dim))
        filters.chart("breakdown", option, dim, labels, height=280)


def regions() -> None:
    current, _ = filters.scoped(skip="region")
    with ui.panel("Revenue by region"):
        totals = metrics.totals(current, "region")
        labels = [str(label) for label in totals.index]
        option = charts.ranked(labels, totals, filters.picks().get("region"))
        filters.chart("region", option, "region", labels, height=280)


def bridge(current, previous) -> None:
    with ui.panel("What moved revenue since the previous period, by category"):
        if previous is None or previous.empty:
            st.caption("There is no earlier data to compare with.")
            return
        before, steps, now = metrics.bridge(current, previous, "category")
        steps = [(str(name), change) for name, change in steps]
        st.echarts_chart(charts.waterfall(before, steps, now), key="bridge", height=320)


def products() -> None:
    current, previous = filters.scoped(skip="product")
    frame = current.groupby("product", observed=True).agg(
        category=("category", "first"), revenue=("revenue", "sum"), units=("units", "sum"))
    frame = frame.sort_values("revenue", ascending=False)
    if previous is not None:
        before = previous.groupby("product", observed=True)["revenue"].sum()
        frame["change"] = (frame["revenue"] / before.reindex(frame.index) - 1) * 100
    weekly = current.pivot_table(
        index="product", columns=(current["date"] - current["date"].min()).dt.days // 7,
        values="revenue", aggfunc="sum", observed=True, fill_value=0)
    frame["trend"] = [weekly.loc[name].iloc[:-1].tolist() for name in frame.index]

    with ui.panel("Products (select a row to see its latest orders)"):
        # A new key when the rows change, so a selection never points at another product.
        state = hash((str(filters.active()), *filters.focus()))
        event = st.dataframe(
            frame.reset_index(), hide_index=True, key=f"products_{state}",
            on_select="rerun", selection_mode="single-row",
            column_config={
                "product": "Product",
                "category": "Category",
                "revenue": st.column_config.ProgressColumn(
                    "Revenue", format="dollar", min_value=0,
                    max_value=float(frame["revenue"].max())),
                "units": st.column_config.NumberColumn("Units", format="localized"),
                "change": st.column_config.NumberColumn("Change", format="%+.1f%%"),
                "trend": st.column_config.LineChartColumn("Weekly trend"),
            },
        )
        if event.selection.rows:
            name = frame.index[event.selection.rows[0]]
            latest = current[current["product"] == name].tail(20).iloc[::-1]
            st.caption(f"Latest orders for {name}")
            st.dataframe(
                latest[["order_id", "date", "region", "channel", "units", "revenue",
                        "delivery_days", "returned"]],
                hide_index=True,
                column_config={
                    "order_id": "Order",
                    "date": st.column_config.DateColumn("Date"),
                    "region": "Region",
                    "channel": "Channel",
                    "units": "Units",
                    "revenue": st.column_config.NumberColumn("Revenue", format="dollar"),
                    "delivery_days": "Delivery days",
                    "returned": "Returned",
                },
            )


def save_edits(key: str, months: list) -> None:
    targets = data.load_targets(default_targets())
    for row, changes in st.session_state[key]["edited_rows"].items():
        for region, value in changes.items():
            if value is not None:
                targets.loc[months[int(row)], region] = value
    data.save_targets(targets)


def targets() -> None:
    with ui.panel("Revenue against target"):
        active = filters.active()
        if active.get("category") or active.get("product") or active.get("channel"):
            st.caption("Targets are set per region, so they are hidden while a category, "
                       "product or channel filter is on.")
            return
        months = metrics.full_months(*filters.period())
        if not months:
            st.caption("Choose a period that contains a whole month to compare with targets.")
            return
        table = data.load_targets(default_targets()).loc[months]
        chosen = active.get("region") or data.REGIONS
        regions_shown = [region for region in data.REGIONS if region in chosen]
        rows = metrics.apply(filters.orders(), {"region": chosen})
        actual = rows.groupby("month", observed=True)["revenue"].sum()
        actual.index = actual.index.astype(str)
        actual = actual.reindex(months, fill_value=0)
        goal = table[regions_shown].sum(axis=1)
        if goal.sum():
            st.caption(f"{ui.money(actual.sum())} against {ui.money(goal.sum())}: "
                       f"{actual.sum() / goal.sum():.1%} of target")
        names = [month_name(code) for code in months]
        st.echarts_chart(charts.target(names, actual, goal), key="target", height=300)
        with st.expander("Edit monthly targets"):
            key = f"targets_{months[0]}_{months[-1]}"
            st.data_editor(
                table, key=key, on_change=save_edits, args=(key, months), disabled=["_index"],
                column_config={
                    "month": st.column_config.TextColumn("Month"),
                    **{region: st.column_config.NumberColumn(
                        region, min_value=0, step=1000, format="dollar", required=True)
                       for region in data.REGIONS},
                },
            )


current, previous = ui.load()
ui.kpis([("revenue", "Revenue", ui.money, False), ("orders", "Orders", ui.count, False),
         ("aov", "Average order", ui.money, False),
         ("return_rate", "Return rate", ui.percent, True)], current, previous)
trend()
left, right = st.columns(2)
with left:
    categories()
with right:
    regions()
bridge(current, previous)
targets()
products()
