"""Rule-based assistant engine.

This is NOT a language model. It recognises a fixed set of question types with
pattern matching, finds the column names you mention, and runs real pandas
calculations on your data. When a question is not supported it says so.
"""

from __future__ import annotations

import re

import pandas as pd

from ai.base import AssistantProvider, AssistantResponse
from utils.columns import all_date_columns, categorical_columns, is_numeric, numeric_columns
from utils.insights import fmt
from utils.profiler import column_profile, missing_summary, profile_dataset
from utils.stats import correlation_matrix, describe_numeric, top_correlations, value_counts_table
from utils.trends import aggregate_time_series, linear_trend

AGG_PATTERNS = [
    (r"\bmedian\b", "median"),
    (r"\b(average|avg|mean)\b", "mean"),
    (r"\b(total|sum)\b", "sum"),
    (r"\b(maximum|max|highest|largest|biggest)\b", "max"),
    (r"\b(minimum|min|lowest|smallest)\b", "min"),
    (r"\b(count|number of|how many)\b", "count"),
]
AGG_LABEL = {"sum": "total", "mean": "average", "median": "median", "max": "maximum", "min": "minimum", "count": "count"}
FREQ_PATTERNS = [
    (r"\b(daily|by day|per day|each day)\b", "Day"),
    (r"\b(weekly|by week|per week|each week)\b", "Week"),
    (r"\b(quarterly|by quarter|per quarter|each quarter)\b", "Quarter"),
    (r"\b(yearly|annually|by year|per year|each year)\b", "Year"),
]


class _NeedMoreInfo(Exception):
    """The question was understood but is missing something. The message tells the user what."""


def _find_agg(q: str) -> str | None:
    for pattern, agg in AGG_PATTERNS:
        if re.search(pattern, q):
            return agg
    return None


def _mentions(q: str, df: pd.DataFrame) -> list[str]:
    """Columns named in the question, in the order they appear."""
    found: list[tuple[str, int, int]] = []
    for column in sorted(df.columns, key=lambda c: -len(str(c))):
        name = str(column).lower().strip()
        if not name:
            continue
        for variant in {name, name.replace("_", " ")}:
            match = re.search(rf"(?<![a-z0-9_]){re.escape(variant)}(?:s|es)?(?![a-z0-9_])", q)
            if match and not any(match.start() < end and match.end() > start for _, start, end in found):
                found.append((column, match.start(), match.end()))
                break
    found.sort(key=lambda item: item[1])
    return [column for column, _, _ in found]


def _strength(r: float) -> str:
    size = abs(r)
    word = "very weak or no" if size < 0.2 else "weak" if size < 0.4 else "moderate" if size < 0.7 else "strong"
    direction = "" if size < 0.2 else " positive" if r > 0 else " negative"
    return f"{word}{direction}"


class RuleBasedProvider(AssistantProvider):
    name = "rule_based"
    label = "Rule-based engine (not a language model)"
    is_llm = False

    # ---------- public API ----------
    def answer(self, question: str, df: pd.DataFrame) -> AssistantResponse:
        q = (question or "").lower().strip()
        if not q:
            return self._unsupported(df, "Type a question first.")
        handlers = [
            self._duplicates, self._missing, self._row_count, self._columns, self._correlation,
            self._top_n, self._trend, self._unique, self._describe, self._aggregate, self._breakdown,
        ]
        try:
            for handler in handlers:
                response = handler(q, df)
                if response is not None:
                    response.engine = self.label
                    return response
        except _NeedMoreInfo as exc:
            return AssistantResponse(answer=str(exc), understood=False, engine=self.label)
        return self._unsupported(df)

    def example_questions(self, df: pd.DataFrame) -> list[str]:
        """Suggestions built from your real columns: a readable group column and a money-like number column."""
        numeric = numeric_columns(df)
        groups = [c for c in categorical_columns(df) if 2 <= df[c].nunique() <= 30]
        groups.sort(key=lambda c: df[c].nunique())
        metric = next((c for k in ("revenue", "sales", "amount", "total", "profit", "price", "cost") for c in numeric if k in str(c).lower()), None)
        metric = metric or (numeric[0] if numeric else None)
        dates = all_date_columns(df)

        questions = ["How many rows are there?", "What columns does the dataset have?", "How many missing values are there?", "Are there duplicate rows?"]
        if metric:
            questions.append(f"What is the average {metric}?")
        if metric and groups:
            questions += [f"Top 5 {groups[0]} by {metric}", f"Total {metric} by {groups[-1]}"]
        if groups:
            questions.append(f"How many unique {groups[0]} are there?")
        if metric and dates:
            questions.append(f"Show the monthly trend of {metric}")
        if len(numeric) >= 2:
            other = next((c for c in numeric if c != metric), numeric[1])
            questions.append(f"Correlation between {metric} and {other}")
        return questions

    # ---------- helpers ----------
    def _unsupported(self, df: pd.DataFrame, lead: str = "I can't answer that question yet.") -> AssistantResponse:
        examples = "\n".join(f"- {q}" for q in self.example_questions(df)[:6])
        text = (
            f"{lead} I am a rule-based assistant, not a language model, so I only understand a fixed set of question types "
            f"and the exact column names in your data. Try questions like:\n{examples}"
        )
        return AssistantResponse(answer=text, understood=False, engine=self.label)

    @staticmethod
    def _split(columns: list[str], df: pd.DataFrame) -> tuple[list[str], list[str]]:
        return [c for c in columns if is_numeric(df[c])], [c for c in columns if not is_numeric(df[c])]

    # ---------- question types ----------
    def _duplicates(self, q, df):
        if not re.search(r"\bduplicat", q):
            return None
        count = int(df.duplicated().sum())
        if count == 0:
            return AssistantResponse("There are no duplicate rows.", steps=["Compared every row with all other rows"])
        table = df[df.duplicated(keep=False)].head(10)
        return AssistantResponse(f"There are {count:,} duplicate rows ({count / max(len(df), 1) * 100:.1f}% of the data). The table shows the first matches.", table=table, steps=["Compared every row with all other rows"])

    def _missing(self, q, df):
        if not re.search(r"\b(missing|null|nulls|blank|empty|nan)\b", q):
            return None
        columns = _mentions(q, df)
        if columns:
            table = pd.DataFrame({"column": columns, "missing": [int(df[c].isna().sum()) for c in columns]})
            total = int(table["missing"].sum())
            return AssistantResponse(f"There are {total:,} missing values in the column(s) you asked about.", table=table, steps=["Counted empty cells per column"])
        summary = missing_summary(df)
        if summary.empty:
            return AssistantResponse("There are no missing values in this dataset.", steps=["Counted empty cells in every column"])
        total = int(summary["Missing"].sum())
        return AssistantResponse(f"There are {total:,} missing values in {len(summary)} column(s).", table=summary, steps=["Counted empty cells in every column"])

    def _row_count(self, q, df):
        pattern = r"\bhow many (rows|records|entries|observations|lines)\b|\bnumber of (rows|records|entries)\b|\b(row|record) count\b|\bsize of (the )?(data ?set|data)\b"
        if not re.search(pattern, q):
            return None
        return AssistantResponse(f"The dataset has {len(df):,} rows and {df.shape[1]} columns.", steps=["Counted rows and columns"])

    def _columns(self, q, df):
        if not re.search(r"\bcolumn names?\b|\b(what|which|list|show|name)\b.*\bcolumns\b|\bhow many columns\b|\bwhat fields\b", q):
            return None
        table = column_profile(df)[["Column", "Type", "Missing"]]
        return AssistantResponse(f"The dataset has {df.shape[1]} columns.", table=table, steps=["Listed every column with its type"])

    def _correlation(self, q, df):
        if not re.search(r"\bcorrelat|\brelationship between\b", q):
            return None
        numeric, _ = self._split(_mentions(q, df), df)
        if len(numeric) >= 2:
            a, b = numeric[0], numeric[1]
            r = df[a].corr(df[b])
            if pd.isna(r):
                raise _NeedMoreInfo(f"I couldn't compute a correlation between '{a}' and '{b}'. One of them may be constant or empty.")
            table = pd.DataFrame({"column A": [a], "column B": [b], "correlation": [round(float(r), 3)]})
            return AssistantResponse(f"The correlation between '{a}' and '{b}' is {r:.2f}, a {_strength(r)} relationship. Correlation does not prove one causes the other.", table=table, steps=["Calculated the Pearson correlation on rows where both values exist"])
        corr = correlation_matrix(df)
        if corr is None:
            raise _NeedMoreInfo("Correlation needs at least two number columns.")
        return AssistantResponse("You didn't name two number columns, so here are the strongest relationships in the data.", table=top_correlations(corr, 8), steps=["Calculated Pearson correlations between all number columns"])

    def _top_n(self, q, df):
        ranking = re.search(r"\b(top|bottom|best|worst)\s*(\d+)?\b", q)
        which = re.search(r"\bwhich\b.*\b(has|have|had|with|gives|generates?|generated)\b.*\b(highest|lowest|most|least|largest|smallest|biggest)\b", q)
        if not (ranking or which):
            return None
        numeric, groups = self._split(_mentions(q, df), df)
        if not groups:
            cats = categorical_columns(df)
            hint = f" For example: 'top 5 {cats[0]} by {numeric_columns(df)[0]}'." if cats and numeric_columns(df) else ""
            raise _NeedMoreInfo("Tell me which column to rank." + hint)
        group = groups[0]
        ascending = bool((ranking and ranking.group(1) in ("bottom", "worst")) or (which and which.group(2) in ("lowest", "least", "smallest")))
        n = int(ranking.group(2)) if ranking and ranking.group(2) else (1 if which and not ranking else 5)
        n = max(1, min(n, 100))

        if numeric:
            metric = numeric[0]
            agg = "mean" if re.search(r"\b(average|avg|mean)\b", q) else "sum"
            series = pd.to_numeric(df[metric], errors="coerce").groupby(df[group]).agg(agg)
            label = f"{AGG_LABEL[agg]} of {metric}"
            steps = [f"Grouped rows by {group}", f"Calculated the {AGG_LABEL[agg]} of {metric} for each group"]
        else:
            series = df.groupby(group).size()
            label = "rows"
            steps = [f"Grouped rows by {group}", "Counted the rows in each group"]
        series = series.sort_values(ascending=ascending).head(n)
        if series.empty:
            raise _NeedMoreInfo("There is no data to rank.")
        table = series.reset_index()
        table.columns = [group, label]
        steps += [f"Sorted {'lowest' if ascending else 'highest'} first and kept {len(table)}"]
        side = "lowest" if ascending else "highest"
        if len(table) == 1:
            text = f"'{table.iloc[0][group]}' has the {side} {label}: {fmt(table.iloc[0][label])}."
        else:
            text = f"{'Bottom' if ascending else 'Top'} {len(table)} {group} by {label}. '{table.iloc[0][group]}' is first with {fmt(table.iloc[0][label])}."
        return AssistantResponse(text, table=table, chart={"kind": "bar", "x": group, "y": label}, steps=steps)

    def _trend(self, q, df):
        pattern = r"\b(trend|over time|monthly|weekly|daily|quarterly|yearly|annually|time series)\b|\b(by|per|each) (day|week|month|quarter|year)\b"
        if not re.search(pattern, q):
            return None
        dates = all_date_columns(df)
        if not dates:
            raise _NeedMoreInfo("I couldn't find a date column in this dataset, so I can't show a trend over time.")
        mentioned = _mentions(q, df)
        date_col = next((c for c in mentioned if c in dates), dates[0])
        numeric, _ = self._split(mentioned, df)
        metric = numeric[0] if numeric else None
        freq = next((label for pat, label in FREQ_PATTERNS if re.search(pat, q)), "Month")
        agg_label = "Average" if re.search(r"\b(average|avg|mean)\b", q) else "Sum"
        try:
            ts = aggregate_time_series(df, date_col, metric, freq, agg_label)
        except ValueError as exc:
            raise _NeedMoreInfo(str(exc)) from exc
        label = f"{agg_label.lower()} of {metric}" if metric else "rows"
        table = ts.rename(columns={"period": date_col, "value": label})
        trend = linear_trend(ts)
        text = f"Here is the {label} by {freq.lower()} using '{date_col}'."
        if trend:
            text += f" Overall the trend is {trend['direction']} ({trend['relative_change'] * 100:+.0f}% across the period)."
        steps = [f"Read '{date_col}' as dates", f"Grouped rows by {freq.lower()}", f"Calculated the {label} for each period"]
        return AssistantResponse(text, table=table, chart={"kind": "line", "x": date_col, "y": label}, steps=steps)

    def _unique(self, q, df):
        if not re.search(r"\b(unique|distinct|different)\b", q):
            return None
        columns = _mentions(q, df)
        if not columns:
            cats = categorical_columns(df)
            hint = f" For example: 'how many unique {cats[0]}'." if cats else ""
            raise _NeedMoreInfo("Which column should I look at?" + hint)
        column = columns[0]
        count = int(df[column].nunique(dropna=True))
        table = value_counts_table(df[column], 25) if count <= 25 else None
        return AssistantResponse(f"'{column}' has {count:,} unique values.", table=table, steps=[f"Counted distinct values in {column}"])

    def _describe(self, q, df):
        if not re.search(r"\b(describe|summary|summarize|summarise|statistics|stats|overview)\b", q):
            return None
        numeric, _ = self._split(_mentions(q, df), df)
        if numeric:
            return AssistantResponse(f"Summary statistics for {', '.join(numeric)}.", table=describe_numeric(df[numeric]), steps=["Calculated count, mean, spread, quartiles, min, max and skew"])
        profile = profile_dataset(df)
        text = (
            f"The dataset has {profile['rows']:,} rows and {profile['columns']} columns "
            f"({profile['numeric_columns']} number, {profile['text_columns']} text, {profile['date_columns']} date). "
            f"{profile['missing_pct']:.1f}% of cells are missing and {profile['duplicate_rows']:,} rows are duplicates."
        )
        stats = describe_numeric(df)
        return AssistantResponse(text, table=stats.head(10) if not stats.empty else None, steps=["Profiled the whole dataset"])

    def _aggregate(self, q, df):
        agg = _find_agg(q)
        if agg is None:
            return None
        numeric, groups = self._split(_mentions(q, df), df)
        if not numeric:
            if agg == "count" and groups:
                return self._breakdown_for(df, groups[0])
            if agg == "count":
                return None
            options = ", ".join(numeric_columns(df)[:6]) or "none found"
            raise _NeedMoreInfo(f"Which number column should I calculate the {AGG_LABEL[agg]} of? Number columns: {options}.")
        metric = numeric[0]
        values = pd.to_numeric(df[metric], errors="coerce")
        if not groups:
            value = getattr(values, agg)()
            return AssistantResponse(f"The {AGG_LABEL[agg]} of '{metric}' is {fmt(float(value))}.", steps=[f"Calculated the {AGG_LABEL[agg]} of {metric} over {int(values.notna().sum()):,} values"])
        group = groups[0]
        series = values.groupby(df[group]).agg(agg).sort_values(ascending=False)
        label = f"{AGG_LABEL[agg]} of {metric}"
        table = series.reset_index()
        table.columns = [group, label]
        text = f"{label.capitalize()} by {group}. '{table.iloc[0][group]}' is highest with {fmt(float(table.iloc[0][label]))}."
        return AssistantResponse(text, table=table.head(50), chart={"kind": "bar", "x": group, "y": label}, steps=[f"Grouped rows by {group}", f"Calculated the {AGG_LABEL[agg]} of {metric} for each group", "Sorted highest first"])

    def _breakdown(self, q, df):
        pattern = r"\b(breakdown|break down|distribution|split|frequency|frequencies|value counts|count by)\b|\b(how many|number of) .* (by|per)\b"
        if not re.search(pattern, q):
            return None
        _, groups = self._split(_mentions(q, df), df)
        if not groups:
            raise _NeedMoreInfo("Which text column should I break down? Use the exact column name.")
        return self._breakdown_for(df, groups[0])

    def _breakdown_for(self, df, column):
        table = value_counts_table(df[column], 20)
        text = f"Breakdown of '{column}': {int(df[column].nunique()):,} distinct values. The most common is '{table.iloc[0]['value']}' ({table.iloc[0]['percent']}%)." if not table.empty else f"'{column}' has no values."
        chart = {"kind": "bar", "x": "value", "y": "count"} if not table.empty else None
        return AssistantResponse(text, table=table, chart=chart, steps=[f"Counted how often each value of {column} appears"])
