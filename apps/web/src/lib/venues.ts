/**
 * Venue mapping (v3 Phase 12 D), built from data/venues.json (tools/write_venues.py; sources in
 * docs/venues.md). The site shows which station a venue uses and our reading of it, never the
 * venues' rules (owner, 2026-12-05) and never a predicted settlement value.
 */
import data from "@/generated/venues.json";

import type { Venue } from "./types";

export type Kind = "high" | "low";

export interface CityVenues {
  city: string;
  stations: string[];
  kalshi?: { station: string; cli: string; kinds: Kind[] };
  polymarket_us?: { station: string; kinds: Kind[] };
  polymarket?: { station: string; kinds: Kind[] };
  robinhood?: { lat: number; lon: number; nearest: string; nearest_km: number; kinds: Kind[] };
}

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

/** Tooltip for a venue tag on a station's row: which venue uses the station, nothing more. */
export function venueTagTitle(v: Venue, city: string): string {
  if (v === "robinhood") return `Nearest station to Robinhood's ${city} point`;
  return `${VENUE_LABEL[v]} uses this station`;
}
