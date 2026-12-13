"""The stored state: versioning, migration, pruning and what a stored run needs to be resumed."""

from datetime import UTC, datetime
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import Status
from custom_components.lueftassistent.coordinator import store as store_module
from custom_components.lueftassistent.coordinator.run import Run
from custom_components.lueftassistent.coordinator.store import STORE_VERSION, StateStore, migrate
from homeassistant.core import HomeAssistant


def test_current_version_needs_no_migration() -> None:
    """Data of the current version is returned unchanged."""
    data = {"rooms": {}}
    assert migrate(STORE_VERSION, data) is data


def test_newer_data_is_refused() -> None:
    """State written by a newer version is never silently read."""
    with pytest.raises(NotImplementedError):
        migrate(STORE_VERSION + 1, {})


def test_older_data_is_migrated_step_by_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each version step runs once, in order."""
    calls: list[int] = []

    def step(version: int) -> Any:
        def migration(data: dict[str, Any]) -> dict[str, Any]:
            calls.append(version)
            return {**data, f"v{version}": True}

        return migration

    monkeypatch.setattr(store_module, "STORE_VERSION", 3)
    monkeypatch.setattr(store_module, "MIGRATIONS", {1: step(1), 2: step(2)})

    assert migrate(1, {"rooms": {}}) == {"rooms": {}, "v1": True, "v2": True}
    assert calls == [1, 2]


async def test_state_survives_a_save_and_a_load(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """A room's state is written under the integration's key and read back."""
    state = StateStore(hass)
    await state.async_load()
    state.room("a")["protocol"].append({"raum": "Bad"})
    await state.async_flush()

    assert hass_storage["lueftassistent.state"]["version"] == STORE_VERSION
    reloaded = StateStore(hass)
    await reloaded.async_load()
    assert reloaded.room("a")["protocol"] == [{"raum": "Bad"}]


async def test_pruning_forgets_deleted_rooms(hass: HomeAssistant) -> None:
    """The state of a room that no longer exists is dropped."""
    state = StateStore(hass)
    await state.async_load()
    state.room("a")["protocol"].append({"x": 1})
    state.room("b")
    state.prune({"b"})

    assert state.room("a")["protocol"] == []


def test_run_roundtrip() -> None:
    """A run keeps every field through its stored form, with the times intact."""
    run = Run(
        status=Status.AIRING,
        requested_at=datetime(2026, 12, 12, 8, 0, tzinfo=UTC),
        mode="kontakt",
        started_at=datetime(2026, 12, 12, 8, 1, tzinfo=UTC),
        recommended_s=420,
        values_start={"t": 21.0},
        hints=["humidity_outdoor"],
    )

    assert Run.from_dict(run.to_dict()) == run


@pytest.mark.parametrize("stored", [{}, {"status": "nonsense", "requested_at": "x", "mode": "kontakt"}])
def test_unreadable_run_is_dropped(stored: dict[str, Any]) -> None:
    """A stored run that cannot be read gives None instead of an error."""
    assert Run.from_dict(stored) is None


async def test_unreadable_stored_run_is_dropped_on_setup(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    config_entry: MockConfigEntry,
) -> None:
    """A damaged stored run does not stop the integration from loading."""
    hass_storage["lueftassistent.state"] = {
        "version": STORE_VERSION,
        "minor_version": 1,
        "key": "lueftassistent.state",
        "data": {"rooms": {"room_bad": {"run": {"status": "airing"}, "helper_open": False, "protocol": []}}},
    }
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("sensor.bad_ventilation_status").state == "idle"
