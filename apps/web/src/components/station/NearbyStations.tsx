"use client";

import nearbyMeta from "@/generated/nearby.json";
import { usePremiumData, usePremiumTier } from "@/lib/premium/client";
import type { NearbyResponse, NearbyStation } from "@/lib/premium/types";
import { conversionTooltip } from "@/lib/temp";

import { TrialButton } from "../billing/TrialButton";
import { LockIcon } from "../LockIcon";
import { Skeleton, UpstreamDown } from "../states";

type Meta = {
  id: string;
  name: string;
  km: number;
  bearing: number;
  compass: string;
  settlement: boolean;
};
const META = nearbyMeta.stations as Record<string, Meta[]>;

const SOURCES =
  'Sources: METAR (aviationweather.gov) and 5-minute ASOS via NOAA MADIS. "30 min" = change since the reading closest to 30 minutes ago. A station without a reading in the last 75 min shows "no recent reading".';

/**
 * Nearby stations (v3 Phase 12 E, design StationV3Full → "Nearby stations").
 * Premium: the upwind notice, the table (settlement station pinned, then upwind first) and a small
 * sketch map; refreshed every 60 s while the tab is visible, values never blanked on an error.
 * Free and signed out: names and distances only (metadata from data/nearby.yaml, built in),
 * grey bars instead of values, the trial button. No reading is ever in their HTML or responses.
 */
export function NearbyStations({ stationId }: { stationId: string }) {
  const { pending, premium } = usePremiumTier();
  const meta = META[stationId] ?? [];
  const data = usePremiumData<NearbyResponse>(`/api/premium/stations/${stationId}/nearby`, premium);
  const d = data.data;
  const wind =
    d && d.order.basis === "wind" && d.order.wind_from_deg !== null
      ? `${stationId} wind ${String(d.order.wind_from_deg).padStart(3, "0")}° at ${d.order.wind_kt} kt`
      : (d?.order.note ?? null);

  return (
    <section
      aria-labelledby="h-nearby"
      data-testid="nearby"
      className="overflow-hidden rounded-[14px] border border-border bg-surface below-fold"
    >
      <div className="flex flex-col gap-0.5 border-b border-border px-5 py-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 id="h-nearby" className="font-display text-xl font-semibold">
            Nearby stations
          </h2>
          <span className="inline-flex items-center gap-1 rounded-full bg-premium-bg px-2 py-[3px] text-[10px] font-semibold tracking-[.06em] text-premium-text">
            <LockIcon size={10} />
            PREMIUM
          </span>
        </div>
        <span className="text-[12.5px] text-muted-2" data-testid="nearby-sub">
          Public airport stations within 50 km · upwind first
          {premium && wind ? ` (${wind})` : ""} · 5-minute data where available
        </span>
      </div>

      {!meta.length ? (
        <p className="px-5 py-4 text-[13.5px] text-text-2">No public airport station within 50 km.</p>
      ) : pending ? (
        <div className="p-5">
          <Skeleton className="h-[300px]" label="Loading nearby stations" />
        </div>
      ) : !premium || data.status === "forbidden" ? (
        <Locked stationId={stationId} meta={meta} />
      ) : !d ? (
        <div className="p-5">
          {data.status === "error" ? (
            <UpstreamDown what="Nearby stations" />
          ) : (
            <Skeleton className="h-[300px]" label="Loading nearby stations" />
          )}
        </div>
      ) : (
        <div className="flex flex-col gap-4 p-5">
          {d.notice ? (
            <p
              role="status"
              data-testid="nearby-notice"
              className="rounded-[10px] border border-[#F0C987] bg-[#FFF6E5] px-3.5 py-2.5 text-[13.5px] text-[#6B3A00]"
            >
              {d.notice.text}
            </p>
          ) : null}
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start">
            <Table rows={d.stations} />
            <Sketch data={d} />
          </div>
        </div>
      )}

      <div className="bg-[#F7F8F6] px-5 py-3 text-xs text-muted-2">
        {SOURCES}
        {premium && data.failed ? " · Connection lost · retrying" : ""}
      </div>
    </section>
  );
} // prettier-ignore

const th =
  "sticky top-0 border-b border-border bg-surface px-3 py-2.5 text-left text-[11px] font-semibold tracking-[.04em] whitespace-nowrap text-muted-2 uppercase";
const td = "border-b border-hairline px-3 py-2.5 whitespace-nowrap";

function signed(n: number) {
  return n > 0 ? `+${n}°` : n < 0 ? `−${Math.abs(n)}°` : "0°";
}

function windText(s: NearbyStation) {
  const w = s.latest?.wind;
  if (!w) return "—";
  if (w.kt === 0) return "calm";
  if (w.variable || w.dir_deg === null) return w.kt !== null ? `VRB ${w.kt} kt` : "—";
  return `${String(w.dir_deg).padStart(3, "0")}° ${w.kt ?? "—"}${w.gust_kt ? `G${w.gust_kt}` : ""} kt`;
}

function age(min: number) {
  return min < 1 ? "just now" : `${min} min ago`;
}

function Table({ rows }: { rows: NearbyStation[] }) {
  return (
    <div
      className="relative min-w-0 flex-1 overflow-x-auto rounded-[10px] border border-border focus-visible:ring-2 focus-visible:ring-brand/50 focus-visible:outline-none"
      tabIndex={0}
      role="region"
      aria-label="Nearby stations table"
    >
      <table className="w-full border-collapse text-[13px]">
        <caption className="sr-only">Nearby stations, upwind first</caption>
        <thead>
          <tr>
            <th scope="col" className={`${th} left-0 z-[2]`}>Station</th>
            <th scope="col" className={th}>Distance</th>
            <th scope="col" className={th}>Upwind</th>
            <th scope="col" className={th}>Now</th>
            <th scope="col" className={th}>30 min</th>
            <th scope="col" className={th}>High so far</th>
            <th scope="col" className={th}>Wind</th>
            <th scope="col" className={th}>Reading</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => {
            const t = s.latest?.temp ?? null;
            const tip = t ? conversionTooltip(t) : "";
            const hi = s.high_so_far?.temp ?? null;
            return (
              <tr key={s.station_id} data-testid="nearby-row" data-station={s.station_id}
                className={s.is_settlement ? "bg-[#F4F6F3]" : "bg-surface"}>
                <th scope="row" className={`${td} sticky left-0 z-[1] bg-inherit text-left font-normal`}>
                  <span className="font-mono font-semibold">{s.station_id}</span>
                  <span className="block max-w-[180px] truncate text-[12px] text-muted-2" title={s.name}>
                    {s.is_settlement ? "Settlement station" : s.name}
                    {s.also_settlement ? " · also a settlement station" : ""}
                  </span>
                </th>
                <td className={td}>{s.is_settlement ? "—" : `${Math.round(s.distance_km)} km ${s.compass ?? ""}`}</td>
                <td className={td}>
                  {s.upwind ? (
                    <span className="rounded bg-[#E6F2F1] px-1.5 py-0.5 text-[10.5px] font-semibold tracking-[.04em] text-brand">UPWIND</span>
                  ) : null}
                </td>
                <td className={`${td} font-mono font-semibold`} title={tip}>
                  {t ? `${t.f_rounded}°` : "—"}
                  {tip ? <span className="sr-only">{` (${tip})`}</span> : null}
                </td>
                <td className={`${td} font-mono`} title={s.change_30 ? `${s.change_30.f.toFixed(1)} °F unrounded, over ${Math.round(s.change_30.minutes)} min` : "No reading 20–40 min earlier"}>
                  {s.change_30 ? signed(s.change_30.f_rounded) : "—"}
                </td>
                <td className={`${td} font-mono`} title={hi ? conversionTooltip(hi) : ""}>{hi ? `${hi.f_rounded}°` : "—"}</td>
                <td className={`${td} font-mono`}>{windText(s)}</td>
                <td className={`${td} text-text-2`}>
                  {s.no_recent_reading ? (
                    <span className="text-[#8A4100]">no recent reading</span>
                  ) : s.latest ? (
                    `${age(s.latest.age_minutes)}${s.latest.source === "hfmetar" ? "" : ` · ${s.latest.source.toUpperCase()}`}`
                  ) : (
                    "—"
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
} // prettier-ignore

/** 25/50 km rings, the upwind sector shaded, neighbours by bearing and distance, the wind arrow.
 * The table above is the main view; the sketch has a text alternative. */
function Sketch({ data }: { data: NearbyResponse }) {
  const R = 110; // px for 50 km
  const c = 130;
  const pos = (bearing: number, km: number) => {
    const a = ((bearing - 90) * Math.PI) / 180;
    const r = (Math.min(km, 50) / 50) * R;
    return [c + r * Math.cos(a), c + r * Math.sin(a)] as const;
  };
  const wind = data.order.basis === "wind" ? data.order.wind_from_deg : null;
  const sector = (() => {
    if (wind === null) return null;
    const [x1, y1] = pos(wind - 45, 50);
    const [x2, y2] = pos(wind + 45, 50);
    return `M${c},${c} L${x1},${y1} A${R},${R} 0 0 1 ${x2},${y2} Z`;
  })();
  const neighbours = data.stations.filter((s) => !s.is_settlement && s.bearing_deg !== null);
  const alt = `Sketch of ${data.station_id} and ${neighbours.length} nearby stations within 50 km${
    wind !== null ? `; wind from ${wind}°, upwind: ${neighbours.filter((s) => s.upwind).map((s) => s.station_id).join(", ") || "none"}` : ""
  }.`;
  return (
    <figure className="flex shrink-0 flex-col items-center gap-1.5">
      <svg width={260} height={260} viewBox="0 0 260 260" role="img" aria-label={alt} data-testid="nearby-sketch">
        <title>{alt}</title>
        {sector ? <path d={sector} fill="#E6F2F1" /> : null}
        <circle cx={c} cy={c} r={R} fill="none" stroke="#C9D1CE" />
        <circle cx={c} cy={c} r={R / 2} fill="none" stroke="#DDE1DC" strokeDasharray="3 3" />
        <text x={c} y={c + R / 2 + 11} fontSize="9" fill="#6B7673" textAnchor="middle">25 km</text>
        <text x={c} y={c + R + 11} fontSize="9" fill="#6B7673" textAnchor="middle">50 km</text>
        {wind !== null ? (
          <g transform={`rotate(${wind} ${c} ${c})`} data-testid="nearby-wind-arrow">
            <line x1={c} y1={c - R - 14} x2={c} y2={c - R + 10} stroke="#0A6E69" strokeWidth="2" />
            <path d={`M${c - 5},${c - R + 4} L${c},${c - R + 12} L${c + 5},${c - R + 4}`} fill="none" stroke="#0A6E69" strokeWidth="2" />
          </g>
        ) : null}
        {neighbours.map((s) => {
          const [x, y] = pos(s.bearing_deg!, s.distance_km);
          const v = s.latest ? String(s.latest.temp.f_rounded) : "—";
          return (
            <g key={s.station_id}>
              <circle cx={x} cy={y} r={4} fill={s.upwind ? "#0A6E69" : "#8A9693"} />
              <text x={x + 6} y={y + 3} fontSize="10" fontWeight="600" fill="#101A1C">{v}</text>
              <text x={x + 6} y={y + 13} fontSize="8.5" fill="#5C6865">{s.station_id}</text>
            </g>
          );
        })}
        <circle cx={c} cy={c} r={5} fill="#101A1C" />
        <text x={c + 7} y={c + 4} fontSize="10" fontWeight="700" fill="#101A1C">{data.station_id}</text>
      </svg>
      <figcaption className="max-w-[260px] text-center text-[11.5px] text-muted-2">
        Sketch: distance rings 25 / 50 km; shaded = upwind (±45° of the wind). Full map view on the Map page.
      </figcaption>
    </figure>
  );
} // prettier-ignore

/** Free and signed out: metadata only (no readings), grey bars, the trial button. */
function Locked({ stationId, meta }: { stationId: string; meta: Meta[] }) {
  return (
    <div className="flex flex-col gap-3 p-5" data-testid="nearby-locked">
      <div className="overflow-x-auto rounded-[10px] border border-border" role="region" aria-label="Nearby stations (Premium values hidden)" tabIndex={0}>
        <table className="w-full border-collapse text-[13px]">
          <caption className="sr-only">Nearby stations within 50 km; values are Premium only</caption>
          <thead>
            <tr>
              <th scope="col" className={`${th} left-0`}>Station</th>
              <th scope="col" className={th}>Distance</th>
              <th scope="col" className={th}>Now · 30 min · High so far · Wind</th>
            </tr>
          </thead>
          <tbody>
            {meta.map((m) => (
              <tr key={m.id} data-testid="nearby-row" data-station={m.id}>
                <th scope="row" className={`${td} sticky left-0 bg-surface text-left font-normal`}>
                  <span className="font-mono font-semibold">{m.id}</span>
                  <span className="block max-w-[200px] truncate text-[12px] text-muted-2" title={m.name}>{m.name}</span>
                </th>
                <td className={td}>{`${Math.round(m.km)} km ${m.compass}`}</td>
                <td className={td}>
                  <span aria-hidden className="inline-block h-3 w-40 rounded bg-[#E7EAE6] align-middle" />
                  <span className="sr-only">Premium only</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2.5 rounded-[10px] border border-dashed border-[#D9A35A] bg-[#FFF7EC] px-3.5 py-2.5 text-[13.5px] text-[#6B3A00]">
        <span>
          <strong className="font-semibold">See weather coming before it reaches {stationId}.</strong>{" "}
          Live readings from up to 8 nearby stations, upwind first.
        </span>
        <TrialButton />
      </div>
    </div>
  );
} // prettier-ignore
