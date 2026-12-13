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
        "room_type": "bathroom",
        "window_contacts": ["binary_sensor.simulation_bad_fenster"],
        "temperature": "sensor.simulation_bad_temperatur",
        "humidity": "sensor.simulation_bad_feuchte",
        "volume": 12,
    },
    {
        "name": "Sim Büro",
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


async def _area(client: HaClient, name: str) -> str:
    """Return the id of the area with this name, creating it when it does not exist yet."""
    for area in await client.ws("config/area_registry/list"):
        if area["name"] == name:
            return area["area_id"]
    return (await client.ws("config/area_registry/create", name=name))["area_id"]


async def _step(client: HaClient, flow_id: str, step_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Submit one form of a room flow and return the next one."""
    result = await client.rest("POST", f"{SUBENTRY_FLOW}/{flow_id}", payload=payload)
    if result.get("type") == "form" and result.get("errors"):
        raise HaError(f"the {step_id} form was not accepted: {result['errors']}")
    return result


async def _room(client: HaClient, entry_id: str, room: dict[str, Any]) -> None:
    """Create a room made of an area named like the room; the room takes the area's name."""
    flow = await client.rest("POST", SUBENTRY_FLOW, payload={"handler": [entry_id, "room"]})
    flow_id = flow["flow_id"]
    area = await _area(client, room["name"])
    await _step(client, flow_id, "area", {"area": area})
    sensors = {key: value for key, value in room.items() if key not in {"name", "room_type"}}
    await _step(client, flow_id, "type", {"room_type": room["room_type"]})
    step = await _step(client, flow_id, "sensors", sensors)
    if step.get("step_id") != "targets":
        raise HaError(f"the room form was not accepted: {step}")
    result = await _step(client, flow_id, "targets", step_defaults(step.get("data_schema")))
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
        created = [room["name"] for room in ROOMS if room["name"] not in existing]
        for room in ROOMS:
            if room["name"] not in existing:
                await _room(client, entry["entry_id"], room)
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
