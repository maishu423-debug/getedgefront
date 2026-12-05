import registry from "@/generated/stations.json";
import { premiumProxy } from "@/lib/premium/server";

const KNOWN = new Set(registry.stations.map((s) => s.id));
const RANGES = new Set(["year", "12m"]);

/** Climate page charts for one station (Premium only; v3 Phase 13). */
export async function GET(req: Request, ctx: RouteContext<"/api/premium/stations/[id]/climate">) {
  const { id } = await ctx.params;
  const sid = id.toUpperCase();
  const range = new URL(req.url).searchParams.get("range") ?? "year";
  if (!KNOWN.has(sid) || !RANGES.has(range)) {
    return Response.json(
      { error: "bad request" },
      { status: 400, headers: { "Cache-Control": "private, no-store" } },
    );
  }
  return premiumProxy("climate", `/stations/${sid}/climate?range=${range}`);
}
