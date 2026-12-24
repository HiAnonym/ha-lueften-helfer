"""Build the protocol entry of a finished run (specification 9.1 and 9.3); the German keys are the stored format."""

from datetime import datetime
from typing import Any

from custom_components.lueftassistent.coordinator.run import Run, Snapshot
from custom_components.lueftassistent.utils.airing import Limits, Reading
from custom_components.lueftassistent.utils.physics import (
    air_change_rate,
    air_changes,
    heat_loss_kwh,
    return_moisture_share,
)
from custom_components.lueftassistent.utils.protocol_format import KIND_STARTED

SCHEMA_VERSION = 2
SOURCE = "integration"


def snapshot(reading: Reading) -> Snapshot:
    """
    Return the values of a reading under their protocol keys; missing values are left out.

    Returns:
        The snapshot with t, rh, ah, voc, pm25, pm10 and co2 where known.

    """
    values = {
        "t": reading.temperature,
        "rh": reading.humidity,
        "ah": reading.absolute_humidity,
        "voc": reading.voc,
        "pm25": reading.pm25,
        "pm10": reading.pm10,
        "co2": reading.co2,
    }
    return {key: round(value, 2) for key, value in values.items() if value is not None}


def _round(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(value, digits)


def _result(run: Run, volume: float, duration_s: float, values_after: Snapshot) -> dict[str, float | None]:
    start, end = run.values_start, run.values_end
    outdoor_ah = run.environment.get("ah_aussen")
    changes = None
    if outdoor_ah is not None and "ah" in start and "ah" in end:
        changes = air_changes(start["ah"], end["ah"], outdoor_ah)

    heat = None
    outdoor_t = run.environment.get("t_aussen")
    if changes is not None and volume > 0 and outdoor_t is not None and "t" in start and "t" in end:
        heat = heat_loss_kwh(volume, changes, (start["t"] + end["t"]) / 2, outdoor_t)

    share = None
    return_g = None
    if "ah" in start and "ah" in end and "ah" in values_after:
        return_g = values_after["ah"] - end["ah"]
        share = return_moisture_share(start["ah"], end["ah"], values_after["ah"])

    return {
        "luftwechsel": _round(changes),
        "luftwechsel_pro_h": None if changes is None else _round(air_change_rate(changes, duration_s)),
        "waerme_kwh": _round(heat, 4),
        "rueckfeuchte_g_m3": _round(return_g),
        "rueckfeuchte_anteil": _round(share),
        "temp_abfall": _round(end["t"] - start["t"]) if "t" in start and "t" in end else None,
        "temp_delle": _round(values_after["t"] - start["t"]) if "t" in start and "t" in values_after else None,
    }


def build_entry(
    run: Run,
    *,
    room: str,
    room_id: str,
    volume: float,
    limits: Limits,
    values_after: Snapshot,
    finished_at: datetime,
    interrupted: bool,
    kind: str = KIND_STARTED,
) -> dict[str, Any]:
    """
    Assemble the protocol entry of a run that was closed and then observed.

    Args:
        run: The finished run; it must have a start and a closing time.
        room: The room's name.
        room_id: The room's stable ID.
        volume: The room volume in m³, 0 when unknown.
        limits: The target values in force.
        values_after: The values at the end of the observation.
        finished_at: When the observation ended.
        interrupted: Whether the observation ended early.
        kind: Started by someone, observed without a start, or too short to count as ventilation.

    Returns:
        The entry as stored, with the German keys of the log format.

    """
    started_at = run.started_at or run.requested_at
    closed_at = run.closed_at or finished_at
    duration_s = (closed_at - started_at).total_seconds()
    entry = {
        "version": SCHEMA_VERSION,
        "raum": room,
        "raum_id": room_id,
        "quelle": SOURCE,
        "person": run.person,
        "modus": run.mode,
        "art": kind,
        "fortgesetzt": run.continued,
        "start": started_at.isoformat(),
        "ende": closed_at.isoformat(),  # codespell:ignore ende
        "dauer_s": round(duration_s),
        "empfohlen_s": run.recommended_s,
        "meldung_nach_s": None if run.notified_at is None else round((run.notified_at - started_at).total_seconds()),
        "grund": run.reason,
        "nachbeobachtung_s": round((finished_at - closed_at).total_seconds()),
        "unterbrochen": interrupted,
        "ueber_grenze_nach_s": run.over_limit_after_s,
        "volumen_m3": volume or None,
        "grenzwerte": {
            "t_min": limits.temperature_min,
            "t_max": limits.temperature_max,
            "rh": limits.humidity_max,
            "voc": limits.voc_max,
            "pm25": limits.pm25_max,
            "pm10": limits.pm10_max,
            "co2": limits.co2_max,
        },
        "werte_start": run.values_start,
        "werte_ende": run.values_end,
        "werte_nach": values_after,
        "umgebung": run.environment,
        "heizung_ende": run.heating_end,
        "ergebnis": _result(run, volume, duration_s, values_after),
    }
    if run.curve:
        entry["verlauf"] = run.curve
    return entry


def summary(entry: dict[str, Any]) -> dict[str, Any]:
    """
    Pick the figures of an entry worth showing as attributes of the sensor "Last ventilation".

    Returns:
        A flat dictionary with the times, the reason, the humidity and temperature before and after, and the heat loss.

    """
    start, end = entry.get("werte_start", {}), entry.get("werte_ende", {})
    result = entry.get("ergebnis", {})
    return {
        "started": entry["start"],
        "ended": entry["ende"],  # codespell:ignore ende
        "duration_minutes": round(entry["dauer_s"] / 60, 1),
        "reason": entry.get("grund"),
        "humidity_start": start.get("rh"),
        "humidity_end": end.get("rh"),
        "temperature_start": start.get("t"),
        "temperature_end": end.get("t"),
        "air_changes": result.get("luftwechsel"),
        "heat_loss_kwh": result.get("waerme_kwh"),
    }
