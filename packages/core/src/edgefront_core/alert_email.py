"""Operator alert emails (Phase 11 B4): Resend → ALERT_EMAIL, at most one per issue per hour.

Used by the worker (5-minute data gone stale, a source failing 3 runs in a row). Never raises:
a failed send is logged and the job carries on. Nothing is sent unless RESEND_API_KEY,
ALERT_EMAIL and EMAIL_FROM are all set (local runs, tests and CI send nothing). Alert text holds
source names, times and error summaries only: no user data, no secrets.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import httpx

from edgefront_core.timeutil import utcnow

log = logging.getLogger("edgefront.alerts")
RESEND_URL = "https://api.resend.com/emails"
REPEAT = timedelta(hours=1)

Post = Callable[..., Any]


class AlertMailer:
    def __init__(
        self,
        api_key: str,
        to: str,
        sender: str,
        now: Callable[[], datetime] = utcnow,
        post: Post = httpx.post,
    ) -> None:
        self.api_key, self.to, self.sender = api_key, to, sender
        self.now, self.post = now, post
        self.last_sent: dict[str, datetime] = {}
        self.open: set[str] = set()

    def alert(self, key: str, subject: str, body: str) -> bool:
        """Send for an active issue, at most once per `REPEAT` per key. True if an email went."""
        self.open.add(key)
        last = self.last_sent.get(key)
        if last is not None and self.now() - last < REPEAT:
            return False
        if self._send(f"[EdgeFront alert] {subject}", body, key):
            self.last_sent[key] = self.now()
            return True
        return False

    def resolved(self, key: str, subject: str, body: str = "") -> bool:
        """One "resolved" email when an issue that was alerted on clears."""
        if key not in self.open:
            return False
        self.open.discard(key)
        was_sent = self.last_sent.pop(key, None) is not None
        return was_sent and self._send(f"[EdgeFront resolved] {subject}", body or subject, key)

    def _send(self, subject: str, body: str, key: str) -> bool:
        try:
            r = self.post(
                RESEND_URL,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "from": self.sender,
                    "to": [self.to],
                    "subject": subject[:200],
                    "text": f"{body}\n\nSent by the EdgeFront worker.",
                },
                timeout=10,
            )
            ok = 200 <= int(r.status_code) < 300
        except Exception as exc:  # network errors: logged, never raised
            log.error("alert email failed", extra={"alert": key, "error": type(exc).__name__})
            return False
        if not ok:
            log.error("alert email failed", extra={"alert": key, "status": r.status_code})
            return False
        log.warning("alert email sent", extra={"alert": key})
        return True


def mailer_from_env(env: dict[str, str] | None = None) -> AlertMailer | None:
    e = os.environ if env is None else env
    key, to, sender = e.get("RESEND_API_KEY"), e.get("ALERT_EMAIL"), e.get("EMAIL_FROM")
    if not (key and to and sender):
        return None
    return AlertMailer(key, to, sender)
