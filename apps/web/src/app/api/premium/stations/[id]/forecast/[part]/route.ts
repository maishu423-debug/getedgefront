import registry from "@/generated/stations.json";
import { premiumProxy } from "@/lib/premium/server";

const KNOWN = new Set(registry.stations.map((s) => s.id));
/** v3 Phase 14 (data only until the designs arrive): NBM range chances, model accuracy, rise
 * left today, NWS forecast evolution. */
const PARTS = new Set(["ranges", "accuracy", "rise", "evolution"]);

export async function GET(
  _req: Request,
  ctx: RouteContext<"/api/premium/stations/[id]/forecast/[part]">,
) {
  const { id, part } = await ctx.params;
  const sid = id.toUpperCase();
  if (!KNOWN.has(sid) || !PARTS.has(part)) {
    return Response.json(
      { error: "bad request" },
      { status: 400, headers: { "Cache-Control": "private, no-store" } },
    );
  }
  return premiumProxy(`forecast-${part}`, `/stations/${sid}/forecast/${part}`);
}
