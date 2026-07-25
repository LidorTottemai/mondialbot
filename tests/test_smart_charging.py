from mondialbot.automations.smart_charging import decide
from mondialbot.config import ChargingConfig
from mondialbot.models import (
    BatteryState,
    ChargeState,
    ChargingStatus,
    PlugState,
    VehicleState,
)


def _state(soc=50.0, plugged=True):
    plug = PlugState.PLUGGED if plugged else PlugState.UNPLUGGED
    status = ChargingStatus.CONNECTED if plugged else ChargingStatus.DISCONNECTED
    return VehicleState(
        vehicle_id="t",
        battery=BatteryState(soc_percent=soc),
        charge=ChargeState(status=status, plug=plug, target_soc_percent=80.0),
    )


def test_not_plugged_never_charges():
    d = decide(_state(plugged=False), ChargingConfig(), hour=3)
    assert d.should_charge is False
    assert "plug" in d.reason


def test_target_reached_stops():
    cfg = ChargingConfig(target_soc_percent=80.0)
    d = decide(_state(soc=80.0), cfg, hour=3)
    assert d.should_charge is False
    assert "target" in d.reason.lower()


def test_cheap_hours_force_charge():
    cfg = ChargingConfig(target_soc_percent=80.0, cheap_hours=[0, 1, 2, 3], max_price=0.10)
    # Even with an unknown/high price, cheap hours win.
    d = decide(_state(soc=50.0), cfg, hour=2, price=99.0)
    assert d.should_charge is True
    assert "cheap" in d.reason


def test_price_below_max_charges():
    cfg = ChargingConfig(target_soc_percent=80.0, max_price=0.15, price_entity="sensor.x")
    d = decide(_state(soc=50.0), cfg, hour=14, price=0.10)
    assert d.should_charge is True


def test_price_above_max_waits():
    cfg = ChargingConfig(target_soc_percent=80.0, max_price=0.15, price_entity="sensor.x")
    d = decide(_state(soc=50.0), cfg, hour=14, price=0.30)
    assert d.should_charge is False


def test_solar_surplus_gate():
    cfg = ChargingConfig(target_soc_percent=80.0, solar_surplus_entity="sensor.pv")
    assert decide(_state(soc=50.0), cfg, hour=12, solar_surplus_w=2000).should_charge is True
    assert decide(_state(soc=50.0), cfg, hour=12, solar_surplus_w=500).should_charge is False


def test_no_constraint_reaches_target():
    cfg = ChargingConfig(target_soc_percent=80.0)
    d = decide(_state(soc=50.0), cfg, hour=14)
    assert d.should_charge is True
