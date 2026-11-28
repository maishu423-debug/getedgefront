import { proxyGet } from "@/lib/proxy";

/** Phase 11 B6: 5-minute data coverage per station (counts, gaps, delays; never readings). */
export async function GET(req: Request) {
  const h = Number(new URL(req.url).searchParams.get("hours") ?? "48");
  const hours = Number.isInteger(h) && h >= 1 && h <= 72 ? h : 48;
  return proxyGet(`/status/hf-coverage?hours=${hours}`);
}
