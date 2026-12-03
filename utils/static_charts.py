"""Static (image) charts for reports, drawn with Matplotlib and Seaborn.

Figures are created with matplotlib's Figure class directly (not pyplot), which
is safe to use inside a web app that runs several sessions at once.
"""

from __future__ import annotations

import base64
import io

import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from utils.columns import numeric_columns

ACCENT = "#3B5BDB"


def _to_data_uri(fig: Figure) -> str:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=110, bbox_inches="tight")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def missing_values_chart(df: pd.DataFrame, top: int = 15) -> str | None:
    pct = (df.isna().mean() * 100).sort_values(ascending=False)
    pct = pct[pct > 0].head(top)
    if pct.empty:
        return None
    with sns.axes_style("whitegrid"):
        fig = Figure(figsize=(7, max(2.2, 0.4 * len(pct) + 1)))
        ax = fig.subplots()
        sns.barplot(x=pct.values, y=[str(i) for i in pct.index], color=ACCENT, ax=ax)
        ax.set_xlabel("Missing values (%)")
        ax.set_ylabel("")
    return _to_data_uri(fig)


def correlation_heatmap_png(df: pd.DataFrame, max_columns: int = 15) -> str | None:
    columns = [c for c in numeric_columns(df) if df[c].nunique() > 1][:max_columns]
    if len(columns) < 2:
        return None
    corr = df[columns].corr()
    size = max(4.5, 0.6 * len(columns) + 2)
    fig = Figure(figsize=(size, size * 0.85))
    ax = fig.subplots()
    sns.heatmap(corr, annot=len(columns) <= 10, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, square=False, ax=ax, cbar_kws={"shrink": 0.8})
    return _to_data_uri(fig)


def histograms_png(df: pd.DataFrame, max_columns: int = 4) -> str | None:
    columns = numeric_columns(df)[:max_columns]
    if not columns:
        return None
    sample = df if len(df) <= 50_000 else df.sample(50_000, random_state=0)
    with sns.axes_style("whitegrid"):
        fig = Figure(figsize=(9, 2.8 * ((len(columns) + 1) // 2)))
        axes = fig.subplots((len(columns) + 1) // 2, 2, squeeze=False).ravel()
        for ax, column in zip(axes, columns):
            sns.histplot(sample[column].dropna(), bins=30, color=ACCENT, ax=ax)
            ax.set_title(str(column), fontsize=10)
            ax.set_xlabel("")
        for ax in axes[len(columns):]:
            ax.axis("off")
        fig.tight_layout()
    return _to_data_uri(fig)
