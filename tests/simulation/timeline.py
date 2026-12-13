"""German layout of the simulation timeline."""

from dataclasses import dataclass, field

from .texts import TEXTS, ui

STATUS_TEXT: dict[str, str] = TEXTS["status"]
HINT_TEXT: dict[str, str] = TEXTS["hint"]


@dataclass(slots=True)
class Row:
    """One line of the timeline."""

    second: int
    status: str
    remaining: str
    temperature: float
    humidity: float
    text: str


@dataclass(slots=True)
class Timeline:
    """The rows of one run plus the facts the summary needs."""

    rows: list[Row] = field(default_factory=list)
    end_reason: str | None = None
    end_second: int | None = None
    end_humidity: float | None = None
    end_hints: tuple[str, ...] = ()
    end_open_values: tuple[str, ...] = ()
    fresh_air: bool = False
    protocol: list[dict] = field(default_factory=list)


def number(value: float, digits: int = 1) -> str:
    """Return a number in German format, without trailing zero decimals."""
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


def clock(second: int) -> str:
    """Return a run time as mm:ss."""
    return f"{second // 60:02d}:{second % 60:02d}"


def remaining_text(state: str, status: str) -> str:
    """Return the remaining time cell: minutes, "unknown" or a dash outside a run."""
    if status != "airing":
        return "–"
    if state in ("unknown", "unavailable"):
        return ui("unknown")
    return ui("minutes", value=number(float(state)))


def end_reason_text(reason: str | None, hints: tuple[str, ...]) -> str:
    """Return why the airing ended; a hint means the values are not good, only airing no longer helps."""
    if reason == "done" and hints:
        return TEXTS["reason"]["nothing_to_gain"]
    return TEXTS["reason"].get(reason or "", reason or "")


def describe_values(names: tuple[str, ...]) -> str:
    """Return the names of values as a comma separated German list."""
    return ", ".join(TEXTS["value"].get(name, name) for name in names)


def render(title: str, story: str, setting: str, timeline: Timeline) -> str:
    """
    Return the printable timeline of one scenario.

    Args:
        title: The scenario title.
        story: A plain description of what happens.
        setting: One line about the room and the outdoor air.
        timeline: The recorded run.

    Returns:
        The text with header, table and summary.

    """
    time, status, remaining, temperature, humidity, what = TEXTS["ui"]["header"]
    lines = [ui("scenario", title=title), story, setting, ""]
    lines.append(f"{time:<6} {status:<22} {remaining:<10} {temperature:>7} {humidity:>8}  {what}")
    lines.extend(
        f"{clock(row.second):<6} {STATUS_TEXT.get(row.status, row.status):<22} {row.remaining:<10} "
        f"{number(row.temperature) + ' °C':>7} {number(row.humidity, 0) + ' %':>8}  {row.text}".rstrip()
        for row in timeline.rows
    )
    lines.append("")
    lines.append(summary(timeline))
    return "\n".join(lines)


def summary(timeline: Timeline) -> str:
    """Return the closing paragraph: why the airing ended, after how long and what was logged."""
    if timeline.end_reason is None:
        return ui("no_end")
    parts = [
        ui(
            "result",
            time=clock(timeline.end_second or 0),
            reason=end_reason_text(timeline.end_reason, timeline.end_hints),
        )
    ]
    if timeline.end_humidity is not None:
        parts.append(ui("end_humidity", value=number(timeline.end_humidity, 0)))
    if timeline.fresh_air:
        parts.append(ui("fresh_air"))
    parts.extend(HINT_TEXT.get(hint, hint) for hint in timeline.end_hints)
    if timeline.end_open_values:
        parts.append(ui("still_open", values=describe_values(timeline.end_open_values)))
    text = ", ".join(parts) + "."
    if not timeline.protocol:
        return text + ui("no_protocol")
    entry = timeline.protocol[-1]
    result = entry.get("ergebnis", {})
    text += ui("protocol", duration=clock(entry["dauer_s"]), reason=entry["grund"])
    if (changes := result.get("luftwechsel")) is not None:
        text += ui("air_changes", value=number(changes, 2))
    if (heat := result.get("waerme_kwh")) is not None:
        text += ui("heat_loss", value=number(heat, 2))
    return text + "."
