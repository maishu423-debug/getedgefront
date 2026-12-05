/**
 * Premium 5-minute payloads (v2 Phase 10), as the internal API sends them through the entitled
 * /api/premium/* routes (services/api/src/edgefront_api/schemas.py, "Premium: 5-minute data").
 */
import type { TempValue } from "@/lib/temp";
import type { ClimateDay, DataStatus, HighSoFar, LowSoFar, MetarBrief } from "@/lib/types";

export interface HfSourceRef {
  source: string;
  producer: string;
  attribution: string;
  last_success_at: string | null;
}

export interface HfReading {
  observed_at: string;
  age_minutes: number;
  /** null when the value is missing or off its grid (then only temp_c is shown) */
  temp: TempValue | null;
  temp_c: number | null;
  temp_precision: "whole_c" | "tenths_c" | "off_grid" | null;
  dewpt_c: number | null;
  wind_dir_deg: number | null;
  wind_kt: number | null;
  gust_kt: number | null;
  altim_inhg: number | null;
  vis_mi: number | null;
  precip_in: number | null;
  /** MADIS data descriptor for temperature (V, Q, X, …) */
  qc_temp: string | null;
  /** X, Q or B: left out of the high/low */
  qc_failed: boolean;
  qc: Record<string, unknown> | null;
  revision: number;
  /** the record exactly as transmitted (MADIS LDAD record, not a METAR); null before Phase 10b */
  raw_message?: string | null;
  sky?: { cover: string; base_ft: number | null }[] | null;
  pres_wx?: string | null;
  received_at: string | null;
  ingested_at: string;
}

export interface HfExtreme {
  value_c: number;
  precision: "whole_c" | "tenths_c";
  observed_at: string;
  temp: TempValue;
}

export interface HfSoFar {
  high: HfExtreme | null;
  low: HfExtreme | null;
  readings: number;
  used: number;
  excluded_qc_count: number;
  excluded_off_grid_count: number;
  missing_temp_count: number;
}

export interface MetarSide {
  latest: MetarBrief | null;
  high_so_far: HighSoFar | null;
  low_so_far: LowSoFar | null;
}

export interface HfSeriesResponse {
  generated_at: string;
  station_id: string;
  hours: number;
  stale_after_minutes?: number;
  in_feed: boolean;
  source: HfSourceRef;
  /** oldest first */
  readings: HfReading[];
}

export interface HfCurrentResponse {
  generated_at: string;
  station_id: string;
  status: DataStatus;
  stale_after_minutes: number;
  in_feed: boolean;
  source: HfSourceRef;
  latest: HfReading | null;
  so_far: HfSoFar;
  metar: MetarSide;
  climate_day: ClimateDay;
}

export interface MapStation {
  station_id: string;
  name: string;
  city: string;
  state: string;
  tz: string;
  lat: number | null;
  lon: number | null;
  venues: ("kalshi" | "polymarket" | "polymarket_us" | "robinhood")[];
  status: DataStatus;
  in_feed: boolean;
  hf_latest: HfReading | null;
  hf_so_far: HfSoFar;
  metar: MetarSide;
  /** v3 Phase 12: change over the last 30 minutes (METAR + 5-minute), null when not computable */
  change_30?: NearbyChange | null;
}

export interface MapResponse {
  generated_at: string;
  source: HfSourceRef;
  stations: MapStation[];
}

// ---------------------------------------------------------------- v3 Phase 12: nearby stations

export type NearbySource = "metar" | "speci" | "hfmetar";

export interface NearbyWind {
  /** direction the wind blows from; null = calm / variable / missing */
  dir_deg: number | null;
  kt: number | null;
  gust_kt: number | null;
  variable: boolean;
}

export interface NearbyReading {
  source: NearbySource;
  observed_at: string;
  age_minutes: number;
  temp: TempValue;
  wind: NearbyWind;
}

export interface NearbyChange {
  /** unrounded difference, °F */
  f: number;
  f_rounded: number;
  minutes: number;
  from_source: NearbySource;
  from_observed_at: string;
}

export interface NearbyExtreme {
  temp: TempValue;
  observed_at: string;
  source: NearbySource;
}

export interface NearbyStation {
  station_id: string;
  name: string;
  is_settlement: boolean;
  also_settlement: boolean;
  distance_km: number;
  bearing_deg: number | null;
  compass: string | null;
  upwind: boolean;
  network: string | null;
  five_minute: boolean | null;
  latest: NearbyReading | null;
  change_30: NearbyChange | null;
  high_so_far: NearbyExtreme | null;
  low_so_far: NearbyExtreme | null;
  no_recent_reading: boolean;
}

export interface NearbyResponse {
  generated_at: string;
  station_id: string;
  approved: boolean;
  order: {
    basis: "wind" | "calm" | "variable" | "missing";
    note: string | null;
    wind_from_deg: number | null;
    wind_kt: number | null;
  };
  stations: NearbyStation[];
  notice: { station_id: string; text: string } | null;
}

export interface MapNearbyStation {
  station_id: string;
  name: string;
  lat: number;
  lon: number;
  settlements: string[];
  also_settlement: boolean;
  latest: NearbyReading | null;
  change_30: NearbyChange | null;
  no_recent_reading: boolean;
}

export interface MapNearbyResponse {
  generated_at: string;
  stations: MapNearbyStation[];
}

/** v3 Phase 13: /api/premium/stations/{id}/climate?range=year|12m */
export interface GlanceDay {
  date: string;
  hi: number | null;
  lo: number | null;
  normal_hi: number | null;
  normal_lo: number | null;
  record_hi: number | null;
  record_lo: number | null;
}
export interface ClimateChartsResponse {
  generated_at: string;
  station_id: string;
  range: "year" | "12m";
  start: string;
  end: string;
  latest_day: string | null;
  source_sid: string | null;
  threaded: boolean;
  since: string | null;
  glance: {
    days: GlanceDay[];
    mean_departure_hi: number | null;
    warmer_both: number;
    colder_both: number;
    records_hi: string[];
    records_lo: string[];
  };
  how_often: {
    first_year: number;
    last_year: number;
    window_start: string;
    window_end: string;
    days: number;
    bins: [number, number][];
    threshold_f: number | null;
    threshold_basis: "high_so_far" | "normal_high" | null;
    high_so_far_f: number | null;
    normal_high_f: number | null;
    at_or_above: number;
    most_common: number | null;
  };
  warmest: {
    month: number;
    since: number | null;
    top: [number, number][];
    so_far_days: number;
    so_far_avg: number | null;
    so_far_rank: number | null;
  };
  months: {
    year: number;
    month: number;
    normal_avg_hi: number | null;
    avg_hi: number | null;
    days: number;
    partial: boolean;
  }[];
  calendar: { date: string; hi: number | null; normal_hi: number | null; diff: number | null }[];
}
