"""Chooses which assistant engine to use."""

from __future__ import annotations

from ai.base import AssistantProvider
from ai.rule_based import RuleBasedProvider

# To add an engine later: write a class that follows AssistantProvider and list it here.
PROVIDERS: dict[str, type[AssistantProvider]] = {
    "rule_based": RuleBasedProvider,
}


def get_provider(requested: str = "none") -> tuple[AssistantProvider, str | None]:
    """Return (engine, notice). The notice explains when the requested engine is not available."""
    requested = (requested or "none").lower()
    if requested in ("none", "rule_based"):
        return RuleBasedProvider(), None
    if requested in PROVIDERS:
        return PROVIDERS[requested](), None
    return RuleBasedProvider(), (
        f"AI_PROVIDER is set to '{requested}', but that engine is not installed in this version. "
        "The rule-based engine is being used instead."
    )
