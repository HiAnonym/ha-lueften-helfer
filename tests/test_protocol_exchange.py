"""Import and export of the protocol: JSONL import with room assignment (T12), CSV and JSONL export (T13)."""

import csv
from datetime import UTC, datetime
import io
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import DOMAIN
from custom_components.lueftassistent.service_actions.download import signed_link
from custom_components.lueftassistent.service_actions.export import export_directory
from custom_components.lueftassistent.utils.protocol_format import COLUMNS, CSV_ENCODING, flatten, parse_jsonl, to_jsonl
from homeassistant.components.persistent_notification import _async_get_or_create_notifications
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

HEADER_LINES = '"time";"entry"\n"2026-12-01T00:00:00";"file integration header"\n'
BUTTON = "button.luftassistent_export_protocol"
OPTIONS_FLOW = "custom_components.lueftassistent.config_flow_handler.options_flow"
WRITE = "custom_components.lueftassistent.service_actions.export._write"


def _v1(room: str, start: str, end: str, **extra: Any) -> dict[str, Any]:
    """A line of the old blueprint's log: the schema without ``raum_id`` and ``quelle``."""
    return {
        "version": 1,
        "raum": room,
        "person": "Kai",
        "modus": "kontakt",
        "fortgesetzt": False,
        "start": start,
        "ende": end,  # codespell:ignore ende
        "dauer_s": 540,
        "empfohlen_s": 420,
        "meldung_nach_s": 420,
        "grund": "done",
        "nachbeobachtung_s": 1800,
        "unterbrochen": False,
        "ueber_grenze_nach_s": None,
        "volumen_m3": 50,
        "grenzwerte": {"t_min": 19, "t_max": 24, "rh": 65},
        "werte_start": {"t": 22.0, "rh": 82.0, "ah": 16.1},
        "werte_ende": {"t": 21.1, "rh": 64.0, "ah": 11.9},
        "werte_nach": {"t": 21.0, "rh": 67.0, "ah": 12.3},
        "umgebung": {"t_aussen": 2.0, "ah_aussen": 4.6, "monat": 12, "stunde": 8},
        "ergebnis": {"luftwechsel": 0.57, "luftwechsel_pro_h": 3.8, "waerme_kwh": 0.06, "rueckfeuchte_anteil": 0.1},
        **extra,
    }


def _file(path: Path, lines: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _lines(*entries: dict[str, Any]) -> list[str]:
    return [json.dumps(entry, ensure_ascii=False) for entry in entries]


async def _import(
    hass: HomeAssistant, entry: MockConfigEntry, path: Path, assign: dict[str, str] | None = None
) -> dict[str, Any]:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"path": str(path)})
    assert result["step_id"] == "import_rooms"
    return await hass.config_entries.options.async_configure(result["flow_id"], assign or {})


async def test_t12_import_skips_headers_duplicates_and_assigns_rooms(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """T12: two header lines, a duplicate and an unknown room; the dialog assigns or discards the room."""
    hass.config.config_dir = str(tmp_path)
    first = _v1("Bad", "2026-12-01T08:00:00+01:00", "2026-12-01T08:09:00+01:00")
    second = _v1("Bad", "2026-12-02T08:00:00+01:00", "2026-12-02T08:09:00+01:00")
    path = _file(
        tmp_path / "blueprint" / "protokoll.jsonl",
        [
            *HEADER_LINES.splitlines(),
            *_lines(first, second, first),
            "not json at all",
            *_lines(_v1("Keller", "2026-12-03T09:00:00+01:00", "2026-12-03T09:05:00+01:00")),
        ],
    )

    result = await _import(hass, init_integration, path, {"Bad": "room_bad", "Keller": "__skip__"})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "import_done"
    assert result["description_placeholders"] == {"added": "2", "duplicates": "1"}
    protocol = init_integration.runtime_data.rooms["room_bad"].protocol
    assert [item["start"] for item in protocol] == [first["start"], second["start"]]
    assert protocol[0]["quelle"] == "blueprint"
    assert protocol[0]["raum_id"] == "room_bad"
    assert protocol[0]["version"] == 2
    assert hass.states.get("sensor.bad_ventilation_ventilation_runs").state == "2"
    assert init_integration.runtime_data.state.archive == {}


async def test_import_again_adds_nothing(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """Importing the same file twice finds every run already there."""
    path = _file(tmp_path / "p.jsonl", _lines(_v1("Bad", "2026-12-01T08:00:00+01:00", "2026-12-01T08:09:00+01:00")))
    await _import(hass, init_integration, path, {"Bad": "room_bad"})

    result = await _import(hass, init_integration, path, {"Bad": "room_bad"})

    assert result["description_placeholders"] == {"added": "0", "duplicates": "1"}
    assert len(init_integration.runtime_data.rooms["room_bad"].protocol) == 1


async def test_an_unknown_room_can_be_kept_as_a_deleted_room(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """A room name that matches no room can be stored in the archive, and shows up in the export."""
    path = _file(tmp_path / "p.jsonl", _lines(_v1("Keller", "2026-12-03T09:00:00+01:00", "2026-12-03T09:05:00+01:00")))

    result = await _import(hass, init_integration, path, {"Keller": "__archive__"})

    assert result["description_placeholders"]["added"] == "1"
    (archived,) = init_integration.runtime_data.state.archive.values()
    assert archived["name"] == "Keller"
    assert archived["protocol"][0]["raum"] == "Keller"
    assert archived["heat_total_kwh"] == pytest.approx(0.06)


async def test_the_form_suggests_the_room_with_the_same_name(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """A name equal to a room's name, ignoring case, is preselected; any other name is preselected as discarded."""
    path = _file(
        tmp_path / "p.jsonl",
        _lines(
            _v1("bad", "2026-12-01T08:00:00+01:00", "2026-12-01T08:09:00+01:00"),
            _v1("Keller", "2026-12-03T09:00:00+01:00", "2026-12-03T09:05:00+01:00"),
        ),
    )
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"path": str(path)})

    assert result["data_schema"]({}) == {"bad": "room_bad", "Keller": "__skip__"}


@pytest.mark.parametrize(
    ("content", "error"),
    [(None, "file_not_found"), ("{}\nnot json\n", "no_entries")],
)
async def test_the_import_reports_a_missing_or_empty_file(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry, content: str | None, error: str
) -> None:
    """A path without a file and a file without entries stay on the form with an error."""
    path = tmp_path / "p.jsonl"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})

    result = await hass.config_entries.options.async_configure(result["flow_id"], {"path": str(path)})

    assert result["errors"] == {"path": error}


async def test_the_import_suggests_the_readable_copy(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The path field starts with the integration's own readable copy of the protocol."""
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})

    (key,) = result["data_schema"].schema
    assert key.description == {"suggested_value": hass.config.path("lueftassistent", "protokoll.jsonl")}


async def test_the_import_refuses_a_path_outside_the_allowed_folders(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Home Assistant's allow list decides which folders may be read."""
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})

    result = await hass.config_entries.options.async_configure(result["flow_id"], {"path": "/etc/hostname"})

    assert result["errors"] == {"path": "path_not_allowed"}


async def test_the_import_reports_a_file_that_cannot_be_read(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """A file that exists but fails to open stays on the form with an error."""
    path = _file(tmp_path / "p.jsonl", ["{}"])
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})

    with patch(f"{OPTIONS_FLOW}._read", side_effect=OSError("denied")):
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"path": str(path)})

    assert result["errors"] == {"path": "file_unreadable"}


async def test_the_import_aborts_while_the_integration_is_not_loaded(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Without loaded rooms there is nothing to assign the runs to."""
    await hass.config_entries.async_unload(init_integration.entry_id)
    result = await hass.config_entries.options.async_init(init_integration.entry_id)

    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "import_protocol"})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loaded"


async def _add_runs(entry: MockConfigEntry) -> None:
    rooms = entry.runtime_data.rooms
    rooms["room_bad"].async_import_entries(
        [
            _v1("Bad", "2026-12-01T08:00:00+01:00", "2026-12-01T08:09:00+01:00"),
            _v1("Bad", "2026-12-05T08:00:00+01:00", "2026-12-05T08:09:00+01:00", person="Zoë"),
        ]
    )
    rooms["room_buero"].async_import_entries([_v1("Büro", "2026-12-03T10:00:00+01:00", "2026-12-03T10:07:00+01:00")])


async def _export(hass: HomeAssistant, **data: Any) -> dict[str, Any]:
    return await hass.services.async_call(DOMAIN, "export", data, blocking=True, return_response=True)


async def test_t13_csv_opens_in_excel(hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry) -> None:
    """T13: the CSV has a byte order mark, semicolons, decimal commas, flat columns and times Excel reads as dates."""
    hass.config.config_dir = str(tmp_path)
    await hass.config.async_set_time_zone("Europe/Berlin")
    await _add_runs(init_integration)

    response = await _export(hass, format="csv")

    path = Path(response["path"])
    assert response["count"] == 3
    assert path.parent == export_directory(hass)
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(raw.decode(CSV_ENCODING)), delimiter=";"))
    assert list(rows[0]) == list(COLUMNS)
    assert [row["start"] for row in rows] == [
        "2026-12-01 08:00:00",
        "2026-12-03 10:00:00",
        "2026-12-05 08:00:00",
    ]
    assert rows[0]["ende"] == "2026-12-01 08:09:00"  # codespell:ignore ende
    assert rows[2]["person"] == "Zoë"
    assert rows[0]["werte_start_rh"] == "82"
    assert rows[0]["ergebnis_waerme_kwh"] == "0,06"
    assert rows[0]["fortgesetzt"] == "nein"
    assert rows[0]["ueber_grenze_nach_s"] == ""


async def test_t13_jsonl_export_imports_again_into_an_empty_installation(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """T13: an exported JSONL file restores identical entries when imported into rooms without a protocol."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)
    original = {
        room_id: [dict(item) for item in coordinator.protocol]
        for room_id, coordinator in init_integration.runtime_data.rooms.items()
    }
    response = await _export(hass, format="jsonl")
    for coordinator in init_integration.runtime_data.rooms.values():
        coordinator.protocol.clear()

    result = await _import(hass, init_integration, Path(response["path"]), {"Bad": "room_bad", "Büro": "room_buero"})

    assert result["description_placeholders"]["added"] == "3"
    for room_id, coordinator in init_integration.runtime_data.rooms.items():
        assert coordinator.protocol == original[room_id]


async def test_the_export_can_be_limited_to_a_room_and_a_period(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """The room is found by name ignoring case; the period filters on the start of a run."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)

    by_room = await _export(hass, room="bad", format="jsonl")
    by_period = await _export(hass, since=datetime(2026, 12, 2, tzinfo=UTC), until=datetime(2026, 12, 4, tzinfo=UTC))

    assert by_room["count"] == 2
    assert [item["raum"] for item in parse_jsonl(Path(by_room["path"]).read_text(encoding="utf-8"))] == ["Bad", "Bad"]
    assert by_period["count"] == 1


async def test_a_wrong_period_is_refused(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """A period that ends before it starts is a validation error."""
    with pytest.raises(ServiceValidationError):
        await _export(hass, since=datetime(2026, 12, 5, tzinfo=UTC), until=datetime(2026, 12, 4, tzinfo=UTC))


async def test_the_export_includes_the_protocol_of_a_deleted_room(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """The archive of a deleted room is exported with the others, and can be picked by the room's name."""
    hass.config.config_dir = str(tmp_path)
    path = _file(tmp_path / "p.jsonl", _lines(_v1("Keller", "2026-12-03T09:00:00+01:00", "2026-12-03T09:05:00+01:00")))
    await _import(hass, init_integration, path, {"Keller": "__archive__"})

    everything = await _export(hass, format="jsonl")
    cellar = await _export(hass, room="keller", format="jsonl")

    assert everything["count"] == 1
    assert cellar["count"] == 1


async def test_the_button_exports_and_leaves_a_notification_with_a_signed_link(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """Pressing the button writes a CSV and creates a persistent notification with a time-limited link."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)

    await hass.services.async_call("button", "press", {"entity_id": BUTTON}, blocking=True)

    (notification,) = _async_get_or_create_notifications(hass).values()
    assert "3 " in notification["message"]
    assert "/api/lueftassistent/export/protokoll-" in notification["message"]
    assert "authSig=" in notification["message"]
    assert len(list(export_directory(hass).glob("protokoll-*.csv"))) == 1


@pytest.mark.parametrize("through", ["action", "button"])
async def test_a_file_that_cannot_be_written_raises_a_translated_error(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry, through: str
) -> None:
    """A full disk or a read-only folder ends the export with an error a user can read, not a bare OSError."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)

    call = (
        _export(hass)
        if through == "action"
        else hass.services.async_call("button", "press", {"entity_id": BUTTON}, blocking=True)
    )
    with patch(WRITE, side_effect=OSError("disk full")), pytest.raises(HomeAssistantError) as raised:
        await call

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "export_write_failed"
    assert raised.value.translation_placeholders == {"error": "disk full"}
    assert "disk full" in str(raised.value)


async def test_the_button_says_so_when_there_is_nothing_to_export(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """Without any run no file is offered."""
    hass.config.config_dir = str(tmp_path)

    await hass.services.async_call("button", "press", {"entity_id": BUTTON}, blocking=True)

    (notification,) = _async_get_or_create_notifications(hass).values()
    assert "nothing to export" in notification["message"]
    assert not export_directory(hass).exists()


async def test_the_download_needs_a_login_and_serves_only_export_files(
    hass: HomeAssistant, hass_client: Any, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """A signed link downloads the file; without a signature or for another name the request fails."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)
    response = await _export(hass, format="csv")
    name = Path(response["path"]).name
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    client = await hass_client()

    ok = await client.get(signed_link(hass, name))
    outside = await client.get(signed_link(hass, "../secret.txt"))
    missing = await client.get(signed_link(hass, "protokoll-20200101-000000.csv"))

    assert ok.status == 200
    assert ok.headers["Content-Disposition"].startswith("attachment")
    assert (await ok.read()).startswith(b"\xef\xbb\xbf")
    assert outside.status == 404
    assert missing.status == 404


def test_flatten_ignores_what_the_schema_does_not_know() -> None:
    """Unknown keys never become columns, so every export has the same header."""
    row = flatten({"raum": "Bad", "unbekannt": 1, "werte_start": {"rh": 50.5, "x": 1}})
    assert set(row) == set(COLUMNS)
    assert row["werte_start_rh"] == "50,5"


async def test_times_without_a_time_zone_are_read_as_local_time(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """A period given without a time zone, as the UI and plain YAML give it, does not fail."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)

    response = await _export(hass, since="2026-12-02 00:00:00", until="2026-12-04 00:00:00")

    assert response["count"] == 1


async def test_two_exports_in_the_same_second_keep_both_files(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """The second file gets a counter instead of overwriting the first."""
    hass.config.config_dir = str(tmp_path)
    await _add_runs(init_integration)

    first = await _export(hass, format="jsonl")
    second = await _export(hass, format="jsonl")

    assert first["path"] != second["path"]
    assert Path(first["path"]).is_file()
    assert Path(second["path"]).is_file()


async def test_imported_runs_cut_by_the_size_limit_are_not_counted(
    hass: HomeAssistant, tmp_path: Path, init_integration: MockConfigEntry
) -> None:
    """Old runs imported into a full protocol fall out at once and neither count as added nor add heat."""
    coordinator = init_integration.runtime_data.rooms["room_bad"]
    coordinator.protocol.extend(
        {
            "start": f"2027-01-01T00:00:{n % 60:02d}+00:00",
            "ende": "2027-01-01T01:00:00+00:00",  # codespell:ignore ende
            "dauer_s": 1,
        }
        for n in range(1000)
    )
    before = coordinator.data.heat_total_kwh

    added = coordinator.async_import_entries([_v1("Bad", "2026-12-01T08:00:00+01:00", "2026-12-01T08:09:00+01:00")])

    assert added == 0
    assert coordinator.data.heat_total_kwh == before


async def test_csv_times_are_local_without_fractions_and_jsonl_keeps_them(hass: HomeAssistant) -> None:
    """A stored UTC time with microseconds becomes local wall-clock time in the CSV; JSONL writes it as stored."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = _v1("Bad", "2026-12-13T12:45:45.123456+00:00", "2026-12-13T12:54:45.987654+00:00")

    row = flatten(entry)

    assert row["start"] == "2026-12-13 13:45:45"
    assert row["ende"] == "2026-12-13 13:54:45"  # codespell:ignore ende
    assert json.loads(to_jsonl([entry]))["start"] == "2026-12-13T12:45:45.123456+00:00"


def test_an_unreadable_time_stays_as_it_is_in_the_csv() -> None:
    """A start that is no time with a time zone is written unchanged instead of being dropped."""
    assert flatten({"start": "gestern"})["start"] == "gestern"


def test_text_that_looks_like_a_formula_is_defused_in_the_csv() -> None:
    """A person or room name starting with = would run as a formula in a spreadsheet."""
    row = flatten({"person": "=1+1", "raum": "Bad", "werte_start": {"t": -1.5}})
    assert row["person"] == "'=1+1"
    assert row["werte_start_t"] == "-1,5"
