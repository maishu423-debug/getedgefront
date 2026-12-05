import { describe, expect, it } from "vitest";

import registry from "@/generated/stations.json";

import { cityVenues, VENUE_LABEL, venueMatches, venueStation, venueTagTitle } from "./venues";

const IDS = new Set(registry.stations.map((s) => s.id));

describe("venue mapping (v3 Phase 12 D)", () => {
  it("New York: Kalshi and Polymarket US on KNYC, Polymarket (intl) on KLGA", () => {
    const c = cityVenues("New York")!;
    expect(venueStation(c, "kalshi")).toBe("KNYC");
    expect(venueStation(c, "polymarket_us")).toBe("KNYC");
    expect(venueStation(c, "polymarket")).toBe("KLGA");
    expect(c.polymarket?.kinds).toEqual(["high", "low"]);
    expect(c.robinhood?.nearest).toMatch(/^K[A-Z0-9]{3}$/);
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

  it("tag tooltips name the station's use only, never a rule", () => {
    expect(venueTagTitle("kalshi", "New York")).toBe("Kalshi uses this station");
    expect(venueTagTitle("robinhood", "New York")).toBe(
      "Nearest station to Robinhood's New York point",
    );
    expect(VENUE_LABEL.robinhood).toBe("Robinhood ≈");
  });

  it("the 'polymarket' filter covers Polymarket US and polymarket.com", () => {
    expect(venueMatches("polymarket_us", "polymarket")).toBe(true);
    expect(venueMatches("polymarket", "polymarket")).toBe(true);
    expect(venueMatches("kalshi", "polymarket")).toBe(false);
    expect(venueMatches("polymarket_us", "kalshi")).toBe(false);
    expect(venueMatches("robinhood", "all")).toBe(true);
  });

  it("wording: no rule text and no predicted settlement value", () => {
    for (const v of ["kalshi", "polymarket_us", "polymarket", "robinhood"] as const) {
      expect(venueTagTitle(v, "Dallas")).not.toMatch(/settles|rule|will settle|expected to/i);
    }
  });
});
