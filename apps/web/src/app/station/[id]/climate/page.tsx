import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { ClimateCharts } from "@/components/climate/ClimateCharts";
import { PageShell } from "@/components/Chrome";
import { Skeleton, UpstreamDown } from "@/components/states";
import registry from "@/generated/stations.json";
import { getClimateToday } from "@/lib/api";
import { pageMeta } from "@/lib/site";
import type { ClimateTodayResponse } from "@/lib/types";

const KNOWN = new Map(registry.stations.map((s) => [s.id, s]));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const NORMAL_SOURCE = { cli: "NWS climate report", acis: "RCC-ACIS 1991–2020" } as const;

export async function generateMetadata({
  params,
}: PageProps<"/station/[id]/climate">): Promise<Metadata> {
  const { id } = await params;
  const st = KNOWN.get(id.toUpperCase());
  if (!st) return { title: "Station not found", robots: { index: false } };
  return pageMeta({
    title: `${st.id} ${st.name} — climate: normals, records and history`,
    description: `Normal and record highs and lows for ${st.id} (${st.name}), how often it gets this warm on this date, the warmest months and the year so far, from NOAA RCC-ACIS.`,
    path: `/station/${st.id}/climate`,
    defaultImage: false,
  });
}

export function generateStaticParams(): { id: string }[] {
  return registry.stations.map((s) => ({ id: s.id }));
}

/** v3 Phase 13: the Climate page (design Climate.dc.html). The first card is free; the charts
 * are Premium (client-loaded, locked teaser for everyone else). */
export default async function ClimatePage({ params }: PageProps<"/station/[id]/climate">) {
  const { id } = await params;
  const st = KNOWN.get(id.toUpperCase());
  if (!st) notFound();
  return (
    <PageShell active="stations">
      <main
        id="main"
        className="mx-auto flex w-full max-w-(--container-content) flex-col gap-6 px-4 pt-7 pb-14 sm:px-8"
      >
        <div className="flex flex-col gap-1">
          <Link href={`/station/${st.id}`} className="text-[13px]">
            ← {st.id} station page
          </Link>
          <span className="font-mono text-[12.5px] font-semibold tracking-[.04em] text-muted">
            {st.id} · {st.name}
          </span>
          <h1 className="font-display text-[40px] font-bold tracking-[-0.03em]">Climate</h1>
        </div>
        <Suspense fallback={<Skeleton className="h-[110px]" label="Loading today's climate" />}>
          <FreeCard sid={st.id} />
        </Suspense>
        <ClimateCharts stationId={st.id} />
      </main>
    </PageShell>
  );
}

async function FreeCard({ sid }: { sid: string }) {
  const res = await getClimateToday(sid);
  if (!res.ok) return <UpstreamDown what="Climate data" />;
  return <FreeCardView d={res.data} />;
}

function FreeCardView({ d }: { d: ClimateTodayResponse }) {
  const [, m, day] = d.climate_date.split("-").map(Number);
  const yr = d.climate_date.slice(0, 4);
  const item = (label: string, value: React.ReactNode, testId: string) => (
    <div className="flex min-w-[150px] flex-col gap-0.5" data-testid={testId}>
      <span className="text-[12.5px] text-muted">{label}</span>
      <span className="font-mono text-[17px] font-semibold">{value}</span>
    </div>
  );
  const src = (s: "cli" | "acis" | null) =>
    s ? <span className="font-sans text-[12px] font-normal text-muted"> ({NORMAL_SOURCE[s]})</span> : null; // prettier-ignore
  const dep = d.ytd_departure_hi;
  return (
    <section aria-label="Today's climate" data-testid="climate-free" className="flex flex-wrap items-center gap-x-8 gap-y-3 rounded-[14px] border border-border bg-surface px-5 py-4">
      <span className="rounded-full bg-[#E6F2F1] px-2 py-[3px] text-[10px] font-semibold tracking-[.06em] text-[#064F4B]">FREE</span>
      {item(`Today · ${MONTHS[m! - 1]} ${day} normal`, d.normal_high_f !== null ? <>{d.normal_high_f}°{src(d.normal_high_source)} / {d.normal_low_f ?? "—"}°{src(d.normal_low_source)}</> : "—", "climate-free-normal")}
      {item("Record high", d.record_high ? `${d.record_high.value_f}° (${d.record_high.years.join(", ")})` : "—", "climate-free-record-high")}
      {item("Record low", d.record_low ? `${d.record_low.value_f}° (${d.record_low.years.join(", ")})` : "—", "climate-free-record-low")}
      {item(`${yr} so far`, dep === null ? "—" : dep === 0 ? "at the normal high" : `${dep > 0 ? "+" : "−"}${Math.abs(dep).toFixed(1)}° ${dep > 0 ? "warmer" : "colder"} than normal`, "climate-free-ytd")}
    </section>
  ); // prettier-ignore
}
