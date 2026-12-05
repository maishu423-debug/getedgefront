"""Scheduled ingest jobs. Each job is idempotent and never raises into the scheduler."""

from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.alert_email import AlertMailer, mailer_from_env
from edgefront_core.cli_ingest import run_cli_ingest
from edgefront_core.climate_ingest import run_climate_ingest
from edgefront_core.db import session_scope
from edgefront_core.dsm_ingest import (
    DsmFetcher,
    IemDsmFetcher,
    NwsApiDsmFetcher,
    run_dsm_ingest,
)
from edgefront_core.forecast_archive import run_forecast_archive
from edgefront_core.forecast_ingest import run_forecast_ingest
from edgefront_core.http import make_client
from edgefront_core.metar_ingest import run_metar_ingest
from edgefront_core.model_text_ingest import PfmIngest, TextModelIngest
from edgefront_core.native_unit_check import run_native_unit_check
from edgefront_core.nbm_backfill import already_done, run_nbm_backfill
from edgefront_core.nbp_ingest import run_nbp_ingest
from edgefront_core.nws_products import NwsProductLister
from edgefront_core.retention import run_retention
from edgefront_core.settings import get_settings
from edgefront_core.timeutil import utcnow
from edgefront_core.venue_check import run_venue_check
from edgefront_worker.grib.hrrr import HrrrIngest
from edgefront_worker.grib.ingest import GribModelIngest
from edgefront_worker.hfmetar import HfmetarIngest
from edgefront_worker.watchdog import check_sources

log = logging.getLogger("edgefront.worker.jobs")


def retention_job(factory: sessionmaker[Session]) -> None:
    try:
        run_retention(factory, warn_bytes=get_settings().db_size_warn_bytes)
    except Exception:  # logged + recorded in source_health by run_retention
        log.warning("retention job ended with an error", extra={"source": "retention"})


def native_unit_job(factory: sessionmaker[Session]) -> None:
    """Weekly: does each station still measure in the unit the registry says? (Q36)"""
    try:
        run_native_unit_check(factory, utcnow())
    except Exception:
        log.exception("native unit check failed", extra={"source": "native_unit_check"})


def metar_job(factory: sessionmaker[Session]) -> None:
    try:
        with make_client() as client:
            run_metar_ingest(factory, client)
    except Exception:  # already logged + recorded in source_health by run_metar_ingest
        log.warning("metar job ended with an error", extra={"source": "metar"})


class HfmetarJob:
    """v2 Phase 9: one long-lived client for the LDM API (keep-alive, 60 s cadence)."""

    def __init__(self, mailer: AlertMailer | None = None) -> None:
        s = get_settings()
        self.client: httpx.Client = make_client(timeout=30)
        self.ingest = HfmetarIngest(
            self.client,
            s.ldm_api_base_url,
            s.madis_api_token,
            max_files=s.hf_max_files_per_run,
            backfill_hours=s.hf_backfill_hours,
            stale_minutes=s.hf_stale_minutes,
            mailer=mailer,
            email_stale_minutes=s.hf_alert_email_minutes,
        )

    def __call__(self, factory: sessionmaker[Session]) -> None:
        try:
            self.ingest.run(factory)
        except Exception:
            log.exception("hfmetar job failed", extra={"source": "hfmetar"})


def nearby_check_job(factory: sessionmaker[Session]) -> None:
    """v3 Phase 12 A3 (weekly): neighbours with no METAR for 72 h are logged and noted; the
    page already shows them as "no recent reading". Nothing is removed automatically."""
    from edgefront_core.nearby import silent_neighbours
    from edgefront_core.source_health import record_success

    try:
        now = utcnow()
        with session_scope(factory) as s:
            silent = silent_neighbours(s, now)
            record_success(
                s, "nearby_check", now, notes=f"silent 72 h: {', '.join(silent) or 'none'}"
            )
        if silent:
            log.warning(
                "neighbours without a METAR for 72 h",
                extra={"source": "nearby_check", "stations": silent},
            )
    except Exception:
        log.exception("nearby check failed", extra={"source": "nearby_check"})


def forecast_archive_job(factory: sessionmaker[Session]) -> None:
    """v3 Phase 14, every 30 min: each forecast's daily high/low, kept 120 days (stored data)."""
    try:
        run_forecast_archive(factory, utcnow())
    except Exception:  # logged + recorded in source_health by run_forecast_archive
        log.warning(
            "forecast archive job ended with an error", extra={"source": "forecast_archive"}
        )


def nbp_job(factory: sessionmaker[Session]) -> None:
    """v3 Phase 14: NBM NBP percentiles (new cycle every 6 h; polled every 30 min)."""
    try:
        with make_client(timeout=120) as client:
            run_nbp_ingest(factory, client, utcnow())
    except Exception:  # logged + recorded in source_health by run_nbp_ingest
        log.warning("nbp job ended with an error", extra={"source": "nbm_nbp"})


class HrrrJob:
    """v3 Phase 14: HRRR 2 m temperature, hourly runs (one long-lived client)."""

    def __init__(self) -> None:
        self.client: httpx.Client = make_client(timeout=60)
        self.ingest = HrrrIngest(self.client)

    def __call__(self, factory: sessionmaker[Session]) -> None:
        try:
            self.ingest.run(factory)
        except Exception:  # logged + recorded in source_health by HrrrIngest
            log.warning("hrrr job ended with an error", extra={"source": "model-hrrr"})


def nbm_backfill_job(factory: sessionmaker[Session]) -> None:
    """v3 Phase 14 (owner Q3), one time: 90 days of NBM daily highs/lows from the AWS archive.
    Resumable; does nothing once it has completed."""
    if already_done(factory):
        return
    try:
        with make_client(timeout=180) as client:
            run_nbm_backfill(factory, client, utcnow())
    except Exception:  # logged + recorded in source_health by run_nbm_backfill
        log.warning("nbm backfill job ended with an error", extra={"source": "nbm_backfill"})


def climate_job(factory: sessionmaker[Session]) -> None:
    """v3 Phase 13, daily: RCC-ACIS history (first run backfills each station), normals."""
    try:
        with make_client(timeout=120) as client:
            run_climate_ingest(factory, client, utcnow())
    except Exception:
        log.exception("climate job failed", extra={"source": "climate"})


def venue_check_job(factory: sessionmaker[Session]) -> None:
    """Monthly (owner, 2026-12-05): is each Polymarket (intl) market still on the station we map?
    A change is logged as a warning; the mapping is only ever changed by hand."""
    try:
        with make_client() as client:
            run_venue_check(factory, client, utcnow())
    except Exception:  # logged + recorded in source_health by run_venue_check
        log.warning("venue check job ended with an error", extra={"source": "venue_check"})


class WatchdogJob:
    """Phase 11 B4: emails the operator about sources failing 3 runs in a row."""

    def __init__(self, mailer: AlertMailer) -> None:
        self.mailer = mailer

    def __call__(self, factory: sessionmaker[Session]) -> None:
        try:
            check_sources(factory, self.mailer, get_settings())
        except Exception:
            log.exception("watchdog failed", extra={"source": "watchdog"})


def alert_mailer() -> AlertMailer | None:
    m = mailer_from_env()
    if m is None:
        log.warning("alert emails off: RESEND_API_KEY, ALERT_EMAIL or EMAIL_FROM not set")
    return m


class ProductJobs:
    """Holds long-lived clients so conditional-request state (Last-Modified) survives runs."""

    def __init__(self) -> None:
        self.nws: httpx.Client = make_client()
        self.iem: httpx.Client = IemDsmFetcher.make_client()
        self.lister = NwsProductLister(self.nws)
        self.nomads: httpx.Client = make_client(timeout=120)  # 28 MB NBM bulletins
        self.text_models = TextModelIngest(self.nomads)
        self.grib_client: httpx.Client = make_client(timeout=60)
        self.grib = GribModelIngest(self.grib_client)
        self.pfm = PfmIngest(self.lister)
        self.dsm_fetchers: dict[str, DsmFetcher] = {
            "nws_api": NwsApiDsmFetcher(self.lister),
            "iem": IemDsmFetcher(self.iem),
        }

    def cli(self, factory: sessionmaker[Session]) -> None:
        try:
            run_cli_ingest(factory, self.lister)
        except Exception:
            log.exception("cli job failed", extra={"source": "cli"})

    def dsm(self, factory: sessionmaker[Session]) -> None:
        try:
            run_dsm_ingest(factory, self.dsm_fetchers)
        except Exception:
            log.exception("dsm job failed", extra={"source": "dsm"})

    def forecast(self, factory: sessionmaker[Session]) -> None:
        try:
            run_forecast_ingest(factory, self.nws)
        except Exception:
            log.exception("forecast job failed", extra={"source": "forecast"})

    def models_text(self, factory: sessionmaker[Session]) -> None:
        """NBM, GFS-MOS, LAMP (NOMADS) then PFM. One model failing never stops the others."""
        for model in ("lamp", "nbm", "gfs_mos"):
            try:
                self.text_models.run(factory, model)
            except Exception:  # logged + recorded in source_health by the ingest
                log.warning("model text job error", extra={"source": f"model_{model}"})
        try:
            self.pfm.run(factory)
        except Exception:
            log.warning("pfm job error", extra={"source": "model_pfm"})

    def models_grib(self, factory: sessionmaker[Session]) -> None:
        """GFS, IFS, AIFS (one at a time, so GRIB memory never stacks). Never raises."""
        for model in ("aifs", "ifs", "gfs"):
            try:
                self.grib.run(factory, model)
            except Exception:  # logged + recorded in source_health by the ingest
                log.warning("grib job error", extra={"source": f"model_{model}"})
