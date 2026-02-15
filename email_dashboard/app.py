"""
Flask application — serves the email intelligence dashboard.
"""

import json
import threading
from datetime import datetime, timezone

from flask import Flask, render_template, jsonify

from email_dashboard.config import (
    FLASK_SECRET_KEY,
    SCAN_LIMIT,
    REFRESH_INTERVAL_MINUTES,
    get_accounts,
)
from email_dashboard.connectors.imap_connector import fetch_all_accounts
from email_dashboard.parser import enrich_email
from email_dashboard.priority import prioritize_emails

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)
app.secret_key = FLASK_SECRET_KEY

# ── In-memory cache ─────────────────────────────────────────
_cache: dict = {
    "emails": [],
    "events": [],
    "last_refresh": None,
    "accounts_status": {},
    "lock": threading.Lock(),
}


def _refresh_emails() -> None:
    """Fetch, parse, classify, and cache all emails."""
    accounts = get_accounts()
    account_status = {}

    if not accounts:
        # No accounts configured — load demo data
        with _cache["lock"]:
            _cache["emails"] = _generate_demo_data()
            _cache["events"] = _extract_all_events(_cache["emails"])
            _cache["last_refresh"] = datetime.now(timezone.utc).isoformat()
            _cache["accounts_status"] = {"Demo": "ok"}
        return

    raw_messages = fetch_all_accounts(accounts, limit=SCAN_LIMIT)

    # Enrich each message
    enriched = []
    for msg in raw_messages:
        if msg.get("uid") == "error":
            account_status[msg["account"]] = "error"
            continue
        account_status.setdefault(msg["account"], "ok")
        enriched.append(enrich_email(msg))

    # Prioritise
    prioritized = prioritize_emails(enriched)

    # Extract all events (calendar + deadline-extracted)
    events = _extract_all_events(prioritized)

    with _cache["lock"]:
        _cache["emails"] = prioritized
        _cache["events"] = events
        _cache["last_refresh"] = datetime.now(timezone.utc).isoformat()
        _cache["accounts_status"] = account_status


def _extract_all_events(emails: list[dict]) -> list[dict]:
    """Collect calendar events and extracted deadlines into a unified event list."""
    events: list[dict] = []
    now = datetime.now(timezone.utc)

    for msg in emails:
        # From .ics attachments
        for ev in msg.get("events", []):
            ev["account"] = msg.get("account", "")
            ev["email_subject"] = msg.get("subject", "")
            # compute days_until
            if ev.get("start"):
                try:
                    start_dt = datetime.fromisoformat(ev["start"])
                    if start_dt.tzinfo is None:
                        start_dt = start_dt.replace(tzinfo=timezone.utc)
                    ev["days_until"] = (start_dt - now).days
                except Exception:
                    ev["days_until"] = None
            events.append(ev)

        # From extracted deadline dates
        for ed in msg.get("extracted_dates", []):
            dt = ed.get("date_dt")
            if dt:
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                days_until = (dt - now).days
                events.append({
                    "title": ed.get("context", msg.get("subject", "")),
                    "start": dt.isoformat(),
                    "end": "",
                    "location": "",
                    "description": msg.get("preview", ""),
                    "source": "extracted",
                    "account": msg.get("account", ""),
                    "email_subject": msg.get("subject", ""),
                    "days_until": days_until,
                })

    # Sort by date ascending
    events.sort(key=lambda e: e.get("start", ""))
    return events


def _generate_demo_data() -> list[dict]:
    """Generate demo emails for when no accounts are configured."""
    now = datetime.now(timezone.utc)
    from datetime import timedelta

    demos = [
        {
            "uid": "demo-1", "account": "Gmail", "message_id": "",
            "from": "professor.smith@university.edu",
            "to": "you@gmail.com",
            "subject": "URGENT: Final Exam Schedule Change - Action Required",
            "date": now.isoformat(), "date_dt": now,
            "body_plain": "The final exam for CS 301 has been moved to March 5, 2026. Please confirm your attendance by February 20.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "The final exam for CS 301 has been moved to March 5, 2026. Please confirm your attendance by February 20.",
            "category": "urgent", "events": [],
            "extracted_dates": [
                {"date": "2026-03-05", "date_dt": datetime(2026, 3, 5, tzinfo=timezone.utc),
                 "raw": "march 5, 2026", "context": "final exam moved to March 5, 2026"},
                {"date": "2026-02-20", "date_dt": datetime(2026, 2, 20, tzinfo=timezone.utc),
                 "raw": "february 20", "context": "confirm attendance by February 20"},
            ],
            "priority_score": 82, "priority_label": "critical",
        },
        {
            "uid": "demo-2", "account": "School", "message_id": "",
            "from": "registrar@university.edu",
            "to": "you@university.edu",
            "subject": "Spring 2026 Registration Deadline - February 28",
            "date": (now - timedelta(hours=3)).isoformat(), "date_dt": now - timedelta(hours=3),
            "body_plain": "This is a reminder that the deadline to register for Spring 2026 courses is February 28, 2026.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "Reminder: deadline to register for Spring 2026 courses is February 28, 2026.",
            "category": "deadline", "events": [],
            "extracted_dates": [
                {"date": "2026-02-28", "date_dt": datetime(2026, 2, 28, tzinfo=timezone.utc),
                 "raw": "february 28, 2026", "context": "registration deadline February 28, 2026"},
            ],
            "priority_score": 68, "priority_label": "critical",
        },
        {
            "uid": "demo-3", "account": "ProtonMail", "message_id": "",
            "from": "billing@cloudservice.com",
            "to": "you@protonmail.com",
            "subject": "Invoice #4821 - Payment Due March 1",
            "date": (now - timedelta(hours=8)).isoformat(), "date_dt": now - timedelta(hours=8),
            "body_plain": "Your invoice of $49.99 is due on March 1, 2026. Please make payment to avoid service interruption.",
            "body_html": "", "attachments": ["invoice_4821.pdf"], "calendar_data": [],
            "preview": "Invoice of $49.99 due March 1, 2026. Pay to avoid service interruption.",
            "category": "transaction", "events": [],
            "extracted_dates": [
                {"date": "2026-03-01", "date_dt": datetime(2026, 3, 1, tzinfo=timezone.utc),
                 "raw": "march 1, 2026", "context": "payment due on March 1, 2026"},
            ],
            "priority_score": 45, "priority_label": "high",
        },
        {
            "uid": "demo-4", "account": "Gmail", "message_id": "",
            "from": "study.group@gmail.com",
            "to": "you@gmail.com",
            "subject": "Study Session Tomorrow - Library Room 204",
            "date": (now - timedelta(hours=2)).isoformat(), "date_dt": now - timedelta(hours=2),
            "body_plain": "Hey everyone, study session for the midterm is tomorrow at 3pm in Library Room 204.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "Study session for the midterm is tomorrow at 3pm in Library Room 204.",
            "category": "event", "events": [],
            "extracted_dates": [],
            "priority_score": 38, "priority_label": "medium",
        },
        {
            "uid": "demo-5", "account": "School", "message_id": "",
            "from": "career.services@university.edu",
            "to": "you@university.edu",
            "subject": "Career Fair - March 10 - Register Now",
            "date": (now - timedelta(days=1)).isoformat(), "date_dt": now - timedelta(days=1),
            "body_plain": "The annual Spring Career Fair will be held on March 10, 2026 in the Student Center. Register by March 3 to guarantee your spot.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "Spring Career Fair on March 10, 2026 in Student Center. Register by March 3.",
            "category": "event", "events": [],
            "extracted_dates": [
                {"date": "2026-03-10", "date_dt": datetime(2026, 3, 10, tzinfo=timezone.utc),
                 "raw": "march 10, 2026", "context": "Career Fair on March 10, 2026"},
                {"date": "2026-03-03", "date_dt": datetime(2026, 3, 3, tzinfo=timezone.utc),
                 "raw": "march 3", "context": "Register by March 3"},
            ],
            "priority_score": 30, "priority_label": "medium",
        },
        {
            "uid": "demo-6", "account": "Gmail", "message_id": "",
            "from": "noreply@socialmedia.com",
            "to": "you@gmail.com",
            "subject": "You have 5 new notifications - Weekly Digest",
            "date": (now - timedelta(days=2)).isoformat(), "date_dt": now - timedelta(days=2),
            "body_plain": "Here's your weekly digest of activity. Click to view your notifications. Unsubscribe at any time.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "Weekly digest of activity. Click to view notifications. Unsubscribe anytime.",
            "category": "newsletter", "events": [], "extracted_dates": [],
            "priority_score": 5, "priority_label": "low",
        },
        {
            "uid": "demo-7", "account": "ProtonMail", "message_id": "",
            "from": "security@bankofamerica.com",
            "to": "you@protonmail.com",
            "subject": "Security Alert: New login detected on your account",
            "date": (now - timedelta(hours=1)).isoformat(), "date_dt": now - timedelta(hours=1),
            "body_plain": "We detected a new login to your account from a new device. If this wasn't you, please secure your account immediately.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "New login detected from a new device. Secure your account if this wasn't you.",
            "category": "security", "events": [], "extracted_dates": [],
            "priority_score": 55, "priority_label": "high",
        },
        {
            "uid": "demo-8", "account": "School", "message_id": "",
            "from": "advisor.jones@university.edu",
            "to": "you@university.edu",
            "subject": "Meeting Scheduled: Academic Advising - Feb 22",
            "date": (now - timedelta(hours=5)).isoformat(), "date_dt": now - timedelta(hours=5),
            "body_plain": "Your academic advising appointment is confirmed for February 22, 2026 at 2:00 PM in Smith Hall 310.",
            "body_html": "", "attachments": [], "calendar_data": [],
            "preview": "Advising appointment confirmed for February 22 at 2:00 PM, Smith Hall 310.",
            "category": "event", "events": [],
            "extracted_dates": [
                {"date": "2026-02-22", "date_dt": datetime(2026, 2, 22, tzinfo=timezone.utc),
                 "raw": "february 22, 2026", "context": "advising appointment February 22, 2026 at 2:00 PM"},
            ],
            "priority_score": 52, "priority_label": "high",
        },
    ]

    # Re-extract events from demo data
    for msg in demos:
        for ed in msg.get("extracted_dates", []):
            dt = ed.get("date_dt")
            if dt and dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

    return demos


# ── Routes ───────────────────────────────────────────────────
@app.route("/")
def dashboard():
    """Serve the main dashboard page."""
    # Auto-refresh on first load
    if _cache["last_refresh"] is None:
        _refresh_emails()
    return render_template("dashboard.html")


@app.route("/api/emails")
def api_emails():
    """Return all prioritized emails as JSON."""
    with _cache["lock"]:
        # Strip non-serializable fields
        safe = []
        for m in _cache["emails"]:
            item = {k: v for k, v in m.items() if k != "date_dt"}
            # Also clean extracted_dates
            cleaned_dates = []
            for ed in item.get("extracted_dates", []):
                cleaned_dates.append({k: v for k, v in ed.items() if k != "date_dt"})
            item["extracted_dates"] = cleaned_dates
            safe.append(item)
        return jsonify(safe)


@app.route("/api/events")
def api_events():
    """Return all upcoming events / deadlines as JSON."""
    with _cache["lock"]:
        return jsonify(_cache["events"])


@app.route("/api/summary")
def api_summary():
    """Return dashboard summary stats."""
    with _cache["lock"]:
        emails = _cache["emails"]
        events = _cache["events"]
        return jsonify({
            "total_emails": len(emails),
            "critical": sum(1 for e in emails if e.get("priority_label") == "critical"),
            "high": sum(1 for e in emails if e.get("priority_label") == "high"),
            "medium": sum(1 for e in emails if e.get("priority_label") == "medium"),
            "low": sum(1 for e in emails if e.get("priority_label") == "low"),
            "upcoming_events": len([e for e in events if (e.get("days_until") or 0) >= 0]),
            "accounts": _cache["accounts_status"],
            "last_refresh": _cache["last_refresh"],
            "refresh_interval": REFRESH_INTERVAL_MINUTES,
        })


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    """Trigger a manual refresh."""
    thread = threading.Thread(target=_refresh_emails, daemon=True)
    thread.start()
    return jsonify({"status": "refreshing"})


# ── Background scheduler ────────────────────────────────────
def _start_scheduler():
    """Start periodic background refresh."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()
        scheduler.add_job(
            _refresh_emails,
            "interval",
            minutes=REFRESH_INTERVAL_MINUTES,
            id="email_refresh",
        )
        scheduler.start()
    except ImportError:
        pass  # APScheduler not installed — manual refresh only
