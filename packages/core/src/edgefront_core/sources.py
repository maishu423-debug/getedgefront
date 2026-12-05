"""Ingest sources known to the status strip, with their schedules (CONTEXT.md §6.4)."""

from __future__ import annotations

from dataclasses import dataclass

from edgefront_core.model_catalog import MODELS
from edgefront_core.settings import Settings


@dataclass(frozen=True)
class SourceInfo:
    key: str
    label: str
    producer: str
    schedule_seconds: int

    @property
    def unhealthy_after_seconds(self) -> int:
        # A source is unhealthy if its last success is older than 3x its schedule.
        return 3 * self.schedule_seconds


def known_sources(settings: Settings) -> list[SourceInfo]:
    """Every ingest source shown on /status (one entry per model since Phase 5)."""
    return [
        SourceInfo(
            "metar", "Hourly METAR + SPECI", "NOAA Aviation Weather Center",
            settings.metar_poll_seconds,
        ),
        SourceInfo(
            "cli", "Daily Climate Report (CLI)", "National Weather Service · api.weather.gov",
            settings.cli_poll_seconds,
        ),
        SourceInfo(
            "dsm_nws", "ASOS Daily Summary (DSM) · NWS",
            "National Weather Service · api.weather.gov",
            settings.dsm_poll_seconds,
        ),
        SourceInfo(
            "dsm_iem", "ASOS Daily Summary (DSM) · IEM",
            "NWS ASOS via Iowa Environmental Mesonet, Iowa State University",
            settings.dsm_poll_seconds,
        ),
        SourceInfo(
            "forecast", "NWS forecast", "National Weather Service · api.weather.gov",
            settings.forecast_poll_seconds,
        ),
    ] + [
        SourceInfo(m.source_key, f"Model guidance · {m.label}", m.producer,
                   settings.model_poll_seconds)
        for m in MODELS
    ] + [
        SourceInfo(  # v3 Phase 13: daily; unhealthy after 3 missed days
            "climate", "Climate history, records and normals",
            "NOAA Regional Climate Centers · RCC-ACIS", 86_400,
        ),
        SourceInfo(  # v3 Phase 14: hourly runs, polled every 15 min
            "model-hrrr", "Model guidance · HRRR (2 m temperature)", "NOAA/NCEP", 900,
        ),
        SourceInfo(  # v3 Phase 14: polled every 30 min; a new cycle every 6 h
            "nbm_nbp", "Model guidance · NBM probabilistic max/min (NBP)",
            "NWS National Blend of Models", 1_800,
        ),
        SourceInfo(  # v3 Phase 14: every 30 min, from stored forecasts (no upstream)
            "forecast_archive", "Forecast history (for model accuracy)", "EdgeFront", 1_800,
        ),
        SourceInfo("worker", "Ingest worker", "EdgeFront", settings.heartbeat_seconds),
    ]  # fmt: skip
