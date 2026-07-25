"""Publish vehicle state into Home Assistant.

Surfaces the BYD's battery, charge and climate state as Home Assistant sensors
so they appear on your dashboard and can drive native HA automations. Uses the
REST ``/api/states`` endpoint, which creates read-only entities that survive
until the next update.
"""
from __future__ import annotations

import logging

from ..homeassistant import HomeAssistantClient
from ..models import VehicleState

log = logging.getLogger(__name__)


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")


class BatterySync:
    def __init__(self, ha: HomeAssistantClient) -> None:
        self._ha = ha

    async def publish(self, state: VehicleState) -> None:
        prefix = f"sensor.{_slug(state.name)}"
        battery = state.battery
        charge = state.charge
        climate = state.climate

        await self._maybe_set(
            f"{prefix}_battery",
            battery.soc_percent,
            {
                "unit_of_measurement": "%",
                "device_class": "battery",
                "friendly_name": f"{state.name} Battery",
            },
        )
        await self._maybe_set(
            f"{prefix}_range",
            battery.range_km,
            {
                "unit_of_measurement": "km",
                "friendly_name": f"{state.name} Range",
            },
        )
        await self._maybe_set(
            f"{prefix}_charging_status",
            charge.status.value,
            {"friendly_name": f"{state.name} Charging Status"},
        )
        await self._maybe_set(
            f"{prefix}_charging_power",
            charge.power_kw,
            {
                "unit_of_measurement": "kW",
                "device_class": "power",
                "friendly_name": f"{state.name} Charging Power",
            },
        )
        await self._maybe_set(
            f"{prefix}_cabin_temp",
            climate.cabin_temp_c,
            {
                "unit_of_measurement": "°C",
                "device_class": "temperature",
                "friendly_name": f"{state.name} Cabin Temperature",
            },
        )
        if state.odometer_km is not None:
            await self._maybe_set(
                f"{prefix}_odometer",
                state.odometer_km,
                {
                    "unit_of_measurement": "km",
                    "friendly_name": f"{state.name} Odometer",
                },
            )

    async def _maybe_set(self, entity_id: str, value, attributes: dict) -> None:
        if value is None:
            return
        try:
            await self._ha.set_state(entity_id, value, attributes)
        except Exception:  # noqa: BLE001 - publishing is best-effort
            log.exception("BatterySync: failed to publish %s", entity_id)
