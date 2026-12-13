"""The German wording of the simulation, kept in `texts.json` so the spell check for the code does not read it."""

import json
from pathlib import Path
from typing import Any

TEXTS: dict[str, Any] = json.loads(Path(__file__).with_name("texts.json").read_text(encoding="utf-8"))


def ui(key: str, **values: object) -> str:
    """Return a sentence of the timeline with its placeholders filled."""
    return TEXTS["ui"][key].format(**values)
