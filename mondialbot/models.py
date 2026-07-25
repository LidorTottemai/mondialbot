"""Shared data models used across the smart-home <-> vehicle bridge.

These are plain dataclasses so that any vehicle adapter (cloud, OBD, ...) and
any smart-home client can speak the same language without leaking
vendor-specific fields into the automation layer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class ChargingStatus(str, Enum):
    """Normalised charging status, independent of the vehicle vendor."""

    UNKNOWN = "unknown"
    DISCONNECTED = "disconnected"
    CONNECTED = "connected"  # plugged in but not drawing power
    CHARGING = "charging"
    COMPLETE = "complete"
    ERROR = "error"


class PlugState(str, Enum):
    UNKNOWN = "unknown"
    UNPLUGGED = "unplugged"
    PLUGGED = "plugged"


@dataclass
class BatteryState:
    """State of charge of the traction battery."""

    # State of charge as a percentage 0-100.
    soc_percent: Optional[float] = None
    # Estimated remaining range in kilometres.
    range_km: Optional[float] = None
    # Whether the battery is being actively conditioned/heated.
    is_conditioning: bool = False

    def is_low(self, threshold: float = 20.0) -> bool:
        return self.soc_percent is not None and self.soc_percent <= threshold


@dataclass
class ChargeState:
    status: ChargingStatus = ChargingStatus.UNKNOWN
    plug: PlugState = PlugState.UNKNOWN
    # Target state of charge the user configured, 0-100.
    target_soc_percent: Optional[float] = None
    # Instantaneous charging power in kilowatts.
    power_kw: Optional[float] = None
    # Estimated minutes until the target SoC is reached.
    minutes_to_target: Optional[int] = None

    @property
    def is_plugged(self) -> bool:
        return self.plug == PlugState.PLUGGED or self.status in (
            ChargingStatus.CONNECTED,
            ChargingStatus.CHARGING,
            ChargingStatus.COMPLETE,
        )


@dataclass
class ClimateState:
    is_on: bool = False
    # Cabin temperature in Celsius.
    cabin_temp_c: Optional[float] = None
    target_temp_c: Optional[float] = None
    defrost: bool = False


@dataclass
class VehicleState:
    """A full snapshot of the vehicle at a point in time."""

    vehicle_id: str
    name: str = "BYD"
    battery: BatteryState = field(default_factory=BatteryState)
    charge: ChargeState = field(default_factory=ChargeState)
    climate: ClimateState = field(default_factory=ClimateState)
    # Odometer in kilometres.
    odometer_km: Optional[float] = None
    is_locked: Optional[bool] = None
    # Whether the vehicle is currently at the home location.
    is_home: Optional[bool] = None
    updated_at: Optional[datetime] = None
