import { ImageResponse } from "next/og";

import registry from "@/generated/stations.json";

/** Per-station share image (Phase 11 B7): the EdgeFront mark, the station's ID and name. Static,
 * built once per station: never a live value. */
export const alt = "EdgeFront station page";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export function generateStaticParams() {
  return registry.stations.map((s) => ({ id: s.id }));
}

export default async function Image({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const st = registry.stations.find((s) => s.id === id.toUpperCase());
  const name = st?.name ?? "Weather station";
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "center", padding: "0 90px", background: "#F4F5F2", color: "#101A1C" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
          <svg width="72" height="72" viewBox="0 0 32 32">
            <rect width="32" height="32" rx="7" fill="#0A6E69" />
            <g transform="translate(3 6.2) scale(0.765)">
              <path d="M1 17 C9 17 11 7 17 7 S25 17 33 17" fill="none" stroke="#fff" strokeWidth="3.1" strokeLinecap="round" />
              <path d="M7 14.6 L10.6 10.2 L12.4 15.2 Z M15.2 7.4 L19.4 3.6 L19.8 8.6 Z M23.4 11.2 L28 8.8 L26.8 14 Z" fill="#fff" />
            </g>
          </svg>
          <span style={{ fontSize: 40, fontWeight: 700, color: "#0A6E69" }}>EdgeFront</span>
        </div>
        <span style={{ fontSize: 150, fontWeight: 700, letterSpacing: "-0.03em", marginTop: 40, lineHeight: 1 }}>{st ? st.id : id.toUpperCase()}</span>
        <span style={{ fontSize: 52, marginTop: 18, color: "#2B3836" }}>{name}</span>
        <span style={{ fontSize: 30, marginTop: 34, color: "#5C6865" }}>Observed weather with its source and time stamp</span>
      </div>
    ),
    size,
  );
} // prettier-ignore
