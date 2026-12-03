"""Central place for constants and settings used across the app."""

from __future__ import annotations

import os

APP_NAME = "Analyst Assistant"
APP_FULL_NAME = "AI-Powered Data Analyst Assistant"
APP_VERSION = "1.0.0"

# Upload limits. Keep MAX_UPLOAD_MB equal to "maxUploadSize" in .streamlit/config.toml.
ALLOWED_EXTENSIONS = (".csv", ".xlsx")
MAX_UPLOAD_MB = 50
MAX_ROWS = 1_000_000
PREVIEW_ROWS = 100

# Which AI provider is requested via the environment ("none" = rule-based only).
# In Phase 2 no AI provider exists yet, so this value is only displayed on the Settings page.
AI_PROVIDER = os.getenv("AI_PROVIDER", "none").strip().lower() or "none"
