# AI-Powered Data Analyst Assistant

[🚀 Live Demo](https://manav-ai-data-analyst.streamlit.app/)

[💻 GitHub Repository](https://github.com/thukralmanav5-star/AI-Powered-Data-Analyst-Assistant)

An interactive, end-to-end data analytics platform built with Python and Streamlit. Upload CSV or Excel datasets, perform data cleaning, exploratory data analysis, statistical analysis, interactive visualizations and safe SQL queries. Generate business insights, ask questions in natural language and export analytical reports—all through one application.

**Development:** Built with assistance from Anthropic Claude, using Python, Streamlit, Pandas and SQLite. The project focuses on modular architecture, transparent analytical logic and practical business intelligence workflows.

> **Honest by design.** The "AI Data Assistant" is a **rule-based engine, not a language model**. It understands a fixed set of question types and runs real pandas calculations. Business insights come from transparent rules. The code is structured so a language-model engine (for example Claude) can be added later without rewriting the app, but **no LLM is connected in this version** and no API key is needed.

<img width="1917" height="906" alt="image" src="https://github.com/user-attachments/assets/ed49fc7b-1c60-4e75-a598-edf4f9205370" />


## Features

| Page | What it does |
|---|---|
| Home Dashboard | Dataset summary, quick actions, one-click sample data |
| Upload Dataset | CSV (auto-detects encoding and delimiter) and multi-sheet Excel, with validation and friendly errors |
| Data Overview | Column profile, missing values, duplicates, rule-based data-quality checks |
| Data Cleaning | Fill or drop missing values, remove duplicates, convert types, trim text, handle outliers. Change log, undo and reset |
| Exploratory Analysis | Summary statistics, distributions, Pearson and Spearman correlations, IQR outliers |
| Visual Analytics | Interactive bar, line, scatter, histogram, box, pie and heatmap charts, with HTML download |
| SQL Query Lab | Read-only SQL on your data via SQLite, with a three-layer safety guard |
| AI Data Assistant | Rule-based Q&A: totals, averages, top-N, trends, correlations, breakdowns, missing values and more |
| Business Insights | Sales, customer tiers, trends and anomaly detection, with editable column mapping |
| Export Reports | CSV, multi-sheet Excel workbook and a standalone HTML report with charts |
| Settings | Engine status, limits, session reset and version info |

## Quick start (Windows, VS Code)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest
streamlit run app.py
```

macOS / Linux: `python3.12 -m venv .venv && source .venv/bin/activate`, then the same `pip`, `pytest` and `streamlit` commands.

Try it immediately with **Try the sample sales data** on the Home page. The sample is synthetic and deliberately messy (missing values, duplicate rows, unusually large orders) so cleaning and anomaly detection have something to find. To also save it as a file: `python -m utils.sample_data`.

## Architecture

```
UI layer         app.py, pages/, components/      what the user sees
Analysis layer   utils/                           pure pandas / NumPy logic (no Streamlit except state.py)
Data layer       database/                        SQLite copy of the dataset + SQL safety guard
Assistant layer  ai/                              provider interface, rule-based engine, registry
```

Rule of thumb: pages call functions and display results. They never contain analysis logic, so the logic can be unit-tested without the UI.

```
app.py                      entry point and sidebar navigation
pages/                      one file per screen
components/                 layout, cards, tables, Plotly chart builders
utils/
  file_loader.py            CSV/Excel reading and validation
  columns.py                column-type helpers, date detection
  profiler.py               profile and data-quality checks
  cleaner.py                cleaning operations (never modify their input)
  stats.py                  statistics, correlations, outliers
  trends.py                 time series, trend, anomaly detection
  business_metrics.py       column-role detection, sales and customer analysis
  insights.py               rule-based insights
  exporter.py, static_charts.py   CSV / Excel / HTML reports
  state.py                  session state, undo history
database/
  sql_guard.py              query validator
  sqlite_manager.py         read-only execution, row and time limits
ai/
  base.py                   AssistantProvider contract
  rule_based.py             the working engine
  registry.py               chooses the engine
tests/                      pytest suite (unit, SQL safety, page click-through, edge cases)
```

## Safety

- **SQL:** only one `SELECT` or `WITH` statement is accepted. Layer 1 is a text validator that ignores comments and quoted text and blocks write/administrative keywords. Layer 2 is SQLite's authorizer, which denies anything except reading. Layer 3 is read-only mode, a 10,000-row result cap and a 10-second time limit. Tests cover each layer, including bypassing the validator.
- **Uploads:** only `.csv` and `.xlsx`, 50 MB and 1,000,000 rows maximum, validated before parsing. Data is processed in memory for the current session and never written to disk.
- **Exports:** text starting with `=`, `@` or a sign followed by non-numeric text is neutralised so it cannot run as a spreadsheet formula.
- **HTML output:** every value placed into HTML (file names, column names, cell values) is escaped. The HTML report is self-contained and contains no scripts.
- **Secrets:** none are required. Keys, if ever added, belong in environment variables or Streamlit secrets. `.env` and `.streamlit/secrets.toml` are git-ignored.

## Limitations

- The assistant only understands the question patterns it was written for and your exact column names. Otherwise it says it cannot answer.
- Business roles (revenue, customer and so on) are guessed from column names. Check the mapping on the Business Insights page.
- Anomaly detection removes a straight-line trend and flags robust outliers. It does not model seasonality, so seasonal peaks can be flagged.
- Excel `.xls` (old format) and PDF export are not supported.
- Large files work (a 400,000-row dataset was tested) but heavy charts sample the data for speed.

## Adding a language-model engine later

1. Create `ai/my_provider.py` with a class that subclasses `AssistantProvider` and implements `answer(question, df)`. Use `schema_summary(df)` from `ai/base.py` to send column names and types without sending any cell values.
2. Register it in `PROVIDERS` in `ai/registry.py`.
3. Set `AI_PROVIDER` and the provider's API key as environment variables (see `.env.example`) or Streamlit secrets.

No page needs to change.

## Deploy to Streamlit Community Cloud

1. Push the repository to GitHub.
2. On share.streamlit.io choose **Create app**, select the repo and set the main file to `app.py`.
3. In **Advanced settings** select Python 3.12.

## Tests

```powershell
pytest
```

The suite covers file loading, profiling, cleaning, statistics, trends, business metrics, insights, SQL safety, the assistant, exports, every chart type, click-through tests of each page and unusual datasets.

## License

MIT. See `LICENSE`.
