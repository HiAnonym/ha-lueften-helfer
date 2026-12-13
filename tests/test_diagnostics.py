"""The diagnostics download shows the settings of the house and each room, without the phones."""

from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import CONF_MOBILE_DEVICES, CONF_ZONE
from custom_components.lueftassistent.diagnostics import async_get_config_entry_diagnostics
from homeassistant.core import HomeAssistant


async def test_diagnostics_redact_the_phones(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The phones of the house are redacted, everything else about the house and the rooms is shown."""
    result = await async_get_config_entry_diagnostics(hass, init_integration)

    assert result["entry"]["data"][CONF_MOBILE_DEVICES] == "**REDACTED**"
    assert result["entry"]["data"][CONF_ZONE] == "zone.home"
    assert result["entry"]["options"] == {}
    assert set(result["rooms"]) == {"room_bad", "room_buero"}
    assert result["rooms"]["room_bad"]["config"]["name"] == "Bad"
    assert result["rooms"]["room_bad"]["ventilating"] is False
    assert result["rooms"]["room_buero"]["window_open"] is False


async def test_diagnostics_redact_phones_in_the_options(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Once the options replace the setup data, the phones in them are redacted as well."""
    hass.config_entries.async_update_entry(init_integration, options={CONF_MOBILE_DEVICES: ["device_b"]})
    await hass.async_block_till_done()

    result = await async_get_config_entry_diagnostics(hass, init_integration)

    assert result["entry"]["options"][CONF_MOBILE_DEVICES] == "**REDACTED**"
