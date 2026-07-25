"""The automation engine: one poll cycle ties everything together.

On each cycle it fetches a fresh vehicle snapshot, publishes it to Home
Assistant, then runs the configured automations (smart charging, climate
preconditioning, presence). Designed to run forever via :meth:`run` but a
single :meth:`run_once` is exposed so tests and cron-style callers can drive it
one step at a time.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from ..config import AutomationConfig
from ..homeassistant import HomeAssistantClient
from ..vehicle.base import VehicleClient, VehicleUnavailable
from .battery_sync import BatterySync
from .climate import ClimateAutomation
from .presence import PresenceAutomation
from .smart_charging import SmartCharging

log = logging.getLogger(__name__)


class AutomationEngine:
    def __init__(
        self,
        config: AutomationConfig,
        ha: HomeAssistantClient,
        vehicle: VehicleClient,
        *,
        poll_interval_seconds: int = 300,
    ) -> None:
        self._config = config
        self._ha = ha
        self._vehicle = vehicle
        self._poll_interval = poll_interval_seconds

        self._battery_sync = BatterySync(ha)
        self._smart_charging = SmartCharging(config.charging, ha)
        self._climate = ClimateAutomation(config.climate)
        self._presence = PresenceAutomation(config.presence, ha)

    async def run_once(self, now: datetime | None = None) -> None:
        now = now or datetime.now()
        try:
            state = await self._vehicle.get_state()
        except VehicleUnavailable as exc:
            log.warning("Vehicle unavailable this cycle: %s", exc)
            return

        log.info(
            "Vehicle %s: SoC=%s%% status=%s home=%s",
            state.name,
            state.battery.soc_percent,
            state.charge.status.value,
            state.is_home,
        )

        if self._config.publish_to_ha:
            await self._battery_sync.publish(state)

        # Each automation is isolated so one failure doesn't stop the others.
        await self._safe(self._smart_charging.apply(self._vehicle, state, now.hour), "smart_charging")
        await self._safe(self._climate.apply(self._vehicle, state, now.time()), "climate")
        await self._safe(self._presence.apply(state), "presence")

    async def _safe(self, coro, name: str) -> None:
        try:
            await coro
        except Exception:  # noqa: BLE001 - isolate individual automations
            log.exception("Automation %r failed", name)

    async def run(self) -> None:
        log.info("Starting automation engine (interval=%ss)", self._poll_interval)
        await self._vehicle.connect()
        try:
            while True:
                await self.run_once()
                await asyncio.sleep(self._poll_interval)
        finally:
            await self._vehicle.close()
