import type { MetadataRoute } from "next";

import registry from "@/generated/stations.json";
import { SITE_URL } from "@/lib/site";

/** Every public page (Phase 11 B7). Stations come from the registry (data/stations.yaml, copied at
 * build time), so the sitemap never depends on the API being up. */
export default function sitemap(): MetadataRoute.Sitemap {
  const page = (
    path: string,
    changeFrequency: "always" | "daily" | "monthly",
    priority: number,
  ) => ({
    url: `${SITE_URL}${path}`,
    changeFrequency,
    priority,
  });
  return [
    page("/", "always", 1),
    ...registry.stations.map((s) => page(`/station/${s.id}`, "always", 0.8)),
    page("/map", "monthly", 0.5),
    page("/pricing", "monthly", 0.5),
    page("/sources", "monthly", 0.4),
    page("/status", "always", 0.3),
    page("/terms", "monthly", 0.2),
    page("/privacy", "monthly", 0.2),
    page("/refund", "monthly", 0.2),
  ];
}
