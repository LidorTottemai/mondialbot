"""BYD cloud adapter (UNOFFICIAL).

⚠️  Important, please read:

BYD does **not** publish an official public API for third-party access to
vehicle data or remote commands. There is no documented, supported endpoint
comparable to Tesla's Fleet API. In practice, people reach a BYD today through
one of these routes, none of which BYD officially supports:

  1. The BYD companion app's private cloud API, reverse-engineered. Endpoints,
     auth, and payloads differ by region (BYD Auto app, DiLink, etc.) and can
     break at any time.
  2. An OBD-II dongle plugged into the car reading the CAN bus locally (see the
     ``obd`` adapter idea in the README) — the most reliable for live battery
     data, but only works while you are near the car.
  3. Surfacing the car in Home Assistant via a community integration and letting
     mondialbot read it back through the Home Assistant client instead.

This module is the seam for route #1. It is intentionally left as a documented
skeleton: fill in ``_login`` and the request helpers with the endpoints that
match *your* region/app once you have them, and map the responses onto the
normalised :mod:`mondialbot.models` objects. Everything else in mondialbot then
works unchanged.

Until it is implemented, constructing this adapter raises a clear error so the
failure is obvious instead of silent.
"""
from __future__ import annotations

from typing import Any, Optional

import aiohttp

from .base import VehicleClient, VehicleUnavailable
from ..models import VehicleState


class BydCloudClient(VehicleClient):
    def __init__(
        self,
        vehicle_id: str,
        name: str = "BYD",
        *,
        username: Optional[str] = None,
        password: Optional[str] = None,
        region: str = "eu",
        base_url: Optional[str] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ) -> None:
        super().__init__(vehicle_id=vehicle_id, name=name)
        self._username = username
        self._password = password
        self._region = region
        # Set this to the cloud host that matches your region/app once known.
        self._base_url = base_url
        self._session = session
        self._token: Optional[str] = None

    async def connect(self) -> None:
        if not self._base_url:
            raise VehicleUnavailable(
                "BydCloudClient is not configured: no cloud base_url is known.\n"
                "BYD has no official public API, so this adapter is a documented "
                "skeleton. Provide the region-specific base_url + credentials and "
                "implement _login()/_get_vehicle_status(), or use the 'mock' "
                "adapter for development. See mondialbot/vehicle/byd_cloud.py."
            )
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        await self._login()

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()

    # --- To be implemented against the real (unofficial) cloud API ------

    async def _login(self) -> None:
        """Authenticate and store an access token in ``self._token``.

        Implement this with the login endpoint for your region. Typical shape::

            resp = await self._session.post(
                f"{self._base_url}/login",
                json={"username": self._username, "password": self._password},
            )
            self._token = (await resp.json())["access_token"]
        """
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    async def _get_vehicle_status(self) -> dict[str, Any]:
        """Fetch the raw status payload for this vehicle from the cloud."""
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    # --- Interface ------------------------------------------------------

    async def get_state(self) -> VehicleState:
        raw = await self._get_vehicle_status()
        return self._map_state(raw)

    def _map_state(self, raw: dict[str, Any]) -> VehicleState:
        """Map a raw cloud payload onto a normalised VehicleState.

        This is where region-specific field names get translated. Left as a
        stub because the payload shape depends on the app/region you use.
        """
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    async def start_charging(self) -> None:
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    async def stop_charging(self) -> None:
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    async def set_charge_limit(self, target_soc_percent: float) -> None:
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    async def start_climate(self, target_temp_c: float, defrost: bool = False) -> None:
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)

    async def stop_climate(self) -> None:
        raise VehicleUnavailable(_NOT_IMPLEMENTED_MSG)


_NOT_IMPLEMENTED_MSG = (
    "The BYD cloud adapter is a documented skeleton and is not implemented, "
    "because BYD provides no official public API. Fill in the endpoints for "
    "your region in mondialbot/vehicle/byd_cloud.py, or use the 'mock' adapter."
)
