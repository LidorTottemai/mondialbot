"""Smart-charging decision logic.

Decides whether the car should be charging right now based on:
  * the configured target state of charge,
  * the current electricity price (read from a Home Assistant sensor),
  * optional solar surplus (charge only from excess PV production),
  * optional "always cheap" hours (e.g. a night tariff window).

The logic here is pure and side-effect free (:func:`decide`) so it is easy to
unit test; :class:`SmartCharging` wires it to the vehicle + Home Assistant.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from ..config import ChargingConfig
from ..homeassistant import HomeAssistantClient
from ..models import ChargingStatus, VehicleState
from ..vehicle.base import VehicleClient

log = logging.getLogger(__name__)


@dataclass
class ChargeDecision:
    should_charge: bool
    reason: str


def decide(
    state: VehicleState,
    config: ChargingConfig,
    *,
    hour: int,
    price: Optional[float] = None,
    solar_surplus_w: Optional[float] = None,
) -> ChargeDecision:
    """Return whether the car should be charging right now, and why."""
    charge = state.charge
    battery = state.battery

    if not charge.is_plugged:
        return ChargeDecision(False, "not plugged in")

    if battery.soc_percent is not None and battery.soc_percent >= config.target_soc_percent:
        return ChargeDecision(False, f"target SoC {config.target_soc_percent:.0f}% reached")

    # A cheap-hours window forces charging on regardless of spot price.
    if config.cheap_hours and hour in config.cheap_hours:
        return ChargeDecision(True, f"within cheap hours ({hour:02d}:00)")

    # Solar-only mode: only charge when there is meaningful PV surplus.
    if config.solar_surplus_entity is not None:
        if solar_surplus_w is None:
            return ChargeDecision(False, "solar surplus unknown")
        # ~1.4 kW is roughly the minimum single-phase EVSE draw.
        if solar_surplus_w >= 1400:
            return ChargeDecision(True, f"solar surplus {solar_surplus_w:.0f} W")
        return ChargeDecision(False, f"insufficient solar surplus ({solar_surplus_w:.0f} W)")

    # Price-based mode.
    if config.max_price is not None:
        if price is None:
            return ChargeDecision(False, "price unknown")
        if price <= config.max_price:
            return ChargeDecision(True, f"price {price} <= max {config.max_price}")
        return ChargeDecision(False, f"price {price} > max {config.max_price}")

    # No price/solar/cheap-hours constraint configured: just reach the target.
    return ChargeDecision(True, "below target SoC, no price constraint")


class SmartCharging:
    def __init__(self, config: ChargingConfig, ha: HomeAssistantClient) -> None:
        self._config = config
        self._ha = ha

    async def apply(self, vehicle: VehicleClient, state: VehicleState, hour: int) -> None:
        price = None
        if self._config.price_entity:
            price = await self._ha.get_float(self._config.price_entity)
        solar = None
        if self._config.solar_surplus_entity:
            solar = await self._ha.get_float(self._config.solar_surplus_entity)

        # Keep the car's charge limit in sync with the configured target.
        if state.charge.target_soc_percent != self._config.target_soc_percent:
            await vehicle.set_charge_limit(self._config.target_soc_percent)

        decision = decide(
            state,
            self._config,
            hour=hour,
            price=price,
            solar_surplus_w=solar,
        )
        is_charging = state.charge.status == ChargingStatus.CHARGING

        if decision.should_charge and not is_charging:
            log.info("Smart charging: START (%s)", decision.reason)
            await vehicle.start_charging()
        elif not decision.should_charge and is_charging:
            log.info("Smart charging: STOP (%s)", decision.reason)
            await vehicle.stop_charging()
        else:
            log.debug("Smart charging: no change (%s)", decision.reason)
