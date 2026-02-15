# Email Intelligence Dashboard

A unified priority dashboard that scans your **Gmail**, **ProtonMail**, and **School (.edu)** email accounts, classifies every message by importance, extracts deadlines and calendar events, and shows you what actually matters — with countdown timers.

## Features

- **Multi-account IMAP scanning** — Gmail, ProtonMail (via Bridge), School .edu
- **Priority scoring (0–100)** — urgency keywords, sender reputation, deadline proximity, recency
- **Deadline & event extraction** — parses dates from email bodies + `.ics` calendar attachments
- **"Days Until" countdowns** — visual countdown badges for every upcoming event/deadline
- **Category tagging** — urgent, deadline, academic, event, transaction, security, newsletter
- **Account filtering** — view all accounts or drill into one
- **Priority filtering** — critical / high / medium / low
- **Auto-refresh** — background polling on a configurable interval
- **Dark-mode dashboard** — clean, modern UI

## Quick Start

```bash
# 1. Clone and enter the project
cd Feb14Th

# 2. Create a virtual environment
python3 -m venv venv && source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure your accounts
cp .env.example .env
# Edit .env with your real credentials (see below)

# 5. Run
python run.py
# Open http://localhost:5000
```

## Account Setup

### Gmail
1. Go to https://myaccount.google.com/apppasswords
2. Generate an App Password (requires 2FA enabled)
3. Put your Gmail address and the app password in `.env`

### ProtonMail
1. Install and run [ProtonMail Bridge](https://proton.me/mail/bridge)
2. Bridge exposes a local IMAP server (default `127.0.0.1:1143`)
3. Copy the Bridge-generated password into `.env`

### School .edu
1. Check your university IT documentation for IMAP server details
2. Common examples: `imap.university.edu:993`
3. Put your .edu email, password, and IMAP server in `.env`

## How Priority Scoring Works

Each email gets a score from 0–100 based on:

| Signal | Points |
|--------|--------|
| Category (urgent, deadline, security, etc.) | up to +35 |
| Deadline within 1 day | +30 |
| Deadline within 3 days | +25 |
| Calendar invite attached | +15 |
| Sender is professor/registrar/advisor | +12 |
| Urgent subject keywords | +10 |
| Received within the last hour | +10 |
| Newsletter / noise keywords | -10 to -15 |

## Demo Mode

If no accounts are configured in `.env`, the dashboard loads with realistic demo data so you can explore the UI immediately.

## Project Structure

```
Feb14Th/
├── run.py                          # Entry point
├── requirements.txt
├── .env.example                    # Template for credentials
├── email_dashboard/
│   ├── app.py                      # Flask app + API routes
│   ├── config.py                   # Environment config loader
│   ├── parser.py                   # Email parsing + date extraction
│   ├── priority.py                 # Priority scoring engine
│   ├── connectors/
│   │   └── imap_connector.py       # Unified IMAP connector
│   ├── templates/
│   │   └── dashboard.html          # Dashboard HTML
│   └── static/
│       ├── css/dashboard.css       # Dashboard styles
│       └── js/dashboard.js         # Dashboard frontend logic
```
