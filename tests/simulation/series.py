"""A series of ventilation runs in one room, to show how the learned values develop (`script/simulate bad5`)."""

from dataclasses import dataclass

from freezegun.api import FrozenDateTimeFactory

from homeassistant.core import HomeAssistant

from .runner import play_scenario, set_up_room, setting_line
from .scenarios import Action, Keyframe, Scenario
from .texts import TEXTS
from .timeline import number

ROOM_ID = "room_1"
BATHROOM = "bathroom"


@dataclass(frozen=True, slots=True)
class Series:
    """Several runs of one room one after the other; the room keeps what it learned in between."""

    key: str
    runs: tuple[Scenario, ...]

    @property
    def title(self) -> str:
        """The German title."""
        return TEXTS["series"][self.key]["title"]

    @property
    def story(self) -> str:
        """The German description of what happens."""
        return TEXTS["series"][self.key]["story"]


@dataclass(frozen=True, slots=True)
class LearnedRow:
    """What the room has learned after one run of a series."""

    number: int
    outdoor_temperature: float
    duration_s: int
    recommended_s: int
    rate_per_h: float | None
    exchange: float | None
    exchange_count: int
    return_moisture: float


def _run(index: int, outdoor_temperature: float, outdoor_humidity: float, humidity: tuple[int, int, int]) -> Scenario:
    start, closed, after = humidity
    return Scenario(
        key=f"bad5-{index}",
        room_type=BATHROOM,
        outdoor_temperature=outdoor_temperature,
        outdoor_absolute_humidity=outdoor_humidity,
        curve=(
            Keyframe(0, 22, start),
            Keyframe(8, 21.4, closed),
            Keyframe(9, 21.3, closed),
            Keyframe(38, 20.6, after),
        ),
        actions=(Action(0, "switch_on"), Action(9, "switch_off")),
        minutes=41,
        expected_reason="done",
    )


SERIES: tuple[Series, ...] = (
    Series(
        key="bad5",
        runs=(
            _run(1, 2, 4.6, (82, 60, 66)),
            _run(2, 5, 5.8, (80, 58, 63)),
            _run(3, 0, 3.8, (84, 60, 64)),
            _run(4, 8, 7.0, (78, 62, 66)),
            _run(5, 3, 5.0, (83, 58, 62)),
        ),
    ),
)


def series_by_key(key: str) -> Series:
    """
    Return the series with the given key.

    Raises:
        KeyError: When no series has this key.

    """
    for series in SERIES:
        if series.key == key.lower():
            return series
    raise KeyError(key)


async def run_series(hass: HomeAssistant, freezer: FrozenDateTimeFactory, series: Series) -> list[LearnedRow]:
    """
    Play the runs one after the other in one room and note what it has learned after each.

    Args:
        hass: The test Home Assistant instance.
        freezer: The frozen clock.
        series: What to play.

    Returns:
        One row per run.

    """
    entry = await set_up_room(hass, series.runs[0])
    coordinator = entry.runtime_data.rooms[ROOM_ID]
    rows: list[LearnedRow] = []
    for number_, scenario in enumerate(series.runs, start=1):
        timeline = await play_scenario(hass, freezer, scenario, entry)
        last = timeline.protocol[-1]
        learned = coordinator.learned
        data = coordinator.data
        rows.append(
            LearnedRow(
                number=number_,
                outdoor_temperature=scenario.outdoor_temperature,
                duration_s=last["dauer_s"],
                recommended_s=last["empfohlen_s"],
                rate_per_h=last["ergebnis"].get("luftwechsel_pro_h"),
                exchange=learned["exchange"],
                exchange_count=learned["exchange_count"],
                return_moisture=data.return_moisture,
            )
        )
    return rows


def render_series(series: Series, rows: list[LearnedRow]) -> str:
    """
    Return the printable table of a series.

    Returns:
        Header, a line about the room and one line per run.

    """
    texts = TEXTS["series_ui"]
    scenario = series.runs[0]
    setting = setting_line(scenario).split(" · ")[0]
    lines = [texts["title"].format(title=series.title), series.story, setting, ""]
    header = texts["header"]
    lines.append(
        f"{header[0]:<4} {header[1]:>7} {header[2]:>9} {header[3]:>10} {header[4]:>10} {header[5]:>7} {header[6]:>8}"
    )
    lines.extend(
        f"{row.number:<4} {number(row.outdoor_temperature) + ' °C':>7} "
        f"{number(row.duration_s / 60) + ' Min.':>9} {number(row.recommended_s / 60, 0) + ' Min.':>10} "
        f"{(number(row.rate_per_h) if row.rate_per_h is not None else '–'):>10} "
        f"{(f'{row.exchange:.2f}'.replace('.', ',') if row.exchange is not None else '–'):>7} "
        f"{number(row.return_moisture * 100, 0) + ' %':>8}"
        for row in rows
    )
    lines.append("")
    lines.append(texts["footer"].format(count=rows[-1].exchange_count))
    return "\n".join(lines)
