"""Centralised configuration loaded from .env"""

import os
from dotenv import load_dotenv

load_dotenv()


def _int(key: str, default: int = 0) -> int:
    return int(os.getenv(key, str(default)))


# ── Gmail ────────────────────────────────────────────────────
GMAIL_EMAIL = os.getenv("GMAIL_EMAIL", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
GMAIL_IMAP_SERVER = os.getenv("GMAIL_IMAP_SERVER", "imap.gmail.com")
GMAIL_IMAP_PORT = _int("GMAIL_IMAP_PORT", 993)

# ── ProtonMail (via Bridge) ─────────────────────────────────
PROTON_EMAIL = os.getenv("PROTON_EMAIL", "")
PROTON_BRIDGE_PASSWORD = os.getenv("PROTON_BRIDGE_PASSWORD", "")
PROTON_IMAP_SERVER = os.getenv("PROTON_IMAP_SERVER", "127.0.0.1")
PROTON_IMAP_PORT = _int("PROTON_IMAP_PORT", 1143)

# ── School .edu ──────────────────────────────────────────────
SCHOOL_EMAIL = os.getenv("SCHOOL_EMAIL", "")
SCHOOL_PASSWORD = os.getenv("SCHOOL_PASSWORD", "")
SCHOOL_IMAP_SERVER = os.getenv("SCHOOL_IMAP_SERVER", "")
SCHOOL_IMAP_PORT = _int("SCHOOL_IMAP_PORT", 993)

# ── Dashboard ────────────────────────────────────────────────
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")
SCAN_LIMIT = _int("SCAN_LIMIT", 50)
REFRESH_INTERVAL_MINUTES = _int("REFRESH_INTERVAL_MINUTES", 15)


def get_accounts() -> list[dict]:
    """Return list of configured (non-empty) email accounts."""
    accounts = []
    if GMAIL_EMAIL and GMAIL_APP_PASSWORD:
        accounts.append({
            "name": "Gmail",
            "email": GMAIL_EMAIL,
            "password": GMAIL_APP_PASSWORD,
            "server": GMAIL_IMAP_SERVER,
            "port": GMAIL_IMAP_PORT,
            "ssl": True,
        })
    if PROTON_EMAIL and PROTON_BRIDGE_PASSWORD:
        accounts.append({
            "name": "ProtonMail",
            "email": PROTON_EMAIL,
            "password": PROTON_BRIDGE_PASSWORD,
            "server": PROTON_IMAP_SERVER,
            "port": PROTON_IMAP_PORT,
            "ssl": PROTON_IMAP_PORT == 993,
        })
    if SCHOOL_EMAIL and SCHOOL_PASSWORD:
        accounts.append({
            "name": "School",
            "email": SCHOOL_EMAIL,
            "password": SCHOOL_PASSWORD,
            "server": SCHOOL_IMAP_SERVER,
            "port": SCHOOL_IMAP_PORT,
            "ssl": True,
        })
    return accounts
