"""Async Home Assistant REST client.

Wraps the subset of the Home Assistant REST API that mondialbot needs:
reading entity states, calling services (to toggle lights, climate, etc.), and
publishing our own sensor states so the vehicle shows up inside Home Assistant.

Docs: https://developers.home-assistant.io/docs/api/rest/
"""
from __future__ import annotations

from typing import Any, Optional

import aiohttp


class HomeAssistantError(RuntimeError):
    """Raised when the Home Assistant API returns an error response."""


class HomeAssistantClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        verify_ssl: bool = True,
        session: Optional[aiohttp.ClientSession] = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._verify_ssl = verify_ssl
        self._session = session
        self._owns_session = session is None

    async def __aenter__(self) -> "HomeAssistantClient":
        await self._ensure_session()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            headers = {
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            }
            connector = aiohttp.TCPConnector(ssl=None if self._verify_ssl else False)
            self._session = aiohttp.ClientSession(headers=headers, connector=connector)
            self._owns_session = True
        return self._session

    async def close(self) -> None:
        if self._session is not None and self._owns_session and not self._session.closed:
            await self._session.close()

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        session = await self._ensure_session()
        url = f"{self._base_url}/api/{path.lstrip('/')}"
        async with session.request(method, url, **kwargs) as resp:
            body = await resp.text()
            if resp.status >= 400:
                raise HomeAssistantError(
                    f"{method} {path} failed: HTTP {resp.status}: {body}"
                )
            if not body:
                return None
            try:
                return await _decode(resp, body)
            except Exception:
                return body

    # --- Public API -----------------------------------------------------

    async def is_available(self) -> bool:
        """Return True if the Home Assistant API is reachable and authorised."""
        try:
            data = await self._request("GET", "/")
        except HomeAssistantError:
            return False
        return bool(data)

    async def get_state(self, entity_id: str) -> Optional[dict]:
        """Return the full state object for an entity, or None if unknown."""
        try:
            return await self._request("GET", f"states/{entity_id}")
        except HomeAssistantError:
            return None

    async def get_state_value(self, entity_id: str) -> Optional[str]:
        state = await self.get_state(entity_id)
        return state.get("state") if state else None

    async def get_float(self, entity_id: str) -> Optional[float]:
        """Read an entity's state and coerce it to a float, or None."""
        value = await self.get_state_value(entity_id)
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    async def call_service(
        self,
        domain: str,
        service: str,
        entity_id: Optional[str | list[str]] = None,
        **service_data: Any,
    ) -> Any:
        """Call a Home Assistant service, e.g. call_service('light', 'turn_on')."""
        payload: dict[str, Any] = dict(service_data)
        if entity_id is not None:
            payload["entity_id"] = entity_id
        return await self._request(
            "POST", f"services/{domain}/{service}", json=payload
        )

    async def set_state(
        self,
        entity_id: str,
        state: Any,
        attributes: Optional[dict] = None,
    ) -> Any:
        """Publish/overwrite an entity's state (used to surface vehicle data)."""
        payload: dict[str, Any] = {"state": str(state)}
        if attributes:
            payload["attributes"] = attributes
        return await self._request("POST", f"states/{entity_id}", json=payload)


async def _decode(resp: aiohttp.ClientResponse, body: str) -> Any:
    content_type = resp.headers.get("Content-Type", "")
    if "application/json" in content_type:
        import json

        return json.loads(body)
    return body
