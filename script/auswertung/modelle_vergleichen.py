#!/usr/bin/env python3
"""
Compare air exchange models on a protocol export (specification chapter 17).

Reads a JSONL export of the Lüftassistent protocol and predicts the air exchange rate of every ventilation run
from the runs before it, once per candidate model and room. Nothing here imports the integration, so the script
runs on a plain Python installation.

Usage:
    python3 script/auswertung/modelle_vergleichen.py EXPORT.jsonl [--room NAME] [--window 20] [--json]

Candidates:
    A  two values: n = k * sqrt(dT), as the room learns it today (10.2)
    B  physical: n = sqrt(a * dT + b * v^2) with dT the temperature difference and v the wind speed
    C  regression: ridge regression over sqrt(dT), wind, wind direction and the other open windows
"""

import argparse
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
import json
import math
from pathlib import Path
import statistics
import sys
from typing import Any

MIN_RATE_PER_H = 0.5
MAX_RATE_PER_H = 60.0
MIN_DELTA_T = 2.0
HELPER_WEIGHT = 0.5
MIN_WEIGHT_SHARE = 0.2
MIN_SAMPLES_B = 8
MIN_SAMPLES_C = 30
RIDGE = 1.0
SELECTION_WINDOW = 20
MIN_COMPARISONS = 8
MIN_GAIN = 0.15
WIND_TO_MS = {"m/s": 1.0, "km/h": 1 / 3.6, "mph": 0.44704, "kn": 0.514444, "kt": 0.514444}
FALLBACK = "A"
MODEL = "Modell"  # codespell:ignore modell


@dataclass(frozen=True, slots=True)
class Sample:
    """One valid ventilation run: what was measured and the conditions it happened under."""

    start: datetime
    rate: float
    delta_t: float
    wind: float | None
    wind_north: float
    wind_east: float
    others: float
    weight: float


@dataclass(frozen=True, slots=True)
class Prediction:
    """One prediction of one run by every candidate; a candidate without enough data has None."""

    truth: float
    values: Mapping[str, float | None]


@dataclass(frozen=True, slots=True)
class ModelScore:
    """How a candidate did against model A on the runs it predicted by itself."""

    model: str
    count: int
    mae: float | None
    mae_a: float | None
    median_error_pct: float | None

    @property
    def gain(self) -> float | None:
        """Return how much smaller the error is than A's on the same runs, as a share, or None."""
        if self.mae is None or not self.mae_a:
            return None
        return 1 - self.mae / self.mae_a


@dataclass(frozen=True, slots=True)
class RoomResult:
    """The comparison for one room."""

    room: str
    samples: int
    scores: Sequence[ModelScore]
    selected: str


def _number(source: Any, *path: str) -> float | None:
    for key in path:
        if not isinstance(source, Mapping):
            return None
        source = source.get(key)
    if isinstance(source, bool) or not isinstance(source, int | float) or not math.isfinite(source):
        return None
    return float(source)


def _started(entry: Mapping[str, Any]) -> datetime | None:
    try:
        started = datetime.fromisoformat(str(entry.get("start")))
    except ValueError:
        return None
    return started if started.tzinfo else started.replace(tzinfo=UTC)


def read_entries(lines: Iterable[str]) -> list[dict[str, Any]]:
    """Return the protocol entries of a JSONL export; lines that are no JSON object are skipped (9.2)."""
    entries: list[dict[str, Any]] = []
    for line in lines:
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            entries.append(data)
    return entries


def to_sample(entry: Mapping[str, Any]) -> Sample | None:
    """Return the entry as a sample, or None when it may not teach the air exchange (10.1)."""
    started = _started(entry)
    rate = _number(entry, "ergebnis", "luftwechsel_pro_h")
    start_t = _number(entry, "werte_start", "t")
    closed_t = _number(entry, "werte_ende", "t")
    outdoor = _number(entry, "umgebung", "t_aussen")
    if (
        started is None
        or not entry.get("grund")
        or entry.get("fortgesetzt")
        or rate is None
        or not MIN_RATE_PER_H <= rate <= MAX_RATE_PER_H
        or start_t is None
        or closed_t is None
        or outdoor is None
    ):
        return None
    delta_t = (start_t + closed_t) / 2 - outdoor
    if delta_t < MIN_DELTA_T:
        return None

    environment = entry.get("umgebung")
    wind = _number(environment, "wind")
    factor = WIND_TO_MS.get(str(_environment_value(environment, "wind_einheit")).lower())
    wind_ms = wind * factor if wind is not None and factor is not None else None
    direction = _number(environment, "windrichtung")
    radians = math.radians(direction) if direction is not None else None
    return Sample(
        start=started,
        rate=rate,
        delta_t=delta_t,
        wind=wind_ms,
        wind_north=wind_ms * math.cos(radians) if wind_ms is not None and radians is not None else 0.0,
        wind_east=wind_ms * math.sin(radians) if wind_ms is not None and radians is not None else 0.0,
        others=_number(environment, "andere_fenster_offen") or 0.0,
        weight=HELPER_WEIGHT if entry.get("modus") == "helfer" else 1.0,
    )


def _environment_value(environment: Any, key: str) -> Any:
    return environment.get(key) if isinstance(environment, Mapping) else None


def group_by_room(entries: Iterable[Mapping[str, Any]]) -> dict[str, list[Sample]]:
    """Return the valid samples per room, oldest first. The room ID names a room, else its name."""
    rooms: dict[str, list[Sample]] = defaultdict(list)
    for entry in entries:
        key = entry.get("raum_id") or entry.get("raum")
        sample = to_sample(entry)
        if key and sample:
            rooms[str(entry.get("raum") or key)].append(sample)
    return {room: sorted(samples, key=lambda sample: sample.start) for room, samples in rooms.items()}


def predict_a(history: Sequence[Sample], now: Sample) -> float | None:
    """Model A: k is a moving average of n / sqrt(dT), exactly as the room learns it (10.2)."""
    k: float | None = None
    for count, sample in enumerate(history, start=1):
        measured = sample.rate / math.sqrt(sample.delta_t)
        if k is None:
            k = measured
        else:
            k += sample.weight * max(1 / count, MIN_WEIGHT_SHARE) * (measured - k)
    return None if k is None else k * math.sqrt(now.delta_t)


def predict_b(history: Sequence[Sample], now: Sample) -> float | None:
    """Model B: n^2 = a * dT + b * v^2 with a and b not negative, fitted by weighted least squares."""
    usable = [sample for sample in history if sample.wind is not None]
    if len(usable) < MIN_SAMPLES_B or now.wind is None:
        return None
    s11 = s12 = s22 = t1 = t2 = 0.0
    for sample in usable:
        wind = sample.wind or 0.0
        target = sample.rate**2
        s11 += sample.weight * sample.delta_t**2
        s12 += sample.weight * sample.delta_t * wind**2
        s22 += sample.weight * wind**4
        t1 += sample.weight * sample.delta_t * target
        t2 += sample.weight * wind**2 * target
    determinant = s11 * s22 - s12**2
    if determinant > 1e-9 * max(s11 * s22, 1.0):
        a = (t1 * s22 - t2 * s12) / determinant
        b = (s11 * t2 - s12 * t1) / determinant
    else:
        a = b = -1.0
    if a < 0 or b < 0:
        only_a = (max(t1 / s11, 0.0) if s11 > 0 else 0.0, 0.0)
        only_b = (0.0, max(t2 / s22, 0.0) if s22 > 0 else 0.0)

        def squared_error(pair: tuple[float, float]) -> float:
            return sum(
                sample.weight * (sample.rate**2 - pair[0] * sample.delta_t - pair[1] * (sample.wind or 0.0) ** 2) ** 2
                for sample in usable
            )

        a, b = min(only_a, only_b, key=squared_error)
    value = a * now.delta_t + b * now.wind**2
    return math.sqrt(value) if value > 0 else None


def _features(sample: Sample) -> list[float]:
    return [math.sqrt(sample.delta_t), sample.wind or 0.0, sample.wind_north, sample.wind_east, sample.others]


def solve(matrix: list[list[float]], vector: list[float]) -> list[float] | None:
    """Solve a linear system by Gauss elimination with partial pivoting; None when it is singular."""
    size = len(vector)
    rows = [[*matrix[i], vector[i]] for i in range(size)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(rows[row][column]))
        if abs(rows[pivot][column]) < 1e-12:
            return None
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for row in range(column + 1, size):
            factor = rows[row][column] / rows[column][column]
            for k in range(column, size + 1):
                rows[row][k] -= factor * rows[column][k]
    result = [0.0] * size
    for row in range(size - 1, -1, -1):
        total = sum(rows[row][k] * result[k] for k in range(row + 1, size))
        result[row] = (rows[row][size] - total) / rows[row][row]
    return result


def predict_c(history: Sequence[Sample], now: Sample) -> float | None:
    """Model C: ridge regression of n over sqrt(dT), wind, wind north, wind east and the other open windows."""
    usable = [sample for sample in history if sample.wind is not None]
    if len(usable) < MIN_SAMPLES_C or now.wind is None:
        return None
    rows = [_features(sample) for sample in usable]
    width = len(rows[0])
    means = [statistics.fmean(row[i] for row in rows) for i in range(width)]
    spreads = [statistics.pstdev(row[i] for row in rows) or 1.0 for i in range(width)]
    design = [[1.0, *((row[i] - means[i]) / spreads[i] for i in range(width))] for row in rows]
    size = width + 1
    gram = [[0.0] * size for _ in range(size)]
    moment = [0.0] * size
    for row, sample in zip(design, usable, strict=True):
        for i in range(size):
            moment[i] += sample.weight * row[i] * sample.rate
            for j in range(size):
                gram[i][j] += sample.weight * row[i] * row[j]
    for i in range(1, size):
        gram[i][i] += RIDGE
    beta = solve(gram, moment)
    if beta is None:
        return None
    now_row = _features(now)
    value = beta[0] + sum(beta[i + 1] * (now_row[i] - means[i]) / spreads[i] for i in range(width))
    return max(value, 0.0)


MODELS: dict[str, Callable[[Sequence[Sample], Sample], float | None]] = {
    "A": predict_a,
    "B": predict_b,
    "C": predict_c,
}


def walk_forward(samples: Sequence[Sample]) -> list[Prediction]:
    """Predict every run from the runs before it, the way the integration would have, once per candidate."""
    predictions: list[Prediction] = []
    for index in range(1, len(samples)):
        history, now = samples[:index], samples[index]
        predictions.append(Prediction(now.rate, {name: model(history, now) for name, model in MODELS.items()}))
    return predictions


def _score(model: str, predictions: Sequence[Prediction]) -> ModelScore:
    own = [p for p in predictions if p.values.get(model) is not None and p.values.get(FALLBACK) is not None]
    if not own:
        return ModelScore(model, 0, None, None, None)
    errors = [abs((p.values[model] or 0.0) - p.truth) for p in own]
    errors_a = [abs((p.values[FALLBACK] or 0.0) - p.truth) for p in own]
    relative = [100 * error / p.truth for error, p in zip(errors, own, strict=True)]
    return ModelScore(
        model, len(own), statistics.fmean(errors), statistics.fmean(errors_a), statistics.median(relative)
    )


def select_model(predictions: Sequence[Prediction], *, window: int = SELECTION_WINDOW) -> str:
    """
    Return the candidate a room should use (17.4): the best one over the last runs, else A.

    A candidate needs MIN_COMPARISONS runs it predicted by itself within the window and an error at least
    MIN_GAIN smaller than A's on those runs.
    """
    best, best_gain = FALLBACK, MIN_GAIN
    for model in MODELS:
        if model == FALLBACK:
            continue
        recent = [p for p in predictions if p.values.get(model) is not None][-window:]
        if len(recent) < MIN_COMPARISONS:
            continue
        gain = _score(model, recent).gain
        if gain is not None and gain >= best_gain:
            best, best_gain = model, gain
    return best


def evaluate(samples_by_room: Mapping[str, Sequence[Sample]], *, window: int = SELECTION_WINDOW) -> list[RoomResult]:
    """Compare the candidates in every room."""
    results: list[RoomResult] = []
    for room in sorted(samples_by_room):
        samples = samples_by_room[room]
        predictions = walk_forward(samples)
        scores = [_score(model, predictions) for model in MODELS]
        results.append(RoomResult(room, len(samples), scores, select_model(predictions, window=window)))
    return results


def _format(value: float | None, pattern: str) -> str:
    return "–" if value is None else pattern.format(value)


def render(results: Sequence[RoomResult]) -> str:
    """Return the comparison as a table of text, one block per room."""
    lines: list[str] = []
    for result in results:
        lines.append(f"{result.room}: {result.samples} gültige Vorgänge, Auswahl: {MODEL} {result.selected}")
        lines.append(f"  {MODEL:<6}  Vorhersagen  Fehler (1/h)  Fehler von A  Verbesserung  Median-Fehler")
        for score in result.scores:
            gain = None if score.model == FALLBACK or score.gain is None else score.gain * 100
            lines.append(
                f"  {score.model:<6}  {score.count:>11}  {_format(score.mae, '{:.2f}'):>12}  "
                f"{_format(score.mae_a, '{:.2f}'):>12}  {_format(gain, '{:+.0f} %'):>12}  "
                f"{_format(score.median_error_pct, '{:.0f} %'):>13}"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def to_json(results: Sequence[RoomResult]) -> str:
    """Return the comparison as JSON."""
    return json.dumps(
        [
            {
                "raum": result.room,
                "vorgaenge": result.samples,
                "auswahl": result.selected,
                "modelle": {
                    score.model: {
                        "vorhersagen": score.count,
                        "fehler_mae": score.mae,
                        "fehler_mae_a": score.mae_a,
                        "verbesserung": score.gain,
                        "median_fehler_prozent": score.median_error_pct,
                    }
                    for score in result.scores
                },
            }
            for result in results
        ],
        ensure_ascii=False,
        indent=2,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the comparison for a JSONL export and print it."""
    parser = argparse.ArgumentParser(description="Vergleicht Luftwechsel-Modelle auf einem JSONL-Export.")
    parser.add_argument("export", type=Path, help="JSONL-Export des Protokolls")
    parser.add_argument("--room", help="nur diesen Raum (Name) auswerten")
    parser.add_argument("--window", type=int, default=SELECTION_WINDOW, help="Vorgänge für die Auswahl (Standard 20)")
    parser.add_argument("--json", action="store_true", help="Ausgabe im JSON-Format")
    args = parser.parse_args(argv)

    try:
        text = args.export.read_text(encoding="utf-8-sig")
    except OSError as error:
        print(f"Datei nicht lesbar: {error}", file=sys.stderr)
        return 1
    rooms = group_by_room(read_entries(text.splitlines()))
    if args.room:
        rooms = {room: samples for room, samples in rooms.items() if room == args.room}
    if not rooms:
        print("Keine gültigen Lüftvorgänge gefunden.", file=sys.stderr)
        return 1
    results = evaluate(rooms, window=args.window)
    print(to_json(results) if args.json else render(results), end="" if not args.json else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
