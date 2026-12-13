"""Set up the development instance with a simulated phone, the house and two simulated rooms (script/seed-dev-rooms)."""

import asyncio
import sys
from typing import Any

from ha_cli.client import HaClient, HaError, default_url, read_token
from ha_cli.flows import CONFIG_FLOW, SUBENTRY_FLOW, step_defaults

DOMAIN = "lueftassistent"
PHONE_NAME = "Simulation Handy"

HOUSE = {
    "outdoor_temperature": "sensor.carport_temperature",
    "outdoor_absolute_humidity": "sensor.carport_absolute_luftfeuchtigkeit",
    "zone": "zone.home",
    "heating_limit": 15,
}

ROOMS: tuple[dict[str, Any], ...] = (
    {
        "name": "Sim Bad",
        "area": None,
        "room_type": "bathroom",
        "window_contacts": ["binary_sensor.simulation_bad_fenster"],
        "temperature": "sensor.simulation_bad_temperatur",
        "humidity": "sensor.simulation_bad_feuchte",
        "volume": 12,
    },
    {
        "name": "Sim Büro",
        "area": None,
        "room_type": "office",
        "temperature": "sensor.simulation_buro_temperatur",
        "humidity": "sensor.simulation_buro_feuchte",
        "volume": 40,
    },
)


async def _phone(client: HaClient) -> str:
    """Return the device id of the simulated phone, registering it when it does not exist yet."""
    for device in await client.ws("config/device_registry/list"):
        if device.get("name") == PHONE_NAME:
            return device["id"]
    await client.rest(
        "POST",
        "/api/mobile_app/registrations",
        payload={
            "app_id": "lueftassistent.simulation",
            "app_name": "Lüftassistent Simulation",
            "app_version": "1.0",
            "device_name": PHONE_NAME,
            "manufacturer": "Simulation",
            "model": "Handy",
            "os_name": "Android",
            "os_version": "16",
            "supports_encryption": False,
        },
    )
    for device in await client.ws("config/device_registry/list"):
        if device.get("name") == PHONE_NAME:
            return device["id"]
    raise HaError("the simulated phone was registered but has no device")


async def _house(client: HaClient, phone: str) -> dict[str, Any]:
    """Return the house entry, creating it when it does not exist yet."""
    entries = await client.rest("GET", "/api/config/config_entries/entry", params={"domain": DOMAIN})
    if entries:
        return entries[0]
    flow = await client.rest("POST", CONFIG_FLOW, payload={"handler": DOMAIN})
    data = step_defaults(flow.get("data_schema")) | HOUSE | {"mobile_devices": [phone]}
    result = await client.rest("POST", f"{CONFIG_FLOW}/{flow['flow_id']}", payload=data)
    if result.get("type") != "create_entry":
        raise HaError(f"the house form was not accepted: {result.get('errors') or result}")
    entries = await client.rest("GET", "/api/config/config_entries/entry", params={"domain": DOMAIN})
    return entries[0]


async def _room(client: HaClient, entry_id: str, room: dict[str, Any], area: str) -> None:
    flow = await client.rest("POST", SUBENTRY_FLOW, payload={"handler": [entry_id, "room"]})
    first = {key: value for key, value in room.items() if value is not None} | {"area": area}
    step = await client.rest("POST", f"{SUBENTRY_FLOW}/{flow['flow_id']}", payload=first)
    if step.get("step_id") != "targets":
        raise HaError(f"the room form was not accepted: {step.get('errors') or step}")
    result = await client.rest(
        "POST",
        f"{SUBENTRY_FLOW}/{flow['flow_id']}",
        payload=step_defaults(step.get("data_schema")),
    )
    if result.get("type") != "create_entry":
        raise HaError(f"the target form was not accepted: {result.get('errors') or result}")


async def _main() -> int:
    url = default_url()
    async with HaClient(url, read_token(url), 30) as client:
        phone = await _phone(client)
        entry = await _house(client, phone)
        existing = {
            subentry["title"]
            for subentry in await client.ws("config_entries/subentries/list", entry_id=entry["entry_id"])
        }
        areas = await client.ws("config/area_registry/list")
        area = areas[0]["area_id"] if areas else None
        if area is None:
            area = (await client.ws("config/area_registry/create", name="Simulation"))["area_id"]
        created = [room["name"] for room in ROOMS if room["name"] not in existing]
        for room in ROOMS:
            if room["name"] not in existing:
                await _room(client, entry["entry_id"], room, area)
    print(f"Simulated rooms ready. Created: {', '.join(created) or 'nothing, they already exist'}.")
    return 0


def main() -> int:
    """Run the setup and turn a failure into a readable message and an exit code."""
    try:
        return asyncio.run(_main())
    except HaError as err:
        print(f"error: {err}", file=sys.stderr)
        return err.code


if __name__ == "__main__":
    sys.exit(main())
