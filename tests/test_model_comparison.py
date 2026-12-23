"""The stand-alone script that compares air exchange models on a protocol export (specification 17.5)."""

import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType

import pytest

SCRIPT_DIR = Path(__file__).parent.parent / "script" / "auswertung"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


compare = _load("modelle_vergleichen")
generator = _load("testdaten_erzeugen")
SAMPLE = SCRIPT_DIR / "beispieldaten.jsonl"


def _results() -> dict[str, object]:
    rooms = compare.group_by_room(compare.read_entries(SAMPLE.read_text(encoding="utf-8").splitlines()))
    return {result.room: result for result in compare.evaluate(rooms)}


def test_sample_file_matches_generator() -> None:
    """The committed sample is what the generator writes, so nobody edits it by hand."""
    assert SAMPLE.read_text(encoding="utf-8") == generator.to_jsonl(generator.generate())


@pytest.mark.parametrize(
    ("room", "selected"),
    [("Schlafzimmer", "A"), ("Bad", "B"), ("Wohnzimmer", "C"), ("Gästezimmer", "A")],
)
def test_each_room_selects_the_model_behind_its_data(room: str, selected: str) -> None:
    """Every sample room has a known cause, so the model that models it wins; too little data falls back to A."""
    assert _results()[room].selected == selected  # type: ignore[attr-defined]


def test_winning_model_beats_a_clearly() -> None:
    """The error of B in the bathroom is a fraction of A's on the same runs."""
    scores = {score.model: score for score in _results()["Bad"].scores}  # type: ignore[attr-defined]
    assert scores["B"].gain is not None
    assert scores["B"].gain > 0.5
    assert scores["B"].count > 8


def test_candidates_without_enough_data_do_not_predict() -> None:
    """Four runs are too few for B and C; A predicts from the second run on."""
    scores = {score.model: score for score in _results()["Gästezimmer"].scores}  # type: ignore[attr-defined]
    assert scores["A"].count == 3
    assert scores["B"].count == 0
    assert scores["B"].gain is None
    assert scores["C"].count == 0


def test_invalid_entries_are_skipped() -> None:
    """Only runs that may teach the air exchange count (10.1)."""
    good = generator.generate()[0]
    cases = [
        {**good, "fortgesetzt": True},
        {**good, "grund": None},
        {**good, "ergebnis": {"luftwechsel_pro_h": 0.1}},
        {**good, "ergebnis": {"luftwechsel_pro_h": 90}},
        {**good, "umgebung": {**good["umgebung"], "t_aussen": 20.5}},
        {**good, "umgebung": {}},
        {**good, "start": "nie"},
    ]
    assert compare.to_sample(good) is not None
    assert [compare.to_sample(case) for case in cases] == [None] * len(cases)


def test_wind_unit_conversion_and_missing_wind() -> None:
    """Wind is converted to m/s; an unknown unit or a missing value leaves it out, with direction taken as zero."""
    good = generator.generate()[0]
    kmh = compare.to_sample({**good, "umgebung": {**good["umgebung"], "wind": 36, "wind_einheit": "km/h"}})
    unknown = compare.to_sample({**good, "umgebung": {**good["umgebung"], "wind_einheit": "Bft"}})
    no_direction = compare.to_sample({**good, "umgebung": {**good["umgebung"], "windrichtung": None}})
    assert kmh.wind == pytest.approx(10.0)
    assert unknown.wind is None
    assert (no_direction.wind_north, no_direction.wind_east) == (0.0, 0.0)


def test_helper_runs_count_half() -> None:
    """A run with a helper's closing time weighs half, like in the room's learning (10.1)."""
    good = generator.generate()[0]
    assert compare.to_sample({**good, "modus": "helfer"}).weight == 0.5
    assert compare.to_sample({**good, "modus": "kontakt"}).weight == 1.0


def test_read_entries_skips_header_lines() -> None:
    """Lines the file integration writes as headers, and lines without an object, are skipped (9.2)."""
    lines = ['"time";"entry"', "", "[1, 2]", json.dumps({"raum": "Bad"})]
    assert compare.read_entries(lines) == [{"raum": "Bad"}]


def test_solve() -> None:
    """The linear solver finds a solution and reports a singular system."""
    assert compare.solve([[2.0, 0.0], [0.0, 4.0]], [2.0, 8.0]) == [1.0, 2.0]
    assert compare.solve([[1.0, 1.0], [1.0, 1.0]], [1.0, 2.0]) is None


def test_model_b_without_wind_variation_behaves_like_a() -> None:
    """With no wind in the history, B can only explain the rate by the temperature difference."""
    entries = [
        {
            **entry,
            "umgebung": {**entry["umgebung"], "wind": 0.0},
            "ergebnis": {"luftwechsel_pro_h": round(2.8 * (21 - entry["umgebung"]["t_aussen"] - 0.5) ** 0.5, 2)},
        }
        for entry in generator.generate()
        if entry["raum"] == "Bad"
    ]
    scores = {score.model: score for score in compare.evaluate(compare.group_by_room(entries))[0].scores}
    assert scores["B"].mae is not None
    assert scores["B"].mae < 0.1
    assert compare.select_model(compare.walk_forward(compare.group_by_room(entries)["Bad"])) == "A"


def test_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    """The table names every room and its choice; --json is parseable; --room narrows it."""
    assert compare.main([str(SAMPLE)]) == 0
    table = capsys.readouterr().out
    assert "Wohnzimmer: 80 gültige Vorgänge, Auswahl: Modell C" in table  # codespell:ignore modell

    assert compare.main([str(SAMPLE), "--json", "--room", "Bad"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [room["raum"] for room in data] == ["Bad"]
    assert data[0]["auswahl"] == "B"
    assert data[0]["modelle"]["A"]["verbesserung"] is None or data[0]["modelle"]["A"]["verbesserung"] == 0


def test_command_line_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A missing file and an export without usable runs end with an error message and exit code 1."""
    assert compare.main([str(tmp_path / "fehlt.jsonl")]) == 1
    assert "nicht lesbar" in capsys.readouterr().err
    empty = tmp_path / "leer.jsonl"
    empty.write_text('"time";"entry"\n', encoding="utf-8")
    assert compare.main([str(empty)]) == 1
    assert "Keine gültigen" in capsys.readouterr().err


def test_generator_writes_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The generator writes its output to the given path."""
    target = tmp_path / "x.jsonl"
    assert generator.main([str(target)]) == 0
    assert target.read_text(encoding="utf-8") == generator.to_jsonl(generator.generate())
    assert "174 Einträge" in capsys.readouterr().out
