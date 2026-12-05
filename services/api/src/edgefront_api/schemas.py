"""Pydantic response models for /api/v1. Temperatures: °C as stored (1 decimal) + whole °F
for display (NWS rounding: .5 rounds up, FMH-1 2.6.3; §6.1). Times are ISO 8601 UTC."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

DataStatus = Literal["ok", "no_data", "stale"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: Literal["api"] = "api"
    db: Literal["ok", "unreachable"]
    generated_at: datetime


class SourceRef(BaseModel):
    source: str = Field(description="Upstream endpoint the data came from")
    producer: str
    last_success_at: datetime | None = Field(
        None, description="Last successful EdgeFront fetch from this source"
    )


class VenueOut(BaseModel):
    venue: Literal["kalshi", "polymarket", "robinhood", "polymarket_us"]
    kind: Literal["high", "low"]
    market: str | None
    settlement_source: str | None
    rules_url: str | None
    verified: bool
    verified_at: datetime | None


class ClimateDayOut(BaseModel):
    date: date
    basis: Literal["LST", "LOCAL"]
    start: datetime
    end: datetime
    ends_in_minutes: int
    elapsed_fraction: float


class SkyLayerOut(BaseModel):
    cover: str
    base_ft: int | None
    type: str | None = None


class TempValueOut(BaseModel):
    """A temperature with both the exact and the whole-°F value (v2 Phase 9 B9)."""

    c: float = Field(description="Degrees Celsius as reported")
    f_exact: float = Field(description="°C * 9/5 + 32, not rounded")
    f_rounded: int = Field(description="Whole °F, NWS rounding (.5 rounds up, FMH-1 2.6.3)")
    f_possible: list[int] | None = Field(
        description="Whole-°F readings an ASOS station (measures in °F) could have made to give "
        "this °C: one for tenths, one or two for whole °C. None at stations measuring in °C"
    )
    precision: Literal["tenths_c", "whole_c"] = Field(
        description="'whole_c': only good to ±0.5 °C (±0.9 °F); show the uncertainty"
    )
    source: Literal["metar_tgroup", "metar_body", "metar_6h_group", "hfmetar"]
    observed_at: datetime


class MetarBrief(BaseModel):
    report_id: int
    report_type: Literal["METAR", "SPECI"]
    observed_at: datetime
    age_minutes: int
    temp_c: float | None
    temp_f: int | None
    temp_precision: Literal["tenths", "whole"] | None
    temp: TempValueOut | None = Field(None, description="Current temperature, exact and rounded")


class MetarOut(MetarBrief):
    raw_text: str
    is_correction: bool
    superseded: bool = Field(description="A later COR replaced this report")
    fetched_at: datetime
    dewpt_c: float | None
    dewpt_f: int | None
    rh_computed: float | None = Field(description="Computed from T/Td (Magnus); not observed")
    wind_dir_deg: int | None
    wind_compass: str | None
    wind_vrb: bool
    wind_kt: int | None
    gust_kt: int | None
    vis_mi: float | None
    sky: list[SkyLayerOut]
    altim_inhg: float | None
    slp_hpa: float | None
    max6h_c: float | None
    min6h_c: float | None
    max24h_c: float | None
    min24h_c: float | None


class HighSoFarOut(BaseModel):
    value_c: float
    value_f: int
    precision: Literal["tenths", "whole"] | None
    kind: Literal["report", "max6h"] = Field(
        description="'report': a METAR/SPECI temperature; 'max6h': a 6-hour max group whose "
        "window lies entirely inside the climate day"
    )
    report_id: int
    report_type: Literal["METAR", "SPECI"]
    observed_at: datetime = Field(description="Observation time of the report it came from")
    temp: TempValueOut | None = Field(None, description="The same value, exact and rounded")


class LowSoFarOut(BaseModel):
    """Lowest temperature of the climate day so far, from METAR (v2 Phase 9 B6)."""

    value_c: float
    value_f: int
    precision: Literal["tenths", "whole"] | None
    kind: Literal["report", "min6h"] = Field(
        description="'report': a METAR/SPECI temperature; 'min6h': a 6-hour minimum group "
        "whose window lies entirely inside the climate day"
    )
    report_id: int
    report_type: Literal["METAR", "SPECI"]
    observed_at: datetime = Field(description="Observation time of the report it came from")
    temp: TempValueOut


class StationMeta(BaseModel):
    id: str
    name: str
    aliases: list[str] = Field(default_factory=list, description="Extra search terms")
    official_name: str | None
    city: str
    state: str
    lat: float | None
    lon: float | None
    elevation_m: float | None
    tz: str
    std_utc_offset_minutes: int
    zone_group: str
    local_time: datetime
    nws_office: str | None
    grid_x: int | None
    grid_y: int | None
    dsm_location: str | None
    pfm_point: str | None
    venues: list[VenueOut]
    venues_verified: bool = Field(description="False while any venue mapping is unverified")


class BoardRow(BaseModel):
    id: str
    name: str
    aliases: list[str] = Field(default_factory=list, description="Extra search terms")
    city: str
    state: str
    tz: str
    zone_group: str
    std_utc_offset_minutes: int
    local_time: datetime
    venues: list[VenueOut]
    latest: MetarBrief | None
    high_so_far: HighSoFarOut | None
    low_so_far: LowSoFarOut | None = None
    nws_today_high_f: int | None = Field(None, description="Filled from Phase 3 (NWS forecast)")
    is_stale: bool
    fresh_high: bool = Field(description="A new high was observed within the last 60 minutes")
    climate_day: ClimateDayOut


class StationsResponse(BaseModel):
    generated_at: datetime
    status: DataStatus
    source: SourceRef
    stale_after_minutes: int
    stations: list[BoardRow]


class StationResponse(BaseModel):
    generated_at: datetime
    station: StationMeta
    climate_day: ClimateDayOut


class CurrentResponse(BaseModel):
    generated_at: datetime
    station_id: str
    status: DataStatus
    source: SourceRef
    stale_after_minutes: int
    is_stale: bool
    latest: MetarOut | None
    high_so_far: HighSoFarOut | None
    low_so_far: LowSoFarOut | None = None
    climate_day: ClimateDayOut


class MetarsResponse(BaseModel):
    generated_at: datetime
    station_id: str
    status: DataStatus
    hours: int
    source: SourceRef
    reports: list[MetarOut] = Field(description="Newest first, raw text exactly as received")


class ObservedPoint(BaseModel):
    report_id: int
    report_type: Literal["METAR", "SPECI"]
    observed_at: datetime
    temp_c: float | None
    temp_f: int | None
    dewpt_c: float | None
    dewpt_f: int | None
    rh_computed: float | None
    wind_dir_deg: int | None
    wind_vrb: bool
    wind_kt: int | None
    gust_kt: int | None
    altim_inhg: float | None
    sky_cover: str | None = Field(description="Greatest cover reported (CLR…OVC/VV)")
    sky: list[SkyLayerOut]


class Gap(BaseModel):
    start: datetime
    end: datetime
    minutes: int


class ObservedResponse(BaseModel):
    generated_at: datetime
    station_id: str
    status: DataStatus
    hours: int
    source: SourceRef
    gap_minutes: int = Field(description="Gaps longer than this are listed and must not be bridged")
    points: list[ObservedPoint] = Field(description="Oldest first; corrected reports only once")
    gaps: list[Gap]


class HighEventOut(BaseModel):
    station_id: str
    station_name: str
    city: str
    climate_date: date
    from_c: float
    from_f: int
    to_c: float
    to_f: int
    observed_at: datetime
    report_id: int
    report_type: Literal["METAR", "SPECI"]


class FeedResponse(BaseModel):
    generated_at: datetime
    source: SourceRef
    events: list[HighEventOut]


class SourceStatus(BaseModel):
    key: str
    label: str
    producer: str
    schedule_seconds: int
    last_success_at: datetime | None
    last_attempt_at: datetime | None
    last_error_at: datetime | None
    last_item_time: datetime | None
    healthy: bool = Field(description="Last success within 3x the schedule")


class HfStageOut(BaseModel):
    count: int
    p50_s: float | None
    p95_s: float | None


class HfLatencyOut(BaseModel):
    window_hours: int
    rows: int
    excluded_backfill: int = Field(
        description="Readings first stored by a catch-up run (worker start, files deferred by the "
        "per-run cap): left out of the percentiles"
    )
    received: HfStageOut = Field(description="Observation -> MADIS received")
    file_modified: HfStageOut = Field(description="Observation -> LDM file written")
    fetched: HfStageOut = Field(description="Observation -> EdgeFront download")
    ingested: HfStageOut = Field(description="Observation -> stored")
    per_station: dict[str, dict[str, HfStageOut]]


class HfFileOut(BaseModel):
    """The newest hourly file processed."""

    name: str
    modified_at: datetime
    processed_at: datetime
    our_rows: int


class HfRoundingCheckOut(BaseModel):
    pairs: int = Field(description="5-minute readings paired with a METAR/SPECI at the same minute")
    matches: int
    mismatches: int
    mismatch_examples: list[str] = Field(description="'KDFW 2026-11-27T15:10:00Z', up to 5")


class HfStatusOut(BaseModel):
    """5-minute HFMETAR pipeline (v2 Phase 9 B8). Kept out of `sources` so the public status
    strip and the web health check are unchanged."""

    last_success_at: datetime | None
    last_error_at: datetime | None
    last_file: HfFileOut | None
    last_reading_at: datetime | None
    stations_reporting_30m: list[str]
    stations_missing_30m: list[str] = Field(description="Active stations without a reading")
    latency: HfLatencyOut
    rounding_check: HfRoundingCheckOut


# ---------------------------------------------------------------- v3 Phase 12: nearby stations


NearbySource = Literal["metar", "speci", "hfmetar"]


class NearbyWindOut(BaseModel):
    dir_deg: int | None = Field(description="Direction the wind blows from; None = calm/variable")
    kt: int | None
    gust_kt: int | None
    variable: bool = False


class NearbyReadingOut(BaseModel):
    source: NearbySource
    observed_at: datetime
    age_minutes: int
    temp: TempValueOut
    wind: NearbyWindOut


class NearbyChangeOut(BaseModel):
    """Latest minus the reading closest to 30 min earlier (20-40 min window)."""

    f: float = Field(description="Unrounded difference, °F (from each reading's f_exact)")
    f_rounded: int = Field(description="Whole °F, NWS rounding")
    minutes: float = Field(description="How far back the earlier reading is")
    from_source: NearbySource
    from_observed_at: datetime


class NearbyExtremeOut(BaseModel):
    temp: TempValueOut
    observed_at: datetime
    source: NearbySource


class NearbyStationOut(BaseModel):
    station_id: str
    name: str
    is_settlement: bool = Field(description="The settlement station itself (pinned first)")
    also_settlement: bool = Field(description="A neighbour that is also a settlement station")
    distance_km: float
    bearing_deg: float | None
    compass: str | None
    upwind: bool
    network: str | None
    five_minute: bool | None
    latest: NearbyReadingOut | None
    change_30: NearbyChangeOut | None
    high_so_far: NearbyExtremeOut | None
    low_so_far: NearbyExtremeOut | None
    no_recent_reading: bool = Field(description="No reading in the last 75 minutes")


class NearbyOrderOut(BaseModel):
    basis: Literal["wind", "calm", "variable", "missing"]
    note: str | None = Field(description='e.g. "wind calm: sorted by distance"')
    wind_from_deg: int | None
    wind_kt: int | None


class NearbyNoticeOut(BaseModel):
    station_id: str
    text: str = Field(description="Observed facts only; never advice")


class NearbyResponse(BaseModel):
    generated_at: datetime
    station_id: str
    approved: bool = Field(description="The neighbour list is owner-approved (data/nearby.yaml)")
    order: NearbyOrderOut
    stations: list[NearbyStationOut] = Field(
        description="The settlement station first, then neighbours upwind first, then by distance"
    )
    notice: NearbyNoticeOut | None


class MapNearbyOut(BaseModel):
    station_id: str
    name: str
    lat: float
    lon: float
    settlements: list[str]
    also_settlement: bool
    latest: NearbyReadingOut | None
    change_30: NearbyChangeOut | None
    no_recent_reading: bool


class MapNearbyResponse(BaseModel):
    generated_at: datetime
    stations: list[MapNearbyOut]


class NearbyStatusOut(BaseModel):
    reporting_75m: int
    total: int


class HfGapOut(BaseModel):
    start: datetime
    end: datetime
    minutes: float
    open: bool


class HfStationCoverageOut(BaseModel):
    station_id: str
    expected: int = Field(description="5-minute slots in the window")
    readings: int
    coverage_pct: float
    gaps: list[HfGapOut] = Field(description="Gaps longer than gap_minutes")
    delay_p50_s: float | None = Field(description="Observation -> stored in EdgeFront")
    delay_p95_s: float | None


class HfCoverageResponse(BaseModel):
    """Phase 11 B6: 5-minute data coverage per station (metadata only, no readings)."""

    generated_at: datetime
    window_hours: int
    gap_minutes: int
    stations: list[HfStationCoverageOut]
    not_in_feed: list[str]


class StatusResponse(BaseModel):
    generated_at: datetime
    sources: list[SourceStatus]
    hfmetar: HfStatusOut | None = None
    nearby: NearbyStatusOut | None = None


# ---------------------------------------------------------------- daily summaries (Phase 3)


class WindOut(BaseModel):
    dir_deg: int | None
    speed_mph: int | None
    time_local: str | None = Field(description="HH:MM, local standard time")


class CoversOut(BaseModel):
    date: date
    kind: Literal["so_far", "preliminary", "final"] | None = Field(
        description="DSM: so_far | final. CLI: preliminary (intraday 'valid as of') | final"
    )


class DailySummaryRow(BaseModel):
    product: Literal["CLI", "DSM"]
    product_name: str
    day: Literal["today", "yesterday"]
    status: Literal["ok", "not_issued_yet", "not_available"]
    reason: str | None = Field(None, description="Why there is no product, in plain words")
    covers: CoversOut
    issuer: str | None = Field(None, description="Issuing office / ARTCC, e.g. KFWD, KZFW")
    source: Literal["nws_api", "iem"] | None = None
    source_label: str | None = None
    attribution: str | None = None
    product_id: str | None = None
    issued_at: datetime | None = None
    valid_as_of_local: str | None = Field(
        None, description="HH:MM LST: CLI 'valid as of' or the DSM 'DS HHMM' issue time"
    )
    is_correction: bool = False
    issuances_for_day: int = 0
    max_f: int | None = None
    max_time_local: str | None = None
    min_f: int | None = None
    min_time_local: str | None = None
    precip_in: float | None = None
    precip_trace: bool = False
    normal_high_f: int | None = None
    normal_low_f: int | None = None
    departure_high_f: int | None = None
    departure_low_f: int | None = None
    peak_wind: WindOut | None = None
    peak_gust: WindOut | None = None
    raw_text: str | None = None
    decode_errors: list[str] = Field(default_factory=list)


class DailySummariesResponse(BaseModel):
    generated_at: datetime
    station_id: str
    tz: str
    times_are: Literal["LST"] = "LST"
    status: Literal["ok", "none_available"]
    message: str | None = None
    today: date
    yesterday: date
    rows: list[DailySummaryRow]
    sources: list[SourceRef]


# ---------------------------------------------------------------- NWS forecast (Phase 3)


class ForecastPeriodOut(BaseModel):
    name: str
    start: datetime
    end: datetime
    temperature_f: int | None
    pop_percent: int | None
    short: str | None
    detailed: str | None


class HourSlotOut(BaseModel):
    start: datetime
    temperature_f: int | None
    pop_percent: int | None
    short: str | None


class ForecastResponse(BaseModel):
    generated_at: datetime
    station_id: str
    status: Literal["ok", "no_data", "stale"]
    label: Literal["FORECAST · NWS"] = "FORECAST · NWS"
    source: SourceRef
    office: str | None
    update_time: datetime | None = Field(description="When the office last updated the forecast")
    fetched_at: datetime | None
    today_high_f: int | None = Field(
        description="Today's daytime period (station local date); null once it has ended"
    )
    today_note: str | None = None
    tonight_low_f: int | None
    today: ForecastPeriodOut | None
    tonight: ForecastPeriodOut | None
    hourly: list[HourSlotOut] = Field(description="Next 14 h in 2 h steps (≤ 7 slots)")
    weather_gov_url: str | None


# ---------------------------------------------------------------- model guidance (Phase 5)

ModelVariable = Literal["temp", "dewpt", "wind", "cloud", "rh"]


class ModelWindow(BaseModel):
    span: Literal["today", "48h"]
    start: datetime = Field(description="UTC; the climate day's start (LST)")
    end: datetime = Field(description="UTC; climate-day end (today) or start + 48 h")
    start_local: datetime = Field(description="Same instant in local standard time")
    end_local: datetime
    climate_date: date
    basis: Literal["LST", "LOCAL"]


class ModelPoint(BaseModel):
    valid_time: datetime
    value: float | None = Field(
        description="Display unit: whole °F, whole kt, whole %; categorical cloud → the plotting "
        "midpoint (§6.5 for MOS/LAMP; the PFM's own range midpoints for PFM). The category is "
        "the data."
    )
    category: str | None = Field(None, description="Cloud code as printed (CL FW SC BK OV B1 B2)")
    category_range: str | None = Field(
        None, description="Sky-cover range of the code where the product defines one (PFM)"
    )
    is_computed: bool = Field(False, description="RH computed from T/Td (Magnus)")


class ModelRunOut(BaseModel):
    cycle_time: datetime
    issuer: str | None = Field(None, description="NWS office for PFM")
    available_at: datetime = Field(description="When EdgeFront first received the run")
    fetched_at: datetime | None
    status: Literal["partial", "complete", "failed"]
    steps_expected: int | None
    steps_fetched: int
    source_url: str | None
    stale: bool = Field(description="Received more than 2x the model's cycle interval ago")


class ModelGrid(BaseModel):
    lat: float | None
    lon: float | None
    distance_km: float | None
    height_m: float | None = Field(None, description="Model orography / PFM point elevation")
    point_name: str | None = None


class ModelSeries(BaseModel):
    id: str
    label: str
    group: Literal["global", "ai", "statistical", "nws"]
    producer: str
    colour_token: str
    licence: str | None
    available: bool
    reason: str | None = Field(None, description="Why there is no line, in plain words")
    reason_code: Literal["no_run", "no_station", "no_variable", "station_failed"] | None = None
    kind: Literal["continuous", "categorical"] | None
    native_unit: str | None
    native_step_hours: list[int]
    run: ModelRunOut | None
    grid: ModelGrid | None
    points: list[ModelPoint] = Field(description="Native valid times only, oldest first")


class ObservedOverlay(BaseModel):
    source: SourceRef
    points: list[ModelPoint] = Field(description="Effective METAR/SPECI values in the window")


class ModelsResponse(BaseModel):
    generated_at: datetime
    station_id: str
    station_name: str
    variable: ModelVariable
    unit: Literal["degF", "kt", "pct"]
    now: datetime
    window: ModelWindow
    observed: ObservedOverlay
    models: list[ModelSeries]


# ---------------------------------------------------------------- Premium: 5-minute data (Phase 9)

HF_LABEL = "5-minute ASOS data (NOAA MADIS)"
HF_ATTRIBUTION = (
    "5-minute ASOS observations from the NOAA Meteorological Assimilation Data Ingest System "
    "(MADIS), provided by the FAA. Data as received; not official METAR observations."
)


class HfSourceRef(BaseModel):
    source: str = HF_LABEL
    producer: str = "FAA ASOS via NOAA MADIS"
    attribution: str = HF_ATTRIBUTION
    last_success_at: datetime | None = None


class HfReadingOut(BaseModel):
    observed_at: datetime
    age_minutes: int
    temp: TempValueOut | None = Field(
        description="Whole °C from MADIS with exact/rounded °F and the possible station readings; "
        "None when missing or off its grid"
    )
    temp_c: float | None
    temp_precision: Literal["whole_c", "tenths_c", "off_grid"] | None
    dewpt_c: float | None
    wind_dir_deg: int | None
    wind_kt: int | None
    gust_kt: int | None
    altim_inhg: float | None
    vis_mi: float | None
    precip_in: float | None
    qc_temp: str | None = Field(description="MADIS data descriptor for temperature (V, Q, X, …)")
    qc_failed: bool = Field(description="Temperature descriptor X, Q or B: left out of high/low")
    qc: dict[str, Any] | None = Field(description="MADIS QC flags per variable, as provided")
    revision: int = Field(description="How often a measured value of this reading changed")
    raw_message: str | None = Field(
        None, description="The record exactly as transmitted (MADIS LDAD record, not a METAR)"
    )
    sky: list[SkyLayerOut] | None = Field(None, description="Sky layers as reported")
    pres_wx: str | None = Field(None, description="Present weather as reported, e.g. -RA")
    received_at: datetime | None
    ingested_at: datetime


class HfExtremeOut(BaseModel):
    value_c: float
    precision: Literal["whole_c", "tenths_c"]
    observed_at: datetime
    temp: TempValueOut


class HfSoFarOut(BaseModel):
    """5-minute high and low of the climate day so far (v2 Phase 9 B6)."""

    high: HfExtremeOut | None
    low: HfExtremeOut | None
    readings: int = Field(description="5-minute readings inside the climate day so far")
    used: int
    excluded_qc_count: int = Field(description="QC-failed readings (X/Q/B) left out")
    excluded_off_grid_count: int
    missing_temp_count: int


class MetarSideOut(BaseModel):
    latest: MetarBrief | None
    high_so_far: HighSoFarOut | None
    low_so_far: LowSoFarOut | None


class HfSeriesResponse(BaseModel):
    generated_at: datetime
    station_id: str
    hours: int
    stale_after_minutes: int = Field(30, description="Delayed when the newest reading is older")
    in_feed: bool = Field(description="False: this station is not in the 5-minute feed")
    source: HfSourceRef
    readings: list[HfReadingOut] = Field(description="Oldest first")


class HfCurrentResponse(BaseModel):
    generated_at: datetime
    station_id: str
    status: DataStatus
    stale_after_minutes: int
    in_feed: bool
    source: HfSourceRef
    latest: HfReadingOut | None
    so_far: HfSoFarOut
    metar: MetarSideOut = Field(description="The hourly METAR values, side by side")
    climate_day: ClimateDayOut


class MapStationOut(BaseModel):
    station_id: str
    name: str
    city: str
    state: str
    tz: str
    lat: float | None
    lon: float | None
    venues: list[Literal["kalshi", "polymarket", "robinhood", "polymarket_us"]] = Field(
        description="Venues that use this station (registry), in a fixed order"
    )
    status: DataStatus
    in_feed: bool
    hf_latest: HfReadingOut | None
    hf_so_far: HfSoFarOut
    change_30: NearbyChangeOut | None = Field(
        default=None, description="v3 Phase 12: 30-minute change (METAR + 5-minute)"
    )
    metar: MetarSideOut


class MapResponse(BaseModel):
    generated_at: datetime
    source: HfSourceRef
    stations: list[MapStationOut]


# ---------------------------------------------------------------- v3 Phase 13: climate


class ClimateRecordOut(BaseModel):
    value_f: int
    years: list[int]  # every year it was reached, oldest first


class ReleaseRowOut(BaseModel):
    series: Literal["dsm", "cli_intraday", "cli_final"]
    label: str
    samples: int  # issues seen in the last 60 days
    usual_local: str | None  # "HH:MM" local standard time (median); None = too few samples
    range_local: tuple[str, str] | None  # typical range (25th-75th percentile)
    issued_today_at: datetime | None
    next_expected_at: datetime | None


class ClimateTodayResponse(BaseModel):
    generated_at: datetime
    station_id: str
    climate_date: date  # today, local standard time
    source_sid: str | None  # RCC-ACIS id; "NYCthr" = the NWS threaded record
    threaded: bool
    since: date | None  # first day of history
    normal_high_f: int | None
    normal_low_f: int | None
    # owner 2026-12-05 (Q2): today's NWS CLI normal when it has one, else RCC-ACIS 1991-2020
    normal_high_source: Literal["cli", "acis"] | None
    normal_low_source: Literal["cli", "acis"] | None
    record_high: ClimateRecordOut | None
    record_low: ClimateRecordOut | None
    # free card on the Climate page: this year so far, average high minus normal high
    ytd_departure_hi: float | None
    ytd_days: int
    releases: list[ReleaseRowOut]


class GlanceDayOut(BaseModel):
    date: date
    hi: int | None
    lo: int | None
    normal_hi: int | None
    normal_lo: int | None
    record_hi: int | None  # the record before that day's year
    record_lo: int | None


class GlanceOut(BaseModel):
    days: list[GlanceDayOut]
    mean_departure_hi: float | None
    warmer_both: int
    colder_both: int
    records_hi: list[date]
    records_lo: list[date]


class HistogramOut(BaseModel):
    first_year: int
    last_year: int
    window_start: str  # "MM-DD"
    window_end: str
    days: int
    bins: list[tuple[int, int]]  # (range start °F, count): the range is start..start+1
    # default threshold (owner 2026-12-05): the higher of today's high so far and today's normal
    # high, as its 2 °F range start; the page lets the reader move it in 2 °F steps
    threshold_f: int | None
    threshold_basis: Literal["high_so_far", "normal_high"] | None
    high_so_far_f: int | None
    normal_high_f: int | None
    at_or_above: int
    most_common: int | None


class WarmestOut(BaseModel):
    month: int
    since: int | None
    top: list[tuple[int, float]]
    so_far_days: int
    so_far_avg: float | None
    so_far_rank: int | None


class MonthRowOut(BaseModel):
    year: int
    month: int
    normal_avg_hi: float | None
    avg_hi: float | None
    days: int
    partial: bool


class CalendarDayOut(BaseModel):
    date: date
    hi: int | None
    normal_hi: int | None
    diff: int | None


class ClimateChartsResponse(BaseModel):
    """v3 Phase 13 (Premium): the Climate page charts for one station."""

    generated_at: datetime
    station_id: str
    range: Literal["year", "12m"]
    start: date
    end: date  # today (local standard time); today's own value is not in the history yet
    latest_day: date | None  # newest day in the stored history
    source_sid: str | None
    threaded: bool
    since: date | None
    glance: GlanceOut
    how_often: HistogramOut
    warmest: WarmestOut
    months: list[MonthRowOut]
    calendar: list[CalendarDayOut]


# ---------------------------------------------------------------- v3 Phase 14: forecasts


class RangeChanceOut(BaseModel):
    lo: int | None  # None: open below ("≤ hi")
    hi: int | None  # None: open above ("≥ lo")
    percent: int


class NbmPercentilesOut(BaseModel):
    mean: int | None
    sd: int | None
    p10: int
    p25: int
    p50: int
    p75: int
    p90: int


class NbmRangesDayOut(BaseModel):
    date: date  # local standard date the period belongs to
    kind: Literal["high", "low"]  # high = NBM daytime 12-hour max; low = overnight 12-hour min
    cycle_time: datetime  # the newest NBM run that has this period (today's: often the 00Z)
    period_end: datetime
    percentiles: NbmPercentilesOut
    chances: list[RangeChanceOut]  # sums to 100


class NbmRangesResponse(BaseModel):
    generated_at: datetime
    station_id: str
    cycle_time: datetime | None  # the newest NBM run we have
    days: list[NbmRangesDayOut]  # today and tomorrow, high and low, where NBM has them
    label: str
    caveat: str
    method: str


class ScoreOut(BaseModel):
    days: int
    cli_days: int  # observed from the CLI final; the rest from RCC-ACIS
    bias: float | None  # forecast - observed, °F; None below min_days
    mae: float | None


class AccuracyRowOut(BaseModel):
    source: str
    label: str
    lead_days: int
    kind: Literal["high", "low"]
    last30: ScoreOut
    last90: ScoreOut


class AccuracyResponse(BaseModel):
    generated_at: datetime
    station_id: str
    min_days: int
    rows: list[AccuracyRowOut]
    method: str


class RiseSourceOut(BaseModel):
    source: Literal["nbm", "hrrr"]
    label: str
    run_time: datetime | None
    max_remaining_f: float | None  # highest value still to come today in that run
    at: datetime | None
    rise_f: float | None  # max_remaining_f - high so far (negative: below the high so far)


class TypicalTimeOut(BaseModel):
    month: int
    days: int
    median_local: str | None  # "HH:MM" local standard time
    range_local: tuple[str, str] | None


class RiseResponse(BaseModel):
    generated_at: datetime
    station_id: str
    climate_date: date
    high_so_far_f: float | None  # the higher of the METAR and 5-minute highs so far
    metar_high_f: int | None
    five_minute_high_f: float | None
    sources: list[RiseSourceOut]
    typical_high_time: TypicalTimeOut
    note: str


class EvolutionPointOut(BaseModel):
    issued_at: datetime
    value_f: float


class EvolutionDayOut(BaseModel):
    date: date
    kind: Literal["high", "low"]
    points: list[EvolutionPointOut]  # oldest first


class EvolutionResponse(BaseModel):
    generated_at: datetime
    station_id: str
    source: str
    days: list[EvolutionDayOut]  # today and tomorrow
