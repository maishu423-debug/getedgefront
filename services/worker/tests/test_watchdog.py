"""Phase 11 B4: the worker emails the operator about a source failing 3 runs in a row."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import SourceHealth
from edgefront_core.settings import Settings
from edgefront_worker.watchdog import check_sources

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


class FakeMailer:
    def __init__(self) -> None:
        self.alerts: list[tuple[str, str, str]] = []
        self.resolutions: list[str] = []

    def alert(self, key: str, subject: str, body: str) -> bool:
        self.alerts.append((key, subject, body))
        return True

    def resolved(self, key: str, subject: str, body: str = "") -> bool:
        self.resolutions.append(key)
        return True


def _row(source: str, ok_ago: timedelta | None, error: str | None = None) -> SourceHealth:
    return SourceHealth(
        source=source,
        last_attempt_at=NOW - timedelta(minutes=1),
        last_success_at=NOW - ok_ago if ok_ago is not None else None,
        last_error_at=NOW - timedelta(minutes=1) if error else None,
        last_error=error,
    )


def test_failing_three_runs_alerts_healthy_resolves_never_run_is_quiet(
    session_factory: sessionmaker[Session],
) -> None:
    settings = Settings()
    with session_scope(session_factory) as s:
        s.add(_row("metar", timedelta(seconds=3 * settings.metar_poll_seconds + 60), "HTTP 503"))
        s.add(_row("cli", timedelta(minutes=2)))
        s.add(_row("forecast", None, "timeout"))  # attempted, never succeeded
        # dsm_nws, models, ...: no row at all → never attempted → no alert
    mailer = FakeMailer()
    failing = check_sources(session_factory, mailer, settings, now=NOW)  # type: ignore[arg-type]
    assert failing == ["metar", "forecast"]
    keys = [a[0] for a in mailer.alerts]
    assert keys == ["source_metar", "source_forecast"]
    metar_body = mailer.alerts[0][2]
    assert "at least 3 runs in a row failed" in metar_body
    assert "HTTP 503" in metar_body
    assert "source_cli" in mailer.resolutions


def test_hfmetar_emails_after_30_minutes_without_new_readings() -> None:
    from edgefront_worker.hfmetar import HfmetarIngest

    mailer = FakeMailer()
    clock = {"t": NOW}
    ing = HfmetarIngest(
        client=None,  # type: ignore[arg-type]
        base_url="https://ldm.example.org",
        token="t",  # noqa: S106 - a test value
        now=lambda: clock["t"],
        mailer=mailer,  # type: ignore[arg-type]
        email_stale_minutes=30,
    )
    ing._email_stale(NOW - timedelta(minutes=20))
    assert mailer.alerts == []
    ing._email_stale(NOW - timedelta(minutes=31))
    assert [a[0] for a in mailer.alerts] == ["hf_no_new_readings"]
    assert "since 11:29Z" in mailer.alerts[0][2]
    ing._email_stale(NOW - timedelta(minutes=2))
    # resolved() is called on every healthy run; the real mailer only emails if an alert was open
    assert mailer.resolutions[-1] == "hf_no_new_readings"
