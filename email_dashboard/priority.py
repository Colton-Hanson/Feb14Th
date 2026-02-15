"""
Priority scoring engine — assigns a 0-100 importance score to each email.
Higher = more important.  The dashboard sorts by this score.
"""

import re
from datetime import datetime, timezone


# ── Weight configuration ─────────────────────────────────────
CATEGORY_SCORES = {
    "urgent": 35,
    "deadline": 30,
    "security": 28,
    "academic": 25,
    "event": 20,
    "transaction": 10,
    "general": 5,
    "newsletter": -10,
}

# Senders that always matter (substrings, lowercased)
HIGH_PRIORITY_SENDERS = [
    "professor", "instructor", "dean", "registrar", "advisor",
    "financial", "bursar", "admin@", "noreply@university",
    "boss", "manager", "hr@",
]

# Subject keywords that boost priority
URGENT_SUBJECT_KEYWORDS = [
    "urgent", "important", "action required", "immediate",
    "asap", "final notice", "last chance", "expiring",
    "past due", "overdue", "mandatory", "required",
]

NOISE_SUBJECT_KEYWORDS = [
    "unsubscribe", "newsletter", "weekly digest",
    "promotion", "sale", "% off", "deal",
    "social media", "notification preferences",
]


def score_email(msg: dict) -> int:
    """Return an importance score from 0–100 for a single enriched email."""
    score = 0

    # ── 1. Category base score ───────────────────────────────
    category = msg.get("category", "general")
    score += CATEGORY_SCORES.get(category, 5)

    # ── 2. Deadline proximity bonus ──────────────────────────
    extracted_dates = msg.get("extracted_dates", [])
    now = datetime.now(timezone.utc)
    for ed in extracted_dates:
        dt = ed.get("date_dt")
        if dt:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            days_until = (dt - now).days
            if days_until < 0:
                score += 5   # already past — still notable
            elif days_until <= 1:
                score += 30  # tomorrow or today
            elif days_until <= 3:
                score += 25
            elif days_until <= 7:
                score += 15
            elif days_until <= 14:
                score += 8

    # ── 3. Calendar event attached ───────────────────────────
    if msg.get("events"):
        score += 15

    # ── 4. Sender importance ─────────────────────────────────
    from_field = (msg.get("from") or "").lower()
    for s in HIGH_PRIORITY_SENDERS:
        if s in from_field:
            score += 12
            break

    # ── 5. Subject keyword scan ──────────────────────────────
    subject_lower = (msg.get("subject") or "").lower()
    for kw in URGENT_SUBJECT_KEYWORDS:
        if kw in subject_lower:
            score += 10
            break
    for kw in NOISE_SUBJECT_KEYWORDS:
        if kw in subject_lower:
            score -= 15
            break

    # ── 6. Recency bonus ─────────────────────────────────────
    date_dt = msg.get("date_dt")
    if date_dt:
        if date_dt.tzinfo is None:
            date_dt = date_dt.replace(tzinfo=timezone.utc)
        age_hours = (now - date_dt).total_seconds() / 3600
        if age_hours < 1:
            score += 10
        elif age_hours < 6:
            score += 7
        elif age_hours < 24:
            score += 4

    # ── 7. Has attachments ───────────────────────────────────
    if msg.get("attachments"):
        score += 3

    # ── 8. Direct recipient (not BCC/mass) ───────────────────
    to_field = (msg.get("to") or "").lower()
    if to_field and "undisclosed" not in to_field:
        score += 2

    # Clamp to 0–100
    return max(0, min(100, score))


def prioritize_emails(messages: list[dict]) -> list[dict]:
    """Score every message and sort by priority (highest first)."""
    for msg in messages:
        msg["priority_score"] = score_email(msg)
        msg["priority_label"] = _label(msg["priority_score"])
    messages.sort(key=lambda m: m["priority_score"], reverse=True)
    return messages


def _label(score: int) -> str:
    if score >= 60:
        return "critical"
    if score >= 40:
        return "high"
    if score >= 20:
        return "medium"
    return "low"
