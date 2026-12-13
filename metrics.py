"""Filtering and KPI arithmetic. Plain pandas, no Streamlit."""

import pandas as pd

DAY = pd.Timedelta(days=1)


def apply(orders: pd.DataFrame, filters: dict) -> pd.DataFrame:
    """Keep rows matching every non-empty filter."""
    mask = None
    for dim, values in filters.items():
        if not values:
            continue
        hit = orders[dim].isin(values)
        mask = hit if mask is None else mask & hit
    return orders if mask is None else orders[mask]


def between(orders: pd.DataFrame, start, end) -> pd.DataFrame:
    return orders[(orders["date"] >= start) & (orders["date"] <= end)]


def previous_period(start: pd.Timestamp, end: pd.Timestamp):
    """The period of equal length just before; whole months stay whole months."""
    if start.day == 1 and (end + DAY).day == 1:
        months = (end.year - start.year) * 12 + end.month - start.month + 1
        return start - pd.DateOffset(months=months), start - DAY
    return start - (end - start) - DAY, start - DAY


def summary(orders: pd.DataFrame) -> dict:
    count = len(orders)
    revenue = float(orders["revenue"].sum())
    return {
        "revenue": revenue,
        "orders": count,
        "units": int(orders["units"].sum()),
        "customers": int(orders["customer_id"].nunique()),
        "aov": revenue / count if count else 0.0,
        "return_rate": float(orders["returned"].mean()) if count else 0.0,
        "delivery_days": float(orders["delivery_days"].mean()) if count else 0.0,
        "on_time_rate": float(1 - orders["late"].mean()) if count else 0.0,
        "late": int(orders["late"].sum()),
    }


def buckets(orders: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """The same KPIs per day or week, for sparklines. A short first week is dropped."""
    size = 1 if (end - start).days < 62 else 7
    # Count back from the end so that the latest bucket is always complete.
    age = (end - orders["date"]).dt.days // size
    full = ((end - start).days + 1) // size
    keep = age < full
    frame = orders[keep].groupby(age[keep]).agg(
        revenue=("revenue", "sum"),
        orders=("order_id", "size"),
        units=("units", "sum"),
        customers=("customer_id", "nunique"),
        return_rate=("returned", "mean"),
        delivery_days=("delivery_days", "mean"),
        late=("late", "sum"),
        late_rate=("late", "mean"),
    )
    frame["aov"] = frame["revenue"] / frame["orders"]
    frame["on_time_rate"] = 1 - frame["late_rate"]
    return frame.reindex(range(full - 1, -1, -1), fill_value=0)


def totals(orders: pd.DataFrame, dim: str, value: str = "revenue") -> pd.Series:
    return orders.groupby(dim, observed=True)[value].sum().sort_values(ascending=False)


def bridge(current: pd.DataFrame, previous: pd.DataFrame, dim: str):
    """Previous total, the change per `dim` (largest rise first), current total."""
    now = current.groupby(dim, observed=True)["revenue"].sum()
    before = previous.groupby(dim, observed=True)["revenue"].sum()
    change = now.sub(before, fill_value=0).sort_values(ascending=False)
    return float(before.sum()), list(change.items()), float(now.sum())


def full_months(start: pd.Timestamp, end: pd.Timestamp) -> list[str]:
    months = pd.period_range(start, end, freq="M")
    return [str(m) for m in months
            if m.start_time >= start and m.end_time.normalize() <= end]
