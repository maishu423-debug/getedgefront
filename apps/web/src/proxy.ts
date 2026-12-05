import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import registry from "@/generated/stations.json";
import { logJson, rateLimitPerMinute } from "@/lib/deploy";
import { clientIp, hit } from "@/lib/ratelimit";
import { securityHeaders } from "@/lib/security";

/**
 * Runs before every page and route (not static assets):
 * - /api/*: per-IP rate limit → 429 with Retry-After (Phase 6 B5)
 * - station URLs, decided before any rendering starts (owner A4): known id in lower case → 308 to
 *   the canonical upper-case URL; unknown id → the not-found page with a real HTTP 404. With
 *   Cache Components the page always streams its prerendered shell with 200, so this is the only
 *   place a 404 status can come from. The id list is src/generated/stations.json, copied from
 *   data/stations.yaml at build time.
 * - security headers, CSP (report-only until CSP_MODE=enforce), HSTS (once enabled) and
 *   `X-Robots-Tag: noindex` until INDEXING_ENABLED=true.
 */
const KNOWN = new Set(registry.stations.map((s) => s.id));

/**
 * One host only: www.getedgefront.com → getedgefront.com (308, path and query kept). Sign in with
 * Google stores its state cookie on the host where the flow starts, but Google always returns to
 * the canonical host, so a flow started on www failed its first try with "state_mismatch".
 */
export function canonicalRedirect(host: string | null, siteUrl: string | undefined): string | null {
  if (!host || !siteUrl) return null;
  let canonical: URL;
  try {
    canonical = new URL(siteUrl);
  } catch {
    return null;
  }
  const h = host.toLowerCase().replace(/:\d+$/, "");
  return canonical.protocol === "https:" && h === `www.${canonical.hostname}`
    ? canonical.origin
    : null;
}

function withHeaders(res: NextResponse, request: NextRequest): NextResponse {
  const https = request.headers.get("x-forwarded-proto") === "https";
  for (const [k, v] of Object.entries(securityHeaders(https))) res.headers.set(k, v);
  return res;
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;

  const origin = canonicalRedirect(request.headers.get("host"), process.env.BETTER_AUTH_URL);
  if (origin) {
    return withHeaders(
      NextResponse.redirect(`${origin}${pathname}${request.nextUrl.search}`, 308),
      request,
    );
  }

  // Stripe's webhook is exempt: every request is signature-checked, and Stripe sends bursts
  // (e.g. many events at once when a subscription renews) from a few shared addresses.
  if (pathname.startsWith("/api/") && pathname !== "/api/stripe/webhook") {
    const ip = clientIp(request.headers);
    const v = hit(ip, Date.now(), rateLimitPerMinute());
    if (!v.ok) {
      logJson("warn", "rate limited", { path: pathname, ip, retry_after_s: v.retryAfterS });
      const res = NextResponse.json(
        { error: "too many requests" },
        {
          status: 429,
          headers: { "Retry-After": String(v.retryAfterS), "Cache-Control": "no-store" },
        },
      );
      return withHeaders(res, request);
    }
    return withHeaders(NextResponse.next(), request);
  }

  const route = stationRoute(pathname, KNOWN);
  if (route.kind === "not-found") {
    const url = request.nextUrl.clone();
    url.pathname = "/_station-not-found"; // no route matches → not-found.tsx, status 404
    return withHeaders(NextResponse.rewrite(url), request);
  }
  if (route.kind === "redirect") {
    const url = request.nextUrl.clone();
    url.pathname = route.to;
    return withHeaders(NextResponse.redirect(url, 308), request);
  }
  return withHeaders(NextResponse.next(), request);
}

/** Station pages (/station/ID and its Climate page /station/ID/climate, v3 Phase 13): an unknown
 * id is a 404 before anything renders; a lower-case known id is redirected to upper case. */
export function stationRoute(
  pathname: string,
  known: Set<string>,
): { kind: "pass" } | { kind: "not-found" } | { kind: "redirect"; to: string } {
  const m = /^\/station\/([^/]+)(\/climate)?\/?$/.exec(pathname);
  if (!m) return { kind: "pass" };
  let raw: string;
  try {
    raw = decodeURIComponent(m[1]!);
  } catch {
    return { kind: "not-found" };
  }
  const upper = raw.toUpperCase();
  if (!known.has(upper)) return { kind: "not-found" };
  if (raw !== upper) return { kind: "redirect", to: `/station/${upper}${m[2] ?? ""}` };
  return { kind: "pass" };
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
