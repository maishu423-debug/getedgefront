import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { PageShell } from "@/components/Chrome";
import { RelativeAge } from "@/components/RelativeAge";
import { Skeleton, UpstreamDown } from "@/components/states";
import { getStatus } from "@/lib/api";
import { COVERAGE, inFiveMinuteFeed } from "@/lib/coverage";
import { formatZulu } from "@/lib/time";
import type { HfStatus, SourceStatus } from "@/lib/types";
import { pageMeta } from "@/lib/site";

export const metadata: Metadata = pageMeta({
  title: "Status",
  description:
    "Live status of every EdgeFront data feed: when each was last checked and its latest data.",
  path: "/status",
});

/** A 5-minute station counts as delayed after this long without a reading (owner, Phase 10). */
const HF_STALE_MIN = 30;

export default function StatusPage() {
  return (
    <PageShell>
      <main id="main" className="mx-auto flex w-full max-w-[960px] flex-col gap-6 px-4 pt-10 pb-16 sm:px-8">
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-[36px] font-bold tracking-[-0.02em]">Status</h1>
          <p className="max-w-2xl text-text-2">
            Each feed as EdgeFront sees it: when it was last checked successfully and the time of
            the newest data it brought. Credits and licences are on <Link href="/sources">Sources</Link>.
          </p>
        </div>
        <Suspense fallback={<Skeleton className="h-[560px]" label="Loading status" />}>
          <Feeds />
        </Suspense>
      </main>
    </PageShell>
  );
} // prettier-ignore

async function Feeds() {
  const res = await getStatus();
  if (!res.ok) return <UpstreamDown what="The status service" />;
  const { generated_at, sources, hfmetar, nearby } = res.data;
  return (
    <>
      <p className="-mt-3 font-mono text-[12.5px] text-muted-2" data-testid="status-generated">
        Checked {formatZulu(generated_at)}
        <RelativeAge iso={generated_at} prefix=" · " />
      </p>
      {nearby && nearby.total ? (
        <p className="-mt-3 text-[13px] text-text-2" data-testid="status-nearby">
          Nearby stations reporting in the last 75 min: {nearby.reporting_75m} of {nearby.total}
        </p>
      ) : null}
      <ul className="flex flex-col divide-y divide-hairline rounded-[14px] border border-border bg-surface">
        {hfmetar ? <FiveMinute hf={hfmetar} now={generated_at} /> : null}
        {sources.filter((s) => s.key !== "worker").map((s) => (
          <Row key={s.key} s={s} />
        ))}
      </ul>
    </>
  );
} // prettier-ignore

function Pill({ ok }: { ok: boolean }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-[13px] font-semibold ${ok ? "text-fresh" : "text-[#8A4100]"}`}>
      <span aria-hidden className={`size-2 rounded-full ${ok ? "bg-fresh" : "bg-warn"}`} />
      {ok ? "OK" : "Delayed"}
    </span>
  );
} // prettier-ignore

function Row({ s }: { s: SourceStatus }) {
  return (
    <li className="grid gap-x-4 gap-y-1 px-5 py-3.5 sm:grid-cols-[1fr_90px_220px]" data-testid="status-row" data-key={s.key}>
      <div className="flex flex-col">
        <span className="font-semibold">{s.label}</span>
        <span className="text-[12.5px] text-muted-2">{s.producer}</span>
      </div>
      <Pill ok={s.healthy} />
      <div className="flex flex-col font-mono text-[12.5px] text-text-2">
        <span>
          Last ok {s.last_success_at ? formatZulu(s.last_success_at) : "never"}
          <RelativeAge iso={s.last_success_at} prefix=" · " />
        </span>
        {s.last_item_time ? <span>Newest data {formatZulu(s.last_item_time)}</span> : null}
      </div>
    </li>
  );
} // prettier-ignore

function FiveMinute({ hf, now }: { hf: HfStatus; now: string }) {
  const ageMin = hf.last_reading_at ? (Date.parse(now) - Date.parse(hf.last_reading_at)) / 60_000 : null;
  const ok = ageMin !== null && ageMin <= HF_STALE_MIN;
  const missing = hf.stations_missing_30m.filter(inFiveMinuteFeed); // KNYC/KBKF aren't in the feed
  const reporting = hf.stations_reporting_30m.length;
  const lat = hf.latency.ingested;
  const min = (s: number | null | undefined) => (s == null ? "—" : `${Math.round(s / 60)} min`);
  return (
    <li className="grid gap-x-4 gap-y-1 px-5 py-3.5 sm:grid-cols-[1fr_90px_220px]" data-testid="status-row" data-key="hfmetar">
      <div className="flex flex-col">
        <span className="font-semibold">5-minute ASOS data (Premium)</span>
        <span className="text-[12.5px] text-muted-2">NOAA MADIS</span>
        <span className="text-[12.5px] text-text-2">
          {reporting} of {COVERAGE.inFeed} stations reported in the last {HF_STALE_MIN} min
          {missing.length ? ` · missing: ${missing.join(", ")}` : ""}
          {lat && lat.count ? ` · delay ${min(lat.p50_s)} typical, 95% within ${min(lat.p95_s)} (last ${hf.latency.window_hours} h)` : ""}
        </span>
      </div>
      <Pill ok={ok} />
      <div className="flex flex-col font-mono text-[12.5px] text-text-2">
        <span>
          Last ok {hf.last_success_at ? formatZulu(hf.last_success_at) : "never"}
          <RelativeAge iso={hf.last_success_at} prefix=" · " />
        </span>
        {hf.last_reading_at ? <span>Newest data {formatZulu(hf.last_reading_at)}</span> : null}
      </div>
    </li>
  );
} // prettier-ignore
