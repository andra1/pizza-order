"""Utility to watch the local macOS iMessage database for messages from a
specified sender and forward their contents via email.

The script polls the ``chat.db`` SQLite database that backs the Messages app
on macOS.  When it detects a new incoming message from the configured sender,
it sends an email notification containing the message body and timestamp.

This module requires that the account running the script has permission to
read ``~/Library/Messages/chat.db``.  macOS protects this database with the
TCC privacy system, so the first time the script runs it may prompt you to
grant "Full Disk Access" or "Messages" permissions.  The script is intended
for personal automations and should only be used on a Mac that you own or
have explicit permission to monitor.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path
from typing import Iterable, Optional

import smtplib


APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)
DEFAULT_DB_PATH = Path("~/Library/Messages/chat.db").expanduser()
DEFAULT_STATE_PATH = Path("~/.imessage_monitor_state.json").expanduser()


@dataclasses.dataclass(slots=True)
class EmailSettings:
    """Configuration for the SMTP server used to deliver notifications."""

    smtp_host: str
    smtp_port: int = 587
    username: Optional[str] = None
    password: Optional[str] = None
    from_address: str = ""
    to_addresses: Iterable[str] = dataclasses.field(default_factory=list)
    use_tls: bool = True


class EmailNotifier:
    """Send email notifications using the provided SMTP configuration."""

    def __init__(self, settings: EmailSettings) -> None:
        if not settings.from_address:
            raise ValueError("EmailSettings.from_address must be provided")
        if not settings.to_addresses:
            raise ValueError("EmailSettings.to_addresses must contain at least one recipient")

        self.settings = settings

    def send(self, subject: str, body: str) -> None:
        message = MIMEText(body)
        message["Subject"] = subject
        message["From"] = self.settings.from_address
        message["To"] = ", ".join(self.settings.to_addresses)

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port) as server:
            if self.settings.use_tls:
                server.starttls()

            if self.settings.username and self.settings.password:
                server.login(self.settings.username, self.settings.password)

            server.sendmail(
                from_addr=self.settings.from_address,
                to_addrs=list(self.settings.to_addresses),
                msg=message.as_string(),
            )


class IMessageMonitor:
    """Monitor the iMessage database for new messages from a specific sender."""

    def __init__(
        self,
        sender_handle: str,
        email_notifier: EmailNotifier,
        db_path: Path = DEFAULT_DB_PATH,
        state_path: Path = DEFAULT_STATE_PATH,
        poll_interval: float = 15.0,
    ) -> None:
        self.sender_handle = sender_handle
        self.email_notifier = email_notifier
        self.db_path = db_path
        self.state_path = state_path
        self.poll_interval = poll_interval
        self._last_seen_timestamp = self._load_last_seen_timestamp()

    # ------------------------------------------------------------------
    # State persistence helpers
    def _load_last_seen_timestamp(self) -> int:
        if not self.state_path.exists():
            return 0

        try:
            with self.state_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (json.JSONDecodeError, OSError):
            return 0

        return int(data.get("last_seen", 0))

    def _persist_last_seen_timestamp(self, timestamp: int) -> None:
        payload = {"last_seen": timestamp}
        tmp_path = self.state_path.with_suffix(".tmp")
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        tmp_path.replace(self.state_path)

    # ------------------------------------------------------------------
    # Database helpers
    def _connect(self) -> sqlite3.Connection:
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Could not find chat database at {self.db_path}. "
                "Ensure the script is running on macOS with Messages enabled."
            )

        # macOS protects the Messages database with file locking.  Open in
        # read-only mode to avoid interfering with the Messages app.
        uri = f"file:{self.db_path}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        return connection

    def _fetch_latest_message_row(self, cursor: sqlite3.Cursor) -> Optional[sqlite3.Row]:
        query = (
            "SELECT message.ROWID AS rowid, message.text, message.date, message.date_ms, "
            "       message.is_from_me, handle.id AS handle_id "
            "FROM message "
            "JOIN handle ON message.handle_id = handle.ROWID "
            "WHERE handle.id = ? AND message.is_from_me = 0 "
            "ORDER BY message.date DESC, message.date_ms DESC "
            "LIMIT 1"
        )
        cursor.execute(query, (self.sender_handle,))
        return cursor.fetchone()

    # ------------------------------------------------------------------
    def _convert_apple_timestamp(self, date_value: int, date_ms: Optional[int]) -> datetime:
        """Convert the Apple ``message.date`` fields into a UTC ``datetime``."""

        # ``date`` is the primary timestamp stored as seconds or nanoseconds since
        # 2001-01-01.  ``date_ms`` is populated on newer macOS versions.  When it
        # exists, prefer the millisecond precision to avoid rounding errors.
        if date_ms and date_ms > 0:
            seconds = date_ms / 1000.0
        else:
            seconds = self._normalize_apple_time(date_value)
        return APPLE_EPOCH + timedelta(seconds=seconds)

    @staticmethod
    def _normalize_apple_time(raw_value: int) -> float:
        """Normalise Apple's variable timestamp units to seconds."""

        # Historically this column used "seconds since 2001-01-01".  More recent
        # macOS releases store nanoseconds.  Detect the unit by magnitude.
        if raw_value > 10**18:  # nanoseconds
            return raw_value / 1_000_000_000
        if raw_value > 10**12:  # microseconds
            return raw_value / 1_000_000
        if raw_value > 10**9:  # milliseconds
            return raw_value / 1_000
        return float(raw_value)

    def _format_email_body(self, message_text: str, message_time: datetime) -> str:
        return (
            f"New iMessage from {self.sender_handle}\n\n"
            f"Received: {message_time.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}\n"
            f"Message:\n{message_text}\n"
        )

    def run_forever(self) -> None:
        """Begin polling the database for new messages."""

        print(f"Monitoring iMessage sender '{self.sender_handle}' for new messages...")
        while True:
            try:
                self._check_for_updates()
            except sqlite3.OperationalError as exc:
                print(f"Database error: {exc}. Retrying in {self.poll_interval:.0f}s")
            except Exception as exc:  # pragma: no cover - diagnostic only
                print(f"Unexpected error: {exc}. Retrying in {self.poll_interval:.0f}s")

            time.sleep(self.poll_interval)

    def _check_for_updates(self) -> None:
        with self._connect() as conn:
            cursor = conn.cursor()
            row = self._fetch_latest_message_row(cursor)

        if not row:
            return

        raw_timestamp = int(row["date"])
        if raw_timestamp <= self._last_seen_timestamp:
            return

        message_text = row["text"] or "(No text body)"
        message_time = self._convert_apple_timestamp(raw_timestamp, row["date_ms"])

        subject = f"New iMessage from {self.sender_handle}"
        body = self._format_email_body(message_text, message_time)

        print(f"Sending email notification for message received at {message_time}.")
        self.email_notifier.send(subject=subject, body=body)

        self._last_seen_timestamp = raw_timestamp
        self._persist_last_seen_timestamp(raw_timestamp)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monitor iMessage for a sender and send email alerts.")
    parser.add_argument("sender", help="The iMessage handle (phone number or email) to monitor.")
    parser.add_argument("to_address", help="Email address that should receive notifications.")
    parser.add_argument("from_address", help="Email address that will send the notifications.")
    parser.add_argument("smtp_host", help="SMTP server hostname.")
    parser.add_argument("smtp_username", help="SMTP account username.")
    parser.add_argument("smtp_password", help="SMTP account password.")
    parser.add_argument(
        "--smtp-port",
        type=int,
        default=587,
        help="SMTP server port (default: 587).",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=15.0,
        help="Seconds between database polls (default: 15).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to chat.db (default: ~/Library/Messages/chat.db).",
    )
    parser.add_argument(
        "--state-path",
        type=Path,
        default=DEFAULT_STATE_PATH,
        help="Path to store last seen timestamp (default: ~/.imessage_monitor_state.json).",
    )
    parser.add_argument(
        "--no-tls",
        action="store_false",
        dest="use_tls",
        help="Disable STARTTLS when connecting to the SMTP server.",
    )
    return parser.parse_args()


def build_monitor_from_args(args: argparse.Namespace) -> IMessageMonitor:
    email_settings = EmailSettings(
        smtp_host=args.smtp_host,
        smtp_port=args.smtp_port,
        username=args.smtp_username,
        password=args.smtp_password,
        from_address=args.from_address,
        to_addresses=[args.to_address],
        use_tls=args.use_tls,
    )
    notifier = EmailNotifier(email_settings)
    return IMessageMonitor(
        sender_handle=args.sender,
        email_notifier=notifier,
        db_path=args.db_path,
        state_path=args.state_path,
        poll_interval=args.poll_interval,
    )


def main() -> None:  # pragma: no cover - CLI wrapper
    args = parse_args()
    monitor = build_monitor_from_args(args)
    monitor.run_forever()


if __name__ == "__main__":  # pragma: no cover
    main()

