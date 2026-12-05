import type { Metadata } from "next";
import Link from "next/link";

import { PageShell } from "@/components/Chrome";
import { COVERAGE } from "@/lib/coverage";
import { pageMeta } from "@/lib/site";

export const metadata: Metadata = pageMeta({
  title: "Sources",
  description:
    "Where EdgeFront's data comes from, with each source's licence and credit, and how observed time, the climate day and “high so far” are defined.",
  path: "/sources",
});

/** One compact card per source (v2-polish): what we use it for, the credit, one link. Live
 * status is on /status; schedules and decoding details are not repeated here. */
interface Source {
  name: string;
  use: string;
  credit: string;
  url: string;
}

const SOURCES: Source[] = [
  {
    name: "NOAA Aviation Weather Center",
    use: "Hourly METAR and SPECI reports.",
    credit: "U.S. government data, public domain.",
    url: "https://aviationweather.gov/data/api/",
  },
  {
    name: "National Weather Service",
    use: "Daily Climate Reports (CLI), some ASOS Daily Summaries (DSM), forecasts and Point Forecast Matrices.",
    credit: "U.S. government data, public domain.",
    url: "https://www.weather.gov/documentation/services-web-api",
  },
  {
    name: "NOAA RCC-ACIS",
    use: "Climate history, records and normals.",
    credit: "NOAA Regional Climate Centers (RCC-ACIS); NCEI 1991–2020 normals.",
    url: "https://www.rcc-acis.org/",
  },
  {
    name: "Iowa Environmental Mesonet",
    use: "ASOS Daily Summaries (DSM) that api.weather.gov doesn't carry.",
    credit: "DSM via Iowa Environmental Mesonet, Iowa State University.",
    url: "https://mesonet.agron.iastate.edu/",
  },
  {
    name: "NOAA MADIS · Premium",
    use: `5-minute ASOS readings for ${COVERAGE.inFeed} of ${COVERAGE.total} stations.`,
    credit:
      "5-minute ASOS observations from the NOAA Meteorological Assimilation Data Ingest System (MADIS), provided by the FAA. Not official METAR reports; no METAR quality control.",
    url: "https://madis.ncep.noaa.gov/madis_OMO.shtml",
  },
  {
    name: "OpenFreeMap · Premium map",
    use: "The street map under the station markers.",
    credit:
      "Map data © OpenStreetMap contributors (ODbL). Tiles © OpenMapTiles (CC BY 4.0), served by OpenFreeMap. Fallback outline: U.S. Census Bureau, public domain.",
    url: "https://openfreemap.org/",
  },
  {
    name: "GFS (NOAA / NCEP)",
    use: "GFS model guidance.",
    credit: "U.S. government data, public domain.",
    url: "https://registry.opendata.aws/noaa-gfs-bdp-pds/",
  },
  {
    name: "ECMWF",
    use: "IFS and AIFS model guidance.",
    credit:
      "Contains ECMWF open data © ECMWF, licensed under Creative Commons Attribution 4.0 (CC BY 4.0). Values taken at each station's grid point; units converted.",
    url: "https://www.ecmwf.int/en/forecasts/datasets/open-data",
  },
  {
    name: "NWS station guidance",
    use: "NBM, GFS-MOS and LAMP model guidance.",
    credit: "U.S. government data, public domain.",
    url: "https://nomads.ncep.noaa.gov/",
  },
];

const DEFS: [string, string][] = [
  [
    "Observed time",
    "When the sensor measured the value (the report's own time). Shown in UTC (Z) and the station's local time.",
  ],
  [
    "Received / fetched time",
    "When the data reached EdgeFront. Upstream products can arrive minutes after they are observed or issued.",
  ],
  [
    "Age and “stale”",
    "Age is now minus observed time. A station's METAR is marked stale (amber) when the latest report is more than 90 minutes old. A source is marked delayed when its last successful check is older than three times its schedule.",
  ],
  [
    "Climate day",
    "Midnight to midnight local standard time, the day the NWS uses for its climate reports. During daylight saving time it runs from 1:00 AM to 1:00 AM on the local clock.",
  ],
  [
    "High and low so far",
    "The highest (lowest) temperature in any hourly METAR or SPECI since the start of the climate day, plus 6-hour maximum (minimum) groups whose whole 6-hour window falls inside the day. They are not settlement values.",
  ],
  [
    "METAR vs DSM vs CLI",
    "METARs are point readings, usually once an hour. The ASOS Daily Summary (DSM) and the NWS Daily Climate Report (CLI) report the day's true maximum and minimum from the sensor, including peaks between hourly reports, so they can be higher (or lower) than the METAR high. Intraday CLI and DSM issues cover the day so far; the final issue arrives after local midnight. Markets name their own settlement source: read each market's rules.",
  ],
  [
    "Model guidance",
    "Third-party model output, labelled MODEL DATA. Each model shows its latest run: values only at the model's own valid times (never interpolated), at the nearest land grid point (land fraction at least 0.5) or the NWS forecast point, with no height or bias adjustment. “Received” is when EdgeFront first got the run; a run received more than twice the model's usual interval ago is marked stale. Cloud categories (CL, FW, SC, BK, OV; PFM B1/B2) are plotted at fixed midpoints and shown as categories. “Today” is the climate day; “48 h” starts at the climate day's start. EdgeFront does not rank, blend or endorse models.",
  ],
  [
    "Units",
    "Temperatures in °F, rounded to whole degrees with the NWS rule (.5 rounds up) from the reported °C, with the unrounded value alongside. METAR wind in knots; DSM and CLI wind in mph, as published. Model wind in knots (PFM is published in mph and converted).",
  ],
];

export default function SourcesPage() {
  return (
    <PageShell active="sources" iem ecmwf>
      <main
        id="main"
        className="mx-auto flex w-full max-w-[1040px] flex-col gap-6 px-4 pt-8 pb-12 sm:px-8"
      >
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-[36px] font-bold tracking-[-0.02em]">Sources</h1>
          <p className="max-w-2xl text-text-2">
            EdgeFront shows data as received, each value with its source and time stamp. It does not
            change, fill in or forecast values.
          </p>
          <p className="text-sm" data-testid="status-link">
            Live status of every feed: see <Link href="/status">Status</Link>
          </p>
        </div>

        <section aria-labelledby="h-src">
          <h2 id="h-src" className="sr-only">
            Data sources
          </h2>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {SOURCES.map((s) => (
              <li
                key={s.name}
                data-testid="source-card"
                className="flex flex-col gap-1.5 rounded-[12px] border border-border bg-surface p-3.5"
              >
                <h3 className="font-display text-[15px] font-semibold">{s.name}</h3>
                <p className="text-[13.5px] text-ink">{s.use}</p>
                <p className="text-[12px] leading-snug text-muted-2">{s.credit}</p>
                <a href={s.url} className="mt-auto pt-1 text-[12.5px] [overflow-wrap:anywhere]">
                  {new URL(s.url).hostname.replace(/^www\./, "")}
                </a>
              </li>
            ))}
          </ul>
        </section>

        <p
          className="rounded-[12px] border border-border bg-surface px-4 py-3 text-[13.5px] leading-relaxed text-text-2"
          data-testid="rounding-note"
        >
          <span className="font-semibold text-ink">Temperatures</span> are whole °F, rounded the NWS
          way (.5 rounds up) from the reported °C. Where only whole °C is available, as in the
          5-minute data, a value can be 1–2 °F off the station&apos;s own reading, so we show the
          possible readings.
        </p>

        <details className="group rounded-[12px] border border-border bg-surface">
          <summary className="cursor-pointer list-none px-4 py-3 font-semibold marker:hidden">
            <h2 id="h-defs" className="inline text-[15px]">
              Definitions
            </h2>
            <span className="ml-2 text-[13px] font-normal text-muted-2">
              observed time, age, climate day, high so far, METAR vs DSM vs CLI, model guidance,
              units
            </span>
          </summary>
          <dl className="flex flex-col divide-y divide-hairline border-t border-border">
            {DEFS.map(([t, d]) => (
              <div key={t} className="flex flex-col gap-1 px-4 py-3">
                <dt className="font-semibold">{t}</dt>
                <dd className="text-sm leading-relaxed text-text-2">{d}</dd>
              </div>
            ))}
          </dl>
        </details>
      </main>
    </PageShell>
  );
}
