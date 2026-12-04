import { describe, expect, it } from "vitest";

import { freshness } from "./freshness";
import type { StatusResponse } from "./types";

const NOW = "2026-11-29T12:00:00Z";
const ago = (m: number) => new Date(Date.parse(NOW) - m * 60_000).toISOString();
function status(over: { metarItem?: number; metarHealthy?: boolean; hf?: number | null; forecast?: boolean } = {}): StatusResponse {
  const src = (key: string, healthy: boolean, item: number | null) => ({
    key, label: key, producer: "p", schedule_seconds: 180, last_success_at: ago(2), last_attempt_at: ago(2),
    last_error_at: null, last_item_time: item === null ? null : ago(item), healthy,
  });
  return {
    generated_at: NOW,
    sources: [src("metar", over.metarHealthy ?? true, over.metarItem ?? 20), src("forecast", over.forecast ?? true, 5), src("cli", false, null)],
    hfmetar: {
      last_success_at: ago(1), last_error_at: null,
      last_reading_at: over.hf === null ? null : ago(over.hf ?? 12),
      stations_reporting_30m: [], stations_missing_30m: [], latency: { window_hours: 6, rows: 0 },
    },
  };
} // prettier-ignore

describe("data freshness for the uptime monitor", () => {
  it("all fresh → ok (other sources, e.g. CLI, don't count)", () => {
    const f = freshness(status());
    expect(f.status).toBe("ok");
    expect(f.feeds.five_minute).toEqual({ ok: true, checked_min: 1, newest_min: 12 });
  });
  it("any one stale → stale", () => {
    expect(freshness(status({ metarItem: 95 })).status).toBe("stale"); // newest METAR > 90 min
    expect(freshness(status({ metarHealthy: false })).status).toBe("stale");
    expect(freshness(status({ hf: 31 })).status).toBe("stale");
    expect(freshness(status({ hf: null })).status).toBe("stale");
    expect(freshness(status({ forecast: false })).status).toBe("stale");
  });
  it("shows ages only, no data values", () => {
    expect(JSON.stringify(freshness(status()))).not.toMatch(/temp|°|KDFW/);
  });
});
