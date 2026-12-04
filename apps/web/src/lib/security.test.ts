import { afterEach, describe, expect, it, vi } from "vitest";

import { clientIp, hit, resetForTests } from "./ratelimit";
import { contentSecurityPolicy, mapOrigins, securityHeaders } from "./security";

afterEach(() => {
  vi.unstubAllEnvs();
  resetForTests();
});

describe("rate limit", () => {
  it("allows `limit` requests per minute per IP, then 429 with a Retry-After", () => {
    const t0 = 1_000_000;
    for (let i = 0; i < 3; i++) expect(hit("1.2.3.4", t0 + i, 3).ok).toBe(true);
    const v = hit("1.2.3.4", t0 + 10_000, 3);
    expect(v).toEqual({ ok: false, retryAfterS: 50 });
    expect(hit("5.6.7.8", t0 + 10_000, 3).ok).toBe(true); // other IPs unaffected
    expect(hit("1.2.3.4", t0 + 60_001, 3).ok).toBe(true); // next window
  });
  it("takes the client IP from Railway's headers", () => {
    expect(clientIp(new Headers({ "x-real-ip": "9.9.9.9", "x-forwarded-for": "1.1.1.1" }))).toBe(
      "9.9.9.9",
    );
    expect(clientIp(new Headers({ "x-forwarded-for": "1.1.1.1, 10.0.0.1" }))).toBe("1.1.1.1");
    expect(clientIp(new Headers())).toBe("unknown");
  });
});

describe("security headers", () => {
  it("CSP has no unsafe-eval, forbids framing and stays same-origin", () => {
    const csp = contentSecurityPolicy(true);
    expect(csp).not.toContain("unsafe-eval");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("default-src 'self'");
    expect(csp).toContain("upgrade-insecure-requests");
    expect(contentSecurityPolicy(false)).not.toContain("upgrade-insecure-requests");
    // ignored (with a console warning) in report-only mode, so only sent when enforcing
    expect(contentSecurityPolicy(true, false)).not.toContain("upgrade-insecure-requests");
  });
  it("allows the live map's basemap and worker, and nothing else outside", () => {
    const csp = contentSecurityPolicy(true);
    expect(csp).toContain("connect-src 'self' https://tiles.openfreemap.org");
    expect(csp).toContain("img-src 'self' data: blob: https://tiles.openfreemap.org");
    expect(csp).toContain("worker-src 'self' blob:");
    expect(csp).toContain("script-src 'self' 'unsafe-inline'"); // no map host for scripts
    expect(mapOrigins("https://maps.example.org/styles/x.json")).toEqual([
      "https://tiles.openfreemap.org",
      "https://maps.example.org",
    ]);
    expect(mapOrigins("http://insecure.example.org/s.json")).toEqual([
      "https://tiles.openfreemap.org",
    ]);
    expect(mapOrigins("not a url")).toEqual(["https://tiles.openfreemap.org"]);
  });
  it("defaults: report-only CSP, noindex, no HSTS", () => {
    vi.stubEnv("NODE_ENV", "production");
    const h = securityHeaders(true);
    expect(h["Content-Security-Policy-Report-Only"]).toBeDefined();
    expect(h["Content-Security-Policy"]).toBeUndefined();
    expect(h["X-Robots-Tag"]).toBe("noindex, nofollow");
    expect(h["Strict-Transport-Security"]).toBeUndefined();
    expect(h["X-Content-Type-Options"]).toBe("nosniff");
    expect(h["Referrer-Policy"]).toBe("strict-origin-when-cross-origin");
  });
  it("go-live switches: enforce CSP, HSTS, indexing", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("CSP_MODE", "enforce");
    vi.stubEnv("HSTS_ENABLED", "true");
    vi.stubEnv("INDEXING_ENABLED", "true");
    const h = securityHeaders(true);
    expect(h["Content-Security-Policy"]).toContain("frame-ancestors 'none'");
    expect(h["Strict-Transport-Security"]).toBe("max-age=86400"); // launch: 1 day, no preload
    expect(h["Cross-Origin-Opener-Policy"]).toBe("same-origin");
    expect(h["X-Robots-Tag"]).toBeUndefined();
    expect(securityHeaders(false)["Strict-Transport-Security"]).toBeUndefined(); // only over HTTPS
  });
  it("HSTS after 7 quiet days: one year with subdomains (still no preload)", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("HSTS_ENABLED", "true");
    vi.stubEnv("HSTS_MAX_AGE", "31536000");
    vi.stubEnv("HSTS_INCLUDE_SUBDOMAINS", "true");
    expect(securityHeaders(true)["Strict-Transport-Security"]).toBe(
      "max-age=31536000; includeSubDomains",
    );
    vi.stubEnv("HSTS_MAX_AGE", "forever");
    expect(securityHeaders(true)["Strict-Transport-Security"]).toBe(
      "max-age=86400; includeSubDomains",
    );
  });
});
