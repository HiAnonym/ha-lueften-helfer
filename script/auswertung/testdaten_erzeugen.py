#!/usr/bin/env python3
"""
Generate the sample export for modelle_vergleichen.py (specification chapter 17).

Five invented rooms with a known cause behind their air exchange, so each candidate model has a room it should win:
the bedroom follows n = k * sqrt(dT), the bathroom adds wind, the living room adds wind direction and open windows,
the guest room has too few runs for anything but the simple model, and in the office the air changes grow slower than
linearly with the duration (N = c * sqrt(dT) * t^0.7).

Usage:
    python3 script/auswertung/testdaten_erzeugen.py [OUTPUT.jsonl]
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
import json
import math
from pathlib import Path
import random
import sys
from typing import Any

SEED = 17
ROOM_TEMPERATURE = 21.0
FIRST_START = datetime(2026, 1, 3, 7, 30, tzinfo=UTC)
DEFAULT_OUTPUT = Path(__file__).with_name("beispieldaten.jsonl")

type Cause = Callable[[float, float, float, int, float], float]


def _bedroom(delta_t: float, wind: float, direction: float, others: int, duration_h: float) -> float:
    return 2.8 * math.sqrt(delta_t)


def _bathroom(delta_t: float, wind: float, direction: float, others: int, duration_h: float) -> float:
    return math.sqrt(6.0 * delta_t + 5.0 * wind**2)


def _living_room(delta_t: float, wind: float, direction: float, others: int, duration_h: float) -> float:
    return 2.0 * math.sqrt(delta_t) + 0.8 * wind + 1.2 * wind * math.cos(math.radians(direction - 225)) + 1.5 * others


def _office(delta_t: float, wind: float, direction: float, others: int, duration_h: float) -> float:
    return 3.2 * math.sqrt(delta_t) * duration_h**-0.3


ROOMS: tuple[tuple[str, str, int, Cause], ...] = (
    ("Schlafzimmer", "raum-schlafzimmer", 40, _bedroom),
    ("Bad", "raum-bad", 50, _bathroom),
    ("Wohnzimmer", "raum-wohnzimmer", 80, _living_room),
    ("Gästezimmer", "raum-gaestezimmer", 4, _bedroom),
    ("Arbeitszimmer", "raum-arbeitszimmer", 40, _office),
)


def _entry(rng: random.Random, room: str, room_id: str, index: int, cause: Cause) -> dict[str, Any]:
    start = FIRST_START + timedelta(hours=31 * index + rng.randint(0, 6))
    outdoor = round(rng.uniform(-4.0, 14.0), 1)
    delta_t = ROOM_TEMPERATURE - outdoor - 0.5
    wind_ms = rng.uniform(0.0, 9.0)
    direction = rng.randrange(0, 360, 15)
    others = rng.randint(0, 2)
    noise = rng.gauss(1.0, 0.05)
    duration = rng.randint(300, 900)
    rate = max(cause(delta_t, wind_ms, direction, others, duration / 3600) * noise, 0.6)
    return {
        "version": 2,
        "raum": room,
        "raum_id": room_id,
        "quelle": "integration",
        "modus": "kontakt" if rng.random() > 0.15 else "helfer",
        "fortgesetzt": False,
        "start": start.isoformat(),
        "ende": (start + timedelta(seconds=duration)).isoformat(),  # codespell:ignore ende
        "dauer_s": duration,
        "grund": "done",
        "unterbrochen": False,
        "nachbeobachtung_s": 1800,
        "werte_start": {"t": ROOM_TEMPERATURE, "rh": 75.0},
        "werte_ende": {"t": ROOM_TEMPERATURE - 1.0, "rh": 60.0},
        "umgebung": {
            "t_aussen": outdoor,
            "wind": round(wind_ms * 3.6, 1),
            "windrichtung": direction,
            "wind_einheit": "km/h",
            "andere_fenster_offen": others,
        },
        "ergebnis": {"luftwechsel_pro_h": round(rate, 2)},
    }


def generate() -> list[dict[str, Any]]:
    """Return the entries of all sample rooms, in the order of their start."""
    rng = random.Random(SEED)
    entries = [
        _entry(rng, room, room_id, index, cause) for room, room_id, count, cause in ROOMS for index in range(count)
    ]
    return sorted(entries, key=lambda entry: entry["start"])


def to_jsonl(entries: list[dict[str, Any]]) -> str:
    """Return the entries as JSONL text, preceded by a header line like the one the file integration writes."""
    header = '"time";"entry"'
    return "\n".join([header, *(json.dumps(entry, ensure_ascii=False) for entry in entries)]) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Write the sample export."""
    args = sys.argv[1:] if argv is None else argv
    output = Path(args[0]) if args else DEFAULT_OUTPUT
    entries = generate()
    output.write_text(to_jsonl(entries), encoding="utf-8")
    print(f"{output}: {len(entries)} Einträge")
    return 0


if __name__ == "__main__":
    sys.exit(main())
