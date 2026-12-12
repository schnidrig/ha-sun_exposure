"""Tests for the detection model: clear sky, when a source can tell,
hysteresis, hourly statistics, saturation and calibration."""

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.sun_exposure import detection
from custom_components.sun_exposure.detection import (
    HourStatistics,
    Plane,
    Thresholds,
)

SOUTH = Plane(azimuth=180, tilt=35, weight=10)
DEFAULT = Thresholds()
NO_ON_DELAY = Thresholds(on_delay=timedelta(0))
START = datetime(2026, 6, 21, 12, tzinfo=UTC)


def test_clear_sky_facing_the_sun() -> None:
    """With the sun high in front of the plane, nearly all light is direct."""
    light = detection.clear_sky(SOUTH, 180, 55)
    assert 850 < light.total < 1100
    assert light.direct > 0.8 * light.total
    assert detection.limitation(55, light, DEFAULT) is None


def test_clear_sky_behind_the_plane() -> None:
    """With the sun behind the plane, only diffuse light is left."""
    light = detection.clear_sky(SOUTH, 0, 20)
    assert light.direct == 0
    assert light.total > 0
    assert detection.limitation(20, light, DEFAULT) == detection.SUN_NOT_ON_PLANE


@pytest.mark.parametrize(
    ("elevation", "reason"),
    [(-5, detection.NIGHT), (0, detection.NIGHT), (5, detection.SUN_LOW)],
)
def test_limitation_by_elevation(elevation: float, reason: str) -> None:
    """At night and with the sun low, a source can't tell."""
    light = detection.clear_sky(SOUTH, 180, elevation)
    assert detection.limitation(elevation, light, DEFAULT) == reason


def test_minimum_elevation_is_a_threshold() -> None:
    """The minimum elevation can be changed."""
    light = detection.clear_sky(SOUTH, 180, 12)
    assert detection.limitation(12, light, DEFAULT) is None
    low = Thresholds(min_elevation=15)
    assert detection.limitation(12, light, low) == detection.SUN_LOW


def test_minimum_direct_light_is_a_threshold() -> None:
    """The direct clear-sky light a source needs can be changed."""
    light = detection.clear_sky(SOUTH, 180, 12)
    assert 100 < light.direct < 600
    assert detection.limitation(12, light, DEFAULT) is (
        None if light.direct >= 250 else detection.SUN_NOT_ON_PLANE
    )
    assert detection.limitation(12, light, Thresholds(min_direct=light.direct + 1)) == (
        detection.SUN_NOT_ON_PLANE
    )
    assert (
        detection.limitation(12, light, Thresholds(min_direct=light.direct - 1)) is None
    )


def test_minimum_direct_share_is_a_threshold() -> None:
    """The share of direct light a source needs can be changed."""
    light = detection.clear_sky(SOUTH, 180, 40)
    share = light.direct / light.total
    assert detection.limitation(40, light, DEFAULT) is None
    above = Thresholds(min_direct_share=share + 0.01)
    assert detection.limitation(40, light, above) == detection.SUN_NOT_ON_PLANE
    below = Thresholds(min_direct_share=share - 0.01)
    assert detection.limitation(40, light, below) is None


def test_flat_plane_sees_the_sun_all_round() -> None:
    """A flat plane gets direct light from any direction the sun is up in."""
    flat = Plane(azimuth=180, tilt=0)
    assert detection.clear_sky(flat, 0, 30).direct == pytest.approx(
        detection.clear_sky(flat, 180, 30).direct
    )


def test_planes_are_weighted() -> None:
    """Several planes: the mean of their light, weighted."""
    east, west = Plane(90, 30, weight=3), Plane(270, 30, weight=1)
    morning = (100, 30)
    light = detection.clear_sky_planes([east, west], *morning)
    e = detection.clear_sky(east, *morning)
    w = detection.clear_sky(west, *morning)
    assert light.total == pytest.approx((3 * e.total + w.total) / 4)
    assert light.direct == pytest.approx((3 * e.direct + w.direct) / 4)
    assert detection.clear_sky_planes([east], *morning) == e


def test_hysteresis() -> None:
    """On at on_index; off only after off_delay below off_index."""
    h = detection.Hysteresis(NO_ON_DELAY)
    t = START
    assert h.update(t, 0.6) is False  # starts from the index alone
    assert h.update(t, DEFAULT.on_index) is True
    assert h.update(t, 0.55) is True  # between the thresholds: stays on
    t += timedelta(minutes=1)
    assert h.update(t, 0.3) is True  # below, but not for long enough
    assert h.update(t + DEFAULT.off_delay - timedelta(seconds=1), 0.3) is True
    assert h.update(t + DEFAULT.off_delay, 0.3) is False
    assert h.update(t + DEFAULT.off_delay, 0.6) is False  # needs on_index again


def test_hysteresis_cloud_passing() -> None:
    """A short dip doesn't count; the delay starts over after it."""
    h = detection.Hysteresis(NO_ON_DELAY)
    t = START
    h.update(t, 0.9)
    h.update(t + timedelta(minutes=1), 0.2)
    h.update(t + timedelta(minutes=3), 0.9)  # the cloud has passed
    h.update(t + timedelta(minutes=4), 0.2)
    assert h.update(t + timedelta(minutes=8), 0.2) is True
    assert h.update(t + timedelta(minutes=9), 0.2) is False


def test_hysteresis_other_thresholds() -> None:
    """The thresholds and the delay can be changed."""
    h = detection.Hysteresis(
        Thresholds(
            on_index=0.8,
            off_index=0.7,
            off_delay=timedelta(0),
            on_delay=timedelta(0),
        )
    )
    assert h.update(START, 0.75) is False
    assert h.update(START, 0.8) is True
    assert h.update(START, 0.69) is False


def test_hysteresis_on_delay() -> None:
    """On only once the index has stayed high for on_delay."""
    h = detection.Hysteresis(DEFAULT)
    t = START
    assert h.update(t, 0.3) is False
    assert h.update(t + timedelta(minutes=1), 0.9) is False  # a bright gap?
    assert h.update(t + timedelta(minutes=3), 0.9) is False
    assert h.update(t + timedelta(minutes=4), 0.9) is True  # 3 minutes high


def test_hysteresis_on_delay_starts_over() -> None:
    """A dip below on_index starts the on delay over."""
    h = detection.Hysteresis(DEFAULT)
    t = START
    h.update(t, 0.3)
    h.update(t + timedelta(minutes=1), 0.9)
    h.update(t + timedelta(minutes=3), 0.6)  # below on_index
    assert h.update(t + timedelta(minutes=4), 0.9) is False
    assert h.update(t + timedelta(minutes=6), 0.9) is False
    assert h.update(t + timedelta(minutes=7), 0.9) is True


def test_hysteresis_no_on_delay_from_unknown() -> None:
    """Coming back from unknown, a high index is sunshine right away."""
    h = detection.Hysteresis(DEFAULT)
    assert h.update(START, 0.9) is True
    assert h.update(START, None) is None
    assert h.update(START + timedelta(minutes=1), 0.9) is True


def test_hysteresis_unknown() -> None:
    """Without an index it's unknown, and forgets the delay."""
    h = detection.Hysteresis(DEFAULT)
    h.update(START, 0.9)
    h.update(START, 0.2)
    assert h.update(START + timedelta(minutes=1), None) is None
    assert h.update(START + timedelta(minutes=10), 0.55) is False


def test_percentile() -> None:
    """Linear interpolation, like numpy's default."""
    assert detection.percentile([1, 2, 3, 4, 5], 50) == 3
    assert detection.percentile([1, 2, 3, 4, 5], 100) == 5
    assert detection.percentile([0, 10], 98) == pytest.approx(9.8)
    assert detection.percentile([7], 98) == 7


def test_hourly_from_states() -> None:
    """Time-weighted hourly statistics from recorded values."""
    h = timedelta(hours=1)
    points = [
        (START - h, 10.0),  # before the start: holds into the first hour
        (START + h / 4, 30.0),
        (START + h / 2, None),  # unavailable
        (START + h * 3 / 4, 50.0),
        (START + h * 2.5, 0.0),
    ]
    hours = detection.hourly(points, START, START + 3 * h)
    assert [x.start for x in hours] == [START, START + h, START + 2 * h]
    first = hours[0]
    # 15 min at 10, 15 at 30, 15 unavailable, 15 at 50
    assert first.mean == pytest.approx((10 + 30 + 50) / 3)
    assert (first.min, first.max) == (10, 50)
    assert hours[1] == HourStatistics(START + h, 50, 50, 50)
    assert hours[2].mean == pytest.approx(25)
    assert (hours[2].min, hours[2].max) == (0, 50)


def test_hourly_without_values() -> None:
    """Hours without any value are left out."""
    points = [(START, None)]
    assert detection.hourly(points, START, START + timedelta(hours=2)) == []


def test_find_saturation() -> None:
    """A maximum hit exactly in several hours is the saturation."""
    h = [HourStatistics(START, 1, 1, m) for m in (65535, 65535, 40000, 65535)]
    assert detection.find_saturation(h) == 65535
    free = [HourStatistics(START, 1, 1, m) for m in (98100, 99870, 101230, 99310)]
    assert detection.find_saturation(free) is None
    assert detection.find_saturation([]) is None


def _position(when: datetime) -> tuple[float, float]:
    """A made-up sun: due south, 50° high from 08:00 to 16:00 UTC, else down."""
    return 180.0, 50.0 if 8 <= when.hour < 16 else -10.0


def _history(scale: float, days: int, cloudy_every: int = 3, cap=None):
    """Hourly statistics of a source with this scale (weight of SOUTH).

    Every `cloudy_every`-th hour is cloudy (a fifth of the clear-sky value).
    With a cap, the sensor saturates there.
    """
    light = detection.clear_sky(SOUTH, 180, 50).total
    hours = []
    for i in range(days * 24):
        start = START + timedelta(hours=i)
        if not 8 <= start.hour < 16:
            hours.append(HourStatistics(start, 0, 0, 0))
            continue
        mean = SOUTH.weight * scale * light
        if i % cloudy_every == 0:
            mean *= 0.2
        low, high = mean * 0.9, mean * 1.1
        if cap is not None and high >= cap:
            mean, high = min(mean, cap), cap
        hours.append(HourStatistics(start, mean, low, high))
    return hours


def test_calibrate_from_the_clear_hours() -> None:
    """The high end of the ratios: the clear hours' scale."""
    calibration = detection.calibrate([SOUTH], _history(0.85, days=10), _position)
    assert calibration.calibrated
    assert calibration.hours == 80
    assert calibration.scale == pytest.approx(0.85)
    assert calibration.saturation is None


def test_calibrate_skips_stuck_hours() -> None:
    """Hours without any change (a stuck sensor) don't count."""
    history = _history(0.85, days=10)
    stuck = [HourStatistics(h.start, 20000, 20000, 20000) for h in history]
    calibration = detection.calibrate([SOUTH], history + stuck, _position)
    assert calibration.scale == pytest.approx(0.85)


def test_calibrate_needs_enough_hours() -> None:
    """With too few hours, no scale."""
    at = START + timedelta(days=3)
    calibration = detection.calibrate([SOUTH], _history(0.7, days=2), _position, at=at)
    assert not calibration.calibrated
    assert calibration.scale is None
    assert calibration.hours == 16
    assert calibration.at == at


def test_calibrate_saturating_sensor() -> None:
    """A light sensor's saturation is found, and its hours are left out."""
    light = detection.clear_sky(SOUTH, 180, 50).total
    cap = SOUTH.weight * 110 * light * 0.95  # clear hours saturate
    history = _history(110, days=30, cloudy_every=2, cap=cap)
    # Some clear hours in the evening sun stay below the cap.
    for i in range(30):
        start = START + timedelta(days=i, hours=5)  # 17:00, sun "lower"
        mean = SOUTH.weight * 110 * light * 0.8
        history.append(HourStatistics(start, mean, mean * 0.9, mean * 1.1))

    def position(when: datetime) -> tuple[float, float]:
        return _position(when) if when.hour != 17 else (180.0, 50.0)

    calibration = detection.calibrate([SOUTH], history, position, saturates=True)
    assert calibration.saturation == pytest.approx(cap)
    # The capped clear hours are left out; the high end is the evening hours
    assert calibration.scale == pytest.approx(110 * 0.8)
    # Without looking for it, the capped hours count, and saturation is None
    plain = detection.calibrate([SOUTH], history, position)
    assert plain.saturation is None


def test_calibrate_skips_hidden_hours() -> None:
    """Hours in which the source's view hid the sun don't count."""

    def position(when: datetime) -> tuple[float, float]:
        # Like _position, but in the east (100°) during the 08:00 hour
        azimuth, elevation = _position(when)
        return (100.0 if when.hour == 8 else azimuth), elevation

    history = _history(0.85, days=10)
    sunny_hours = detection.calibrate([SOUTH], history, position).hours

    def east_hidden(azimuth: float, elevation: float) -> bool:
        return azimuth > 120

    calibration = detection.calibrate([SOUTH], history, position, visible=east_hidden)
    # The 08:00 hour of each of the 10 days is left out; the scale comes
    # from the others
    assert sunny_hours - calibration.hours == 10
    assert calibration.scale == pytest.approx(0.85)
