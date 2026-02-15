"""
Unified IMAP connector that works for Gmail, ProtonMail Bridge, and School .edu.
Each account is just a different set of (server, port, email, password, ssl) params.
"""

import imaplib
import email
import email.header
import email.utils
from datetime import datetime, timezone
from typing import Optional


class IMAPConnector:
    """Connects to any IMAP mailbox and fetches recent messages."""

    def __init__(
        self,
        server: str,
        port: int,
        email_address: str,
        password: str,
        use_ssl: bool = True,
        account_name: str = "Unknown",
    ):
        self.server = server
        self.port = port
        self.email_address = email_address
        self.password = password
        self.use_ssl = use_ssl
        self.account_name = account_name
        self._connection: Optional[imaplib.IMAP4] = None

    # ── connection lifecycle ─────────────────────────────────
    def connect(self) -> None:
        if self.use_ssl:
            self._connection = imaplib.IMAP4_SSL(self.server, self.port)
        else:
            self._connection = imaplib.IMAP4(self.server, self.port)
            self._connection.starttls()
        self._connection.login(self.email_address, self.password)

    def disconnect(self) -> None:
        if self._connection:
            try:
                self._connection.logout()
            except Exception:
                pass
            self._connection = None

    # ── fetching ─────────────────────────────────────────────
    def fetch_recent(self, folder: str = "INBOX", limit: int = 50) -> list[dict]:
        """Return the *limit* most-recent messages as lightweight dicts."""
        if not self._connection:
            self.connect()

        self._connection.select(folder, readonly=True)

        # Search for all messages, grab the last `limit` UIDs
        status, data = self._connection.search(None, "ALL")
        if status != "OK" or not data[0]:
            return []

        msg_ids = data[0].split()
        recent_ids = msg_ids[-limit:]  # newest last

        messages: list[dict] = []
        for mid in recent_ids:
            status, msg_data = self._connection.fetch(mid, "(RFC822)")
            if status != "OK":
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            parsed = self._parse_message(msg, mid)
            if parsed:
                messages.append(parsed)

        return list(reversed(messages))  # newest first

    # ── parsing helpers ──────────────────────────────────────
    def _parse_message(self, msg: email.message.Message, uid: bytes) -> Optional[dict]:
        subject = self._decode_header(msg.get("Subject", ""))
        from_raw = self._decode_header(msg.get("From", ""))
        to_raw = self._decode_header(msg.get("To", ""))
        date_str = msg.get("Date", "")
        message_id = msg.get("Message-ID", "")

        date_parsed = self._parse_date(date_str)

        body_plain, body_html, attachments, calendar_data = self._extract_parts(msg)

        return {
            "uid": uid.decode() if isinstance(uid, bytes) else str(uid),
            "account": self.account_name,
            "message_id": message_id,
            "from": from_raw,
            "to": to_raw,
            "subject": subject,
            "date": date_parsed.isoformat() if date_parsed else date_str,
            "date_dt": date_parsed,
            "body_plain": body_plain[:5000],  # cap to avoid memory bloat
            "body_html": body_html[:10000],
            "attachments": attachments,
            "calendar_data": calendar_data,
        }

    @staticmethod
    def _decode_header(value: str) -> str:
        if not value:
            return ""
        parts = email.header.decode_header(value)
        decoded = []
        for fragment, charset in parts:
            if isinstance(fragment, bytes):
                decoded.append(fragment.decode(charset or "utf-8", errors="replace"))
            else:
                decoded.append(fragment)
        return " ".join(decoded)

    @staticmethod
    def _parse_date(date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        try:
            parsed = email.utils.parsedate_to_datetime(date_str)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed
        except Exception:
            return None

    @staticmethod
    def _extract_parts(
        msg: email.message.Message,
    ) -> tuple[str, str, list[str], list[str]]:
        """Walk MIME parts and pull out plain text, HTML, attachment names, and .ics data."""
        body_plain = ""
        body_html = ""
        attachments: list[str] = []
        calendar_data: list[str] = []

        if not msg.is_multipart():
            ct = msg.get_content_type()
            payload = msg.get_payload(decode=True)
            charset = msg.get_content_charset() or "utf-8"
            if payload:
                text = payload.decode(charset, errors="replace")
                if ct == "text/plain":
                    body_plain = text
                elif ct == "text/html":
                    body_html = text
                elif ct == "text/calendar":
                    calendar_data.append(text)
            return body_plain, body_html, attachments, calendar_data

        for part in msg.walk():
            ct = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))

            if "attachment" in disposition:
                fname = part.get_filename()
                if fname:
                    attachments.append(IMAPConnector._decode_header(fname))
                # Also check if the attachment is an .ics file
                if ct == "text/calendar" or (fname and fname.endswith(".ics")):
                    payload = part.get_payload(decode=True)
                    if payload:
                        calendar_data.append(
                            payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                        )
                continue

            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")

            if ct == "text/plain" and not body_plain:
                body_plain = text
            elif ct == "text/html" and not body_html:
                body_html = text
            elif ct == "text/calendar":
                calendar_data.append(text)

        return body_plain, body_html, attachments, calendar_data


def fetch_all_accounts(accounts: list[dict], limit: int = 50) -> list[dict]:
    """Fetch recent emails from every configured account and merge them."""
    all_messages: list[dict] = []

    for acct in accounts:
        connector = IMAPConnector(
            server=acct["server"],
            port=acct["port"],
            email_address=acct["email"],
            password=acct["password"],
            use_ssl=acct.get("ssl", True),
            account_name=acct["name"],
        )
        try:
            connector.connect()
            messages = connector.fetch_recent(limit=limit)
            all_messages.extend(messages)
        except Exception as exc:
            # Store a synthetic error message so the dashboard can show it
            all_messages.append({
                "uid": "error",
                "account": acct["name"],
                "message_id": "",
                "from": "System",
                "to": "",
                "subject": f"[Connection Error] {acct['name']}: {exc}",
                "date": datetime.now(timezone.utc).isoformat(),
                "date_dt": datetime.now(timezone.utc),
                "body_plain": str(exc),
                "body_html": "",
                "attachments": [],
                "calendar_data": [],
            })
        finally:
            connector.disconnect()

    # Sort newest-first across all accounts
    all_messages.sort(
        key=lambda m: m.get("date_dt") or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    return all_messages
