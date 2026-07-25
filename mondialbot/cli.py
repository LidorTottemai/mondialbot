"""Command-line entry point.

    mondialbot run                 # start the automation loop
    mondialbot status              # print one vehicle snapshot and exit
    mondialbot once                # run a single automation cycle and exit

Configuration is read from ``config.yaml`` (override with --config).
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from .automations import AutomationEngine
from .config import Config
from .homeassistant import HomeAssistantClient
from .vehicle import create_vehicle


def _build(config: Config):
    ha = HomeAssistantClient(
        config.home_assistant.base_url,
        config.home_assistant.token,
        verify_ssl=config.home_assistant.verify_ssl,
    )
    vehicle = create_vehicle(
        config.vehicle.adapter,
        config.vehicle.vehicle_id,
        config.vehicle.name,
        config.vehicle.options,
    )
    return ha, vehicle


async def _run(config: Config) -> None:
    ha, vehicle = _build(config)
    engine = AutomationEngine(
        config.automation,
        ha,
        vehicle,
        poll_interval_seconds=config.poll_interval_seconds,
    )
    try:
        await engine.run()
    finally:
        await ha.close()


async def _once(config: Config) -> None:
    ha, vehicle = _build(config)
    engine = AutomationEngine(
        config.automation, ha, vehicle, poll_interval_seconds=config.poll_interval_seconds
    )
    try:
        await vehicle.connect()
        await engine.run_once()
    finally:
        await vehicle.close()
        await ha.close()


async def _status(config: Config) -> None:
    ha, vehicle = _build(config)
    try:
        await vehicle.connect()
        state = await vehicle.get_state()
        print(f"Vehicle: {state.name} ({state.vehicle_id})")
        print(f"  Battery:  {state.battery.soc_percent}%  (~{state.battery.range_km} km)")
        print(f"  Charging: {state.charge.status.value}  {state.charge.power_kw} kW")
        print(f"  Target:   {state.charge.target_soc_percent}%")
        print(f"  Climate:  {'on' if state.climate.is_on else 'off'}  cabin={state.climate.cabin_temp_c}°C")
        print(f"  At home:  {state.is_home}")
    finally:
        await vehicle.close()
        await ha.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mondialbot", description=__doc__)
    parser.add_argument("command", choices=["run", "once", "status"], help="what to do")
    parser.add_argument("--config", default="config.yaml", help="path to config.yaml")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    try:
        config = Config.load(args.config)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    runner = {"run": _run, "once": _once, "status": _status}[args.command]
    try:
        asyncio.run(runner(config))
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
