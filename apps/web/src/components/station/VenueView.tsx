"use client";

import Link from "next/link";
import { useId, useState, useSyncExternalStore } from "react";

import { inFiveMinuteFeed, NOT_IN_FEED_NOTE } from "@/lib/coverage";
import { usePremiumData, usePremiumTier } from "@/lib/premium/client";
import type { HfCurrentResponse, HfExtreme } from "@/lib/premium/types";
import { fmtFExact, type TempValue } from "@/lib/temp";
import { formatLocalTime } from "@/lib/time";
import type { CurrentResponse, HighSoFar, LowSoFar, Venue } from "@/lib/types";
import {
  CHECKED,
  cityVenues,
  type CityVenues,
  type Kind,
  ruleText,
  VENUE_INFO,
  VENUE_LABEL,
  VENUE_ORDER,
  venueStation,
} from "@/lib/venues";

/** Remembered per browser; storage may be blocked (private mode, policies), so never required. */
const STORE_KEY = "ef:venue";

function readStored(): string | null {
  try {
    return window.localStorage.getItem(STORE_KEY);
  } catch {
    return null;
  }
}

const listeners = new Set<() => void>();
function subscribeStored(cb: () => void): () => void {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

function writeStored(v: Venue) {
  try {
    window.localStorage.setItem(STORE_KEY, v);
  } catch {
    // storage blocked: the choice lasts for this page only
  }
  listeners.forEach((f) => f());
}

type Reading = { temp: TempValue; at: string; src: "5-minute" | "METAR" };

function fromMetar(x: HighSoFar | LowSoFar | null | undefined): Reading | null {
  if (!x?.temp) return null;
  return { temp: x.temp, at: x.observed_at, src: "METAR" };
}

function fromHf(x: HfExtreme | null | undefined): Reading | null {
  return x ? { temp: x.temp, at: x.observed_at, src: "5-minute" } : null;
}

/** Highest (lowest) of the METAR and 5-minute values; a tie keeps the METAR. */
function pick(kind: Kind, a: Reading | null, b: Reading | null): Reading | null {
  if (!a || !b) return a ?? b;
  if (kind === "high") return b.temp.f_exact > a.temp.f_exact ? b : a;
  return b.temp.f_exact < a.temp.f_exact ? b : a;
}

/**
 * Venue view (v3 Phase 12 D): "Show numbers as [venue]" and the settlement box for the chosen
 * venue: which source it settles on, its rule, and our reading so far where we have the data the
 * rule uses. Wording rules: "settles on", "rule", "our reading"; never a predicted settlement value.
 * Free viewers get METAR values only (in the server HTML); 5-minute peaks load for Premium only.
 */
export function VenueView({
  stationId,
  city,
  tz,
  initial,
}: {
  stationId: string;
  city: string;
  tz: string;
  initial: CurrentResponse | null;
}) {
  const c = cityVenues(city);
  const options = c ? VENUE_ORDER.filter((v) => (v === "robinhood" ? c.robinhood : c[v])) : [];
  const enabled = c ? options.filter((v) => venueStation(c, v) === stationId) : [];
  const stored = useSyncExternalStore(subscribeStored, readStored, () => null);
  const [picked, setPicked] = useState<Venue | null>(null);
  const ok = (x: string | null): x is Venue => !!x && (enabled as string[]).includes(x);
  const chosen: Venue | null = ok(picked) ? picked : ok(stored) ? stored : (enabled[0] ?? null);

  const { premium } = usePremiumTier();
  const inFeed = inFiveMinuteFeed(stationId);
  const numbers = chosen === "kalshi" || chosen === "polymarket_us";
  const hf = usePremiumData<HfCurrentResponse>(
    `/api/premium/stations/${stationId}/hf-current`,
    premium && inFeed && numbers,
  );
  const name = useId();

  if (!c || !options.length) return null;

  return (
    <section
      aria-labelledby="h-venue"
      data-testid="venue-view"
      className="overflow-hidden rounded-[14px] border border-border bg-surface"
    >
      <div className="flex flex-col gap-3 border-b border-border px-5 py-4">
        <h2 id="h-venue" className="font-display text-xl font-semibold">
          Settlement rules for {city}
        </h2>
        <fieldset className="flex flex-wrap items-center gap-2">
          <legend className="float-left mr-1 text-[13px] font-medium text-muted">
            Show numbers as
          </legend>
          {options.map((v) => {
            const other = venueStation(c, v);
            const on = other === stationId;
            const tip = on
              ? undefined
              : v === "robinhood"
                ? `Robinhood's ${city} point is nearest to ${other}`
                : `${VENUE_INFO[v].name} settles on ${other} in ${city}`;
            return (
              <span key={v} className="inline-flex items-center gap-1">
                <label
                  title={tip}
                  className={`inline-flex min-h-9 items-center gap-1.5 rounded-[9px] border px-3 text-[13px] font-medium ${
                    !on
                      ? "cursor-not-allowed border-border text-muted-2"
                      : chosen === v
                        ? "cursor-pointer border-brand bg-[#E6F2F1] text-[#064F4B]"
                        : "cursor-pointer border-border text-text-2 hover:border-brand/50"
                  } has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-brand/50`}
                >
                  <input
                    type="radio"
                    name={name}
                    value={v}
                    checked={chosen === v}
                    disabled={!on}
                    onChange={() => {
                      setPicked(v);
                      writeStored(v);
                    }}
                    className="sr-only"
                  />
                  {VENUE_LABEL[v]}
                  {!on ? (
                    <span className="sr-only">
                      {" "}
                      (uses {other}: {tip})
                    </span>
                  ) : null}
                </label>
                {!on && other ? (
                  <Link
                    href={`/station/${other}`}
                    className="text-[12.5px] text-brand underline"
                    aria-label={`${VENUE_LABEL[v]}: go to ${other}`}
                  >
                    {other} →
                  </Link>
                ) : null}
              </span>
            );
          })}
        </fieldset>
      </div>
      <div className="px-5 py-4" data-testid="settlement-box">
        {chosen ? (
          <SettlementBox
            c={c}
            v={chosen}
            stationId={stationId}
            tz={tz}
            initial={initial}
            premium={premium}
            inFeed={inFeed}
            hf={premium && hf.status !== "forbidden" ? hf.data : null}
          />
        ) : (
          <p className="text-[13.5px] text-text-2">
            No venue we track settles on {stationId}. The stations each venue uses in {city} are
            linked above.
          </p>
        )}
        <p className="mt-3 text-[12px] text-muted-2">
          Rules checked {fmtDate(CHECKED)}. Venue names identify which markets use a station;
          EdgeFront is not affiliated with any venue.
        </p>
      </div>
    </section>
  );
}

function fmtDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y!, m! - 1, d!)).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
}

function SettlementBox({
  c,
  v,
  stationId,
  tz,
  initial,
  premium,
  inFeed,
  hf,
}: {
  c: CityVenues;
  v: Venue;
  stationId: string;
  tz: string;
  initial: CurrentResponse | null;
  premium: boolean;
  inFeed: boolean;
  hf: HfCurrentResponse | null;
}) {
  const info = VENUE_INFO[v];
  const rulesLink = (
    <a
      href={info.rules_url}
      target="_blank"
      rel="noopener noreferrer"
      className="text-[13px] text-brand underline"
    >
      {info.name} rules ↗
    </a>
  );
  const head = (
    <p className="text-[15px] font-semibold">
      {info.name} settles on {info.source}
    </p>
  );

  if (v === "robinhood" && c.robinhood) {
    const rh = c.robinhood;
    return (
      <div className="flex flex-col gap-2">
        {head}
        <p className="text-[13.5px] text-text-2" data-testid="venue-rule">
          {ruleText(c, v)}
        </p>
        <p className="text-[13.5px] text-text-2">
          Nearest station to Robinhood&apos;s {c.city} point: <strong>{rh.nearest}</strong>,{" "}
          {rh.nearest_km.toFixed(1)} km away (not Robinhood&apos;s source).
        </p>
        {rulesLink}
      </div>
    );
  }

  if (v === "polymarket") {
    return (
      <div className="flex flex-col gap-2">
        {head}
        <p className="text-[13.5px] text-text-2" data-testid="venue-rule">
          {ruleText(c, v)}
        </p>
        <p className="text-[13.5px] text-text-2">
          Station: <strong>{stationId}</strong>. No number shown until the rule is confirmed.
        </p>
        {rulesLink}
      </div>
    );
  }

  const kinds: Kind[] = (v === "kalshi" ? c.kalshi?.kinds : c.polymarket_us?.kinds) ?? ["high"];
  const fresh = hf?.metar;
  const metar = {
    high: fromMetar(fresh ? fresh.high_so_far : initial?.high_so_far),
    low: fromMetar(fresh ? fresh.low_so_far : initial?.low_so_far),
  };
  const five = {
    high: hf?.in_feed ? fromHf(hf.so_far.high) : null,
    low: hf?.in_feed ? fromHf(hf.so_far.low) : null,
  };
  return (
    <div className="flex flex-col gap-2">
      {head}
      <p className="text-[13.5px] text-text-2" data-testid="venue-rule">
        Rule: {ruleText(c, v)}
      </p>
      <div className="mt-1 flex flex-col gap-1.5" data-testid="our-reading">
        <span className="text-[13px] font-semibold text-muted">Our reading so far today</span>
        {kinds.map((k) => (
          <ReadingLine key={k} kind={k} r={pick(k, metar[k], five[k])} tz={tz} />
        ))}
        <p className="text-[12.5px] text-muted-2">
          {!premium
            ? "METAR only. 5-minute peaks are Premium."
            : !inFeed
              ? NOT_IN_FEED_NOTE
              : "Highest/lowest of the METAR and 5-minute readings."}{" "}
          Our reading is not the settlement value: {info.name} settles on {info.source}.
        </p>
      </div>
      {rulesLink}
    </div>
  );
}

function ReadingLine({ kind, r, tz }: { kind: Kind; r: Reading | null; tz: string }) {
  const label = kind === "high" ? "High" : "Low";
  if (!r) {
    return (
      <p className="text-[14px]">
        {label}: <span className="text-muted-2">no reading yet</span>
      </p>
    );
  }
  return (
    <p className="text-[14px]" data-testid={`our-${kind}`}>
      {label}: <strong className="font-mono text-[16px]">{r.temp.f_rounded} °F</strong>{" "}
      <span className="text-muted-2">
        ({fmtFExact(r.temp)} °F unrounded · {r.src} at {formatLocalTime(r.at, tz)})
      </span>
    </p>
  );
}
