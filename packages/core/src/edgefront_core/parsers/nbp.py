"""NBM NBP bulletin (`blend_nbptx.tHHz`): probabilistic max/min temperature (v3 Phase 14).

Per station, every 12 hours out to ~10 days, the 12-hour maximum (columns at 00 UTC: NBM's
*daytime* max) and minimum (12 UTC: the overnight min):

    UTC    12| 00  12| 00 ...
    FHR    24| 36  48| 60 ...
    TXNMN  58| 66  42| 53 ...     mean            TXNSD   3|  3   3| ...   standard deviation
    TXNP1  54| 61  37| 49 ...     10th percentile  (P2 25th, P5 50th, P7 75th, P9 90th)

Values are right-aligned under the UTC hour of their column, so each value is read at that
column's position (the "|" day separators are layout only). A column whose cells are blank is
left out; nothing is filled in. Checked on the 2026-12-05 12Z bulletin (KDFW, KLAX, KNYC).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

_HEADER = re.compile(
    r"^ (?P<sid>[A-Z0-9]{3,5})\s+NBM\s+NBP GUIDANCE\s+(?P<d>\d\d/\d\d/\d{4})\s+(?P<t>\d{4}) UTC"
)
ROWS = {
    "TXNMN": "mean",
    "TXNSD": "sd",
    "TXNP1": "p10",
    "TXNP2": "p25",
    "TXNP5": "p50",
    "TXNP7": "p75",
    "TXNP9": "p90",
}


class NbpDecodeError(ValueError):
    pass


@dataclass(frozen=True)
class NbpPeriod:
    valid_end: datetime  # end of the 12-hour period (UTC)
    kind: str  # "max" (00 UTC column: daytime max) or "min" (12 UTC column)
    fhr: int
    mean: int | None
    sd: int | None
    p10: int | None
    p25: int | None
    p50: int | None
    p75: int | None
    p90: int | None


@dataclass(frozen=True)
class NbpStation:
    station_id: str
    cycle: datetime
    periods: list[NbpPeriod]


def split_blocks(text: str) -> dict[str, list[str]]:
    blocks: dict[str, list[str]] = {}
    cur: list[str] | None = None
    for line in text.splitlines():
        m = _HEADER.match(line)
        if m:
            cur = [line] if m.group("sid") not in blocks else None
            if cur is not None:
                blocks[m.group("sid")] = cur
            continue
        if cur is not None:
            cur.append(line)
    return blocks


def _cell(line: str, end: int) -> int | None:
    s = line[max(0, end - 3) : end].replace("|", " ").strip()
    if not s:
        return None
    if not re.fullmatch(r"-?\d+", s):
        raise NbpDecodeError(f"bad cell {s!r}")
    return int(s)


def decode_block(lines: list[str]) -> NbpStation:
    m = _HEADER.match(lines[0])
    if not m:
        raise NbpDecodeError("no header")
    cycle = datetime.strptime(f"{m.group('d')} {m.group('t')}", "%m/%d/%Y %H%M").replace(tzinfo=UTC)
    rows = {ln[:7].strip(): ln for ln in lines[1:] if ln[:7].strip()}
    utc, fhr = rows.get("UTC"), rows.get("FHR")
    if not utc or not fhr:
        raise NbpDecodeError("no UTC/FHR rows")
    ends = [mm.end() for mm in re.finditer(r"\d+", utc[7:])]
    ends = [e + 7 for e in ends]
    periods = []
    for end in ends:
        hour = _cell(utc, end)
        fh = _cell(fhr, end)
        if hour is None or fh is None:
            continue
        valid = cycle + timedelta(hours=fh)
        if valid.hour != hour:
            raise NbpDecodeError(f"FHR {fh} is {valid:%H}Z, column says {hour:02d}Z")
        if hour not in (0, 12):
            raise NbpDecodeError(f"unexpected period end {hour:02d}Z")
        vals = {
            name: _cell(rows[label], end) if label in rows else None for label, name in ROWS.items()
        }
        if all(v is None for v in vals.values()):
            continue
        periods.append(NbpPeriod(valid, "max" if hour == 0 else "min", fh, **vals))
    if not periods:
        raise NbpDecodeError("no periods")
    return NbpStation(m.group("sid"), cycle, periods)


def decode_bulletin(text: str, ids: list[str]) -> tuple[dict[str, NbpStation], dict[str, str]]:
    blocks = split_blocks(text)
    ok: dict[str, NbpStation] = {}
    errors: dict[str, str] = {}
    for sid in ids:
        if sid not in blocks:
            continue
        try:
            ok[sid] = decode_block(blocks[sid])
        except NbpDecodeError as e:
            errors[sid] = str(e)
    return ok, errors
