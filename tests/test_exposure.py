"""Tests for the sun exposure geometry."""

import pytest

from custom_components.sun_exposure.exposure import HLine, Horizon, Line, SunExposure

from .const import LIVING_ROOM, ROOF, ROSE


@pytest.mark.parametrize(
    ("azimuth", "elevation", "expected"),
    [
        (110, 20, False),  # before the first opening (wall)
        (150, 20, True),  # opening 1, between forest and balcony
        (150, 2, False),  # behind the forest
        (150, 48, False),  # above the balcony edge (46° at this azimuth)
        (195, 58, True),  # opening 2: no balcony, the view goes up to the roof
        (195, 2, False),  # behind the forest
        (220, 10, False),  # opening 3: behind the neighbour's house
        (220, 25, True),  # between the neighbour's house and the roof
        (220, 58, False),  # above the roof edge
        (250, 20, False),  # past the end (wall)
    ],
)
def test_living_room(azimuth: float, elevation: float, expected: bool) -> None:
    """Known sun positions give the expected result."""
    assert SunExposure(LIVING_ROOM).isSunlit(azimuth, elevation) is expected


def test_limit_types() -> None:
    """Openings are parsed into the right limit types."""
    openings = SunExposure(LIVING_ROOM).openings
    assert isinstance(openings[120]["above"], Horizon)
    assert isinstance(openings[120]["below"], HLine)
    assert isinstance(openings[190]["below"], Line)
    assert isinstance(openings[205]["above"], Line)
    assert openings[240] == {"above": None, "below": None}


def test_point_with_angle_is_a_line() -> None:
    """One point with an angle is an inclined line, like the two-point form."""
    exposure = SunExposure(
        {
            "orientation": 180,
            "openings": [
                {"azimuth": 190, "below": [{**ROOF[0], "angle": 19.64}]},
                {"azimuth": 240},
            ],
        }
    )
    by_angle = exposure.openings[190]["below"]
    by_points = Line(180, ROOF)
    assert isinstance(by_angle, Line)
    for azimuth in (190, 215, 235):
        assert by_angle.getElevationAtAzimuth(azimuth) == pytest.approx(
            by_points.getElevationAtAzimuth(azimuth), abs=0.05
        )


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
    line = Line(180, ROOF)
    assert line.getElevationAtAzimuth(190) == pytest.approx(62)
    assert line.getElevationAtAzimuth(235) == pytest.approx(40)


@pytest.mark.parametrize(
    ("azimuth", "elevation", "expected"),
    [
        (20, 12, True),  # above the houses to the north
        (20, 8, False),
        (90, 28, True),  # due east, above the hedge (27.2° there)
        (90, 26, False),
        (180, 6, True),  # above the fields
        (240, 30, True),  # above the shed roof
        (240, 20, False),
        (300, 13, True),  # above the trees to the west
        (359.9, 13, True),  # full circle
        (359.9, 11, False),
    ],
)
def test_plant_full_circle(azimuth: float, elevation: float, expected: bool) -> None:
    """A plant: openings all around, including due east and west."""
    assert SunExposure(ROSE).isSunlit(azimuth, elevation) is expected


def test_hedge_across_east_is_symmetric() -> None:
    """A north-south hedge is highest due east, where it is closest."""
    hedge = SunExposure(ROSE).openings[45]["above"]
    assert hedge.getElevationAtAzimuth(90) == pytest.approx(27.24, abs=0.01)
    assert hedge.getElevationAtAzimuth(60) == pytest.approx(
        hedge.getElevationAtAzimuth(120)
    )


@pytest.mark.parametrize("azimuth", [60, 89.99, 90, 90.01, 100, 120])
def test_two_point_line_ignores_orientation(azimuth: float) -> None:
    """Two points describe the same edge, whatever the orientation.

    Includes directions exactly perpendicular to the orientation, where the
    old tangent-based formula broke down.
    """
    points = [{"azimuth": 60, "elevation": 10}, {"azimuth": 120, "elevation": 12}]
    expected = Line(90, points).getElevationAtAzimuth(azimuth)
    for orientation in (0, 45, 135, 180, 270):
        assert Line(orientation, points).getElevationAtAzimuth(
            azimuth
        ) == pytest.approx(expected, abs=1e-9)


def test_point_perpendicular_to_orientation() -> None:
    """A measured point exactly 90° from the orientation works."""
    points = [{"azimuth": 90, "elevation": 10}, {"azimuth": 120, "elevation": 12}]
    assert Line(0, points).getElevationAtAzimuth(100) == pytest.approx(
        Line(90, points).getElevationAtAzimuth(100), abs=1e-9
    )


@pytest.mark.parametrize(
    "make",
    [
        # two points at the same azimuth: the edge would look vertical
        lambda: Line(
            0, [{"azimuth": 50, "elevation": 10}, {"azimuth": 50, "elevation": 20}]
        ),
        # the same point twice
        lambda: Line(
            0, [{"azimuth": 50, "elevation": 10}, {"azimuth": 50, "elevation": 10}]
        ),
        # an edge parallel to the wall, seen exactly along the wall
        lambda: HLine(0, elevation=10, azimuth=90),
    ],
)
def test_impossible_edges_are_rejected(make) -> None:
    """Points that don't describe a visible edge raise ValueError."""
    with pytest.raises(ValueError):
        make()


@pytest.mark.parametrize(
    ("elevation", "expected"), [(-30, False), (0, False), (1, True)]
)
def test_opening_without_limits_needs_sun_above_horizon(
    elevation: float, expected: bool
) -> None:
    """Without `above`, the horizon is the lower limit."""
    window = SunExposure(
        {"orientation": 180, "openings": [{"azimuth": 120}, {"azimuth": 240}]}
    )
    assert window.isSunlit(180, elevation) is expected
