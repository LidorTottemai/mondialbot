# mondialbot

Bridge your **Home Assistant** smart home and your **BYD** electric vehicle.

mondialbot polls the car, publishes its battery/charge/climate state into Home
Assistant, and runs four automations:

- **Smart charging** — charge only when electricity is cheap, when there's
  solar surplus, or within a night-tariff window, up to a target state of charge.
- **Battery/state sync** — the car's SoC, range, charging power, cabin temp and
  odometer appear as Home Assistant sensors you can put on a dashboard.
- **Climate preconditioning** — warm/cool the cabin before your departure times,
  preferably while still plugged in.
- **Presence automations** — toggle Home Assistant entities when the car
  arrives home or leaves.

## ⚠️ About connecting to a BYD

**BYD has no official public API** for third-party access to vehicle data or
remote commands (unlike Tesla's Fleet API). mondialbot is built so this is the
*only* part that depends on your specific setup — everything else works today.
Your options for the vehicle connection (the `vehicle.adapter` setting):

| Adapter | Status | Notes |
|---------|--------|-------|
| `mock`  | ✅ works out of the box | Simulated car — develop & test every automation with no credentials. |
| `cloud` | 🧩 documented skeleton | Unofficial BYD app cloud. Region-specific; fill in the endpoints in `mondialbot/vehicle/byd_cloud.py`. |

Two other routes that fit the same `VehicleClient` interface if you'd rather:

- **OBD-II dongle** — a WiFi/Bluetooth dongle reading the CAN bus gives the most
  reliable live battery data, but only while you're near the car. Implement a
  new adapter class extending `VehicleClient`.
- **Existing HA integration** — if a community integration already surfaces your
  BYD in Home Assistant, point mondialbot's reads at those HA entities instead.

Because there is no official API, mondialbot **ships working end-to-end against
the `mock` adapter** and leaves the real BYD connection as a clearly-marked seam
you complete once you know which route you have access to.

## Quick start

```bash
pip install -e ".[dev]"          # install
cp config.example.yaml config.yaml
# edit config.yaml, then:
export HA_TOKEN=...              # your Home Assistant long-lived token
mondialbot status               # print a vehicle snapshot (mock by default)
mondialbot once                 # run a single automation cycle
mondialbot run                  # run the automation loop forever
```

With `adapter: mock` you can run all of the above immediately — no car needed.

## How it fits together

```
                +----------------------+
   BYD  <-----> |  VehicleClient       |  (mock | cloud | obd | ...)
                |  (mondialbot.vehicle) |
                +----------+-----------+
                           |
                +----------v----------+        +-----------------------+
                |  AutomationEngine   | <----> |  HomeAssistantClient   | <--> Home Assistant
                |  smart_charging     |        |  (REST: states,        |
                |  climate            |        |   services)            |
                |  presence           |        +-----------------------+
                |  battery_sync       |
                +---------------------+
```

The automation layer depends only on the abstract `VehicleClient` interface
(`mondialbot/vehicle/base.py`), so swapping the BYD backend never touches the
automations.

## Configuration

See `config.example.yaml` for every option with comments. Secrets use `${VAR}`
placeholders resolved from environment variables, so `config.yaml` stays free of
tokens and passwords.

Key sections:

- `home_assistant` — `base_url` + long-lived `token`.
- `vehicle` — which `adapter`, plus adapter `options` (credentials/region).
- `automation.charging` — `target_soc_percent`, `price_entity` + `max_price`,
  optional `solar_surplus_entity`, and `cheap_hours`.
- `automation.climate` — `precondition_before` departure times + `target_temp_c`.
- `automation.presence` — `on_arrival` / `on_departure` HA entities.

## Implementing the real BYD connection

1. Decide your route (cloud / OBD / via-HA).
2. For the cloud route: fill in `_login`, `_get_vehicle_status` and `_map_state`
   in `mondialbot/vehicle/byd_cloud.py` with the endpoints for your region, then
   set `vehicle.adapter: cloud` and the `options` in `config.yaml`.
3. For a new route: subclass `VehicleClient`, implement its methods, and add it
   to the factory in `mondialbot/vehicle/__init__.py`.

The mock adapter (`mondialbot/vehicle/mock.py`) is a reference implementation of
every method.

## Development

```bash
pip install -e ".[dev]"
pytest            # 19 tests, no network required
```

## Disclaimer

Interacting with a vehicle through unofficial interfaces may violate the
manufacturer's terms of service and can carry safety implications. Use at your
own risk, keep charge/temperature limits sane, and never rely on remote commands
for safety-critical behaviour.
