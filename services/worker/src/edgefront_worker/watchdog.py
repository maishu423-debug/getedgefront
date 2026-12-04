"""Source watchdog (Phase 11 B4): email the operator when an ingest source fails 3 runs in a row.

"3 in a row" uses the same rule as the public /status page: a source is unhealthy when its last
success is older than 3x its schedule (edgefront_core.sources). Checked every 5 minutes; at most
one email per source per hour, and one "resolved" email when it recovers. A source that has never
been attempted (just deployed, or switched off) is not alerted on.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.alert_email import AlertMailer
from edgefront_core.db import session_scope
from edgefront_core.models import SourceHealth
from edgefront_core.settings import Settings
from edgefront_core.sources import known_sources
from edgefront_core.timeutil import as_utc, utcnow

log = logging.getLogger("edgefront.worker.watchdog")


def check_sources(
    factory: sessionmaker[Session],
    mailer: AlertMailer,
    settings: Settings,
    now: datetime | None = None,
) -> list[str]:
    """Returns the keys of the sources that are failing (for tests and the log)."""
    now = now or utcnow()
    failing: list[str] = []
    with session_scope(factory) as s:
        rows = {h.source: h for h in s.query(SourceHealth)}
    for src in known_sources(settings):
        if src.key == "worker":
            continue  # the heartbeat: if the worker is down, nothing here runs (uptime monitor)
        h = rows.get(src.key)
        if h is None or h.last_attempt_at is None:
            continue  # never attempted
        last_ok = as_utc(h.last_success_at) if h.last_success_at else None
        age = (now - last_ok).total_seconds() if last_ok else None
        key = f"source_{src.key}"
        if age is None or age > src.unhealthy_after_seconds:
            failing.append(src.key)
            since = last_ok.strftime("%Y-%m-%d %H:%MZ") if last_ok else "never"
            err = (h.last_error or "no error recorded")[:400]
            mailer.alert(
                key, f"{src.label} is failing",
                f"{src.label} ({src.producer}) has had no successful run since {since}: at least "
                f"3 runs in a row failed (schedule every {src.schedule_seconds // 60} min).\n"
                f"Last error: {err}\nPublic status: https://getedgefront.com/status",
            )  # fmt: skip
        else:
            mailer.resolved(key, f"{src.label} is working again")
    if failing:
        log.warning("sources failing", extra={"sources": failing})
    return failing
