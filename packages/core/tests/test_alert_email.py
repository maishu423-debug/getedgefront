"""Phase 11 B4: operator alert emails, at most one per issue per hour, never raising."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from edgefront_core.alert_email import AlertMailer, mailer_from_env


class Clock:
    def __init__(self) -> None:
        self.t = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t


class Resp:
    def __init__(self, code: int) -> None:
        self.status_code = code


def make(code: int = 200, boom: bool = False) -> tuple[AlertMailer, Clock, list[dict[str, Any]]]:
    sent: list[dict[str, Any]] = []
    clock = Clock()

    def post(url: str, **kw: Any) -> Resp:
        if boom:
            raise OSError("network down")
        sent.append({"url": url, **kw})
        return Resp(code)

    return (
        AlertMailer("re_test", "ops@example.org", "EdgeFront <a@example.org>", clock, post),
        clock,
        sent,
    )


def test_one_email_per_issue_per_hour_then_one_resolved() -> None:
    m, clock, sent = make()
    assert m.alert("source_metar", "METAR is failing", "details")
    clock.t += timedelta(minutes=5)
    assert not m.alert("source_metar", "METAR is failing", "details")  # throttled
    assert m.alert("source_cli", "CLI is failing", "other issue")  # a different issue still goes
    clock.t += timedelta(minutes=56)
    assert m.alert("source_metar", "METAR is failing", "details")  # an hour later: again
    assert m.resolved("source_metar", "METAR is working again")
    assert not m.resolved("source_metar", "METAR is working again")  # only once
    subjects = [s["json"]["subject"] for s in sent]
    assert subjects == [
        "[EdgeFront alert] METAR is failing",
        "[EdgeFront alert] CLI is failing",
        "[EdgeFront alert] METAR is failing",
        "[EdgeFront resolved] METAR is working again",
    ]
    assert sent[0]["json"]["to"] == ["ops@example.org"]
    assert sent[0]["headers"]["Authorization"] == "Bearer re_test"


def test_resolved_without_an_alert_sends_nothing() -> None:
    m, _, sent = make()
    assert not m.resolved("source_metar", "fine")
    assert sent == []


def test_failures_are_logged_never_raised_and_retried_next_run() -> None:
    m, _, _ = make(boom=True)
    assert not m.alert("k", "s", "b")
    m2, _, sent = make(code=500)
    assert not m2.alert("k", "s", "b")
    assert not m2.alert("k", "s", "b")  # not throttled after a failed send: tried again
    assert len(sent) == 2


def test_off_unless_fully_configured() -> None:
    assert mailer_from_env({}) is None
    assert mailer_from_env({"RESEND_API_KEY": "re_x", "ALERT_EMAIL": "a@example.org"}) is None
    full = {"RESEND_API_KEY": "re_x", "ALERT_EMAIL": "a@example.org", "EMAIL_FROM": "b@example.org"}
    assert mailer_from_env(full) is not None
