"""
config.py
Loads app configuration/secrets.

Priority:
1. Environment variables (used in production on Render, GitHub Actions, etc.)
2. Local data/settings.json (used for quick local testing only - DO NOT COMMIT
   real secrets in settings.json; it's in .gitignore)
"""

import json
import os

SETTINGS_PATH = os.path.join(os.path.dirname(__file__), "data", "settings.json")


def _load_local_settings():
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_local_settings(data: dict):
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    existing = _load_local_settings()
    existing.update(data)
    with open(SETTINGS_PATH, "w") as f:
        json.dump(existing, f, indent=2)
    return existing


_local = _load_local_settings()

SERPAPI_KEY = os.environ.get("SERPAPI_KEY") or _local.get("SERPAPI_KEY", "")
EMAIL = os.environ.get("EMAIL") or _local.get("EMAIL", "")
APP_PASS = os.environ.get("APP_PASS") or _local.get("APP_PASS", "")
WHATSAPP_NUMBER = os.environ.get("WHATSAPP_NUMBER") or _local.get("WHATSAPP_NUMBER", "")
SENDER_NAME = os.environ.get("SENDER_NAME") or _local.get("SENDER_NAME", "Singing Bowl Export")
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")


def is_search_connected():
    return bool(SERPAPI_KEY)


def is_mail_connected():
    return bool(EMAIL and APP_PASS)
