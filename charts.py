"""ECharts option builders."""

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
RED, GRAY = "#ec4647", "#b4b4b4"
CHANNEL_COLORS = {"Online": BLUE, "Retail": ORANGE, "Partner": AQUA}
FADED = 0.3


def _base(legend_shown: bool = False, **extra) -> dict:
    return {
        "grid": {"left": 8, "right": 28, "top": 40 if legend_shown else 16, "bottom": 8,
                 "containLabel": True},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "animationDurationUpdate": 500,
        **extra,
    }


def _items(labels, values, selected) -> list:
    """Data points; everything but the selected label is faded."""
    return [
        {"value": round(float(v), 2),
         "itemStyle": {"opacity": 1 if selected in (None, label) else FADED}}
        for label, v in zip(labels, values, strict=True)
    ]


def stacked(labels, series: dict, selected=None, clickable=True) -> dict:
    return _base(
        legend_shown=True,
        legend={"top": 0},
        xAxis={"type": "category", "data": list(labels)},
        yAxis={"type": "value"},
        series=[
            {"name": name, "type": "bar", "stack": "total",
             "data": _items(labels, values, selected),
             "color": CHANNEL_COLORS.get(name, BLUE),
             "itemStyle": {"borderColor": "#ffffff", "borderWidth": 1},
             **({"selectedMode": "single"} if clickable else {})}
            for name, values in series.items()
        ],
    )


def ranked(labels, values, selected=None, color=BLUE, clickable=True) -> dict:
    """Horizontal bars, first label on top."""
    return _base(
        xAxis={"type": "value"},
        yAxis={"type": "category", "data": list(labels), "inverse": True},
        series=[{
            "type": "bar", "color": color, "barMaxWidth": 26,
            "data": _items(labels, values, selected),
            "itemStyle": {"borderRadius": [0, 4, 4, 0]},
            **({"selectedMode": "single"} if clickable else {}),
        }],
    )


def lines(labels, series: dict, colors=(BLUE, ORANGE)) -> dict:
    return _base(
        legend_shown=len(series) > 1,
        legend={"top": 0, "show": len(series) > 1},
        tooltip={"trigger": "axis"},
        xAxis={"type": "category", "data": list(labels)},
        yAxis={"type": "value", "scale": True},
        series=[
            {"name": name, "type": "line", "showSymbol": len(labels) <= 31,
             "color": color, "data": [round(float(v), 2) for v in values]}
            for (name, values), color in zip(series.items(), colors, strict=False)
        ],
    )


def target(labels, actual, goal) -> dict:
    option = lines(labels, {"Target": goal}, colors=(ORANGE,))
    option["legend"] = {"top": 0}
    option["grid"]["top"] = 40
    option["yAxis"] = {"type": "value"}
    option["series"].insert(0, {
        "name": "Actual", "type": "bar", "color": BLUE, "barMaxWidth": 40,
        "data": [round(float(v), 2) for v in actual],
        "itemStyle": {"borderRadius": [4, 4, 0, 0]},
    })
    return option


def short(value: float) -> str:
    for size, suffix in ((1e6, "M"), (1e3, "k")):
        if abs(value) >= size:
            return f"{value / size:.1f}{suffix}"
    return f"{value:.0f}"


def waterfall(previous: float, steps: list, current: float) -> dict:
    """Previous total, one rise or fall per step, current total. The axis starts at zero."""
    def bar(height, color, text):
        return {"value": round(height), "itemStyle": {"color": color},
                "label": {"show": True, "position": "top", "formatter": text}}

    labels = ["Previous", *[name for name, _ in steps], "Current"]
    base, bars, level = [0], [bar(previous, GRAY, short(previous))], previous
    for _, change in steps:
        base.append(round(level if change >= 0 else level + change))
        sign = "+" if change >= 0 else "-"
        bars.append(bar(abs(change), BLUE if change >= 0 else RED, sign + short(abs(change))))
        level += change
    base.append(0)
    bars.append(bar(current, GRAY, short(current)))
    return _base(
        tooltip={"show": False},
        xAxis={"type": "category", "data": labels, "axisLabel": {"interval": 0}},
        yAxis={"type": "value"},
        series=[
            {"type": "bar", "stack": "bridge", "silent": True,
             "itemStyle": {"color": "transparent"}, "data": base},
            {"type": "bar", "stack": "bridge", "data": bars},
        ],
    )
