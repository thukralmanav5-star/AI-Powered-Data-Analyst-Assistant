"""The contract every assistant engine follows.

The app talks only to AssistantProvider. Today the only engine is the rule-based
one. A language-model engine (for example Claude) can be added later by writing a
new class with the same `answer` method and registering it in ai/registry.py,
without changing any page.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class AssistantResponse:
    answer: str
    table: pd.DataFrame | None = None
    chart: dict | None = None  # {"kind": "bar" | "line", "x": column, "y": column}
    understood: bool = True
    engine: str = ""
    steps: list[str] = field(default_factory=list)  # plain-language record of what was computed


class AssistantProvider(ABC):
    name: str = "base"
    label: str = "Assistant"
    is_llm: bool = False  # True only for engines backed by a language model

    @abstractmethod
    def answer(self, question: str, df: pd.DataFrame) -> AssistantResponse:
        """Answer a question about the dataset."""

    def example_questions(self, df: pd.DataFrame) -> list[str]:
        return []


def schema_summary(df: pd.DataFrame, max_columns: int = 60) -> str:
    """Column names and types only (no cell values). The safe context to send to an external model."""
    lines = [f"- {column} ({dtype})" for column, dtype in list(df.dtypes.astype(str).items())[:max_columns]]
    extra = len(df.columns) - max_columns
    if extra > 0:
        lines.append(f"- ... and {extra} more columns")
    return f"Dataset with {len(df):,} rows and {len(df.columns)} columns:\n" + "\n".join(lines)
