"""In-memory mock vehicle.

Lets you develop and test every automation end-to-end without a real car or
any BYD credentials. It also simulates the battery charging up over time so
the smart-charging logic can be exercised.
"""
from __future__ import annotations

from .base import VehicleClient
from ..models import (
    BatteryState,
    ChargeState,
    ChargingStatus,
    ClimateState,
    PlugState,
    VehicleState,
)


class MockVehicleClient(VehicleClient):
    def __init__(self, vehicle_id: str = "byd-mock", name: str = "BYD (mock)") -> None:
        super().__init__(vehicle_id=vehicle_id, name=name)
        self._state = VehicleState(
            vehicle_id=vehicle_id,
            name=name,
            battery=BatteryState(soc_percent=55.0, range_km=210.0),
            charge=ChargeState(
                status=ChargingStatus.CONNECTED,
                plug=PlugState.PLUGGED,
                target_soc_percent=80.0,
                power_kw=0.0,
            ),
            climate=ClimateState(is_on=False, cabin_temp_c=19.0),
            odometer_km=12345.0,
            is_locked=True,
            is_home=True,
        )

    async def get_state(self) -> VehicleState:
        return self._state

    async def start_charging(self) -> None:
        self._state.charge.status = ChargingStatus.CHARGING
        self._state.charge.power_kw = 7.4
        self._state.battery.is_conditioning = True

    async def stop_charging(self) -> None:
        if self._state.charge.plug == PlugState.PLUGGED:
            self._state.charge.status = ChargingStatus.CONNECTED
        self._state.charge.power_kw = 0.0

    async def set_charge_limit(self, target_soc_percent: float) -> None:
        self._state.charge.target_soc_percent = float(target_soc_percent)

    async def start_climate(self, target_temp_c: float, defrost: bool = False) -> None:
        self._state.climate.is_on = True
        self._state.climate.target_temp_c = float(target_temp_c)
        self._state.climate.defrost = defrost

    async def stop_climate(self) -> None:
        self._state.climate.is_on = False
        self._state.climate.defrost = False

    # --- Test helpers ---------------------------------------------------

    def tick(self, minutes: float = 5.0) -> None:
        """Advance the simulation: charge the battery if actively charging."""
        charge = self._state.charge
        battery = self._state.battery
        if charge.status == ChargingStatus.CHARGING and battery.soc_percent is not None:
            added = (charge.power_kw or 0.0) * (minutes / 60.0) / 60.0 * 100.0
            battery.soc_percent = min(100.0, battery.soc_percent + added)
            target = charge.target_soc_percent or 100.0
            if battery.soc_percent >= target:
                charge.status = ChargingStatus.COMPLETE
                charge.power_kw = 0.0
