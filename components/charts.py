"""Interactive Plotly chart builders. Pure functions: DataFrame in, figure out (no Streamlit)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from utils.columns import is_numeric
from utils.trends import AGGREGATIONS, aggregate_time_series

MAX_POINTS = 50_000
MAX_COLOR_GROUPS = 12


class ChartError(ValueError):
    """The chosen columns can't be drawn this way. The message tells the user what to change."""


def _style(fig: go.Figure, title: str = "") -> go.Figure:
    fig.update_layout(title=title, margin=dict(l=10, r=10, t=60 if title else 20, b=10), legend=dict(orientation="h", y=-0.2))
    return fig


def _sample(df: pd.DataFrame) -> pd.DataFrame:
    return df if len(df) <= MAX_POINTS else df.sample(MAX_POINTS, random_state=0)


def _check_color(df: pd.DataFrame, color: str | None) -> str | None:
    if color and not is_numeric(df[color]) and df[color].nunique() > MAX_COLOR_GROUPS * 2:
        return None  # too many colours would make the chart unreadable
    return color


def aggregate_frame(df: pd.DataFrame, group_cols: list[str], value_col: str | None, agg_label: str) -> tuple[pd.DataFrame, str]:
    """Group and aggregate. Returns the table (with a 'value' column) and a label for the value axis."""
    if value_col is None or agg_label == "Count":
        table = df.groupby(group_cols, dropna=True).size().reset_index(name="value")
        return table, "Number of rows" if value_col is None else f"Count of {value_col}"
    if not is_numeric(df[value_col]):
        raise ChartError(f"'{value_col}' is not a number column, so it can't be {agg_label.lower()}d. Choose a number column or use Count.")
    table = df.groupby(group_cols, dropna=True)[value_col].agg(AGGREGATIONS[agg_label]).reset_index(name="value")
    return table, f"{agg_label} of {value_col}"


def bar_chart(df, x, y=None, agg_label="Sum", color=None, top_n=15, horizontal=False):
    color = _check_color(df, color) if color != x else None
    table, label = aggregate_frame(df, [x] + ([color] if color else []), y, agg_label)
    if table.empty:
        raise ChartError("There is no data to chart for these columns.")
    leaders = table.groupby(x)["value"].sum().nlargest(top_n).index
    table = table[table[x].isin(leaders)]
    order = list(table.groupby(x)["value"].sum().sort_values(ascending=False).index)
    kwargs = dict(color=color, category_orders={x: order}, labels={"value": label})
    fig = px.bar(table, x="value", y=x, orientation="h", **kwargs) if horizontal else px.bar(table, x=x, y="value", **kwargs)
    return _style(fig, f"{label} by {x}")


def line_chart(df, date_col, y=None, freq_label="Month", agg_label="Sum", color=None):
    color = _check_color(df, color)
    label = "Number of rows" if y is None else f"{agg_label} of {y}"
    try:
        if color:
            leaders = df[color].value_counts().head(MAX_COLOR_GROUPS).index
            frames = []
            for name in leaders:
                ts = aggregate_time_series(df[df[color] == name], date_col, y, freq_label, agg_label)
                ts[color] = name
                frames.append(ts)
            ts = pd.concat(frames)
        else:
            ts = aggregate_time_series(df, date_col, y, freq_label, agg_label)
    except ValueError as exc:
        raise ChartError(str(exc)) from exc
    fig = px.line(ts, x="period", y="value", color=color, markers=True, labels={"period": date_col, "value": label})
    return _style(fig, f"{label} by {freq_label.lower()}")


def scatter_chart(df, x, y, color=None):
    for column in (x, y):
        if not is_numeric(df[column]):
            raise ChartError(f"'{column}' is not a number column. A scatter chart needs two number columns.")
    color = _check_color(df, color)
    fig = px.scatter(_sample(df), x=x, y=y, color=color, opacity=0.7)
    return _style(fig, f"{y} vs {x}")


def histogram_chart(df, x, bins=30, color=None):
    if not is_numeric(df[x]):
        raise ChartError(f"'{x}' is not a number column. Pick a number column, or use a bar chart for categories.")
    color = _check_color(df, color)
    fig = px.histogram(_sample(df), x=x, nbins=bins, color=color, marginal="box")
    return _style(fig, f"Distribution of {x}")


def box_chart(df, y, x=None):
    if not is_numeric(df[y]):
        raise ChartError(f"'{y}' is not a number column.")
    data = _sample(df)
    if x:
        leaders = data[x].value_counts().head(15).index
        data = data[data[x].isin(leaders)]
    return _style(px.box(data, x=x, y=y, points="outliers"), f"{y}" + (f" by {x}" if x else ""))


def pie_chart(df, names, value=None, agg_label="Sum", top_n=8):
    table, label = aggregate_frame(df, [names], value, agg_label)
    table = table.nlargest(top_n, "value")
    if (table["value"] < 0).any():
        raise ChartError("A pie chart can't show negative values. Try a bar chart.")
    fig = px.pie(table, names=names, values="value", hole=0.45)
    return _style(fig, f"{label} by {names}")


def correlation_heatmap(corr: pd.DataFrame) -> go.Figure:
    fig = px.imshow(corr, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale="RdBu_r", aspect="auto")
    return _style(fig, "Correlation between number columns")


def bar_from_table(table: pd.DataFrame, x: str, y: str) -> go.Figure:
    return _style(px.bar(table, x=x, y=y), f"{y} by {x}")


def line_from_table(table: pd.DataFrame, x: str, y: str) -> go.Figure:
    return _style(px.line(table, x=x, y=y, markers=True), f"{y} over time")


def trend_figure(ts: pd.DataFrame, title: str, value_label: str = "value") -> go.Figure:
    """Time series with the fitted trend line and anomalies highlighted. ts needs period, value, expected, is_anomaly."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ts["period"], y=ts["value"], mode="lines+markers", name=value_label))
    if ts["expected"].notna().any():
        fig.add_trace(go.Scatter(x=ts["period"], y=ts["expected"], mode="lines", name="Trend", line=dict(dash="dash")))
    flagged = ts[ts["is_anomaly"]]
    if not flagged.empty:
        fig.add_trace(go.Scatter(x=flagged["period"], y=flagged["value"], mode="markers", name="Unusual", marker=dict(size=13, color="#E03131", symbol="diamond")))
    return _style(fig, title)
