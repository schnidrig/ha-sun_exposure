"""Tests for predicting the sunlit periods."""

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.sun_exposure.exposure import SunExposure
from custom_components.sun_exposure.forecast import merge, sunlit_periods

DAY = datetime(2026, 6, 1, tzinfo=UTC)
SECOND = timedelta(seconds=1)

# A window that sees the sun from 120° to 240°, with nothing in the way
WINDOW = SunExposure(
    {"orientation": 180, "openings": [{"azimuth": 120}, {"azimuth": 240}]}
)


def moving_sun(when: datetime) -> tuple[float, float]:
    """An artificial sun at 30° elevation, turning 15° per hour from 90° at DAY.

    It reaches 120° after 2 hours and 240° after 10 hours.
    """
    hours = (when - DAY).total_seconds() / 3600
    return 90 + 15 * hours, 30.0


def test_period_found_to_the_second() -> None:
    """Start and end of a period are found to within a second."""
    [(start, end)] = sunlit_periods(WINDOW, moving_sun, DAY, DAY + timedelta(hours=12))
    assert abs(start - (DAY + timedelta(hours=2))) <= SECOND
    assert abs(end - (DAY + timedelta(hours=10))) <= SECOND
    assert start.microsecond == end.microsecond == 0


def test_period_cut_at_the_range() -> None:
    """A period running at the start or end of the range is cut there."""
    start, end = DAY + timedelta(hours=3), DAY + timedelta(hours=5)
    assert sunlit_periods(WINDOW, moving_sun, start, end) == [(start, end)]


def test_several_periods() -> None:
    """An opening the sun can't enter splits the day into two periods."""
    window = SunExposure(
        {
            "orientation": 180,
            "openings": [
                {"azimuth": 120},
                {"azimuth": 150, "above": [{"elevation": 60}]},  # too high
                {"azimuth": 180},
                {"azimuth": 240},
            ],
        }
    )
    periods = sunlit_periods(window, moving_sun, DAY, DAY + timedelta(hours=12))
    assert [
        (
            round((s - DAY) / timedelta(hours=1), 3),
            round((e - DAY) / timedelta(hours=1), 3),
        )
        for s, e in periods
    ] == [(2.0, 4.0), (6.0, 10.0)]


def test_no_sun_below_the_horizon() -> None:
    """A sun below the horizon never gives a period."""

    def night(when: datetime) -> tuple[float, float]:
        return moving_sun(when)[0], -5.0

    assert sunlit_periods(WINDOW, night, DAY, DAY + timedelta(hours=12)) == []


@pytest.mark.parametrize(
    ("periods", "expected"),
    [
        ([(1, 2), (2, 3)], [(1, 3)]),  # touching: joined
        ([(1, 2), (3, 4)], [(1, 2), (3, 4)]),  # apart: kept
        ([(3, 4), (1, 2)], [(1, 2), (3, 4)]),  # sorted
    ],
)
def test_merge(periods, expected) -> None:
    """Touching periods are joined, e.g. across midnight."""
    hours = [(DAY + timedelta(hours=s), DAY + timedelta(hours=e)) for s, e in periods]
    assert merge(hours) == [
        (DAY + timedelta(hours=s), DAY + timedelta(hours=e)) for s, e in expected
    ]


def test_no_empty_period_at_the_end() -> None:
    """Sun arriving exactly at the end of the range gives no empty period."""
    end = DAY + timedelta(hours=2)  # the moving sun reaches 120° right then
    assert sunlit_periods(WINDOW, moving_sun, DAY, end) == []
