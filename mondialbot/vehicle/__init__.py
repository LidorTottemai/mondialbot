"""Vehicle adapters.

The automation layer only ever talks to the :class:`VehicleClient` interface,
so BYD can be reached through whatever mechanism you actually have access to
(cloud app API, OBD dongle, ...) without the rest of the code changing.
"""
from .base import VehicleClient, VehicleUnavailable
from .mock import MockVehicleClient


def create_vehicle(adapter: str, vehicle_id: str, name: str, options: dict) -> VehicleClient:
    """Factory that builds a vehicle client from configuration."""
    adapter = (adapter or "mock").lower()
    if adapter == "mock":
        return MockVehicleClient(vehicle_id=vehicle_id, name=name)
    if adapter == "cloud":
        # Imported lazily so the (unofficial) cloud deps are optional.
        from .byd_cloud import BydCloudClient

        return BydCloudClient(vehicle_id=vehicle_id, name=name, **options)
    raise ValueError(
        f"Unknown vehicle adapter {adapter!r}. Available: 'mock', 'cloud'."
    )


__all__ = [
    "VehicleClient",
    "VehicleUnavailable",
    "MockVehicleClient",
    "create_vehicle",
]
