import type { MetadataRoute } from "next";
import { connection } from "next/server";

import { indexingEnabled } from "@/lib/deploy";
import { SITE_URL } from "@/lib/site";

export const NOT_INDEXED = [
  "/api/",
  "/account",
  "/signin",
  "/check-email",
  "/reset-password",
  "/verify-email",
];

/** Until the owner's "go live" (INDEXING_ENABLED=true) every crawler is turned away. */
export default async function robots(): Promise<MetadataRoute.Robots> {
  await connection(); // read the switch per request, never at build time
  if (!indexingEnabled()) return { rules: [{ userAgent: "*", disallow: "/" }] };
  return {
    // API, account and sign-in flows (checkout is under /api/billing and on Stripe) stay out
    rules: [{ userAgent: "*", allow: "/", disallow: NOT_INDEXED }],
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}
