"""Configuration loading for mondialbot.

Configuration comes from a YAML file (default: ``config.yaml``) with values
that may reference environment variables using ``${VAR}`` syntax. This keeps
secrets (tokens, passwords) out of the committed config file.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand_env(value: Any) -> Any:
    """Recursively replace ``${VAR}`` placeholders with environment values."""
    if isinstance(value, str):
        def repl(match: "re.Match[str]") -> str:
            name = match.group(1)
            env = os.environ.get(name)
            if env is None:
                raise KeyError(f"Environment variable {name!r} referenced in config is not set")
            return env

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


@dataclass
class HomeAssistantConfig:
    base_url: str
    token: str
    verify_ssl: bool = True


@dataclass
class VehicleConfig:
    # Which adapter to use: "cloud", "mock", or a custom one.
    adapter: str = "mock"
    vehicle_id: str = "byd"
    name: str = "BYD"
    # Free-form options passed straight to the adapter (credentials, region...).
    options: dict = field(default_factory=dict)


@dataclass
class ChargingConfig:
    # Home Assistant entity exposing the current electricity price.
    price_entity: Optional[str] = None
    # Charge only when price is at or below this value.
    max_price: Optional[float] = None
    # Optional solar surplus power sensor (watts) for solar-only charging.
    solar_surplus_entity: Optional[str] = None
    target_soc_percent: float = 80.0
    # Charge during these hours regardless of price (24h format), e.g. [0, 6].
    cheap_hours: list[int] = field(default_factory=list)


@dataclass
class ClimateAutomationConfig:
    # Precondition the cabin before these local times (HH:MM).
    precondition_before: list[str] = field(default_factory=list)
    target_temp_c: float = 22.0
    # Only precondition when plugged in (so it doesn't drain the battery).
    require_plugged: bool = True


@dataclass
class PresenceConfig:
    # HA entities toggled when the car arrives / leaves home.
    on_arrival: list[str] = field(default_factory=list)
    on_departure: list[str] = field(default_factory=list)


@dataclass
class AutomationConfig:
    charging: ChargingConfig = field(default_factory=ChargingConfig)
    climate: ClimateAutomationConfig = field(default_factory=ClimateAutomationConfig)
    presence: PresenceConfig = field(default_factory=PresenceConfig)
    # Sync vehicle battery/charge state into HA sensors.
    publish_to_ha: bool = True


@dataclass
class Config:
    home_assistant: HomeAssistantConfig
    vehicle: VehicleConfig
    automation: AutomationConfig
    # How often to poll the vehicle + evaluate automations, in seconds.
    poll_interval_seconds: int = 300

    @classmethod
    def from_dict(cls, raw: dict) -> "Config":
        raw = _expand_env(raw)
        ha = HomeAssistantConfig(**raw["home_assistant"])
        vehicle = VehicleConfig(**raw.get("vehicle", {}))

        auto_raw = raw.get("automation", {})
        automation = AutomationConfig(
            charging=ChargingConfig(**auto_raw.get("charging", {})),
            climate=ClimateAutomationConfig(**auto_raw.get("climate", {})),
            presence=PresenceConfig(**auto_raw.get("presence", {})),
            publish_to_ha=auto_raw.get("publish_to_ha", True),
        )
        return cls(
            home_assistant=ha,
            vehicle=vehicle,
            automation=automation,
            poll_interval_seconds=raw.get("poll_interval_seconds", 300),
        )

    @classmethod
    def load(cls, path: str | Path = "config.yaml") -> "Config":
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(
                f"Config file not found: {path}. Copy config.example.yaml to {path} and edit it."
            )
        with path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        return cls.from_dict(raw)
