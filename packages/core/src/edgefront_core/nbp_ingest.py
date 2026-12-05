"""v3 Phase 14: NBM NBP bulletin ingest (probabilistic max/min) from NOMADS.

Each poll: the newest of the 00/06/12/18 UTC cycles that exists upstream; if we don't have it
yet, download the bulletin (~27 MB, every NBM station) and keep only our stations' blocks. Rows
older than KEEP_DAYS are pruned. Same client, User-Agent and retry rules as the other NOMADS
text products (model_text_ingest).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.http import get_with_retry
from edgefront_core.model_text_ingest import NOMADS, exists
from edgefront_core.models import NbmPercentile, Station
from edgefront_core.parsers.nbp import NbpStation, decode_bulletin
from edgefront_core.source_health import record_failure, record_success
from edgefront_core.timeutil import as_utc

log = logging.getLogger("edgefront.nbp")

SOURCE = "nbm_nbp"
KEEP_DAYS = 120
CYCLE_HOURS = (0, 6, 12, 18)


def nbp_url(cycle: datetime) -> str:
    d, hh = cycle.strftime("%Y%m%d"), cycle.strftime("%H")
    return f"{NOMADS}/blend/prod/blend.{d}/{hh}/text/blend_nbptx.t{hh}z"


def candidate_cycles(now: datetime) -> list[datetime]:
    """The last four 6-hourly cycles, newest first."""
    six = now.replace(minute=0, second=0, microsecond=0)
    six = six.replace(hour=six.hour - six.hour % 6)
    return [six - timedelta(hours=6 * k) for k in range(4)]


def store(s: Session, blocks: dict[str, NbpStation], fetched_at: datetime) -> int:
    n = 0
    for sid, b in blocks.items():
        s.execute(
            delete(NbmPercentile).where(
                NbmPercentile.station_id == sid, NbmPercentile.cycle_time == b.cycle
            )
        )
        for p in b.periods:
            s.add(
                NbmPercentile(
                    station_id=sid, cycle_time=b.cycle, valid_end=p.valid_end, kind=p.kind,
                    fhr=p.fhr, mean_f=p.mean, sd_f=p.sd, p10_f=p.p10, p25_f=p.p25,
                    p50_f=p.p50, p75_f=p.p75, p90_f=p.p90, fetched_at=fetched_at,
                )
            )  # fmt: skip
            n += 1
    return n


@dataclass
class NbpResult:
    cycle: datetime | None = None
    status: str = "up_to_date"  # up_to_date | no_cycle | stored
    rows: int = 0
    bytes: int = 0
    missing: list[str] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)


def run_nbp_ingest(
    factory: sessionmaker[Session],
    client: httpx.Client,
    now: datetime,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> NbpResult:
    res = NbpResult()
    try:
        with session_scope(factory) as s:
            ids = list(s.scalars(select(Station.id).where(Station.active).order_by(Station.id)))
            have = {
                as_utc(c)
                for c in s.scalars(select(NbmPercentile.cycle_time).distinct())
                if c is not None
            }
        for cycle in candidate_cycles(now):
            if cycle in have:
                res.cycle = cycle
                break
            if not exists(client, nbp_url(cycle), sleep):
                continue
            r = get_with_retry(client, nbp_url(cycle), sleep=sleep)
            r.raise_for_status()
            res.cycle, res.bytes = cycle, len(r.content)
            blocks, res.errors = decode_bulletin(r.content.decode("ascii", errors="replace"), ids)
            res.missing = [i for i in ids if i not in blocks and i not in res.errors]
            with session_scope(factory) as s:
                res.rows = store(s, blocks, now)
            res.status = "stored"
            break
        else:
            res.status = "no_cycle"
        with session_scope(factory) as s:
            s.execute(
                delete(NbmPercentile).where(
                    NbmPercentile.cycle_time < now - timedelta(days=KEEP_DAYS)
                )
            )
            latest = s.scalar(select(func.max(NbmPercentile.cycle_time)))
            notes = f"cycle {res.cycle:%Y-%m-%d %HZ}" if res.cycle else "no cycle yet"
            if res.missing or res.errors:
                notes += f"; missing {res.missing}; failed {sorted(res.errors)}"
            record_success(
                s, SOURCE, now, last_item_time=as_utc(latest) if latest else None, notes=notes
            )
    except Exception as exc:
        log.exception("nbp ingest failed", extra={"source": SOURCE})
        with session_scope(factory) as s:
            record_failure(s, SOURCE, now, f"{type(exc).__name__}: {exc}")
        raise
    log.info(
        "nbp ingest",
        extra={"source": SOURCE, "status": res.status, "count_new": res.rows, "bytes": res.bytes},
    )
    return res
