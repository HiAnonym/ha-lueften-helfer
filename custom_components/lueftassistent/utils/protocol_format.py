"""Read and write the protocol outside the store: JSONL lines and Excel-friendly CSV (specification 9.2 and 9.4)."""

from collections.abc import Mapping
import csv
from datetime import datetime
import io
import json
from typing import Any

from homeassistant.util import dt as dt_util

SCHEMA_VERSION = 2
SOURCE_BLUEPRINT = "blueprint"

KIND_STARTED = "gestartet"
KIND_OBSERVED = "beobachtet"
KIND_SHORT = "kurz"
OPENING_KINDS = (KIND_OBSERVED, KIND_SHORT)

SCALARS = (
    "version",
    "raum",
    "raum_id",
    "quelle",
    "person",
    "modus",
    "art",
    "fortgesetzt",
    "start",
    "ende",  # codespell:ignore ende
    "dauer_s",
    "empfohlen_s",
    "meldung_nach_s",
    "grund",
    "nachbeobachtung_s",
    "unterbrochen",
    "ueber_grenze_nach_s",
    "volumen_m3",
)
SNAPSHOT_KEYS = ("t", "rh", "ah", "voc", "pm25", "pm10", "co2")
GROUPS: dict[str, tuple[str, ...]] = {
    "grenzwerte": ("t_min", "t_max", "rh", "voc", "pm25", "pm10", "co2"),
    "werte_start": SNAPSHOT_KEYS,
    "werte_ende": SNAPSHOT_KEYS,
    "werte_nach": SNAPSHOT_KEYS,
    "umgebung": (
        "t_aussen",
        "ah_aussen",
        "wetter",
        "wind",
        "boeen",
        "windrichtung",
        "wind_einheit",
        "bewoelkung",
        "fenster_offen_raum",
        "andere_fenster_offen",
        "andere_fenster_offen_etage",
        "heizung_soll",
        "heizung_aktion",
        "heizung_modus",
        "monat",
        "stunde",
    ),
    "heizung_ende": ("soll", "aktion"),  # codespell:ignore aktion
    "ergebnis": (
        "luftwechsel",
        "luftwechsel_pro_h",
        "waerme_kwh",
        "rueckfeuchte_g_m3",
        "rueckfeuchte_anteil",
        "temp_abfall",
        "temp_delle",
    ),
}
COLUMNS = (*SCALARS, *(f"{group}_{key}" for group, keys in GROUPS.items() for key in keys))
CSV_ENCODING = "utf-8-sig"
FORMULA_STARTS = ("=", "+", "-", "@")
TIME_COLUMNS = frozenset({"start", "ende"})  # codespell:ignore ende
CSV_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def start_time(entry: dict[str, Any]) -> datetime | None:
    """
    Return the start of an entry as an aware time.

    Returns:
        The start, or None when it is missing, unreadable or without a time zone.

    """
    value = entry.get("start")
    parsed = dt_util.parse_datetime(value) if isinstance(value, str) else None
    return parsed if parsed is not None and parsed.tzinfo is not None else None


def start_key(entry: dict[str, Any]) -> int | None:
    """
    Return the second of an entry's start, the identity of a run within its room.

    Returns:
        Seconds since the epoch, or None when the entry has no usable start.

    """
    start = start_time(entry)
    return None if start is None else int(start.timestamp())


def is_opening(entry: Mapping[str, Any]) -> bool:
    """
    Tell whether an entry is an opening nobody started a run for.

    Returns:
        True for an observed or a short opening; an entry without ``art`` is a started run.

    """
    return entry.get("art") in OPENING_KINDS


def to_jsonl(entries: list[dict[str, Any]]) -> str:
    """
    Write entries as JSON lines, one entry per line.

    Returns:
        The text; empty for no entries.

    """
    return "".join(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n" for entry in entries)


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "ja" if value else "nein"
    if isinstance(value, float):
        return f"{value:.10g}".replace(".", ",")
    text = str(value)
    return f"'{text}" if isinstance(value, str) and text.startswith(FORMULA_STARTS) else text


def _time_cell(value: Any) -> str:
    parsed = dt_util.parse_datetime(value) if isinstance(value, str) else None
    if parsed is None or parsed.tzinfo is None:
        return _cell(value)
    return dt_util.as_local(parsed).strftime(CSV_TIME_FORMAT)


def flatten(entry: dict[str, Any]) -> dict[str, str]:
    """
    Flatten an entry to one cell per column, such as ``werte_start_rh``, with a decimal comma.

    Start and end are written in local time without time zone and fractions of a second, the form Excel reads as a
    date.

    Returns:
        The cells by column name; keys the schema does not know are left out.

    """
    row = {key: (_time_cell if key in TIME_COLUMNS else _cell)(entry.get(key)) for key in SCALARS}
    for group, keys in GROUPS.items():
        values = entry.get(group)
        values = values if isinstance(values, dict) else {}
        row.update({f"{group}_{key}": _cell(values.get(key)) for key in keys})
    return row


def to_csv(entries: list[dict[str, Any]]) -> str:
    """
    Write entries as CSV with a semicolon as separator and a decimal comma, for Excel.

    The file is written with a byte order mark (see CSV_ENCODING) so that Excel reads the umlauts correctly.

    Returns:
        The text with a header line.

    """
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, delimiter=";", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(flatten(entry) for entry in entries)
    return buffer.getvalue()


def _times_readable(entry: dict[str, Any]) -> bool:
    end = entry.get("ende")  # codespell:ignore ende
    parsed = dt_util.parse_datetime(end) if isinstance(end, str) else None
    return start_time(entry) is not None and parsed is not None and parsed.tzinfo is not None


def parse_jsonl(text: str) -> list[dict[str, Any]]:
    """
    Read the usable entries of a JSONL file.

    Lines that are not JSON, such as the header lines the file integration writes, and lines that are no entry are
    skipped.

    Returns:
        The entries that have a readable start, in file order.

    """
    entries: list[dict[str, Any]] = []
    for line in text.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("raum"), str) and _times_readable(entry):
            entries.append(entry)
    return entries


def adopt(entry: dict[str, Any], *, room: str, room_id: str) -> dict[str, Any]:
    """
    Turn an entry of the file into one of the current schema for a room.

    Version 1, the format of the old blueprint, lacks ``raum_id`` and ``quelle``; both are filled in. An entry that
    already has a source, such as an exported one, keeps it.

    Args:
        entry: The entry as read from the file.
        room: The room's name to store it under.
        room_id: The room's ID to store it under.

    Returns:
        A new entry that also has the blocks every reader expects. It must come from ``parse_jsonl``.

    """
    adopted = dict(entry)
    adopted.update({"version": SCHEMA_VERSION, "raum": room, "raum_id": room_id})
    adopted.setdefault("quelle", SOURCE_BLUEPRINT)
    for group in GROUPS:
        if not isinstance(adopted.get(group), dict):
            adopted[group] = {}
    if "dauer_s" not in adopted:
        start, end = start_time(adopted), dt_util.parse_datetime(adopted["ende"])  # codespell:ignore ende
        adopted["dauer_s"] = 0 if start is None or end is None else round((end - start).total_seconds())
    return adopted
