"""The learning model's calculations (specification 10 and test T15)."""

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import math
from typing import Any

import pytest

from custom_components.lueftassistent.coordinator.protocol import build_entry
from custom_components.lueftassistent.coordinator.run import Run, Status
from custom_components.lueftassistent.utils.airing import Limits
from custom_components.lueftassistent.utils.learning import (
    LearnedValues,
    entry_weight,
    exchange_coefficient,
    initial_values,
    opening_valid_for_exchange,
    recommended_duration_s,
    relearn,
    temperature_difference,
    update,
    valid_for_exchange,
    valid_for_return_moisture,
)

MAX_S = 30 * 60


def make_entry(
    *,
    rate: float | None = 12.0,
    delta: float = 16.0,
    share: float | None = 0.3,
    start: str = "2026-01-01T08:00:00+01:00",
    **changes: Any,
) -> dict[str, Any]:
    """Invent an entry with a mean room temperature of 20 °C and a ΔT of `delta`."""
    entry: dict[str, Any] = {
        "raum": "Bad",
        "start": start,
        "modus": "kontakt",
        "fortgesetzt": False,
        "grund": "done",
        "unterbrochen": False,
        "nachbeobachtung_s": 1800,
        "werte_start": {"t": 20.0},
        "werte_ende": {"t": 20.0},
        "umgebung": {"t_aussen": 20.0 - delta},
        "ergebnis": {"luftwechsel_pro_h": rate, "rueckfeuchte_anteil": share},
    }
    entry.update(changes)
    return entry


def learn(values: LearnedValues, *entries: dict[str, Any]) -> LearnedValues:
    for entry in entries:
        values = update(values, entry)
    return values


def test_temperature_difference_uses_the_mean_of_start_and_closing() -> None:
    entry = make_entry(delta=10.0)
    entry["werte_ende"] = {"t": 18.0}
    assert temperature_difference(entry) == pytest.approx(9.0)


def test_temperature_difference_is_none_without_outdoor_temperature() -> None:
    assert temperature_difference(make_entry(umgebung={"t_aussen": None})) is None
    assert temperature_difference(make_entry(werte_start={})) is None


def test_a_normal_entry_is_valid_for_both() -> None:
    entry = make_entry()
    assert valid_for_exchange(entry)
    assert valid_for_return_moisture(entry)


@pytest.mark.parametrize(
    "changes",
    [
        {"grund": None},
        {"fortgesetzt": True},
        {"umgebung": {}},
    ],
)
def test_entries_invalid_for_the_air_exchange(changes: dict[str, Any]) -> None:
    entry = make_entry(**changes)
    assert not valid_for_exchange(entry)
    assert not valid_for_return_moisture(entry)
    assert exchange_coefficient(entry) is None


@pytest.mark.parametrize(
    ("rate", "delta", "valid"),
    [
        (0.49, 16.0, False),
        (0.5, 16.0, True),
        (25.0, 16.0, True),
        (25.1, 16.0, False),
        (None, 16.0, False),
        (12.0, 1.9, False),
        (12.0, 2.0, True),
    ],
)
def test_limits_of_the_air_exchange(rate: float | None, delta: float, valid: bool) -> None:
    assert valid_for_exchange(make_entry(rate=rate, delta=delta)) is valid


@pytest.mark.parametrize(
    "changes",
    [
        {"unterbrochen": True},
        {"nachbeobachtung_s": 1199},
        {"ergebnis": {"luftwechsel_pro_h": 12.0, "rueckfeuchte_anteil": None}},
    ],
)
def test_entries_valid_only_for_the_air_exchange(changes: dict[str, Any]) -> None:
    entry = make_entry(**changes)
    assert valid_for_exchange(entry)
    assert not valid_for_return_moisture(entry)


def test_twenty_minutes_of_observation_are_enough() -> None:
    assert valid_for_return_moisture(make_entry(nachbeobachtung_s=1200))


def test_helper_entries_count_half() -> None:
    assert entry_weight(make_entry(modus="helfer")) == 0.5
    assert entry_weight(make_entry(modus="kontakt")) == 1.0
    assert entry_weight(make_entry(modus=None)) == 1.0


def test_exchange_coefficient() -> None:
    assert exchange_coefficient(make_entry(rate=12.0, delta=16.0)) == pytest.approx(3.0)


def test_initial_values_come_from_the_room_type() -> None:
    bath = initial_values("bathroom")
    assert bath.exchange is None
    assert bath.exchange_count == 0
    assert bath.return_moisture == pytest.approx(0.3)
    assert initial_values("living_room").return_moisture == 0.0


def test_t15_three_entries_give_k_three_then_average_then_twenty_percent() -> None:
    values = learn(initial_values("other"), *(make_entry(rate=12.0, delta=16.0) for _ in range(3)))
    assert values.exchange == pytest.approx(3.0)
    assert values.exchange_count == 3

    duration = recommended_duration_s(values, room_temperature=20.0, outdoor_temperature=-5.0, max_duration_s=MAX_S)
    assert duration == pytest.approx(4 * 60)

    values = update(values, make_entry(rate=16.0, delta=16.0))
    assert values.exchange == pytest.approx(3.25)

    values = update(values, make_entry(rate=16.0, delta=16.0))
    assert values.exchange == pytest.approx(3.25 + 0.2 * (4 - 3.25))

    values = update(values, make_entry(rate=16.0, delta=16.0))
    assert values.exchange == pytest.approx(3.4 + 0.2 * (4 - 3.4))


def test_the_first_entry_sets_k_even_as_a_helper_entry() -> None:
    values = update(initial_values("other"), make_entry(modus="helfer", rate=12.0, delta=16.0))
    assert values.exchange == pytest.approx(3.0)
    assert values.exchange_count == 1


def test_a_helper_entry_moves_k_half_as_far() -> None:
    values = learn(initial_values("other"), make_entry(rate=12.0, delta=16.0))
    values = update(values, make_entry(modus="helfer", rate=16.0, delta=16.0))
    assert values.exchange == pytest.approx(3.0 + 0.5 * 0.5 * 1.0)


def test_the_start_value_of_r_counts_as_two_entries() -> None:
    values = update(initial_values("bathroom"), make_entry(share=0.6))
    assert values.return_moisture == pytest.approx(0.3 + (0.6 - 0.3) / 3)
    assert values.return_moisture_count == 1

    values = update(values, make_entry(share=0.6))
    assert values.return_moisture == pytest.approx(0.4 + (0.6 - 0.4) / 4)

    for _ in range(10):
        values = update(values, make_entry(share=0.6))
    assert values.return_moisture_count == 12
    before = values.return_moisture
    values = update(values, make_entry(share=0.1))
    assert values.return_moisture == pytest.approx(before + 0.2 * (0.1 - before))


@pytest.mark.parametrize(("share", "expected"), [(5.0, 0.8), (-5.0, 0.0)])
def test_r_stays_between_zero_and_point_eight(share: float, expected: float) -> None:
    values = initial_values("bathroom")
    for _ in range(40):
        values = update(values, make_entry(share=share))
    assert values.return_moisture == pytest.approx(expected, abs=0.05)
    assert 0.0 <= values.return_moisture <= 0.8


def test_an_entry_valid_only_for_the_air_exchange_leaves_r_alone() -> None:
    values = update(initial_values("bathroom"), make_entry(unterbrochen=True))
    assert values.return_moisture == pytest.approx(0.3)
    assert values.return_moisture_count == 0
    assert values.exchange_count == 1


def test_an_invalid_entry_changes_nothing() -> None:
    start = initial_values("bathroom")
    assert update(start, make_entry(fortgesetzt=True)) == start


def test_update_does_not_modify_the_entry() -> None:
    entry = make_entry()
    snapshot = deepcopy(entry)
    update(initial_values("other"), entry)
    assert entry == snapshot


def test_relearn_equals_learning_step_by_step() -> None:
    entries = [
        make_entry(rate=10.0, share=0.2, start="2026-01-01T08:00:00+01:00"),
        make_entry(rate=14.0, share=0.4, start="2026-01-02T08:00:00+01:00"),
        make_entry(rate=12.0, share=0.5, start="2026-01-03T08:00:00+01:00", fortgesetzt=True),
        make_entry(rate=9.0, share=0.1, start="2026-01-04T08:00:00+01:00", modus="helfer"),
    ]
    assert relearn(entries, "bathroom") == learn(initial_values("bathroom"), *entries)


def test_relearn_ignores_the_order_of_the_entries() -> None:
    entries = [make_entry(rate=8.0 + day, start=f"2026-01-0{day}T08:00:00+01:00") for day in range(1, 6)]
    assert relearn(reversed(entries), "other") == relearn(entries, "other")


def test_relearn_orders_by_the_real_time_across_a_clock_change() -> None:
    first = make_entry(rate=10.0, start="2026-03-29T01:30:00+01:00")
    second = make_entry(rate=20.0, start="2026-03-29T03:15:00+02:00")
    assert relearn([second, first], "other") == learn(initial_values("other"), first, second)


def test_relearn_without_entries_gives_the_start_values() -> None:
    assert relearn([], "bathroom") == initial_values("bathroom")


def test_entries_built_by_the_integration_teach_the_model() -> None:
    started = datetime(2026, 1, 5, 8, 0, tzinfo=UTC)
    closed = started + timedelta(minutes=7)
    run = Run(
        status=Status.OBSERVING,
        requested_at=started,
        mode="kontakt",
        started_at=started,
        recommended_s=420,
        values_start={"t": 21.0, "rh": 82.0, "ah": 15.0},
        values_end={"t": 21.0, "rh": 64.0, "ah": 11.6},
        environment={"t_aussen": 5.0, "ah_aussen": 4.6},
        reason="done",
        closed_at=closed,
    )
    limits = Limits(19, 24, 65, 150, 15, 45, 800)
    entry = build_entry(
        run,
        room="Bad",
        room_id="room-1",
        volume=20.0,
        limits=limits,
        values_after={"t": 20.5, "rh": 66.0, "ah": 12.3},
        finished_at=closed + timedelta(minutes=30),
        interrupted=False,
    )

    assert valid_for_return_moisture(entry)
    values = update(initial_values("bathroom"), entry)
    assert values.exchange == pytest.approx(exchange_coefficient(entry))
    assert values.exchange == pytest.approx(entry["ergebnis"]["luftwechsel_pro_h"] / math.sqrt(16.0))
    assert values.return_moisture_count == 1


def learned(k: float = 3.0, count: int = 3) -> LearnedValues:
    return LearnedValues(exchange=k, exchange_count=count, return_moisture=0.0, return_moisture_count=0)


def test_no_duration_before_three_valid_entries() -> None:
    assert (
        recommended_duration_s(learned(count=2), room_temperature=20.0, outdoor_temperature=0.0, max_duration_s=MAX_S)
        is None
    )
    assert (
        recommended_duration_s(
            initial_values("bathroom"), room_temperature=20.0, outdoor_temperature=0.0, max_duration_s=MAX_S
        )
        is None
    )


def test_maximum_duration_without_outdoor_temperature() -> None:
    assert (
        recommended_duration_s(learned(), room_temperature=20.0, outdoor_temperature=None, max_duration_s=MAX_S)
        == MAX_S
    )


def test_too_high_humidity_needs_more_than_one_air_change() -> None:
    duration = recommended_duration_s(
        learned(),
        room_temperature=21.0,
        outdoor_temperature=5.0,
        max_duration_s=MAX_S,
        humidity_start=15.0,
        humidity_target=8.0,
        humidity_outdoor=4.6,
    )
    changes = math.log((15.0 - 4.6) / (8.0 - 4.6))
    assert changes > 1
    assert duration == pytest.approx(changes / (3.0 * math.sqrt(16.0)) * 3600)


def test_at_least_one_air_change_even_when_the_target_is_close() -> None:
    duration = recommended_duration_s(
        learned(),
        room_temperature=21.0,
        outdoor_temperature=5.0,
        max_duration_s=MAX_S,
        humidity_start=8.2,
        humidity_target=8.0,
        humidity_outdoor=4.6,
    )
    assert duration == pytest.approx(1 / (3.0 * 4.0) * 3600)


def test_unreachable_target_falls_back_to_one_air_change() -> None:
    duration = recommended_duration_s(
        learned(),
        room_temperature=21.0,
        outdoor_temperature=5.0,
        max_duration_s=MAX_S,
        humidity_start=8.0,
        humidity_target=4.0,
        humidity_outdoor=4.6,
    )
    assert duration == pytest.approx(300)


def test_temperature_difference_is_at_least_two_kelvin() -> None:
    duration = recommended_duration_s(learned(), room_temperature=20.0, outdoor_temperature=19.0, max_duration_s=MAX_S)
    assert duration == pytest.approx(1 / (3.0 * math.sqrt(2.0)) * 3600)


@pytest.mark.parametrize(("k", "expected"), [(100.0, 60.0), (0.01, MAX_S)])
def test_duration_is_limited_to_one_minute_and_the_maximum(k: float, expected: float) -> None:
    assert (
        recommended_duration_s(learned(k), room_temperature=20.0, outdoor_temperature=0.0, max_duration_s=MAX_S)
        == expected
    )


@pytest.mark.parametrize(
    ("changes", "valid"),
    [
        ({"dauer_s": 179}, False),
        ({"dauer_s": 180}, True),
        ({"ergebnis": {"luftwechsel_pro_h": 25.1, "rueckfeuchte_anteil": 0.3}}, False),
        ({"ergebnis": {"luftwechsel_pro_h": 25.0, "rueckfeuchte_anteil": 0.3}}, True),
        ({"werte_start": {"t": 20.0, "ah": 10.0}, "werte_ende": {"t": 20.0, "ah": 9.6}}, False),
        ({"werte_start": {"t": 20.0, "ah": 10.0}, "werte_ende": {"t": 20.0, "ah": 9.5}}, True),
    ],
)
def test_a_run_teaches_k_only_when_it_was_long_and_clear_enough(changes: dict[str, Any], valid: bool) -> None:
    assert valid_for_exchange(make_entry(**changes)) is valid


def test_an_entry_without_duration_or_humidity_is_not_judged_on_them() -> None:
    entry = make_entry()
    assert "dauer_s" not in entry
    assert valid_for_exchange(entry)


def test_a_short_run_still_teaches_the_return_moisture() -> None:
    entry = make_entry(dauer_s=60)
    assert not valid_for_exchange(entry)
    assert valid_for_return_moisture(entry)
    learned = update(initial_values("bathroom"), entry)
    assert learned.exchange is None
    assert learned.return_moisture_count == 1


def make_opening(*, rate: float = 12.0, start: str = "2026-01-01T08:00:00+01:00", **changes: Any) -> dict[str, Any]:
    """Invent an opening of ten minutes nobody started a run for."""
    return make_entry(rate=rate, start=start, **{"art": "beobachtet", "grund": None, "dauer_s": 600, **changes})


@pytest.mark.parametrize(
    ("changes", "valid"),
    [
        ({}, True),
        ({"art": "kurz"}, False),
        ({"fortgesetzt": True}, False),
        ({"dauer_s": 179}, False),
        ({"dauer_s": 180}, True),
        ({"dauer_s": MAX_S}, True),
        ({"dauer_s": MAX_S + 1}, False),
        ({"dauer_s": None}, False),
        ({"werte_start": {"t": 20.0, "ah": 10.0}, "werte_ende": {"t": 20.0, "ah": 9.6}}, False),
        ({"werte_start": {"t": 20.0, "ah": 10.0}, "werte_ende": {"t": 20.0, "ah": 9.5}}, True),
        ({"umgebung": {"t_aussen": 19.0}}, False),
    ],
)
def test_which_openings_teach_the_air_exchange(changes: dict[str, Any], valid: bool) -> None:
    opening = make_opening(**changes)
    assert opening_valid_for_exchange(opening, MAX_S) is valid
    values = update(initial_values("bathroom"), opening, max_opening_s=MAX_S)
    assert values.exchange_all_count == int(valid)
    assert replace(values, exchange_all=None, exchange_all_count=0) == initial_values("bathroom")


def test_an_opening_counts_half_and_only_in_the_version_with_openings() -> None:
    runs = [make_entry(rate=12.0, start=f"2026-01-0{day}T08:00:00+01:00") for day in (1, 2, 3)]
    opening = make_opening(rate=16.0, start="2026-01-04T08:00:00+01:00")
    before = learn(initial_values("bathroom"), *runs)
    after = learn(before, opening)

    assert entry_weight(opening) == 0.5
    assert before.exchange_all == before.exchange == pytest.approx(3.0)
    assert before.exchange_all_count == before.exchange_count == 3
    assert after.exchange_all == pytest.approx(3.0 + 0.5 / 3.5 * (4.0 - 3.0))
    assert after.exchange_all_count == 4
    assert replace(after, exchange_all=before.exchange_all, exchange_all_count=3) == before

    applied = after.with_openings()
    assert (applied.exchange, applied.exchange_count) == (after.exchange_all, 4)
    assert applied.return_moisture == after.return_moisture


def test_a_started_run_teaches_both_versions() -> None:
    opening = make_opening(rate=16.0)
    run = make_entry(rate=12.0, start="2026-01-02T08:00:00+01:00")
    values = relearn([run, opening], "bathroom", max_opening_s=MAX_S)

    assert (values.exchange, values.exchange_count) == (pytest.approx(3.0), 1)
    assert (values.exchange_all, values.exchange_all_count) == (pytest.approx((0.5 * 4.0 + 3.0) / 1.5), 2)


def test_an_opening_that_came_first_keeps_only_half_the_weight() -> None:
    """The first entry sets k outright, but the next ones outweigh an opening twice as fast as a started run."""
    first = make_opening(rate=2.0, start="2026-01-01T08:00:00+01:00")
    later = ("2026-01-02T08:00:00+01:00", "2026-01-03T08:00:00+01:00")
    runs = learn(initial_values("bathroom"), first, *(make_entry(rate=12.0, start=start) for start in later))
    openings = learn(initial_values("bathroom"), first, *(make_opening(rate=12.0, start=start) for start in later))

    assert runs.exchange_all == pytest.approx((0.5 * 0.5 + 3.0 + 3.0) / 2.5)
    assert openings.exchange_all == pytest.approx((0.5 + 3.0 + 3.0) / 3)


def test_both_versions_are_the_same_without_openings() -> None:
    entries = [
        make_entry(rate=rate, modus=mode, start=f"2026-01-0{day}T08:00:00+01:00")
        for day, (rate, mode) in enumerate([(12.0, "helfer"), (16.0, "kontakt"), (8.0, "helfer")], start=1)
    ]
    values = relearn(entries, "bathroom")
    assert (values.exchange_all, values.exchange_all_count) == (values.exchange, values.exchange_count)
