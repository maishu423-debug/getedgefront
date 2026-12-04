/**
 * Venue mapping (v3 Phase 12 D), built from data/venues.json (tools/write_venues.py, checked
 * against each venue's published rules; sources in docs/venues.md).
 *
 * Wording rules: "settles on", "rule", "our reading". Never a predicted settlement value.
 */
import data from "@/generated/venues.json";

import type { Venue } from "./types";

export type Kind = "high" | "low";

export interface VenueInfo {
  name: string;
  source: string;
  rule: string;
  rules_url: string;
}

export interface CityVenues {
  city: string;
  stations: string[];
  kalshi?: { station: string; cli: string; kinds: Kind[] };
  polymarket_us?: { station: string; kinds: Kind[] };
  polymarket?: { station: string; kinds: Kind[] };
  robinhood?: { lat: number; lon: number; nearest: string; nearest_km: number; kinds: Kind[] };
}

export const CHECKED: string = data.checked;
export const VENUE_INFO = data.venues as Record<Venue, VenueInfo>;
const CITIES = data.cities as CityVenues[];

/** Short labels for tags and the venue toggle. */
export const VENUE_LABEL: Record<Venue, string> = {
  kalshi: "Kalshi",
  polymarket_us: "Polymarket US",
  polymarket: "Polymarket (intl)",
  robinhood: "Robinhood ≈",
};

/** Display order everywhere (toggle, tags). */
export const VENUE_ORDER: Venue[] = ["kalshi", "polymarket_us", "polymarket", "robinhood"];

/** Board/map filter: "polymarket" covers both Polymarket US and polymarket.com. */
export function venueMatches(v: Venue, filter: Venue | "all"): boolean {
  if (filter === "all") return true;
  if (filter === "polymarket") return v === "polymarket" || v === "polymarket_us";
  return v === filter;
}

export function cityVenues(city: string): CityVenues | null {
  return CITIES.find((c) => c.city === city) ?? null;
}

/** The station a venue uses in this city (Robinhood: our nearest station, not its source). */
export function venueStation(c: CityVenues, v: Venue): string | null {
  if (v === "robinhood") return c.robinhood?.nearest ?? null;
  return c[v]?.station ?? null;
}

/** Tooltip for a venue tag on a station's row. */
export function venueTagTitle(v: Venue, city: string): string {
  if (v === "robinhood")
    return `Nearest station to Robinhood's ${city} point (not Robinhood's source)`;
  return `${VENUE_INFO[v].name} settles on ${VENUE_INFO[v].source}`;
}

/** Rule text with the city's details filled in. */
export function ruleText(c: CityVenues, v: Venue): string {
  const r = VENUE_INFO[v].rule;
  if (v === "robinhood" && c.robinhood) {
    return r
      .replace("{lat}", c.robinhood.lat.toFixed(4))
      .replace("{lon}", c.robinhood.lon.toFixed(4))
      .replace("{city}", c.city);
  }
  if (v === "kalshi" && c.kalshi) return r.replace("{cli}", c.kalshi.cli);
  const st = venueStation(c, v);
  return r.replace("{station}", st ?? "");
}
