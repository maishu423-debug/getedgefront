"""v3 Phase 14: one-time NBM backfill of `forecast_dailies` for 90 days (owner 2026-12-05, Q3).

For each of the last BACKFILL_DAYS days, the 12 UTC NBM run exactly as the live ingest builds it
(NBH hourly, then NBS 3-hourly beyond NBH's last hour; `model_text_ingest.merge_tail`), from the
public NBM archive on AWS. Only the daily highs/lows are kept (`forecast_archive.series_days`,
the same rule as live runs); the raw bulletins are never stored. Resumable: a day whose 12 UTC
run is already in `forecast_dailies` is skipped. Download time, bytes and rows are recorded on
/status (source "nbm_backfill").
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.forecast_archive import _basis, _write, series_days
from edgefront_core.http import get_with_retry
from edgefront_core.model_text_ingest import merge_tail
from edgefront_core.models import ForecastDaily, SourceHealth, Station
from edgefront_core.parsers.model_text import decode_bulletin
from edgefront_core.source_health import record_failure, record_success

log = logging.getLogger("edgefront.nbm_backfill")

SOURCE = "nbm_backfill"
ARCHIVE = "https://noaa-nbm-grib2-pds.s3.amazonaws.com"
BACKFILL_DAYS = 90
CYCLE_HOUR = 12


def archive_url(product: str, cycle: datetime) -> str:
    d, hh = cycle.strftime("%Y%m%d"), cycle.strftime("%H")
    return f"{ARCHIVE}/blend.{d}/{hh}/text/blend_{product}tx.t{hh}z"


@dataclass
class BackfillResult:
    days_done: int = 0
    days_skipped: int = 0
    days_missing: list[str] = field(default_factory=list)
    rows: int = 0
    bytes: int = 0
    seconds: float = 0.0


def already_done(factory: sessionmaker[Session]) -> bool:
    with session_scope(factory) as s:
        h = s.get(SourceHealth, SOURCE)
        return bool(h and h.last_success_at and (h.notes or "").startswith("complete"))


def run_nbm_backfill(
    factory: sessionmaker[Session],
    client: httpx.Client,
    now: datetime,
    *,
    days: int = BACKFILL_DAYS,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> BackfillResult:
    res = BackfillResult()
    t0 = clock()
    try:
        with session_scope(factory) as s:
            stations = {st.id: st for st in s.scalars(select(Station).where(Station.active))}
            for st in stations.values():
                s.expunge(st)
            done = {
                c.replace(tzinfo=UTC) if c.tzinfo is None else c
                for c in s.scalars(
                    select(ForecastDaily.issued_at).where(ForecastDaily.source == "nbm").distinct()
                )
            }
        ids = sorted(stations)
        today = now.replace(hour=CYCLE_HOUR, minute=0, second=0, microsecond=0)
        for k in range(days, 0, -1):
            cycle = today - timedelta(days=k)
            if cycle in done:
                res.days_skipped += 1
                continue
            texts: dict[str, str] = {}
            for product in ("nbh", "nbs"):
                r = get_with_retry(client, archive_url(product, cycle), sleep=sleep)
                if r.status_code in (403, 404):
                    break
                r.raise_for_status()
                res.bytes += len(r.content)
                texts[product] = r.content.decode("ascii", errors="replace")
            if len(texts) < 2:
                res.days_missing.append(f"{cycle:%Y-%m-%d}")
                continue
            nbh, _ = decode_bulletin(texts["nbh"], ids)
            nbs, _ = decode_bulletin(texts["nbs"], ids)
            del texts
            with session_scope(factory) as s:
                for sid in ids:
                    series = merge_tail(nbh.get(sid), nbs.get(sid))
                    pts = [
                        (v.valid_time, float(v.value))
                        for v in series
                        if v.variable == "temp" and v.value is not None and v.native_unit == "degF"
                    ]
                    st = stations[sid]
                    res.rows += _write(
                        s, st, "nbm", cycle, series_days(pts, st.tz, _basis(st)), now
                    )
            res.days_done += 1
            if res.days_done % 10 == 0:
                log.info(
                    "nbm backfill progress",
                    extra={
                        "source": SOURCE,
                        "days": res.days_done,
                        "count_new": res.rows,
                        "bytes": res.bytes,
                    },
                )
        res.seconds = round(clock() - t0, 1)
        with session_scope(factory) as s:
            record_success(
                s, SOURCE, now,
                notes=(
                    f"complete: {res.days_done} days added, {res.days_skipped} already there, "
                    f"{len(res.days_missing)} missing upstream {res.days_missing[:5]}; "
                    f"{res.rows} rows; {res.bytes / 1e9:.2f} GB downloaded in {res.seconds:.0f} s"
                ),
            )  # fmt: skip
    except Exception as exc:
        log.exception("nbm backfill failed", extra={"source": SOURCE})
        with session_scope(factory) as s:
            record_failure(
                s, SOURCE, now, f"{type(exc).__name__}: {exc} (after {res.days_done} days)"
            )
        raise
    log.info(
        "nbm backfill",
        extra={
            "source": SOURCE,
            "days": res.days_done,
            "count_new": res.rows,
            "bytes": res.bytes,
            "seconds": res.seconds,
        },
    )
    return res
