"""The e2e test data at every time of day (owner, 2026-12-05: stop time-of-day CI failures).

The e2e seed is built relative to "now", so a rule that holds at most minutes can fail when CI
happens to run at the wrong one (twice so far: no hourly METAR before ~00:53 local; a :53 METAR
with a different wind than the 5-minute readings). This seeds one database at ~60 times spread
over hours AND minutes, plus known edges, and checks, through the same API code the pages use,
what the e2e tests rely on. Every failing time is reported at once.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_api import nearby_api, services
from edgefront_core import db, e2e_seed, settings
from edgefront_core.db import session_scope
from edgefront_core.hf_store import hf_day_summary
from edgefront_core.models import HfObservation, Station
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed
from edgefront_core.settings import Settings
from edgefront_core.timeutil import as_utc

CFG = Settings(_env_file=None, app_env="test")
CST = timedelta(hours=-6)
CI = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "ci.yml"
TEST_RUN = timedelta(minutes=7)  # the e2e tests read the data up to ~7 min after the seed


def cst_minutes(t: datetime) -> int:
    local = t + CST
    return local.hour * 60 + local.minute


def in_guard(t: datetime) -> bool:
    """CI waits out 23:45-00:12 CST before seeding (ci.yml, e2e-midnight-guard)."""
    m = cst_minutes(t)
    return m >= 23 * 60 + 45 or m < 12


def test_ci_keeps_the_midnight_guard() -> None:
    text = CI.read_text(encoding="utf-8")
    assert "e2e-midnight-guard" in text
    assert '"$m" -ge 1425 ] || [ "$m" -lt 12' in text  # 23:45 .. 00:12 CST, as in_guard()


def sweep_times() -> list[datetime]:
    start = datetime(2026, 12, 5, 0, 3, tzinfo=UTC)
    times = [start + timedelta(minutes=37 * k) for k in range(48)]  # ~30 h, 48 different minutes
    for h in (0, 6, 12, 18):  # the minutes after each :53 METAR, at several hours
        times += [datetime(2026, 12, 5, h, m, tzinfo=UTC) for m in (54, 56, 58)]
    lst_midnight = datetime(2026, 12, 6, 6, 0, tzinfo=UTC)  # 00:00 CST
    times += [lst_midnight + timedelta(minutes=m) for m in (1, 30, 89, 91, 120)]
    times += [
        datetime(2027, 3, 14, 8, 30, tzinfo=UTC),  # US DST starts (2 AM CST -> 3 AM CDT)
        datetime(2026, 11, 1, 7, 30, tzinfo=UTC),  # US DST ends
        datetime(2027, 1, 1, 6, 20, tzinfo=UTC),  # new year, just after CST midnight
        datetime(2027, 3, 1, 15, 10, tzinfo=UTC),  # first of a month
    ]
    return sorted(set(times))


def check(s: Session, now: datetime) -> list[str]:
    bad: list[str] = []
    dfw = s.get(Station, "KDFW")
    assert dfw is not None
    # Nearby (premium.spec "Nearby stations" + "live map, nearby"): KDTO upwind first, the notice
    nb = nearby_api.station_nearby(s, dfw, now)
    first = next((x for x in nb.stations if not x.is_settlement), None)
    if first is None or first.station_id != "KDTO" or not first.upwind:
        bad.append(f"first neighbour {first.station_id if first else None} (want KDTO, upwind)")
    if nb.notice is None or not nb.notice.text.startswith("KDTO dropped"):
        bad.append(f"notice {nb.notice.text if nb.notice else None!r}")
    # "5-MIN cards": a highest hourly METAR today, except in the first 90 min of the CST day
    lst_minutes = cst_minutes(now)
    cur = services.current(s, dfw, now, CFG)
    if lst_minutes >= 90 and cur.high_so_far is None:
        bad.append(f"no METAR high so far at {lst_minutes} min into the CST day")
    # "1 reading excluded (QC)" in KDFW's day so far
    start, end = nearby_api._day(dfw, now)
    rows = s.scalars(
        select(HfObservation).where(
            HfObservation.station_id == "KDFW",
            HfObservation.observed_at >= start,
            HfObservation.observed_at <= now,
        )
    ).all()
    qc = hf_day_summary(rows, start, end).excluded_qc_count
    if qc != 1:
        bad.append(f"{qc} QC-excluded readings today (want 1)")
    # fresh vs stale (30 min): KDFW fresh, KSEA delayed
    for sid, stale in (("KDFW", False), ("KSEA", True)):
        newest = s.scalar(
            select(HfObservation.observed_at)
            .where(HfObservation.station_id == sid)
            .order_by(HfObservation.observed_at.desc())
            .limit(1)
        )
        age = None if newest is None else now - as_utc(newest)
        if age is None or (age > timedelta(minutes=30)) != stale:
            bad.append(f"{sid} age {age} (want {'stale' if stale else 'fresh'})")
    return bad


def test_e2e_seed_holds_at_every_time_of_day(
    db_url: str, session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    with session_scope(session_factory) as s:
        seed(s, load_registry())
    monkeypatch.setenv("DATABASE_URL", db_url)
    failures: dict[str, list[str]] = {}
    checked = 0
    for seeded_at in sweep_times():
        if in_guard(seeded_at):
            continue  # CI never seeds here
        settings.get_settings.cache_clear()
        db.get_engine.cache_clear()
        try:
            e2e_seed.seed_e2e(seeded_at)
        finally:
            settings.get_settings.cache_clear()
            db.get_engine.cache_clear()
        for now in (seeded_at, seeded_at + TEST_RUN):
            with session_scope(session_factory) as s:
                if bad := check(s, now):
                    failures[f"seeded {seeded_at:%Y-%m-%d %H:%MZ}, read {now:%H:%MZ}"] = bad
        checked += 1
    assert checked >= 55
    assert failures == {}, "\n".join(f"{t}: {'; '.join(b)}" for t, b in failures.items())
