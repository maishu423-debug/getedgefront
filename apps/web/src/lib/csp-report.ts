/**
 * A CSP violation report reduced to what's needed to fix the policy (Phase 11 B3). Never logged:
 * query strings and fragments (reset and verification links carry tokens), the referrer, the
 * script sample, full URLs of blocked resources (only their origin, or the keyword like "inline").
 * Accepts the legacy `report-uri` body ({"csp-report": {...}}) and Reporting API arrays.
 */
export interface CspViolation {
  directive: string;
  blocked: string;
  page: string;
  disposition: string;
}

const clip = (s: unknown, n = 80) => (typeof s === "string" ? s.slice(0, n) : "");

function originOrKeyword(u: string): string {
  if (!u) return "";
  if (/^(inline|eval|self|data|blob|wasm-eval|trusted-types-[a-z-]+)$/.test(u)) return u;
  try {
    const url = new URL(u);
    return url.protocol === "http:" || url.protocol === "https:" ? url.origin : url.protocol;
  } catch {
    return clip(u, 40).replace(/[?#].*$/, "");
  }
}

function pathOnly(u: string): string {
  try {
    return new URL(u).pathname.slice(0, 120);
  } catch {
    return "";
  }
}

export function sanitizeCspReport(body: unknown): CspViolation[] {
  const items: Record<string, unknown>[] = [];
  if (Array.isArray(body)) {
    for (const r of body) {
      const b = (r as { body?: Record<string, unknown> })?.body;
      if (b && typeof b === "object") items.push(b);
    }
  } else if (body && typeof body === "object" && "csp-report" in body) {
    const r = (body as Record<string, unknown>)["csp-report"];
    if (r && typeof r === "object") items.push(r as Record<string, unknown>);
  }
  return items.slice(0, 10).map((r) => ({
    directive: clip(
      r["effective-directive"] ?? r["effectiveDirective"] ?? r["violated-directive"],
      40,
    ),
    blocked: originOrKeyword(clip(r["blocked-uri"] ?? r["blockedURL"], 300)),
    page: pathOnly(clip(r["document-uri"] ?? r["documentURL"], 500)),
    disposition: clip(r["disposition"], 12),
  }));
}
