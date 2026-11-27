"""Tests for the sun exposure geometry."""

import pytest

from custom_components.sun_exposure.exposure import HLine, Horizon, Line, SunExposure

from .const import LIVING_ROOM


@pytest.mark.parametrize(
    ("azimuth", "elevation", "expected"),
    [
        (90, 30, False),  # before the first opening
        (140, 30, True),  # first opening, between the limits
        (140, 3, False),  # under the horizon limit
        (140, 60, False),  # over the balcony
        (190, 30, True),  # second opening, above the roof edge
        (200, 8, False),  # second opening, below the roof edge
        (250, 10, True),  # third opening, no upper limit
        (250, 0.5, False),  # third opening, under the horizontal line
        (280, 20, False),  # past the end marker
    ],
)
def test_living_room(azimuth: float, elevation: float, expected: bool) -> None:
    """Known sun positions give the expected result."""
    assert SunExposure(LIVING_ROOM).isSunlit(azimuth, elevation) is expected


def test_limit_types() -> None:
    """Openings are parsed into the right limit types."""
    openings = SunExposure(LIVING_ROOM).openings
    assert isinstance(openings[100]["above"], Horizon)
    assert isinstance(openings[100]["below"], HLine)
    assert isinstance(openings[170]["above"], Line)
    assert isinstance(openings[230]["above"], HLine)
    assert openings[230]["below"] is None
    assert openings[270] == {"above": None, "below": None}


def test_hline_is_highest_facing_the_window() -> None:
    """A horizontal line appears lower the further the sun is from the normal."""
    line = HLine(180, elevation=50, azimuth=180)
    assert line.getElevationAtAzimuth(180) == pytest.approx(50)
    assert line.getElevationAtAzimuth(140) < 50
    assert line.getElevationAtAzimuth(140) == pytest.approx(
        line.getElevationAtAzimuth(220)
    )


def test_line_passes_through_its_points() -> None:
    """A two-point line goes through both points."""
    line = Line(
        180, [{"azimuth": 170, "elevation": 6}, {"azimuth": 210, "elevation": 14}]
    )
    assert line.getElevationAtAzimuth(170) == pytest.approx(6)
    assert line.getElevationAtAzimuth(210) == pytest.approx(14)
