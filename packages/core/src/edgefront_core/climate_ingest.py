"""v3 Phase 13: climate history and normals from RCC-ACIS (data.rcc-acis.org, public, no key).

Per station, `climate_source` is the ACIS id: the NWS threaded record ("NYCthr", which matches
the CLI's records, checked in docs/phase13-plan.md) where one exists, else the ICAO.

- History: daily max/min temperature, precipitation and snowfall since the record began. The
  first run for a station backfills everything; later runs re-read the last RECENT_DAYS days,
  which ACIS still revises.
- Normals: NCEI 1991-2020 daily normals, read once a year (a leap year, so Feb 29 is included).

Values are stored as published: "M" (missing) and "S" (in a later total) are NULL, "T" (trace)
is 0 with the trace flag, and an "A" (multi-day accumulation) is NULL: it is not a daily value.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import ClimateDaily, ClimateNormal, CliProduct, Station
from edgefront_core.source_health import record_failure, record_success

log = logging.getLogger("edgefront.climate")

SOURCE = "climate"
ACIS_URL = "https://data.rcc-acis.org/StnData"
RECENT_DAYS = 45
NORMALS_YEAR = 2024  # a leap year: the request returns all 366 calendar days
FIELDS = ("max_f", "min_f", "precip_in", "precip_trace", "snow_in", "snow_trace")


class AcisError(RuntimeError):
    pass


NO_DATA = "no data available"  # ACIS's answer for a valid id with nothing in the range


def _check(body: dict[str, Any]) -> bool:
    """False when ACIS has nothing for the range (e.g. KBKF normals); raises on other errors."""
    if "error" not in body:
        return True
    if str(body["error"]).strip().lower() == NO_DATA:
        return False
    raise AcisError(str(body["error"]))


# ---------------------------------------------------------------- parsing


@dataclass(frozen=True)
class Value:
    number: Decimal | None
    trace: bool = False


def parse_value(raw: object) -> Value:
    """One ACIS daily value: "52", "-3", "0.25", "T", "M", "S", "1.20A" (accumulated)."""
    s = str(raw).strip()
    if s in ("", "M", "S") or s.endswith("A"):
        return Value(None)
    if s == "T":
        return Value(Decimal(0), trace=True)
    try:
        return Value(Decimal(s))
    except InvalidOperation:
        return Value(None)


def _int(v: Value) -> int | None:
    return None if v.number is None else int(v.number)


@dataclass
class DayRow:
    day: date
    max_f: int | None
    min_f: int | None
    precip_in: Decimal | None
    precip_trace: bool
    snow_in: Decimal | None
    snow_trace: bool

    def values(self) -> dict[str, Any]:
        return {f: getattr(self, f) for f in FIELDS}


def parse_history(body: dict[str, Any]) -> list[DayRow]:
    if not _check(body):
        return []
    out = []
    for rec in body.get("data", []):
        day = date.fromisoformat(rec[0])
        mx, mn, pc, sn = (parse_value(x) for x in rec[1:5])
        if mx.number is None and mn.number is None and pc.number is None and sn.number is None:
            continue  # nothing published for the day: no row
        out.append(DayRow(day, _int(mx), _int(mn), pc.number, pc.trace, sn.number, sn.trace))
    return out


def parse_normals(
    body: dict[str, Any],
) -> list[tuple[int, int, int | None, int | None, Decimal | None]]:
    if not _check(body):
        return []
    out = []
    for rec in body.get("data", []):
        d = date.fromisoformat(rec[0])
        mx, mn, pc = (parse_value(x) for x in rec[1:4])
        if mx.number is None and mn.number is None:
            continue
        out.append((d.month, d.day, _int(mx), _int(mn), pc.number))
    return out


# ---------------------------------------------------------------- fetch


def _post(
    client: httpx.Client, payload: dict[str, Any], sleep: Callable[[float], None]
) -> dict[str, Any]:
    last = ""
    for attempt in range(4):
        try:
            r = client.post(ACIS_URL, json=payload)
            if r.status_code < 500:
                r.raise_for_status()
                body = r.json()
                if not isinstance(body, dict):
                    raise AcisError("acis: expected a JSON object")
                return body
            last = f"HTTP {r.status_code}"
        except httpx.TransportError as exc:
            last = f"{type(exc).__name__}: {exc}"
        sleep(2.0 * 2**attempt)
    raise AcisError(f"acis unavailable: {last}")


def fetch_history(
    client: httpx.Client, sid: str, start: date | str, end: date, *, sleep: Callable[[float], None]
) -> list[DayRow]:
    body = _post(
        client,
        {
            "sid": sid,
            "sdate": start if isinstance(start, str) else start.isoformat(),
            "edate": end.isoformat(),
            "elems": [{"name": "maxt"}, {"name": "mint"}, {"name": "pcpn"}, {"name": "snow"}],
        },
        sleep,
    )
    return parse_history(body)


def fetch_normals(
    client: httpx.Client, sid: str, *, sleep: Callable[[float], None]
) -> list[tuple[int, int, int | None, int | None, Decimal | None]]:
    body = _post(
        client,
        {
            "sid": sid,
            "sdate": f"{NORMALS_YEAR}-01-01",
            "edate": f"{NORMALS_YEAR}-12-31",
            "elems": [
                {"name": "maxt", "normal": "1"},
                {"name": "mint", "normal": "1"},
                {"name": "pcpn", "normal": "1"},
            ],
        },
        sleep,
    )
    return parse_normals(body)


# ---------------------------------------------------------------- store


@dataclass
class StoreResult:
    new: int = 0
    changed: int = 0
    same: int = 0


def store_history(
    session: Session, station_id: str, sid: str, rows: Sequence[DayRow], now: datetime
) -> StoreResult:
    res = StoreResult()
    if not rows:
        return res
    lo, hi = min(r.day for r in rows), max(r.day for r in rows)
    existing = {
        e.date: e
        for e in session.scalars(
            select(ClimateDaily).where(
                ClimateDaily.station_id == station_id,
                ClimateDaily.date >= lo,
                ClimateDaily.date <= hi,
            )
        )
    }
    new: list[dict[str, Any]] = []
    for r in rows:
        e = existing.get(r.day)
        if e is None:
            new.append(
                {
                    "station_id": station_id,
                    "date": r.day,
                    **r.values(),
                    "source_sid": sid,
                    "updated_at": now,
                }
            )
            continue
        vals = r.values()
        if any(_differs(getattr(e, f), v) for f, v in vals.items()) or e.source_sid != sid:
            for f, v in vals.items():
                setattr(e, f, v)
            e.source_sid = sid
            e.updated_at = now
            res.changed += 1
        else:
            res.same += 1
    for i in range(0, len(new), 5000):
        session.execute(insert(ClimateDaily), new[i : i + 5000])
    res.new = len(new)
    return res


def _differs(a: object, b: object) -> bool:
    if isinstance(a, Decimal) or isinstance(b, Decimal):
        return (None if a is None else Decimal(str(a))) != (None if b is None else Decimal(str(b)))
    return a != b


def store_normals(
    session: Session,
    station_id: str,
    sid: str,
    rows: Sequence[tuple[int, int, int | None, int | None, Decimal | None]],
    now: datetime,
) -> int:
    existing = {
        (n.month, n.day): n
        for n in session.scalars(
            select(ClimateNormal).where(ClimateNormal.station_id == station_id)
        )
    }
    for m, d, mx, mn, pc in rows:
        n = existing.get((m, d))
        if n is None:
            session.add(
                ClimateNormal(
                    station_id=station_id, month=m, day=d, max_f=mx, min_f=mn, precip_in=pc,
                    source_sid=sid, updated_at=now,
                )
            )  # fmt: skip
        else:
            n.max_f, n.min_f, n.precip_in, n.source_sid, n.updated_at = mx, mn, pc, sid, now
    return len(rows)


# ---------------------------------------------------------------- run


@dataclass
class ClimateResult:
    stations: int = 0
    backfilled: list[str] = field(default_factory=list)
    new: int = 0
    changed: int = 0
    normals: int = 0
    errors: list[str] = field(default_factory=list)
    normal_diffs: list[str] = field(default_factory=list)


def run_climate_ingest(
    factory: sessionmaker[Session],
    client: httpx.Client,
    now: datetime,
    *,
    sleep: Callable[[float], None] = time.sleep,
    pause: float = 1.0,
) -> ClimateResult:
    """One pass over the settlement stations. A station that fails is logged and skipped; the
    run is recorded as failed only when every station failed."""
    res = ClimateResult()
    today = now.date()
    with session_scope(factory) as s:
        todo = [
            (st.id, st.climate_source)
            for st in s.scalars(select(Station).where(Station.active).order_by(Station.id))
            if st.climate_source
        ]
        have = dict(
            s.execute(
                select(ClimateDaily.station_id, func.count()).group_by(ClimateDaily.station_id)
            ).all()
        )
        normals = dict(
            s.execute(
                select(ClimateNormal.station_id, func.max(ClimateNormal.updated_at)).group_by(
                    ClimateNormal.station_id
                )
            ).all()
        )
    for station_id, sid in todo:
        res.stations += 1
        try:
            full = not have.get(station_id)
            start: date | str = "por" if full else today - timedelta(days=RECENT_DAYS)
            rows = fetch_history(client, sid, start, today, sleep=sleep)
            # normals: on the first run, yearly after that; a station with none published (KBKF)
            # is asked again on the 1st of each month, not every day
            if station_id in normals:
                need_normals = _older_than_a_year(normals[station_id], now)
            else:
                need_normals = full or today.day == 1
            nrows = fetch_normals(client, sid, sleep=sleep) if need_normals else []
            with session_scope(factory) as s:
                st = store_history(s, station_id, sid, rows, now)
                if nrows:
                    res.normals += store_normals(s, station_id, sid, nrows, now)
            res.new += st.new
            res.changed += st.changed
            if full:
                res.backfilled.append(station_id)
        except Exception as exc:
            res.errors.append(f"{station_id} ({sid}): {type(exc).__name__}: {exc}"[:300])
            log.warning(
                "climate station failed",
                extra={"source": SOURCE, "station": station_id, "error": str(exc)[:300]},
            )
        sleep(pause)
    with session_scope(factory) as s:
        res.normal_diffs = normal_differences(s, today - timedelta(days=1))
    if res.normal_diffs:
        log.warning(
            "CLI and RCC-ACIS normals differ by 2 F or more",
            extra={"source": SOURCE, "differences": res.normal_diffs},
        )
    notes = f"stations {res.stations}, new {res.new}, changed {res.changed}, normals {res.normals}"
    if res.backfilled:
        notes += f", backfilled {', '.join(res.backfilled)}"
    if res.normal_diffs:
        notes += f", normals differ: {'; '.join(res.normal_diffs)}"
    with session_scope(factory) as s:
        if res.errors and len(res.errors) == res.stations:
            record_failure(s, SOURCE, now, "; ".join(res.errors)[:2000])
        else:
            record_success(s, SOURCE, now, notes=notes)
            if res.errors:
                record_failure(s, SOURCE, now, "; ".join(res.errors)[:2000])
    log.info(
        "climate ingest",
        extra={
            "source": SOURCE,
            "stations": res.stations,
            "count_new": res.new,
            "count_changed": res.changed,
            "errors": len(res.errors),
        },
    )
    return res


NORMAL_DIFF_F = 2  # owner 2026-12-05: log a day where the CLI and RCC-ACIS normals differ by >= 2


def normal_differences(session: Session, day: date) -> list[str]:
    """Stations whose CLI for `day` prints a normal that differs from the stored RCC-ACIS normal
    by NORMAL_DIFF_F or more, e.g. "KDFW 2026-12-04 high CLI 63 / RCC-ACIS 60"."""
    out: list[str] = []
    seen: set[str] = set()
    rows = session.execute(
        select(CliProduct.station_id, CliProduct.normal_high_f, CliProduct.normal_low_f)
        .where(CliProduct.climate_date == day)
        .order_by(CliProduct.station_id, CliProduct.issued_at.desc())
    ).all()
    for sid, cli_hi, cli_lo in rows:
        if sid in seen or (cli_hi is None and cli_lo is None):
            continue
        seen.add(sid)  # the latest CLI for the day only
        n = session.get(ClimateNormal, (sid, day.month, day.day))
        if n is None:
            continue
        for kind, cli, acis in (("high", cli_hi, n.max_f), ("low", cli_lo, n.min_f)):
            if cli is not None and acis is not None and abs(cli - acis) >= NORMAL_DIFF_F:
                out.append(f"{sid} {day.isoformat()} {kind} CLI {cli} / RCC-ACIS {acis}")
    return out


def _older_than_a_year(at: datetime, now: datetime) -> bool:
    at = at if at.tzinfo else at.replace(tzinfo=now.tzinfo)
    return now - at > timedelta(days=365)
