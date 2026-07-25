"""Abstract vehicle interface.

Every concrete adapter (cloud, OBD, mock, ...) implements this contract. The
automation engine depends only on this interface, never on a specific vendor,
so swapping in a real BYD backend is a one-line config change.
"""
from __future__ import annotations

import abc

from ..models import VehicleState


class VehicleUnavailable(RuntimeError):
    """Raised when the vehicle cannot be reached or the request failed."""


class VehicleClient(abc.ABC):
    """The contract the automation layer relies on.

    Read operations return normalised :mod:`mondialbot.models` objects.
    Command operations should be idempotent where possible and must raise
    :class:`VehicleUnavailable` on failure rather than returning silently.
    """

    def __init__(self, vehicle_id: str, name: str = "BYD") -> None:
        self.vehicle_id = vehicle_id
        self.name = name

    async def connect(self) -> None:
        """Authenticate / open any long-lived connection. Optional."""

    async def close(self) -> None:
        """Release resources. Optional."""

    # --- Reads ----------------------------------------------------------

    @abc.abstractmethod
    async def get_state(self) -> VehicleState:
        """Return a full snapshot of the vehicle."""

    # --- Commands -------------------------------------------------------

    @abc.abstractmethod
    async def start_charging(self) -> None:
        ...

    @abc.abstractmethod
    async def stop_charging(self) -> None:
        ...

    @abc.abstractmethod
    async def set_charge_limit(self, target_soc_percent: float) -> None:
        ...

    @abc.abstractmethod
    async def start_climate(self, target_temp_c: float, defrost: bool = False) -> None:
        """Start cabin pre-conditioning."""

    @abc.abstractmethod
    async def stop_climate(self) -> None:
        ...

    async def __aenter__(self) -> "VehicleClient":
        await self.connect()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()
