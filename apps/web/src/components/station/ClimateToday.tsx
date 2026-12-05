/**
 * v3 Phase 13 (free): "Today vs climate" and "Release schedule" (design StationV3Full).
 *
 * Records and normals come from RCC-ACIS: the NWS threaded record where one exists (it matches
 * the CLI), else the station's own record, labelled as such. The release schedule is learned
 * from when each report was issued over the last 60 days; it is not an NWS schedule.
 */
import Link from "next/link";

import type { ClimateRecord, ClimateTodayResponse, HighSoFar, ReleaseRow } from "@/lib/types";
import { hhmmTo12h } from "@/lib/time";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function dayLabel(iso: string): string {
  const [, m, d] = iso.split("-").map(Number);
  return `${MONTHS[m! - 1]} ${d}`;
}

/** Standard-time abbreviation (the reports use local standard time all year). */
function stdAbbrev(tz: string): string {
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "short" }).formatToParts(new Date(Date.UTC(2026, 0, 15, 12))); // prettier-ignore
  return parts.find((p) => p.type === "timeZoneName")?.value ?? "LST";
}

function years(r: ClimateRecord): string {
  return r.years.length > 3
    ? `${r.years.slice(-3).join(", ")} and ${r.years.length - 3} earlier`
    : r.years.join(", ");
}

/** Clock time of an instant in local standard time ("4:31 PM"), whatever the season. */
function lstClock(iso: string, stdOffsetMin: number): string {
  const d = new Date(Date.parse(iso) + stdOffsetMin * 60_000);
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return hhmmTo12h(`${hh}:${mm}`);
}

const NORMAL_SOURCE = { cli: "NWS climate report", acis: "RCC-ACIS 1991–2020" } as const;

/** A normal with its source next to it (owner 2026-12-05: the CLI's normal when it has one). */
function Normal({ value, source }: { value: number | null; source: "cli" | "acis" | null }) {
  if (value === null || source === null) return <>—</>;
  return (
    <>
      {value}° <span className="font-sans text-[12.5px] font-normal text-muted">({NORMAL_SOURCE[source]})</span>
    </>
  );
} // prettier-ignore

function signed(n: number): string {
  return n > 0 ? `+${n}°` : n < 0 ? `−${Math.abs(n)}°` : "0°";
}

function Row({
  label,
  children,
  testId,
}: {
  label: string;
  children: React.ReactNode;
  testId?: string;
}) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-hairline py-2 last:border-b-0" data-testid={testId}>
      <span className="text-[13.5px] text-text-2">{label}</span>
      <span className="font-mono text-[15px] font-semibold">{children}</span>
    </div>
  ); // prettier-ignore
}

export function ClimateToday({
  data,
  tz,
  stdOffsetMin,
  highSoFar,
  failed,
}: {
  data: ClimateTodayResponse | null;
  tz: string;
  stdOffsetMin: number;
  highSoFar: HighSoFar | null;
  failed: boolean;
}) {
  return (
    <div className="flex flex-wrap items-stretch gap-6">
      <ClimateCard data={data} highSoFar={highSoFar} failed={failed} />
      <ScheduleCard rows={data?.releases ?? []} tz={tz} off={stdOffsetMin} failed={failed} />
    </div>
  );
}

function ClimateCard({
  data,
  highSoFar,
  failed,
}: {
  data: ClimateTodayResponse | null;
  highSoFar: HighSoFar | null;
  failed: boolean;
}) {
  const hasClimate = !!data && (data.record_high || data.normal_high_f !== null);
  const hi = highSoFar ? (highSoFar.temp?.f_rounded ?? Math.round(highSoFar.value_f)) : null;
  const since = data?.since?.slice(0, 4);
  return (
    <section
      aria-labelledby="h-clim"
      data-testid="climate-today"
      className="flex min-w-0 flex-[1_1_380px] flex-col gap-2 rounded-[14px] border border-border bg-surface px-5 py-4"
    >
      <h2 id="h-clim" className="font-display text-xl font-semibold">
        Today vs climate{data ? <span className="font-sans text-[15px] font-medium text-muted"> · {dayLabel(data.climate_date)}</span> : null}
      </h2>
      {failed ? (
        <p className="text-[13.5px] text-text-2">Climate data is unavailable right now.</p>
      ) : !hasClimate ? (
        <p className="text-[13.5px] text-text-2" data-testid="climate-none">
          No climate history is available for this station yet.
        </p>
      ) : (
        <>
          <div>
            <Row label="Normal high" testId="climate-normal-high">
              <Normal value={data.normal_high_f} source={data.normal_high_source} />
            </Row>
            <Row label="Normal low" testId="climate-normal-low">
              <Normal value={data.normal_low_f} source={data.normal_low_source} />
            </Row>
            <Row label="Record high" testId="climate-record-high">
              {data.record_high ? <>{data.record_high.value_f}° <span className="font-sans text-[13px] font-normal text-muted">({years(data.record_high)})</span></> : "—"}
            </Row>
            <Row label="Record low" testId="climate-record-low">
              {data.record_low ? <>{data.record_low.value_f}° <span className="font-sans text-[13px] font-normal text-muted">({years(data.record_low)})</span></> : "—"}
            </Row>
            {hi !== null && data.normal_high_f !== null ? (
              <Row label="High so far vs normal" testId="climate-departure">
                {signed(hi - data.normal_high_f)}
              </Row>
            ) : null}
          </div>
          <Link href={`/station/${data.station_id}/climate`} className="self-start text-[13.5px] font-semibold" data-testid="climate-charts-link">
            Climate charts →
          </Link>
          <p className="text-[12px] text-muted-2" data-testid="climate-source">
            Records: NOAA RCC-ACIS
            {data.normal_high_f !== null ? "; normals as labelled" : " (no normals published for this station)"}
            {since
              ? data.threaded
                ? ` · records since ${since} (NWS threaded record).`
                : ` · records since ${since} at this station; they may differ from the NWS record.`
              : "."}{" "}
            Today does not count toward a record here.
          </p>
        </>
      )}
    </section>
  ); // prettier-ignore
}

function ScheduleCard({
  rows,
  tz,
  off,
  failed,
}: {
  rows: ReleaseRow[];
  tz: string;
  off: number;
  failed: boolean;
}) {
  const zone = stdAbbrev(tz);
  return (
    <section
      aria-labelledby="h-sched"
      data-testid="release-schedule"
      className="flex min-w-0 flex-[1_1_380px] flex-col gap-2 rounded-[14px] border border-border bg-surface px-5 py-4"
    >
      <h2 id="h-sched" className="font-display text-xl font-semibold">
        Release schedule
      </h2>
      {failed ? (
        <p className="text-[13.5px] text-text-2">The release schedule is unavailable right now.</p>
      ) : rows.length === 0 ? (
        <p className="text-[13.5px] text-text-2">No DSM or CLI reports received for this station yet.</p>
      ) : (
        <ul className="flex flex-col">
          {rows.map((r) => (
            <li key={r.series} data-testid={`release-${r.series}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-hairline py-2 text-[13.5px] last:border-b-0">
              <span className="rounded-md bg-[#EEF1EF] px-2 py-0.5 font-mono text-[11.5px] font-semibold text-text-2">{r.label}</span>
              <ReleaseText r={r} off={off} zone={zone} />
            </li>
          ))}
        </ul>
      )}
      <p className="text-[12px] text-muted-2">
        Times learned from when each report was issued over the last 60 days (median and typical
        range), in local standard time. Not an NWS schedule.
      </p>
    </section>
  ); // prettier-ignore
}

function ReleaseText({ r, off, zone }: { r: ReleaseRow; off: number; zone: string }) {
  if (!r.usual_local) {
    return <span className="text-text-2">Learning: {r.samples} of 7 reports seen so far</span>;
  }
  const usual = hhmmTo12h(r.usual_local);
  const range = r.range_local ? `${hhmmTo12h(r.range_local[0])}–${hhmmTo12h(r.range_local[1])}` : null;
  if (r.issued_today_at) {
    return (
      <span>
        Usually <b>{usual}</b> {zone}{" "}
        <span className="text-muted">· issued today {lstClock(r.issued_today_at, off)} ✓</span>
      </span>
    );
  }
  return (
    <span>
      Next expected <b>{r.next_expected_at ? lstClock(r.next_expected_at, off) : usual}</b> {zone}
      {range ? <span className="text-muted"> (usually {range})</span> : null}
    </span>
  );
} // prettier-ignore
