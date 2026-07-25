from datetime import datetime

import pytest

from mondialbot.automations import AutomationEngine
from mondialbot.config import (
    AutomationConfig,
    ChargingConfig,
    ClimateAutomationConfig,
    PresenceConfig,
)
from mondialbot.models import ChargingStatus
from mondialbot.vehicle import MockVehicleClient


class FakeHA:
    """Minimal Home Assistant stand-in that records published states."""

    def __init__(self, floats=None):
        self._floats = floats or {}
        self.published = {}
        self.services = []

    async def get_float(self, entity_id):
        return self._floats.get(entity_id)

    async def set_state(self, entity_id, value, attributes=None):
        self.published[entity_id] = value

    async def call_service(self, domain, service, entity_id=None, **data):
        self.services.append((domain, service, entity_id))

    async def close(self):
        pass


def _engine(ha, vehicle, charging=None):
    cfg = AutomationConfig(
        charging=charging or ChargingConfig(target_soc_percent=80.0),
        climate=ClimateAutomationConfig(),
        presence=PresenceConfig(),
        publish_to_ha=True,
    )
    return AutomationEngine(cfg, ha, vehicle, poll_interval_seconds=1)


@pytest.mark.asyncio
async def test_run_once_publishes_battery():
    ha = FakeHA()
    vehicle = MockVehicleClient()
    engine = _engine(ha, vehicle)
    await engine.run_once(now=datetime(2026, 7, 25, 14, 0))
    assert ha.published["sensor.byd__mock_battery"] == 55.0


@pytest.mark.asyncio
async def test_run_once_starts_charging_when_below_target():
    ha = FakeHA()
    vehicle = MockVehicleClient()
    engine = _engine(ha, vehicle)
    # SoC 55 < target 80, plugged in, no price constraint -> should charge.
    await engine.run_once(now=datetime(2026, 7, 25, 14, 0))
    state = await vehicle.get_state()
    assert state.charge.status == ChargingStatus.CHARGING


@pytest.mark.asyncio
async def test_run_once_stops_when_price_too_high():
    ha = FakeHA(floats={"sensor.price": 0.50})
    vehicle = MockVehicleClient()
    charging = ChargingConfig(
        target_soc_percent=80.0, price_entity="sensor.price", max_price=0.15
    )
    engine = _engine(ha, vehicle, charging=charging)
    await engine.run_once(now=datetime(2026, 7, 25, 14, 0))
    state = await vehicle.get_state()
    assert state.charge.status != ChargingStatus.CHARGING
