"""Cabin pre-conditioning.

Warms or cools the cabin ahead of configured departure times so the car is
comfortable when you leave, ideally while still plugged in so it draws from the
grid rather than the traction battery.
"""
from __future__ import annotations

import logging
from datetime import time as dtime
from typing import Iterable

from ..config import ClimateAutomationConfig
from ..models import VehicleState
from ..vehicle.base import VehicleClient

log = logging.getLogger(__name__)

# Start conditioning this many minutes before the target departure time.
_LEAD_MINUTES = 20


def _parse_times(values: Iterable[str]) -> list[dtime]:
    out: list[dtime] = []
    for v in values:
        hh, _, mm = v.partition(":")
        out.append(dtime(hour=int(hh), minute=int(mm or 0)))
    return out


def should_precondition(
    now: dtime,
    departure_times: Iterable[str],
    *,
    lead_minutes: int = _LEAD_MINUTES,
) -> bool:
    """True if ``now`` falls inside the lead window before any departure."""
    now_minutes = now.hour * 60 + now.minute
    for dep in _parse_times(departure_times):
        dep_minutes = dep.hour * 60 + dep.minute
        if 0 <= (dep_minutes - now_minutes) <= lead_minutes:
            return True
    return False


class ClimateAutomation:
    def __init__(self, config: ClimateAutomationConfig) -> None:
        self._config = config

    async def apply(self, vehicle: VehicleClient, state: VehicleState, now: dtime) -> None:
        if not self._config.precondition_before:
            return

        want = should_precondition(now, self._config.precondition_before)

        if want and self._config.require_plugged and not state.charge.is_plugged:
            log.debug("Climate: skip preconditioning, car not plugged in")
            return

        if want and not state.climate.is_on:
            log.info(
                "Climate: START preconditioning to %.1f°C", self._config.target_temp_c
            )
            await vehicle.start_climate(self._config.target_temp_c)
        elif not want and state.climate.is_on:
            log.info("Climate: STOP preconditioning (outside window)")
            await vehicle.stop_climate()
