"""Reusable card widgets (metric cards and feature cards)."""

from __future__ import annotations

import html

import streamlit as st


def kpi_card(label: str, value: str, helper: str = "") -> str:
    helper_html = f'<div class="kpi-helper">{html.escape(helper)}</div>' if helper else ""
    return (
        f'<div class="kpi-card"><div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-value">{html.escape(str(value))}</div>{helper_html}</div>'
    )


def render_kpi_row(items: list[tuple[str, str, str]]) -> None:
    """items = [(label, value, helper_text), ...]"""
    columns = st.columns(len(items))
    for column, (label, value, helper) in zip(columns, items):
        column.markdown(kpi_card(label, value, helper), unsafe_allow_html=True)


def feature_card(icon: str, title: str, text: str, status: str = "") -> str:
    pill = ""
    if status == "live":
        pill = '<span class="pill pill-success">Available now</span>'
    elif status:
        pill = f'<span class="pill pill-soon">{html.escape(status)}</span>'
    return (
        f'<div class="feature-card"><div class="feature-icon">{html.escape(icon)}</div>'
        f'<div class="feature-title">{html.escape(title)}</div>'
        f'<div class="feature-text">{html.escape(text)}</div>{pill}</div>'
    )


def render_feature_cards(cards: list[tuple[str, str, str, str]]) -> None:
    """cards = [(icon, title, text, status), ...]. Use status 'live' or a short 'Coming in ...' text."""
    columns = st.columns(len(cards))
    for column, (icon, title, text, status) in zip(columns, cards):
        column.markdown(feature_card(icon, title, text, status), unsafe_allow_html=True)


def insight_card(title: str, text: str, level: str = "info") -> str:
    level = level if level in ("positive", "info", "warning") else "info"
    return (
        f'<div class="insight-card insight-{level}"><div class="insight-title">{html.escape(title)}</div>'
        f'<div class="insight-text">{html.escape(text)}</div></div>'
    )


def render_insights(insights) -> None:
    """insights: list of objects with title, text and level."""
    for item in insights:
        st.markdown(insight_card(item.title, item.text, item.level), unsafe_allow_html=True)
