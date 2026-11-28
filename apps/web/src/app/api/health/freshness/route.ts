import { connection } from "next/server";

import { getStatus } from "@/lib/api";
import { freshness } from "@/lib/freshness";

/** Public data-freshness check for the uptime monitor (Phase 11 B4): 200 when METAR, 5-minute
 * and forecast data are all fresh, 503 otherwise or when the API can't be reached. States and
 * ages only, never data values. */
export async function GET() {
  await connection();
  const headers = { "Cache-Control": "no-store" };
  const res = await getStatus();
  if (!res.ok) return Response.json({ status: "unavailable" }, { status: 503, headers });
  const f = freshness(res.data);
  return Response.json(f, { status: f.status === "ok" ? 200 : 503, headers });
}
