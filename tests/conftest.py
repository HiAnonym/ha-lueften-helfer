"""Shared fixtures for the lueftassistent tests."""

from collections.abc import Generator
import logging
from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import (
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_MOBILE_DEVICES,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_WINDOW_CONTACTS,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.util import slugify

HOUSE_DATA: dict[str, Any] = {
    CONF_ZONE: "zone.home",
    CONF_MOBILE_DEVICES: ["device_a"],
    CONF_HEATING_LIMIT: 15.0,
}

ROOM_WITH_CONTACT: dict[str, Any] = {
    CONF_ROOM_NAME: "Bad",
    CONF_AREA: "bad",
    CONF_ROOM_TYPE: "bathroom",
    CONF_WINDOW_CONTACTS: ["binary_sensor.bad_fenster", "binary_sensor.bad_dach"],
    CONF_TEMPERATURE: "sensor.bad_temperature",
    CONF_HUMIDITY: "sensor.bad_humidity",
    **template_values("bathroom"),
}

ROOM_WITHOUT_CONTACT: dict[str, Any] = {
    CONF_ROOM_NAME: "Büro",
    CONF_AREA: slugify("Büro"),
    CONF_ROOM_TYPE: "office",
    CONF_TEMPERATURE: "sensor.buero_temperature",
    CONF_HUMIDITY: "sensor.buero_humidity",
    **template_values("office"),
}


@pytest.fixture(autouse=True)
def fail_on_deprecation_report(caplog: pytest.LogCaptureFixture) -> Generator[None]:
    """Fail a test when Home Assistant logs a deprecation this integration caused."""
    yield
    reports = [
        message
        for record in [*caplog.get_records("setup"), *caplog.get_records("call")]
        if record.levelno >= logging.WARNING
        and DOMAIN in (message := record.getMessage())
        and message.startswith(("Detected that custom integration", "The deprecated"))
    ]
    assert not reports, "\n".join(reports)


@pytest.fixture(autouse=True)
def isolated_config_dir(request: pytest.FixtureRequest, tmp_path: Path) -> None:
    """Point the configuration directory of a test's Home Assistant at a temporary one, so the protocol copy stays out of the repository."""
    if "hass" in request.fixturenames:
        hass = request.getfixturevalue("hass")
        hass.config.config_dir = str(tmp_path)
        hass.config.allowlist_external_dirs.add(str(tmp_path))


@pytest.fixture(autouse=True)
def areas(request: pytest.FixtureRequest) -> None:
    """Create the areas the rooms of the tests are made of; entity IDs start with the area name."""
    if "hass" in request.fixturenames:
        registry = ar.async_get(request.getfixturevalue("hass"))
        for name in ("Bad", "Büro", "Raum"):
            registry.async_create(name)


@pytest.fixture
def house_entry() -> MockConfigEntry:
    """Return a house entry without rooms."""
    return MockConfigEntry(domain=DOMAIN, title="Lüftassistent", data=HOUSE_DATA)


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a house entry with a room that has window contacts and one that has none."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data=HOUSE_DATA,
        subentries_data=[
            ConfigSubentryData(
                data=ROOM_WITH_CONTACT,
                subentry_type=SUBENTRY_TYPE_ROOM,
                title="Bad",
                unique_id=None,
                subentry_id="room_bad",
            ),
            ConfigSubentryData(
                data=ROOM_WITHOUT_CONTACT,
                subentry_type=SUBENTRY_TYPE_ROOM,
                title="Büro",
                unique_id=None,
                subentry_id="room_buero",
            ),
        ],
    )


@pytest.fixture
async def init_integration(hass: HomeAssistant, config_entry: MockConfigEntry) -> MockConfigEntry:
    """
    Set up the integration from the house entry with its two rooms.

    Returns:
        The config entry, now loaded.

    """
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
