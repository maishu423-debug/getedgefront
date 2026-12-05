"""v3 Phase 14: NBM NBP parser, ingest and the 2 °F range chances."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from core_fixtures import FIXTURES
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import NbmPercentile, SourceHealth
from edgefront_core.nbm_ranges import Percentiles, cdf, range_chances
from edgefront_core.nbp_ingest import candidate_cycles, nbp_url, run_nbp_ingest
from edgefront_core.parsers.nbp import NbpDecodeError, decode_block, decode_bulletin, split_blocks
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed

REPO = Path(__file__).resolve().parents[3]
TEXT = (FIXTURES / "nomads_text" / "blend_nbptx_t12z_20261205_3stations.txt").read_text(
    encoding="ascii"
)


def test_decode_real_blocks() -> None:
    ok, err = decode_bulletin(TEXT, ["KDFW", "KLAX", "KNYC", "KZZZ"])
    assert err == {}
    assert set(ok) == {"KDFW", "KLAX", "KNYC"}
    dfw = ok["KDFW"]
    assert dfw.cycle == datetime(2026, 12, 5, 12, tzinfo=UTC)
    assert len(dfw.periods) == 18
    first, second = dfw.periods[0], dfw.periods[1]
    # the raw bulletin: UTC 12| 00, TXNMN 58| 66, TXNSD 3| 3, TXNP1 54| 61, TXNP9 60| 70
    assert (first.kind, first.valid_end, first.fhr) == (
        "min",
        datetime(2026, 12, 6, 12, tzinfo=UTC),
        24,
    )
    assert (first.mean, first.sd, first.p10, first.p25, first.p50, first.p75, first.p90) == (
        58,
        3,
        54,
        56,
        58,
        60,
        60,
    )
    assert (second.kind, second.valid_end) == ("max", datetime(2026, 12, 7, 0, tzinfo=UTC))
    assert (second.mean, second.p10, second.p50, second.p90) == (66, 61, 67, 70)
    assert dfw.periods[-1].fhr == 228


def test_a_wrong_column_hour_is_an_error_never_a_guess() -> None:
    lines = split_blocks(TEXT)["KDFW"]
    bad = [lines[0], lines[1], lines[2].replace(" 12|", " 13|", 1), *lines[3:]]
    with pytest.raises(NbpDecodeError):
        decode_block(bad)


# ---------------------------------------------------------------- range chances


def test_cdf_passes_through_the_percentiles_and_the_chances_sum_to_100() -> None:
    p = Percentiles(61, 64, 67, 69, 70, 3)
    for v, q in zip((61, 64, 67, 69, 70), (0.10, 0.25, 0.50, 0.75, 0.90), strict=True):
        assert abs(cdf(p, v) - q) < 1e-9
    r = range_chances(p)
    assert sum(x.percent for x in r) == 100
    assert r[0].lo is None and r[-1].hi is None  # open ends  # noqa: PT018
    assert all(x.hi == x.lo + 1 for x in r[1:-1] if x.lo is not None and x.hi is not None)
    assert all(x.lo % 2 == 0 for x in r[1:-1] if x.lo is not None)  # even starts, like brackets


def test_tied_percentiles_and_a_tight_spread() -> None:
    for p in (Percentiles(54, 56, 58, 60, 60, 3), Percentiles(70, 70, 70, 70, 70, 1)):
        r = range_chances(p)
        assert sum(x.percent for x in r) == 100
        assert all(x.percent >= 0 for x in r)
    tight = range_chances(Percentiles(70, 70, 70, 70, 70, 1))
    assert max(tight, key=lambda x: x.percent).lo == 70


def test_out_of_order_percentiles_are_refused() -> None:
    with pytest.raises(ValueError, match="out of order"):
        range_chances(Percentiles(60, 58, 62, 64, 66, 2))


# ---------------------------------------------------------------- ingest


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
    return session_factory


def test_candidate_cycles() -> None:
    assert candidate_cycles(datetime(2026, 12, 5, 14, 20, tzinfo=UTC)) == [
        datetime(2026, 12, 5, h, tzinfo=UTC) for h in (12, 6, 0)
    ] + [datetime(2026, 12, 4, 18, tzinfo=UTC)]


def test_ingest_newest_cycle_once(db: sessionmaker[Session]) -> None:
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(f"{req.method} {req.url}")
        if str(req.url) == nbp_url(datetime(2026, 12, 5, 12, tzinfo=UTC)):
            return httpx.Response(200, content=TEXT.encode() if req.method == "GET" else b"")
        return httpx.Response(404)

    now = datetime(2026, 12, 5, 14, 20, tzinfo=UTC)
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        r = run_nbp_ingest(db, c, now, sleep=lambda _s: None)
    assert (r.status, r.rows) == ("stored", 3 * 18)
    assert "KDFW" not in r.missing
    assert "KBOS" in r.missing  # not in the 3-station fixture
    with session_scope(db) as s:
        assert s.scalar(select(func.count()).select_from(NbmPercentile)) == 54
        h = s.get(SourceHealth, "nbm_nbp")
        assert h is not None
        assert "cycle 2026-12-05 12Z" in (h.notes or "")
    calls.clear()
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        r2 = run_nbp_ingest(db, c, now, sleep=lambda _s: None)
    assert r2.status == "up_to_date"
    assert not any(c.startswith("GET") for c in calls)
