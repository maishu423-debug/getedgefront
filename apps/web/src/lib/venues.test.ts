import { describe, expect, it } from "vitest";

import registry from "@/generated/stations.json";

import {
  cityVenues,
  ruleText,
  VENUE_INFO,
  VENUE_LABEL,
  venueMatches,
  venueStation,
  venueTagTitle,
} from "./venues";

const IDS = new Set(registry.stations.map((s) => s.id));

describe("venue mapping (v3 Phase 12 D)", () => {
  it("New York: Kalshi and Polymarket US on KNYC, Polymarket (intl) on KLGA", () => {
    const c = cityVenues("New York")!;
    expect(venueStation(c, "kalshi")).toBe("KNYC");
    expect(venueStation(c, "polymarket_us")).toBe("KNYC");
    expect(venueStation(c, "polymarket")).toBe("KLGA");
    expect(c.polymarket?.kinds).toEqual(["high", "low"]);
    expect(c.robinhood?.nearest).toMatch(/^K[A-Z0-9]{3}$/);
    expect(ruleText(c, "kalshi")).toContain("Central Park (CLINYC)");
  });

  it("Chicago: Kalshi on KMDW, Polymarket (intl) on KORD", () => {
    const c = cityVenues("Chicago")!;
    expect(venueStation(c, "kalshi")).toBe("KMDW");
    expect(venueStation(c, "polymarket_us")).toBe("KMDW");
    expect(venueStation(c, "polymarket")).toBe("KORD");
  });

  it("Dallas: Kalshi on KDFW, Polymarket (intl) on KDAL, no Polymarket US", () => {
    const c = cityVenues("Dallas")!;
    expect(venueStation(c, "kalshi")).toBe("KDFW");
    expect(venueStation(c, "polymarket")).toBe("KDAL");
    expect(c.polymarket_us).toBeUndefined();
  });

  it("every mapped station is in the registry", () => {
    for (const city of ["New York", "Chicago", "Dallas", "Austin", "San Francisco"]) {
      const c = cityVenues(city)!;
      for (const v of ["kalshi", "polymarket_us", "polymarket", "robinhood"] as const) {
        const s = venueStation(c, v);
        if (s) expect(IDS.has(s), `${city} ${v} ${s}`).toBe(true);
      }
    }
  });

  it("Robinhood: RTMA point, no number, nearest station labelled as not its source", () => {
    const c = cityVenues("New York")!;
    const t = ruleText(c, "robinhood");
    expect(t).toMatch(/^Robinhood settles on NOAA RTMA at 40\.7141, -74\.0129 \(New York\)/);
    expect(t).toContain("we don't have that data yet");
    expect(venueTagTitle("robinhood", "New York")).toContain("not Robinhood's source");
    expect(VENUE_LABEL.robinhood).toBe("Robinhood ≈");
  });

  it("the 'polymarket' filter covers Polymarket US and polymarket.com", () => {
    expect(venueMatches("polymarket_us", "polymarket")).toBe(true);
    expect(venueMatches("polymarket", "polymarket")).toBe(true);
    expect(venueMatches("kalshi", "polymarket")).toBe(false);
    expect(venueMatches("polymarket_us", "kalshi")).toBe(false);
    expect(venueMatches("robinhood", "all")).toBe(true);
  });

  it("wording: never a predicted settlement value", () => {
    const all = JSON.stringify(VENUE_INFO);
    expect(all).not.toMatch(/will settle at|expected to settle|likely to settle/i);
  });
});
