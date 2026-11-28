/**
 * Data freshness for the uptime monitor (Phase 11 B4): GET /api/health/freshness answers 200 only
 * when every feed below is fresh, else 503. It shows only states and ages in minutes, no data.
 *  - metar: checked successfully within 3x its schedule, and the newest report under 90 min old
 *  - five_minute: the newest 5-minute reading under 30 min old (owner: a station is delayed then)
 *  - forecast: checked successfully within 3x its schedule
 * (The NWS current-temperature feed would join here if it is built: Phase 11 A2.)
 */
import type { StatusResponse } from "./types";

export const METAR_NEWEST_MAX_MIN = 90;
export const FIVE_MINUTE_MAX_MIN = 30;

export interface FeedFreshness {
  ok: boolean;
  /** minutes since the last successful check (null: never) */
  checked_min: number | null;
  /** minutes since the newest data item (null: none) */
  newest_min: number | null;
}

export interface Freshness {
  status: "ok" | "stale";
  checked_at: string;
  feeds: Record<"metar" | "five_minute" | "forecast", FeedFreshness>;
}

const mins = (now: number, iso: string | null | undefined) =>
  iso ? Math.max(0, Math.round((now - Date.parse(iso)) / 60_000)) : null;

export function freshness(st: StatusResponse): Freshness {
  const now = Date.parse(st.generated_at);
  const by = new Map(st.sources.map((s) => [s.key, s]));
  const src = (key: string) => {
    const s = by.get(key);
    return { s, checked: mins(now, s?.last_success_at), newest: mins(now, s?.last_item_time) };
  };
  const m = src("metar");
  const f = src("forecast");
  const hfNewest = mins(now, st.hfmetar?.last_reading_at);
  const feeds = {
    metar: {
      ok: Boolean(m.s?.healthy) && m.newest !== null && m.newest <= METAR_NEWEST_MAX_MIN,
      checked_min: m.checked,
      newest_min: m.newest,
    },
    five_minute: {
      ok: hfNewest !== null && hfNewest <= FIVE_MINUTE_MAX_MIN,
      checked_min: mins(now, st.hfmetar?.last_success_at),
      newest_min: hfNewest,
    },
    forecast: { ok: Boolean(f.s?.healthy), checked_min: f.checked, newest_min: f.newest },
  };
  const ok = Object.values(feeds).every((x) => x.ok);
  return { status: ok ? "ok" : "stale", checked_at: st.generated_at, feeds };
}
