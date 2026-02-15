#!/usr/bin/env python3
"""Entry point — run the Email Intelligence Dashboard."""

from email_dashboard.app import app, _start_scheduler

if __name__ == "__main__":
    _start_scheduler()
    print("\n  ╔══════════════════════════════════════════════╗")
    print("  ║   Email Intelligence Dashboard               ║")
    print("  ║   Running at: http://localhost:5000           ║")
    print("  ╚══════════════════════════════════════════════╝\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
