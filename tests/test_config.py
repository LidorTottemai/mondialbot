import os

import pytest

from mondialbot.config import Config


def test_loads_and_expands_env(monkeypatch):
    monkeypatch.setenv("HA_TOKEN", "secret-token")
    raw = {
        "home_assistant": {"base_url": "http://ha:8123", "token": "${HA_TOKEN}"},
        "vehicle": {"adapter": "mock", "vehicle_id": "byd"},
        "automation": {
            "charging": {"target_soc_percent": 90, "max_price": 0.2},
            "climate": {"precondition_before": ["07:30"]},
            "presence": {"on_arrival": ["light.x"]},
        },
        "poll_interval_seconds": 60,
    }
    cfg = Config.from_dict(raw)
    assert cfg.home_assistant.token == "secret-token"
    assert cfg.vehicle.adapter == "mock"
    assert cfg.automation.charging.target_soc_percent == 90
    assert cfg.automation.climate.precondition_before == ["07:30"]
    assert cfg.poll_interval_seconds == 60


def test_missing_env_raises():
    raw = {
        "home_assistant": {"base_url": "http://ha:8123", "token": "${DOES_NOT_EXIST}"},
    }
    with pytest.raises(KeyError):
        Config.from_dict(raw)


def test_defaults_when_sections_absent(monkeypatch):
    monkeypatch.setenv("HA_TOKEN", "t")
    cfg = Config.from_dict(
        {"home_assistant": {"base_url": "http://ha:8123", "token": "${HA_TOKEN}"}}
    )
    assert cfg.vehicle.adapter == "mock"
    assert cfg.automation.charging.target_soc_percent == 80.0
    assert cfg.poll_interval_seconds == 300
