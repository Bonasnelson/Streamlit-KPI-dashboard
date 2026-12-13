"""Seeded sample orders and the locally saved revenue targets."""

from pathlib import Path

import numpy as np
import pandas as pd

START = pd.Timestamp("2024-12-01")
END = pd.Timestamp("2026-11-30")
ROWS = 500_000

REGIONS = ["North", "South", "East", "West"]
CHANNELS = ["Online", "Retail", "Partner"]
# category: [(product, price, yearly growth)]
CATALOG = {
    "Electronics": [("Headphones", 79, 0.35), ("Monitor", 229, 0.10), ("Webcam", 49, -0.35),
                    ("Speaker", 99, 0.05), ("Keyboard", 59, 0.15)],
    "Home": [("Desk lamp", 35, 0.05), ("Kettle", 42, -0.10), ("Blender", 65, -0.20),
             ("Air purifier", 149, 0.45)],
    "Sports": [("Yoga mat", 29, 0.10), ("Dumbbells", 85, -0.15), ("Bottle", 18, 0.25),
               ("Backpack", 55, 0.20)],
    "Office": [("Chair", 189, -0.05), ("Desk", 279, 0.00), ("Notebook pack", 12, -0.25),
               ("Printer", 159, -0.30)],
}
CATEGORIES = list(CATALOG)
PRODUCTS = [name for items in CATALOG.values() for name, _, _ in items]

TARGETS_FILE = Path(__file__).parent / "data" / "targets.csv"


def make_orders(rows: int = ROWS, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    items = [(cat, *item) for cat, products in CATALOG.items() for item in products]
    price = np.array([item[2] for item in items], dtype=float)
    growth = np.array([item[3] for item in items])

    days = pd.date_range(START, END)
    age = np.arange(len(days)) / 365  # years since START
    season = 1 + 0.25 * np.isin(days.month, [11, 12]) - 0.12 * np.isin(days.month, [1, 2])
    season = season * np.where(days.day_of_week >= 5, 0.8, 1.0)

    # Weight of each (day, product) pair: season times that product's trend.
    weight = season[:, None] * np.exp(np.outer(age, np.log1p(growth)))
    pair = rng.choice(weight.size, size=rows, p=weight.ravel() / weight.sum())
    day, product = np.divmod(pair, len(items))
    day_order = np.argsort(day, kind="stable")
    day, product = day[day_order], product[day_order]

    region = rng.choice(len(REGIONS), rows, p=[0.32, 0.24, 0.18, 0.26])
    channel = rng.choice(len(CHANNELS), rows, p=[0.55, 0.30, 0.15])
    units = 1 + rng.poisson(0.6, rows)
    # Delivery slows in the East and during the year-end peak.
    peak = np.isin(days.month.to_numpy()[day], [11, 12])
    delivery = 1 + rng.poisson(2.4 + 0.9 * (region == 2) + 0.8 * peak)
    category_index = np.array([CATEGORIES.index(item[0]) for item in items])[product]
    returned = rng.random(rows) < np.array([0.07, 0.05, 0.04, 0.03])[category_index]

    dates = days[day]
    return pd.DataFrame({
        "order_id": np.arange(1, rows + 1),
        "date": dates,
        "month": pd.Categorical(dates.strftime("%Y-%m")),
        "region": pd.Categorical.from_codes(region, REGIONS),
        "category": pd.Categorical.from_codes(category_index, CATEGORIES),
        "product": pd.Categorical.from_codes(product, PRODUCTS),
        "channel": pd.Categorical.from_codes(channel, CHANNELS),
        "customer_id": rng.integers(1, 40_001, rows),
        "units": units,
        "revenue": np.round(price[product] * units * rng.uniform(0.9, 1.05, rows), 2),
        "delivery_days": delivery,
        "late": delivery > 5,
        "returned": returned,
    })


def default_targets(orders: pd.DataFrame) -> pd.DataFrame:
    """Month by region: the same month a year earlier plus 8%, rounded to 1,000."""
    actual = orders.pivot_table(index="month", columns="region", values="revenue",
                                aggfunc="sum", observed=False)
    actual.index = actual.index.astype(str)
    actual.columns = actual.columns.astype(str)
    base = actual.shift(12).bfill()
    return (base * 1.08).round(-3)[REGIONS]


def load_targets(defaults: pd.DataFrame, path: Path = TARGETS_FILE) -> pd.DataFrame:
    targets = defaults.copy()
    if path.exists():
        saved = pd.read_csv(path, index_col="month")
        targets.update(saved)
    targets.index.name = "month"
    return targets


def save_targets(targets: pd.DataFrame, path: Path = TARGETS_FILE) -> None:
    path.parent.mkdir(exist_ok=True)
    targets.to_csv(path, index_label="month")
