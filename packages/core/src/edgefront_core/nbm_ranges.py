"""v3 Phase 14: chance of each 2 °F range, computed by EdgeFront from NBM NBP percentiles.

NBP gives five percentiles (10/25/50/75/90th) plus a mean and standard deviation for each
12-hour max/min. We build one distribution from them:

- between the 10th and 90th percentile: a straight line through the five percentiles (the CDF);
- below the 10th / above the 90th: a normal tail with NBM's own standard deviation, joined so
  the CDF is continuous (F(p10) = 0.10, F(p90) = 0.90).

A reported value is a whole °F, so the range "66-67" is the chance the value is 66 or 67,
i.e. the continuous value in [65.5, 67.5). The first and last ranges are open ("≤ 59", "≥ 76"),
so the chances always sum to 100 %. Shown as "NBM model probability, computed by EdgeFront from
NBM percentiles". It is NBM's distribution, not ours, and never a recommendation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Z10 = -1.2815515655446004  # Φ⁻¹(0.10)
Z90 = 1.2815515655446004
QUANTS = (0.10, 0.25, 0.50, 0.75, 0.90)


def _phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


@dataclass(frozen=True)
class Percentiles:
    p10: float
    p25: float
    p50: float
    p75: float
    p90: float
    sd: float | None

    def knots(self) -> list[tuple[float, float]]:
        return list(zip((self.p10, self.p25, self.p50, self.p75, self.p90), QUANTS, strict=True))


def cdf(p: Percentiles, x: float) -> float:
    k = p.knots()
    sigma = max(1.0, p.sd or 1.0)
    if x < k[0][0]:
        return _phi(Z10 + (x - k[0][0]) / sigma)
    if x >= k[-1][0]:
        return _phi(Z90 + (x - k[-1][0]) / sigma)
    # the last knot at or below x, then interpolate towards the next higher value
    i = max(j for j, (v, _) in enumerate(k) if v <= x)
    v0, q0 = k[i]
    nxt = next(((v, q) for v, q in k[i + 1 :] if v > v0), None)
    if nxt is None:
        return q0
    v1, q1 = nxt
    return q0 + (q1 - q0) * (x - v0) / (v1 - v0)


@dataclass(frozen=True)
class RangeChance:
    lo: int | None  # None: open below ("≤ hi")
    hi: int | None  # None: open above ("≥ lo")
    percent: int


def _largest_remainder(raw: list[float]) -> list[int]:
    floors = [math.floor(r) for r in raw]
    short = 100 - sum(floors)
    order = sorted(range(len(raw)), key=lambda i: raw[i] - floors[i], reverse=True)
    for i in order[:short]:
        floors[i] += 1
    return floors


def range_chances(p: Percentiles, *, min_percent: float = 1.0) -> list[RangeChance]:
    """2 °F ranges starting on even numbers (like the market brackets), from the first range
    with ≥ `min_percent` to the last; everything outside goes into the two open ends."""
    if not (p.p10 <= p.p25 <= p.p50 <= p.p75 <= p.p90):
        raise ValueError("percentiles out of order")
    lo_b = (math.floor(p.p10 - 6)) // 2 * 2
    hi_b = (math.ceil(p.p90 + 6)) // 2 * 2
    bins = [(b, cdf(p, b + 1.5) - cdf(p, b - 0.5)) for b in range(lo_b, hi_b + 2, 2)]
    keep = [i for i, (_, m) in enumerate(bins) if m * 100 >= min_percent]
    first, last = (keep[0], keep[-1]) if keep else (len(bins) // 2, len(bins) // 2)
    first = max(first, 1)  # always leave an open range at each end
    last = min(last, len(bins) - 2)
    below = cdf(p, bins[first][0] - 0.5)
    above = 1 - cdf(p, bins[last][0] + 1.5)
    shown = [(b, m) for b, m in bins[first : last + 1]]
    raw = [below * 100] + [m * 100 for _, m in shown] + [above * 100]
    pct = _largest_remainder(raw)
    out = [RangeChance(None, bins[first][0] - 1, pct[0])]
    out += [RangeChance(b, b + 1, pct[i + 1]) for i, (b, _) in enumerate(shown)]
    out.append(RangeChance(bins[last][0] + 2, None, pct[-1]))
    return out
