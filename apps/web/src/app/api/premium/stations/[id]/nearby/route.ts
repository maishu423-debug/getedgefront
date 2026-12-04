import registry from "@/generated/stations.json";
import { premiumProxy } from "@/lib/premium/server";

const KNOWN = new Set(registry.stations.map((s) => s.id));

/** A settlement station and its reviewed neighbours, upwind first (Premium only; v3 Phase 12). */
export async function GET(_req: Request, ctx: RouteContext<"/api/premium/stations/[id]/nearby">) {
  const { id } = await ctx.params;
  const sid = id.toUpperCase();
  if (!KNOWN.has(sid)) {
    return Response.json(
      { error: "bad request" },
      { status: 400, headers: { "Cache-Control": "private, no-store" } },
    );
  }
  return premiumProxy("nearby", `/stations/${sid}/nearby`);
}
