import { premiumProxy } from "@/lib/premium/server";

/** Neighbours inside the map's view, W,S,E,N (Premium only; v3 Phase 12). Loaded by bbox only
 * when zoomed in, never all at once. */
export async function GET(req: Request) {
  const bbox = new URL(req.url).searchParams.get("bbox") ?? "";
  const parts = bbox.split(",").map(Number);
  const ok =
    parts.length === 4 &&
    parts.every(Number.isFinite) &&
    parts[0]! < parts[2]! &&
    parts[1]! < parts[3]! &&
    (parts[2]! - parts[0]!) * (parts[3]! - parts[1]!) <= 100;
  if (!ok) {
    return Response.json(
      { error: "bad request" },
      { status: 400, headers: { "Cache-Control": "private, no-store" } },
    );
  }
  const clean = parts.map((n) => n.toFixed(4)).join(",");
  return premiumProxy("map-nearby", `/map/nearby?bbox=${clean}`);
}
