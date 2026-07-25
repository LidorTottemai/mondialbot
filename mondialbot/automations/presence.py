"""Presence-based automations.

When the car transitions to "home" (arrival) or away (departure), toggle the
configured Home Assistant entities — e.g. turn on the driveway light and open
the garage on arrival, turn everything off on departure.
"""
from __future__ import annotations

import logging
from typing import Optional

from ..config import PresenceConfig
from ..homeassistant import HomeAssistantClient
from ..models import VehicleState

log = logging.getLogger(__name__)


def _domain_of(entity_id: str) -> str:
    return entity_id.split(".", 1)[0]


class PresenceAutomation:
    def __init__(self, config: PresenceConfig, ha: HomeAssistantClient) -> None:
        self._config = config
        self._ha = ha
        # Remembers the last known presence so we only act on transitions.
        self._was_home: Optional[bool] = None

    async def _toggle(self, entities: list[str], turn_on: bool) -> None:
        service = "turn_on" if turn_on else "turn_off"
        for entity in entities:
            domain = _domain_of(entity)
            try:
                await self._ha.call_service(domain, service, entity_id=entity)
            except Exception:  # noqa: BLE001 - one bad entity shouldn't abort the rest
                log.exception("Presence: failed to %s %s", service, entity)

    async def apply(self, state: VehicleState) -> None:
        is_home = state.is_home
        if is_home is None:
            return

        # First observation: record baseline, don't fire on startup.
        if self._was_home is None:
            self._was_home = is_home
            return

        if is_home and not self._was_home:
            log.info("Presence: car ARRIVED home")
            await self._toggle(self._config.on_arrival, turn_on=True)
        elif not is_home and self._was_home:
            log.info("Presence: car LEFT home")
            await self._toggle(self._config.on_departure, turn_on=False)

        self._was_home = is_home
