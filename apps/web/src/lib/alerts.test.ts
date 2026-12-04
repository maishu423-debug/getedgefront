import { describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

import { shouldSend } from "./alerts";

describe("operator alerts: one per issue per hour", () => {
  it("throttles per key", () => {
    const sent = new Map<string, number>();
    const t = Date.parse("2026-11-29T12:00:00Z");
    expect(shouldSend("stripe_webhook_error", t, sent)).toBe(true);
    expect(shouldSend("stripe_webhook_error", t + 59 * 60_000, sent)).toBe(false);
    expect(shouldSend("stripe_webhook_signature", t + 60_000, sent)).toBe(true);
    expect(shouldSend("stripe_webhook_error", t + 60 * 60_000, sent)).toBe(true);
  });
});
