"""Build downloadable files: CSV, Excel workbook and a standalone HTML report.

Security note: text that starts with = + - or @ can be run as a formula when a
file is opened in Excel ("formula injection"). Text cells like that are
neutralised with a leading apostrophe in every export.
"""

from __future__ import annotations

import html
import io
import re
from datetime import datetime

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from utils.columns import categorical_columns
from utils.insights import Insight
from utils.profiler import column_profile, missing_summary, profile_dataset, quality_issues
from utils.static_charts import correlation_heatmap_png, histograms_png, missing_values_chart
from utils.stats import describe_numeric

_PLAIN_NUMBER = r"^[+\-]?[\d.,]+(?:[eE][+\-]?\d+)?$"
HEADER_FILL = PatternFill("solid", fgColor="3B5BDB")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def neutralize_formulas(df: pd.DataFrame) -> pd.DataFrame:
    """Prefix risky text cells with an apostrophe so spreadsheets treat them as plain text."""
    result = df.copy()
    for column in categorical_columns(result):
        series = result[column]
        mask = series.notna()
        text = series[mask].astype(str)
        starts_sign = text.str.match(r"^[+\-]") & (text.str.len() > 1) & ~text.str.match(_PLAIN_NUMBER)
        risky = text.str.match(r"^[=@]") | starts_sign
        if risky.any():
            fixed = text.where(~risky, "'" + text)
            result[column] = series.where(~mask, fixed.reindex(series.index))
    return result


def dataset_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """UTF-8 with a BOM so Excel opens accented characters correctly."""
    return neutralize_formulas(df).to_csv(index=False).encode("utf-8-sig")


def _summary_table(df: pd.DataFrame, dataset_name: str) -> pd.DataFrame:
    profile = profile_dataset(df)
    return pd.DataFrame(
        [
            ("Dataset", dataset_name),
            ("Generated", datetime.now().strftime("%Y-%m-%d %H:%M")),
            ("Rows", f"{profile['rows']:,}"),
            ("Columns", profile["columns"]),
            ("Missing cells", f"{profile['missing_cells']:,} ({profile['missing_pct']:.2f}%)"),
            ("Duplicate rows", f"{profile['duplicate_rows']:,}"),
            ("Memory use (MB)", round(profile["memory_mb"], 2)),
        ],
        columns=["Item", "Value"],
    )


def _style_sheet(worksheet) -> None:
    for cell in worksheet[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(vertical="center")
    worksheet.freeze_panes = "A2"
    for index, column_cells in enumerate(worksheet.iter_cols(min_row=1, max_row=min(worksheet.max_row, 200)), start=1):
        longest = max((len(str(c.value)) for c in column_cells if c.value is not None), default=8)
        worksheet.column_dimensions[get_column_letter(index)].width = min(max(longest + 2, 10), 60)


def build_excel_report(df: pd.DataFrame, dataset_name: str, cleaning_log: list[dict] | None = None, insights: list[Insight] | None = None, include_data: bool = True) -> bytes:
    """Multi-sheet Excel workbook: summary, column profile, statistics, missing values, log, insights, data."""
    sheets: dict[str, pd.DataFrame] = {"Summary": _summary_table(df, dataset_name), "Column profile": column_profile(df)}
    numeric = describe_numeric(df)
    if not numeric.empty:
        sheets["Numeric statistics"] = numeric
    missing = missing_summary(df)
    if not missing.empty:
        sheets["Missing values"] = missing
    if cleaning_log:
        sheets["Cleaning log"] = pd.DataFrame(cleaning_log)
    if insights:
        sheets["Insights"] = pd.DataFrame([{"Level": i.level, "Insight": i.title, "Details": i.text} for i in insights])
    if include_data:
        sheets["Data"] = neutralize_formulas(df)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name[:31], index=False)
            _style_sheet(writer.sheets[name[:31]])
    return buffer.getvalue()


_HTML_STYLE = """
body{font-family:'Segoe UI',Inter,Arial,sans-serif;margin:0;background:#f6f7fb;color:#1c2333;line-height:1.5}
.wrap{max-width:1000px;margin:0 auto;padding:32px 24px}
header{background:linear-gradient(120deg,#0B1437,#1F2F86 55%,#0F766E);color:#fff;border-radius:16px;padding:28px 32px;margin-bottom:24px}
header h1{margin:0 0 4px;font-size:28px} header p{margin:0;opacity:.85}
h2{margin:32px 0 12px;font-size:20px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.kpi{background:#fff;border:1px solid #e3e6ef;border-radius:12px;padding:14px 16px}
.kpi b{display:block;font-size:24px} .kpi span{color:#667085;font-size:13px}
.card{background:#fff;border:1px solid #e3e6ef;border-radius:12px;padding:14px 18px;margin:8px 0}
.warning{border-left:4px solid #E67700} .info{border-left:4px solid #3B5BDB} .positive,.success{border-left:4px solid #0CA678}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}
th{background:#3B5BDB;color:#fff;text-align:left;padding:8px 10px} td{padding:7px 10px;border-bottom:1px solid #eceef5}
.scroll{overflow-x:auto;border-radius:12px;border:1px solid #e3e6ef} img{max-width:100%;border-radius:8px;background:#fff;border:1px solid #e3e6ef}
footer{margin-top:40px;color:#667085;font-size:12px}
@media print{body{background:#fff}.wrap{padding:0}}
"""


def _table_html(frame: pd.DataFrame, max_rows: int = 30) -> str:
    return '<div class="scroll">' + frame.head(max_rows).to_html(index=False, escape=True, border=0, na_rep="", float_format=lambda v: f"{v:,.4g}") + "</div>"


def _card(level: str, title: str, text: str) -> str:
    return f'<div class="card {html.escape(level)}"><b>{html.escape(title)}</b><br>{html.escape(text)}</div>'


def build_html_report(df: pd.DataFrame, dataset_name: str, cleaning_log: list[dict] | None = None, insights: list[Insight] | None = None, include_charts: bool = True) -> str:
    """A single self-contained HTML file (charts embedded as images) that opens in any browser."""
    profile = profile_dataset(df)
    kpis = [
        ("Rows", f"{profile['rows']:,}"), ("Columns", f"{profile['columns']}"),
        ("Missing cells", f"{profile['missing_pct']:.1f}%"), ("Duplicate rows", f"{profile['duplicate_rows']:,}"),
    ]
    parts = [
        f"<header><h1>Data report: {html.escape(dataset_name)}</h1><p>Generated {datetime.now():%Y-%m-%d %H:%M} by the AI-Powered Data Analyst Assistant</p></header>",
        '<div class="kpis">' + "".join(f'<div class="kpi"><b>{html.escape(v)}</b><span>{html.escape(k)}</span></div>' for k, v in kpis) + "</div>",
        "<h2>Data quality checks</h2>" + "".join(_card(level, "Check", text) for level, text in quality_issues(df)),
    ]
    if insights:
        parts.append("<h2>Business insights</h2>" + "".join(_card(i.level, i.title, i.text) for i in insights))
    parts.append("<h2>Columns</h2>" + _table_html(column_profile(df), 100))
    numeric = describe_numeric(df)
    if not numeric.empty:
        parts.append("<h2>Numeric statistics</h2>" + _table_html(numeric, 50))

    if include_charts:
        images = [("Missing values", missing_values_chart(df)), ("Distributions", histograms_png(df)), ("Correlations", correlation_heatmap_png(df))]
        for title, uri in images:
            if uri:
                parts.append(f'<h2>{title}</h2><img alt="{title} chart" src="{uri}">')

    if cleaning_log:
        parts.append("<h2>Cleaning log</h2>" + _table_html(pd.DataFrame(cleaning_log), 100))
    parts.append("<h2>Data preview</h2>" + _table_html(df, 20))
    parts.append("<footer>Insights are produced by transparent rules applied to your data. No AI model was used to create this report.</footer>")

    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Data report</title><style>{_HTML_STYLE}</style></head><body><div class="wrap">{"".join(parts)}</div></body></html>'
