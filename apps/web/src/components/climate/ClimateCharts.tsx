"use client";

/**
 * v3 Phase 13 (Premium): the Climate page charts (design Climate.dc.html). Layout, copy and
 * colours from the design; every number from /api/premium/stations/{id}/climate.
 *
 * Each chart has a text summary or a table. Free and signed-out visitors get the locked teaser:
 * grey placeholders only, and no request to /api/premium/*.
 */
import Link from "next/link";
import { useState } from "react";

import { usePremiumData, usePremiumTier } from "@/lib/premium/client";
import type { ClimateChartsResponse, GlanceDay } from "@/lib/premium/types";

import { TrialButton } from "../billing/TrialButton";
import { Skeleton, UpstreamDown } from "../states";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]; // prettier-ignore
const C = {
  band: "#DCEBE9",
  hi: "#B2450D",
  lo: "#1D4E89",
  grid: "#ECEFEC",
  axis: "#56625F",
  ink: "#101A1C",
  teal: "#0A6E69",
  normal: "#C9D1CE",
};
const POLL_MS = 10 * 60_000; // daily data; only "how often"'s threshold moves during the day
type Range = "year" | "12m";

const md = (iso: string) => {
  const [, m, d] = iso.split("-").map(Number);
  return `${MONTHS[m! - 1]} ${d}`;
};
const signed = (n: number, digits = 0) =>
  n > 0 ? `+${n.toFixed(digits)}°` : n < 0 ? `−${Math.abs(n).toFixed(digits)}°` : `${(0).toFixed(digits)}°`; // prettier-ignore

export function ClimateCharts({ stationId }: { stationId: string }) {
  const { pending, premium } = usePremiumTier();
  const [range, setRange] = useState<Range>("year");
  const res = usePremiumData<ClimateChartsResponse>(
    `/api/premium/stations/${stationId}/climate?range=${range}`,
    premium,
    POLL_MS,
  );
  return (
    <div className="flex flex-col gap-6" data-testid="climate-charts">
      <div role="group" aria-label="Range" className="flex gap-1 self-start rounded-[10px] bg-[#EEF1EF] p-1">
        {(["year", "12m"] as const).map((r) => (
          <button
            key={r}
            type="button"
            aria-pressed={range === r}
            onClick={() => setRange(r)}
            className={`rounded-[8px] px-3 py-1.5 text-[13.5px] font-medium ${range === r ? "bg-surface text-ink shadow-sm" : "text-text-2 hover:text-ink"}`}
          >
            {r === "year" ? "This year" : "Last 12 months"}
          </button>
        ))}
      </div>
      {pending ? (
        <Skeleton className="h-[420px]" label="Loading climate charts" />
      ) : !premium || res.status === "forbidden" ? (
        <Locked />
      ) : !res.data ? (
        res.status === "error" ? <UpstreamDown what="Climate charts" /> : <Skeleton className="h-[420px]" label="Loading climate charts" />
      ) : (
        <Charts d={res.data} />
      )}
    </div>
  ); // prettier-ignore
}

function Card({ title, sub, children, testId }: { title: string; sub: string; children: React.ReactNode; testId: string }) {
  const id = `h-${testId}`;
  return (
    <section aria-labelledby={id} data-testid={testId} className="flex min-w-0 flex-col gap-3 rounded-[14px] border border-border bg-surface p-5">
      <div className="flex flex-col gap-0.5">
        <h2 id={id} className="font-display text-xl font-semibold">{title}</h2>
        <span className="text-[13px] text-muted">{sub}</span>
      </div>
      {children}
    </section>
  );
} // prettier-ignore

function Charts({ d }: { d: ClimateChartsResponse }) {
  const yearLabel = d.range === "year" ? d.end.slice(0, 4) : "the last 12 months";
  return (
    <>
      <Glance d={d} label={yearLabel} />
      <div className="flex flex-wrap gap-6">
        <div className="flex min-w-0 flex-[2_1_520px] flex-col"><HowOften d={d} /></div>
        <div className="flex min-w-0 flex-[1_1_300px] flex-col"><Warmest d={d} /></div>
      </div>
      <div className="flex flex-wrap gap-6">
        <div className="flex min-w-0 flex-[2_1_520px] flex-col"><Months d={d} label={yearLabel} /></div>
        <div className="flex min-w-0 flex-[1_1_340px] flex-col"><Calendar d={d} /></div>
      </div>
      <p className="text-[12px] text-muted-2" data-testid="climate-charts-source">
        Source: NOAA Regional Climate Centers (RCC-ACIS) daily data and 1991–2020 normals;{" "}
        {d.threaded ? "records use the NWS threaded city record" : "records are this station's own (they may differ from the NWS record)"}
        {d.since ? `, since ${d.since.slice(0, 4)}` : ""}. Updated daily; today is not included until its final values are in.
        {d.latest_day ? ` Latest day: ${md(d.latest_day)}.` : ""}
      </p>
    </>
  );
} // prettier-ignore

// ---------------------------------------------------------------- year at a glance

function Glance({ d, label }: { d: ClimateChartsResponse; label: string }) {
  const days = d.glance.days;
  const W = 1200, H = 350, L = 56, R = 1180, T = 20, B = 330; // prettier-ignore
  const vals = days.flatMap((x) => [x.hi, x.lo, x.record_hi, x.record_lo, x.normal_hi, x.normal_lo]).filter((v): v is number => v !== null); // prettier-ignore
  if (!vals.length) {
    return (
      <Card title="The year at a glance" sub="Daily highs and lows against the normal range and the records for each day" testId="climate-glance">
        <p className="text-[13.5px] text-text-2">No climate history for this period yet.</p>
      </Card>
    ); // prettier-ignore
  }
  const lo = Math.floor(Math.min(...vals) / 10) * 10, hi = Math.ceil(Math.max(...vals) / 10) * 10; // prettier-ignore
  const x = (i: number) => L + (i * (R - L)) / Math.max(1, days.length - 1);
  const y = (v: number) => B - ((v - lo) * (B - T)) / (hi - lo || 1);
  const line = (get: (g: GlanceDay) => number | null) => {
    let p = "", pen = false; // prettier-ignore
    days.forEach((g, i) => {
      const v = get(g);
      if (v === null) return void (pen = false);
      p += `${pen ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)} `;
      pen = true;
    });
    return p;
  };
  const band = (() => {
    const pts = days.map((g, i) => [i, g.normal_hi, g.normal_lo] as const).filter(([, a, b]) => a !== null && b !== null); // prettier-ignore
    if (!pts.length) return "";
    return `M${pts.map(([i, a]) => `${x(i).toFixed(1)} ${y(a!).toFixed(1)}`).join(" L")} L${[...pts].reverse().map(([i, , b]) => `${x(i).toFixed(1)} ${y(b!).toFixed(1)}`).join(" L")} Z`; // prettier-ignore
  })();
  const ticks: number[] = [];
  for (let v = lo; v <= hi; v += 20) ticks.push(v);
  const monthStarts = days.map((g, i) => [g.date, i] as const).filter(([iso]) => iso.endsWith("-01"));
  const dep = d.glance.mean_departure_hi;
  const nRec = d.glance.records_hi.length + d.glance.records_lo.length;
  const summary =
    `Summary: ${label === "the last 12 months" ? "The last 12 months have" : `${label} has`} run ` +
    (dep === null ? "with no normals to compare" : dep === 0 ? "at the normal on average" : `${Math.abs(dep).toFixed(1)}° ${dep > 0 ? "above" : "below"} the normal high on average`) +
    `; ${d.glance.warmer_both} days were warmer than normal for both the high and the low, and ${d.glance.colder_both} colder for both. ` +
    (nRec ? `New daily records: ${d.glance.records_hi.length} high, ${d.glance.records_lo.length} low (${[...d.glance.records_hi, ...d.glance.records_lo].sort().map(md).join(", ")}).` : "No daily records were set in this period."); // prettier-ignore
  return (
    <Card title="The year at a glance" sub={`Daily highs and lows in ${label} against the normal range and the records for each day`} testId="climate-glance">
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] text-text-2" aria-hidden>
        <Key swatch={<span className="inline-block h-2.5 w-4 rounded-sm" style={{ background: C.band }} />}>Normal range (1991–2020)</Key>
        <Key swatch={<Dot c={C.hi} />}>Daily high</Key>
        <Key swatch={<Dot c={C.lo} />}>Daily low</Key>
        <Key swatch={<Dash c={C.hi} />}>Record high</Key>
        <Key swatch={<Dash c={C.lo} />}>Record low</Key>
      </div>
      <svg viewBox={`0 0 ${W} ${H + 20}`} width="100%" role="img" aria-labelledby="glance-sum">
        {ticks.map((v) => (
          <g key={v}>
            <path d={`M${L} ${y(v)} H${R}`} stroke={C.grid} />
            <text x={L - 8} y={y(v) + 4} textAnchor="end" fontFamily="var(--font-mono)" fontSize="11" fill={C.axis}>{v}°</text>
          </g>
        ))}
        {monthStarts.map(([iso, i]) => (
          <text key={iso} x={x(i)} y={H + 12} fontFamily="Inter" fontSize="11" fill={C.axis}>{MONTHS[Number(iso.slice(5, 7)) - 1]}</text>
        ))}
        <path d={band} fill={C.band} />
        <path d={line((g) => g.record_hi)} fill="none" stroke={C.hi} strokeWidth="1.2" strokeDasharray="3 3" />
        <path d={line((g) => g.record_lo)} fill="none" stroke={C.lo} strokeWidth="1.2" strokeDasharray="3 3" />
        {days.map((g, i) => (
          <g key={g.date}>
            {g.hi !== null ? <circle cx={x(i)} cy={y(g.hi)} r="1.9" fill={C.hi} /> : null}
            {g.lo !== null ? <circle cx={x(i)} cy={y(g.lo)} r="1.9" fill={C.lo} /> : null}
          </g>
        ))}
        <path d={`M${x(days.length - 1)} ${T} V${B}`} stroke={C.ink} strokeWidth="1.5" />
        <text x={x(days.length - 1) - 6} y={T + 12} textAnchor="end" fontFamily="Inter" fontSize="12" fontWeight="600" fill={C.ink}>Today</text>
      </svg>
      <p id="glance-sum" className="text-[13.5px] text-text-2">{summary}</p>
    </Card>
  );
} // prettier-ignore

const Key = ({ swatch, children }: { swatch: React.ReactNode; children: React.ReactNode }) => (
  <span className="inline-flex items-center gap-1.5">{swatch}{children}</span>
); // prettier-ignore
const Dot = ({ c }: { c: string }) => <span className="inline-block size-2 rounded-full" style={{ background: c }} />; // prettier-ignore
const Dash = ({ c }: { c: string }) => <span className="inline-block w-4 border-t-2 border-dashed" style={{ borderColor: c }} />; // prettier-ignore

// ---------------------------------------------------------------- how often

/** Days at or above `t` in the 2 °F bins. */
export function atOrAbove(bins: [number, number][], t: number): number {
  return bins.reduce((n, [b, c]) => (b >= t ? n + c : n), 0);
}

function HowOften({ d }: { d: ClimateChartsResponse }) {
  const h = d.how_often;
  // owner 2026-12-05: the reader can move the threshold in 2 °F steps; nothing is saved
  const [picked, setPicked] = useState<number | null>(null);
  const [ws, we] = [h.window_start, h.window_end].map((s) => md(`2000-${s}`));
  const sub = `Daily highs from ${ws} to ${we}, ${h.first_year}–${h.last_year} (${h.days} days), in 2 °F ranges like the market brackets`;
  if (!h.bins.length) {
    return <Card title="How often does it get this warm?" sub={sub} testId="climate-howoften"><p className="text-[13.5px] text-text-2">Not enough history for this date yet.</p></Card>; // prettier-ignore
  }
  const W = 760, H = 230, L = 12, R = 748, B = 200, T = 12; // prettier-ignore
  const max = Math.max(...h.bins.map(([, c]) => c), 1);
  const bw = (R - L) / h.bins.length;
  const lowest = h.bins[0]![0];
  const highest = h.bins[h.bins.length - 1]![0] + 2; // one step past the warmest range: 0 days
  const t = Math.min(highest, Math.max(lowest, picked ?? h.threshold_f ?? h.most_common ?? lowest));
  const n = atOrAbove(h.bins, t);
  const pct = h.days ? Math.round((100 * n) / h.days) : 0;
  const common = h.most_common;
  const basis =
    h.threshold_basis === "high_so_far"
      ? `today's high so far (${h.high_so_far_f}°)${h.normal_high_f !== null ? `, at or above the normal high of ${h.normal_high_f}°` : ""}`
      : h.threshold_basis === "normal_high"
        ? `today's normal high (${h.normal_high_f}°)${h.high_so_far_f !== null ? `, above the high so far of ${h.high_so_far_f}°` : ""}`
        : null;
  const step = (k: number) => setPicked(Math.min(highest, Math.max(lowest, t + 2 * k)));
  const btn = "inline-flex size-9 items-center justify-center rounded-[8px] border border-border bg-surface font-mono text-[18px] font-semibold text-ink hover:border-brand/50 disabled:cursor-not-allowed disabled:text-muted-2"; // prettier-ignore
  return (
    <Card title="How often does it get this warm?" sub={sub} testId="climate-howoften">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Threshold">
        <button type="button" className={btn} onClick={() => step(-1)} disabled={t <= lowest} aria-label="Lower the threshold by 2 °F">−</button>
        <span className="min-w-[88px] text-center font-mono text-[15px] font-semibold" data-testid="climate-threshold">{t}° or more</span>
        <button type="button" className={btn} onClick={() => step(1)} disabled={t >= highest} aria-label="Raise the threshold by 2 °F">+</button>
        {picked !== null && picked !== h.threshold_f && h.threshold_f !== null ? (
          <button type="button" className="text-[13px] font-semibold text-brand underline" onClick={() => setPicked(null)}>Back to {h.threshold_f}°</button>
        ) : null}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-labelledby="hist-sum">
        {h.bins.map(([b, c], i) => {
          const bh = ((B - T) * c) / max;
          return (
            <g key={b}>
              <rect x={L + i * bw + 2} y={B - bh} width={Math.max(1, bw - 4)} height={bh} rx="3" fill={b >= t ? C.hi : C.teal} />
              {bw > 30 || i % 2 === 0 ? <text x={L + i * bw + bw / 2} y={B + 16} textAnchor="middle" fontFamily="var(--font-mono)" fontSize="10.5" fill={C.axis}>{b}–{b + 1}</text> : null}
            </g>
          );
        })}
      </svg>
      <p id="hist-sum" className="text-[13.5px] text-text-2" aria-live="polite" data-testid="climate-howoften-summary">
        Highs of {t}° or more: {n} of {h.days} days ({pct}%).{common !== null ? ` Most common range: ${common}–${common + 1}°.` : ""} History only, not a forecast.
      </p>
      {basis ? <p className="text-[12.5px] text-muted-2">The threshold starts at {basis}. Use − and + to move it in 2 °F steps.</p> : null}
      <details>
        <summary className="cursor-pointer text-[13px] font-semibold text-brand">Show as a table</summary>
        <table className="mt-2 w-full text-[13px]">
          <caption className="sr-only">Days per 2 °F range of the daily high</caption>
          <thead><tr><th scope="col" className="text-left">Range</th><th scope="col" className="text-right">Days</th></tr></thead>
          <tbody>{h.bins.map(([b, c]) => <tr key={b}><td className="font-mono">{b}–{b + 1}°</td><td className="text-right font-mono">{c}</td></tr>)}</tbody>
        </table>
      </details>
    </Card>
  );
} // prettier-ignore

// ---------------------------------------------------------------- warmest months

function Warmest({ d }: { d: ClimateChartsResponse }) {
  const w = d.warmest;
  const name = MONTHS_LONG[w.month - 1]!;
  return (
    <Card title={`Warmest ${name}s`} sub={`Average daily high${w.since ? `, since ${w.since}` : ""}`} testId="climate-warmest">
      {w.top.length ? (
        <table className="w-full text-[13.5px]">
          <caption className="sr-only">{`The 10 warmest ${name}s by average daily high`}</caption>
          <thead><tr className="text-left text-[12px] text-muted"><th scope="col">Rank</th><th scope="col">Year</th><th scope="col" className="text-right">Avg high</th></tr></thead>
          <tbody>
            {w.top.map(([y, v], i) => (
              <tr key={y} className="border-t border-hairline"><td className="py-1 font-mono">{i + 1}</td><td className="font-mono">{y}</td><td className="text-right font-mono">{v.toFixed(1)}°</td></tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-[13.5px] text-text-2">No complete {name} in the history yet.</p>
      )}
      {w.so_far_avg !== null ? (
        <p className="text-[13px] text-text-2" data-testid="climate-warmest-sofar">
          {name} {d.end.slice(0, 4)} so far ({w.so_far_days} {w.so_far_days === 1 ? "day" : "days"}): {w.so_far_avg.toFixed(1)}°
          {w.so_far_rank !== null ? `, would rank #${w.so_far_rank}` : ""}.{w.so_far_days < 10 ? " Early in the month, so this changes fast." : ""}
        </p>
      ) : null}
    </Card>
  );
} // prettier-ignore

// ---------------------------------------------------------------- month by month

function Months({ d, label }: { d: ClimateChartsResponse; label: string }) {
  const rows = d.months;
  const vals = rows.flatMap((r) => [r.normal_avg_hi, r.avg_hi]).filter((v): v is number => v !== null);
  const W = 760, H = 220, L = 40, R = 748, B = 196, T = 12; // prettier-ignore
  const lo = vals.length ? Math.floor(Math.min(...vals) / 20) * 20 - (Math.min(...vals) % 20 < 5 ? 20 : 0) : 0;
  const hi = vals.length ? Math.ceil(Math.max(...vals) / 20) * 20 : 100;
  const y = (v: number) => B - ((v - lo) * (B - T)) / (hi - lo || 1);
  const gw = (R - L) / Math.max(1, rows.length);
  const partial = rows.find((r) => r.partial);
  const ticks: number[] = [];
  for (let v = lo; v <= hi; v += 20) ticks.push(v);
  return (
    <Card title="Month by month" sub={`Average daily high: normal (grey) vs ${label} (teal).${partial ? ` *${MONTHS_LONG[partial.month - 1]} = days so far` : ""}`} testId="climate-months">
      <svg viewBox={`0 0 ${W} ${H + 20}`} width="100%" role="img" aria-label={`Average daily high per month: normal (grey) vs ${label} (teal). The table below has the values.`}>
        {ticks.map((v) => (
          <g key={v}>
            <path d={`M${L} ${y(v)} H${R}`} stroke={C.grid} />
            <text x={L - 8} y={y(v) + 4} textAnchor="end" fontFamily="var(--font-mono)" fontSize="11" fill={C.axis}>{v}°</text>
          </g>
        ))}
        {rows.map((r, i) => {
          const x0 = L + i * gw + gw * 0.15;
          const bw = gw * 0.33;
          return (
            <g key={`${r.year}-${r.month}`}>
              {r.normal_avg_hi !== null ? <rect x={x0} y={y(r.normal_avg_hi)} width={bw} height={B - y(r.normal_avg_hi)} rx="3" fill={C.normal} /> : null}
              {r.avg_hi !== null ? <rect x={x0 + bw + 2} y={y(r.avg_hi)} width={bw} height={B - y(r.avg_hi)} rx="3" fill={C.teal} /> : null}
              <text x={L + i * gw + gw / 2} y={H + 12} textAnchor="middle" fontFamily="Inter" fontSize="11" fill={C.axis}>{MONTHS[r.month - 1]}{r.partial ? "*" : ""}</text>
            </g>
          );
        })}
      </svg>
      <details>
        <summary className="cursor-pointer text-[13px] font-semibold text-brand">Show as a table</summary>
        <table className="mt-2 w-full text-[13px]">
          <caption className="sr-only">Average daily high per month</caption>
          <thead><tr className="text-left"><th scope="col">Month</th><th scope="col" className="text-right">Normal</th><th scope="col" className="text-right">{label === "the last 12 months" ? "Observed" : label}</th><th scope="col" className="text-right">Diff</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={`${r.year}-${r.month}`} className="border-t border-hairline">
                <td>{MONTHS[r.month - 1]} {r.year}{r.partial ? "*" : ""}</td>
                <td className="text-right font-mono">{r.normal_avg_hi !== null ? `${r.normal_avg_hi.toFixed(1)}°` : "—"}</td>
                <td className="text-right font-mono">{r.avg_hi !== null ? `${r.avg_hi.toFixed(1)}°` : "—"}</td>
                <td className="text-right font-mono">{r.avg_hi !== null && r.normal_avg_hi !== null ? signed(r.avg_hi - r.normal_avg_hi, 1) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </Card>
  );
} // prettier-ignore

// ---------------------------------------------------------------- day by day

const SCALE = ["#1D4E89", "#6E9BC9", "#EEF1EE", "#F0A56E", "#B2450D"]; // −12 … 0 … +12 °F
const SPAN = 12;

function hex(c: string): [number, number, number] {
  return [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)) as [number, number, number];
}
/** Colour for a departure from normal, on the design's blue → neutral → orange scale. */
export function diffColor(diff: number): string {
  const t = (Math.max(-SPAN, Math.min(SPAN, diff)) + SPAN) / (2 * SPAN); // 0..1
  const pos = t * (SCALE.length - 1);
  const i = Math.min(SCALE.length - 2, Math.floor(pos));
  const f = pos - i;
  const [a, b] = [hex(SCALE[i]!), hex(SCALE[i + 1]!)];
  return `#${a.map((v, k) => Math.round(v + (b[k]! - v) * f).toString(16).padStart(2, "0")).join("").toUpperCase()}`;
} // prettier-ignore
/** Ink or white, whichever reads better on the cell (WCAG relative luminance). */
export function textOn(bg: string): string {
  const lum = (v: number) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }; // prettier-ignore
  const [r, g, b] = hex(bg).map(lum) as [number, number, number];
  const L = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const vsInk = (L + 0.05) / (0.0119 + 0.05); // #101A1C ≈ 0.0119
  const vsWhite = 1.05 / (L + 0.05);
  return vsInk >= vsWhite ? C.ink : "#FFFFFF";
}

function contrast(a: string, b: string): number {
  const lum = (c: string) => {
    const [r, g, bl] = hex(c).map((v) => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); // prettier-ignore
    return 0.2126 * r! + 0.7152 * g! + 0.0722 * bl!;
  };
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x! + 0.05) / (y! + 0.05);
}

/** The cell colour and its text colour, readable at 4.5:1: a mid-tone the scale lands on that
 * no text colour reads well on is darkened a little (towards ink) until white text passes. */
export function cellColors(diff: number): { bg: string; fg: string } {
  let bg = diffColor(diff);
  for (let k = 0; k < 20; k++) {
    const fg = textOn(bg);
    if (contrast(bg, fg) >= 4.5) return { bg, fg };
    const [r, g, b] = hex(bg);
    bg = `#${[r, g, b]
      .map((v) =>
        Math.round(v * 0.94)
          .toString(16)
          .padStart(2, "0"),
      )
      .join("")
      .toUpperCase()}`;
  }
  return { bg, fg: "#FFFFFF" };
}

function Calendar({ d }: { d: ClimateChartsResponse }) {
  const cal = d.calendar;
  if (!cal.length) return null;
  const first = cal[0]!.date;
  const [y, m] = first.split("-").map(Number);
  const lead = new Date(Date.UTC(y!, m! - 1, 1)).getUTCDay();
  return (
    <Card title={`${MONTHS_LONG[m! - 1]} ${y}, day by day`} sub="Each day's high, coloured by difference from normal" testId="climate-calendar">
      <div className="grid grid-cols-7 gap-1 text-center text-[11px] text-muted" aria-hidden>
        {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((w) => <span key={w}>{w}</span>)}
      </div>
      <ul className="grid grid-cols-7 gap-1" aria-label={`Daily highs in ${MONTHS_LONG[m! - 1]} ${y}`}>
        {Array.from({ length: lead }, (_, i) => <li key={`pad${i}`} aria-hidden />)}
        {cal.map((c) => {
          const day = Number(c.date.slice(8, 10));
          const { bg, fg } = c.diff !== null ? cellColors(c.diff) : { bg: "#F1F3F0", fg: C.ink };
          const label = c.hi === null ? `${md(c.date)}: no data` : `${md(c.date)}: high ${c.hi}°${c.diff !== null ? `, ${signed(c.diff)} vs normal` : ""}`;
          return (
            <li key={c.date} aria-label={label} className="flex aspect-[1.25] flex-col justify-between rounded-[8px] px-1.5 py-1 text-[11px]" style={{ background: bg, color: fg }}>
              <span aria-hidden>{day}</span>
              <span aria-hidden className="text-right font-mono font-semibold">{c.hi !== null ? `${c.hi}°` : "—"}</span>
            </li>
          );
        })}
      </ul>
      <div className="flex items-center gap-2 text-[12px] text-muted" aria-hidden>
        <span>Colder</span>
        <span className="h-2 flex-1 rounded" style={{ background: `linear-gradient(90deg,${SCALE.join(",")})` }} />
        <span>Warmer</span>
      </div>
    </Card>
  );
} // prettier-ignore

// ---------------------------------------------------------------- locked

function Locked() {
  return (
    <div className="relative" data-testid="climate-locked">
      <div aria-hidden className="flex flex-col gap-6 opacity-60">
        <div className="h-[300px] rounded-[14px] border border-border bg-surface p-5"><div className="h-full rounded-[10px] bg-[#E7EAE6]" /></div>
        <div className="flex flex-wrap gap-6">
          <div className="h-[220px] flex-[2_1_520px] rounded-[14px] border border-border bg-surface p-5"><div className="h-full rounded-[10px] bg-[#E7EAE6]" /></div>
          <div className="h-[220px] flex-[1_1_300px] rounded-[14px] border border-border bg-surface p-5"><div className="h-full rounded-[10px] bg-[#E7EAE6]" /></div>
        </div>
      </div>
      <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 rounded-[14px] bg-[rgba(244,245,242,.9)] p-6 text-center">
        <span className="font-display text-lg font-semibold">Climate charts are Premium</span>
        <span className="max-w-md text-[14px] text-text-2">Normals, records and decades of daily history for every settlement station.</span>
        <TrialButton />
        <Link href="/pricing" className="text-[13px]">See what Premium includes</Link>
      </div>
    </div>
  );
} // prettier-ignore
