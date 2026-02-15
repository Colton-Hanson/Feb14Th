"""
Email parser — extracts structured events, deadlines, and key info from raw emails.
"""

import re
from datetime import datetime, timezone
from typing import Optional

from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

try:
    from icalendar import Calendar as ICalendar
except ImportError:
    ICalendar = None


# ── Date extraction patterns ────────────────────────────────
DATE_PATTERNS = [
    # "Due: March 15, 2026" / "Deadline: 3/15/2026"
    r"(?:due|deadline|by|before|submit by|expires?)\s*:?\s*(\w+ \d{1,2},?\s*\d{4})",
    r"(?:due|deadline|by|before|submit by|expires?)\s*:?\s*(\d{1,2}/\d{1,2}/\d{2,4})",
    # "on February 20, 2026" / "on 2/20/2026"
    r"\bon\s+(\w+ \d{1,2},?\s*\d{4})",
    r"\bon\s+(\d{1,2}/\d{1,2}/\d{2,4})",
    # "March 15" (no year — assume current year)
    r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{1,2}(?:st|nd|rd|th)?)\b",
]

# ── Event keyword patterns ──────────────────────────────────
EVENT_KEYWORDS = [
    "meeting", "appointment", "conference", "webinar", "seminar",
    "workshop", "class", "lecture", "exam", "quiz", "test",
    "presentation", "interview", "orientation", "ceremony",
    "office hours", "lab session", "study group", "review session",
]

DEADLINE_KEYWORDS = [
    "due", "deadline", "submit", "assignment", "homework",
    "project", "paper", "essay", "report", "application",
    "registration", "enrollment", "payment", "tuition",
    "financial aid", "fafsa", "scholarship",
]


def extract_text_from_html(html: str) -> str:
    """Strip HTML tags and return readable text."""
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text(separator=" ", strip=True)


def extract_dates_from_text(text: str) -> list[dict]:
    """Find date references in text and return them with surrounding context."""
    found: list[dict] = []
    text_lower = text.lower()

    for pattern in DATE_PATTERNS:
        for match in re.finditer(pattern, text_lower):
            raw = match.group(1)
            try:
                dt = dateutil_parser.parse(raw, fuzzy=True, default=datetime.now())
                # If no year was in the string and parsed date is in the past, bump to next year
                if dt.year == datetime.now().year and dt < datetime.now():
                    if str(datetime.now().year) not in raw:
                        dt = dt.replace(year=dt.year + 1)
                # Grab context around the match
                start = max(0, match.start() - 60)
                end = min(len(text_lower), match.end() + 60)
                context = text[start:end].strip()
                found.append({
                    "date": dt.strftime("%Y-%m-%d"),
                    "date_dt": dt,
                    "raw": raw,
                    "context": context,
                })
            except (ValueError, OverflowError):
                continue

    # Deduplicate by date string
    seen = set()
    unique = []
    for d in found:
        if d["date"] not in seen:
            seen.add(d["date"])
            unique.append(d)
    return unique


def parse_ical_events(ical_strings: list[str]) -> list[dict]:
    """Parse .ics / iCalendar data into event dicts."""
    if not ICalendar or not ical_strings:
        return []

    events = []
    for ics in ical_strings:
        try:
            cal = ICalendar.from_ical(ics)
            for component in cal.walk():
                if component.name == "VEVENT":
                    summary = str(component.get("SUMMARY", "No title"))
                    dtstart = component.get("DTSTART")
                    dtend = component.get("DTEND")
                    location = str(component.get("LOCATION", ""))
                    description = str(component.get("DESCRIPTION", ""))

                    start_dt = dtstart.dt if dtstart else None
                    end_dt = dtend.dt if dtend else None

                    # Normalise to datetime
                    if isinstance(start_dt, datetime):
                        pass
                    elif start_dt:
                        start_dt = datetime.combine(start_dt, datetime.min.time()).replace(
                            tzinfo=timezone.utc
                        )

                    events.append({
                        "title": summary,
                        "start": start_dt.isoformat() if start_dt else "",
                        "end": end_dt.isoformat() if end_dt else "",
                        "location": location,
                        "description": description[:300],
                        "source": "ical",
                    })
        except Exception:
            continue
    return events


def classify_email_type(subject: str, body: str) -> str:
    """Return a category tag for the email."""
    combined = f"{subject} {body}".lower()

    if any(kw in combined for kw in ["unsubscribe", "newsletter", "digest", "weekly update"]):
        return "newsletter"
    if any(kw in combined for kw in ["invoice", "receipt", "payment", "order confirmed", "shipping"]):
        return "transaction"
    if any(kw in combined for kw in DEADLINE_KEYWORDS):
        return "deadline"
    if any(kw in combined for kw in EVENT_KEYWORDS):
        return "event"
    if any(kw in combined for kw in ["urgent", "important", "action required", "asap", "immediately"]):
        return "urgent"
    if any(kw in combined for kw in ["verify", "confirm your", "reset password", "security alert"]):
        return "security"
    if any(kw in combined for kw in ["grade", "score", "gpa", "transcript", "academic"]):
        return "academic"
    return "general"


def enrich_email(msg: dict) -> dict:
    """Take a raw email dict and add parsed metadata."""
    body_text = msg.get("body_plain", "") or extract_text_from_html(msg.get("body_html", ""))
    subject = msg.get("subject", "")

    # Category
    msg["category"] = classify_email_type(subject, body_text)

    # Extracted dates / deadlines
    msg["extracted_dates"] = extract_dates_from_text(f"{subject} {body_text}")

    # Calendar events from .ics attachments
    msg["events"] = parse_ical_events(msg.get("calendar_data", []))

    # Readable body preview
    msg["preview"] = (body_text[:200] + "...") if len(body_text) > 200 else body_text

    return msg
