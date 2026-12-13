"""Which values count, and when a run ends (specification 5.2)."""

import pytest

from custom_components.lueftassistent.utils.airing import (
    Assessment,
    EndReason,
    Limits,
    Outdoor,
    Reading,
    assess,
    end_reason,
)

LIMITS = Limits(
    temperature_min=19,
    temperature_max=24,
    humidity_max=65,
    voc_max=150,
    pm25_max=15,
    pm10_max=45,
    co2_max=800,
)
WINTER = Outdoor(temperature=2, absolute_humidity=4.6)


def _assess(
    reading: Reading,
    outdoor: Outdoor = WINTER,
    *,
    return_moisture: float = 0.0,
    started: tuple[str, ...] = (),
) -> Assessment:
    return assess(
        reading,
        LIMITS,
        outdoor,
        start_ah=reading.absolute_humidity,
        return_moisture=return_moisture,
        started_keys=started,
    )


def test_values_in_range_are_not_open() -> None:
    """Everything below its limit leaves nothing open."""
    result = _assess(Reading(temperature=21, humidity=60, voc=100, co2=700))
    assert result.exceeded == ()
    assert result.open_values == ()


def test_missing_sensors_are_skipped() -> None:
    """Only temperature and humidity are required; the rest simply do not count."""
    assert _assess(Reading(temperature=21, humidity=60)).open_values == ()
    assert _assess(Reading()).open_values == ()


def test_each_value_over_its_limit_is_open() -> None:
    """Humidity, VOC, PM and CO₂ over the limit are all reported."""
    result = _assess(Reading(temperature=21, humidity=82, voc=210, pm25=20, pm10=50, co2=900))
    assert result.open_values == ("humidity", "voc", "pm25", "pm10", "co2")


def test_humidity_does_not_count_when_the_outdoor_air_is_wetter() -> None:
    """In summer the outdoor air cannot dry the room: the value is exceeded but does not count."""
    result = _assess(Reading(temperature=24, humidity=80), Outdoor(temperature=20, absolute_humidity=18))
    assert result.exceeded == ("humidity",)
    assert result.open_values == ()
    assert result.humidity_blocked_by_outdoor


def test_humidity_counts_without_an_outdoor_value() -> None:
    """Without outdoor humidity the room humidity always counts."""
    assert _assess(Reading(temperature=21, humidity=82), Outdoor()).open_values == ("humidity",)


def test_upper_temperature_counts_only_when_it_is_cooler_outside() -> None:
    """Outdoor air that is warmer than the room does not cool it."""
    hot = Reading(temperature=27, humidity=40)
    assert _assess(hot, Outdoor(temperature=30)).open_values == ()
    assert _assess(hot, Outdoor(temperature=30)).temperature_blocked_by_outdoor
    assert _assess(hot, Outdoor(temperature=10)).open_values == ("temperature",)
    assert _assess(hot, Outdoor()).open_values == ("temperature",)


def test_return_moisture_tightens_the_humidity_limit() -> None:
    """The same room is fine at 62 % as a living room but still open as a bathroom that returns moisture."""
    reading = Reading(temperature=21, humidity=82)
    later = Reading(temperature=21, humidity=62)
    start_ah = reading.absolute_humidity
    plain = assess(later, LIMITS, WINTER, start_ah=start_ah, return_moisture=0.0)
    bath = assess(later, LIMITS, WINTER, start_ah=start_ah, return_moisture=0.3)
    assert plain.open_values == ()
    assert bath.open_values == ("humidity",)


def _end(
    elapsed: float,
    reading: Reading,
    *,
    exceeded: bool,
    recommended: float = 300,
    maximum: float = 1800,
    started: tuple[str, ...] = (),
) -> EndReason | None:
    return end_reason(
        elapsed_s=elapsed,
        reading=reading,
        limits=LIMITS,
        assessment=_assess(reading, started=started),
        started_exceeded=exceeded,
        recommended_s=recommended,
        max_s=maximum,
    )


def test_nothing_ends_in_the_first_minute() -> None:
    """Sensors report with a delay, so the first minute never ends a run, not even a cold room."""
    assert _end(30, Reading(temperature=10, humidity=40), exceeded=True) is None
    assert _end(59, Reading(temperature=21, humidity=40), exceeded=True) is None


def test_cold_ends_before_everything_else() -> None:
    """A room colder than the lower limit ends the run even when values are still too high."""
    assert _end(120, Reading(temperature=18, humidity=90), exceeded=True) is EndReason.COLD


def test_done_when_every_value_is_in_range() -> None:
    """A run that started out of range ends once everything is in range."""
    assert _end(420, Reading(temperature=21, humidity=60), exceeded=True) is EndReason.DONE
    assert _end(420, Reading(temperature=21, humidity=80), exceeded=True) is None


def test_fresh_air_run_ends_at_the_recommended_duration() -> None:
    """A run that started in range ends at the recommended duration, not earlier."""
    reading = Reading(temperature=21, humidity=50)
    assert _end(90, reading, exceeded=False) is None
    assert _end(299, reading, exceeded=False) is None
    assert _end(300, reading, exceeded=False) is EndReason.DONE


@pytest.mark.parametrize("exceeded", [True])
def test_timeout_at_the_maximum_duration(exceeded: bool) -> None:
    """Values still too high at the maximum duration end the run as a timeout."""
    reading = Reading(temperature=21, humidity=85)
    assert _end(1799, reading, exceeded=exceeded) is None
    assert _end(1800, reading, exceeded=exceeded) is EndReason.TIMEOUT


def test_a_started_value_that_is_unreadable_is_reported() -> None:
    """Only a value that was out of range at the start is reported when it cannot be read any more."""
    reading = Reading(temperature=21, humidity=60)
    assert _assess(reading, started=("humidity", "voc", "co2")).unreadable == ("voc", "co2")
    assert _assess(Reading(), started=("humidity", "temperature")).unreadable == ("humidity", "temperature")
    assert _assess(reading).unreadable == ()


def test_an_unreadable_value_never_counts_as_in_range() -> None:
    """The run waits for the recommended duration instead of ending as soon as the readable values are fine."""
    reading = Reading(temperature=21, humidity=60)
    started = ("humidity", "voc")
    assert _end(120, reading, exceeded=True, started=started) is None
    assert _end(299, reading, exceeded=True, started=started) is None
    assert _end(300, reading, exceeded=True, started=started) is EndReason.DONE


def test_an_unreadable_value_does_not_hide_another_one_that_is_still_high() -> None:
    """With a readable value still out of range the run goes on to the maximum duration."""
    reading = Reading(temperature=21, humidity=85)
    started = ("humidity", "voc")
    assert _end(600, reading, exceeded=True, started=started) is None
    assert _end(1800, reading, exceeded=True, started=started) is EndReason.TIMEOUT
