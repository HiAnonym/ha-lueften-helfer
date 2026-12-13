"""The fixed scenarios of `script/simulate`: sensor curves, operator actions and what a run is expected to do."""

from dataclasses import dataclass, field
from typing import Any, Literal

from custom_components.lueftassistent.const import CONF_HUMIDITY_MAX

from .texts import TEXTS

ActionKind = Literal["switch_on", "switch_off", "window_open", "window_close"]


@dataclass(frozen=True, slots=True)
class Keyframe:
    """The room values at one minute; the runner interpolates linearly between two keyframes."""

    minute: float
    temperature: float
    humidity: float
    voc: float | None = None


@dataclass(frozen=True, slots=True)
class Action:
    """Something the person does at a given minute."""

    minute: float
    kind: ActionKind


@dataclass(frozen=True, slots=True)
class Scenario:
    """One scripted run: the room, the outdoor air, the curves and what the run must end with."""

    key: str
    room_type: str
    outdoor_temperature: float
    outdoor_absolute_humidity: float
    curve: tuple[Keyframe, ...]
    actions: tuple[Action, ...]
    minutes: int
    expected_reason: str
    contact: bool = False
    room_settings: dict[str, Any] = field(default_factory=dict)
    expected_hints: tuple[str, ...] = ()
    expected_end_minutes: tuple[float, float] = (0, 0)
    max_end_humidity: float | None = None
    expected_fresh_air: bool = False

    @property
    def title(self) -> str:
        """The German title."""
        return TEXTS["scenarios"][self.key]["title"]

    @property
    def story(self) -> str:
        """The German description of what happens."""
        return TEXTS["scenarios"][self.key]["story"]


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        key="t1",
        room_type="other",
        room_settings={CONF_HUMIDITY_MAX: 65},
        outdoor_temperature=2,
        outdoor_absolute_humidity=4.6,
        curve=(Keyframe(0, 22, 82), Keyframe(7, 21.5, 64), Keyframe(9, 21.1, 64), Keyframe(30, 20.5, 68)),
        actions=(Action(0, "switch_on"), Action(9, "switch_off")),
        minutes=42,
        expected_reason="done",
        expected_end_minutes=(6.5, 8),
        max_end_humidity=65,
    ),
    Scenario(
        key="t14",
        room_type="other",
        outdoor_temperature=0,
        outdoor_absolute_humidity=3.5,
        curve=(Keyframe(0, 21, 40), Keyframe(10, 20.2, 40)),
        actions=(Action(0, "switch_on"), Action(6, "switch_off")),
        minutes=38,
        expected_reason="done",
        expected_end_minutes=(4.5, 5.5),
        expected_fresh_air=True,
    ),
    Scenario(
        key="frost",
        room_type="living_room",
        outdoor_temperature=-5,
        outdoor_absolute_humidity=2.4,
        curve=(Keyframe(0, 21, 62), Keyframe(2, 19.6, 60), Keyframe(4, 18.2, 58), Keyframe(10, 18, 58)),
        actions=(Action(0, "switch_on"), Action(5, "switch_off")),
        minutes=38,
        expected_reason="cold",
        expected_end_minutes=(2.5, 4.5),
    ),
    Scenario(
        key="t16",
        room_type="bathroom",
        outdoor_temperature=2,
        outdoor_absolute_humidity=4.6,
        curve=(Keyframe(0, 22, 82), Keyframe(7, 21.5, 64), Keyframe(14, 21, 44), Keyframe(30, 20.5, 50)),
        actions=(Action(0, "switch_on"), Action(12, "switch_off")),
        minutes=45,
        expected_reason="done",
        expected_end_minutes=(7.5, 12),
        max_end_humidity=63,
    ),
    Scenario(
        key="t3",
        room_type="other",
        outdoor_temperature=22,
        outdoor_absolute_humidity=18,
        curve=(Keyframe(0, 24, 75), Keyframe(10, 24, 75)),
        actions=(Action(0, "switch_on"), Action(5, "switch_off")),
        minutes=37,
        expected_reason="done",
        expected_hints=("humidity_outdoor",),
        expected_end_minutes=(1, 2),
    ),
)


def by_key(key: str) -> Scenario:
    """
    Return the scenario with the given key.

    Args:
        key: The scenario key, such as "t1".

    Returns:
        The scenario.

    Raises:
        KeyError: When no scenario has this key.

    """
    for scenario in SCENARIOS:
        if scenario.key == key.lower():
            return scenario
    raise KeyError(key)
