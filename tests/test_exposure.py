"""Tests for the sun exposure geometry."""

import pytest

from custom_components.sun_exposure.exposure import (
    Horizon,
    HorizontalEdge,
    InclinedEdge,
    Opening,
    SunExposure,
)

from .const import FOREST, LIVING_ROOM, LIVING_ROOM_RELATIVE, ROOF, ROSE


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
    assert SunExposure(LIVING_ROOM).is_sunlit(azimuth, elevation) is expected


def test_limit_types() -> None:
    """Openings are parsed into the right limit types."""
    exposure = SunExposure(LIVING_ROOM)
    assert isinstance(exposure.opening_at(120).above, Horizon)
    assert isinstance(exposure.opening_at(120).below, HorizontalEdge)
    assert isinstance(exposure.opening_at(190).below, InclinedEdge)
    assert isinstance(exposure.opening_at(205).above, InclinedEdge)
    # The last entry only marks the end: no limits, and no opening at 240°.
    assert exposure.openings[-1] == Opening(start=240)
    assert exposure.opening_at(240) is None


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
    by_angle = exposure.opening_at(190).below
    by_points = InclinedEdge(180, ROOF)
    assert isinstance(by_angle, InclinedEdge)
    for azimuth in (190, 215, 235):
        assert by_angle.elevation_at(azimuth) == pytest.approx(
            by_points.elevation_at(azimuth), abs=0.05
        )


def test_hline_is_highest_facing_the_window() -> None:
    """A horizontal line appears lower the further the sun is from the normal."""
    line = HorizontalEdge(180, elevation=50, azimuth=180)
    assert line.elevation_at(180) == pytest.approx(50)
    assert line.elevation_at(140) < 50
    assert line.elevation_at(140) == pytest.approx(line.elevation_at(220))


def test_line_passes_through_its_points() -> None:
    """A two-point line goes through both points."""
    line = InclinedEdge(180, ROOF)
    assert line.elevation_at(190) == pytest.approx(62)
    assert line.elevation_at(235) == pytest.approx(40)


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
    assert SunExposure(ROSE).is_sunlit(azimuth, elevation) is expected


def test_hedge_across_east_is_symmetric() -> None:
    """A north-south hedge is highest due east, where it is closest."""
    hedge = SunExposure(ROSE).opening_at(45).above
    assert hedge.elevation_at(90) == pytest.approx(27.24, abs=0.01)
    assert hedge.elevation_at(60) == pytest.approx(hedge.elevation_at(120))


@pytest.mark.parametrize("azimuth", [60, 89.99, 90, 90.01, 100, 120])
def test_two_point_line_ignores_orientation(azimuth: float) -> None:
    """Two points describe the same edge, whatever the orientation.

    Includes directions exactly perpendicular to the orientation, where the
    old tangent-based formula broke down.
    """
    points = [{"azimuth": 60, "elevation": 10}, {"azimuth": 120, "elevation": 12}]
    expected = InclinedEdge(90, points).elevation_at(azimuth)
    for orientation in (0, 45, 135, 180, 270):
        assert InclinedEdge(orientation, points).elevation_at(azimuth) == pytest.approx(
            expected, abs=1e-9
        )


def test_point_perpendicular_to_orientation() -> None:
    """A measured point exactly 90° from the orientation works."""
    points = [{"azimuth": 90, "elevation": 10}, {"azimuth": 120, "elevation": 12}]
    assert InclinedEdge(0, points).elevation_at(100) == pytest.approx(
        InclinedEdge(90, points).elevation_at(100), abs=1e-9
    )


@pytest.mark.parametrize(
    "make",
    [
        # two points at the same azimuth: the edge would look vertical
        lambda: InclinedEdge(
            0, [{"azimuth": 50, "elevation": 10}, {"azimuth": 50, "elevation": 20}]
        ),
        # the same point twice
        lambda: InclinedEdge(
            0, [{"azimuth": 50, "elevation": 10}, {"azimuth": 50, "elevation": 10}]
        ),
        # an edge parallel to the wall, seen exactly along the wall
        lambda: HorizontalEdge(0, elevation=10, azimuth=90),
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
    assert window.is_sunlit(180, elevation) is expected


def test_notes_change_nothing() -> None:
    """Notes on openings and points don't affect the geometry."""
    import copy

    noted = copy.deepcopy(LIVING_ROOM)
    noted["description"] = "with notes"
    for opening in noted["openings"]:
        opening["note"] = "an opening"
        for limit in ("above", "below"):
            for point in opening.get(limit) or []:
                point["note"] = "a point"
    plain, with_notes = SunExposure(LIVING_ROOM), SunExposure(noted)
    for azimuth in range(100, 260, 5):
        for elevation in range(0, 70, 5):
            assert plain.is_sunlit(azimuth, elevation) == with_notes.is_sunlit(
                azimuth, elevation
            )


def _north_window(starts: list[float]) -> dict:
    """A window facing north: a balcony, then open sky, then a house to the east."""
    a, b, c, d = starts
    return {
        "orientation": 0,
        "openings": [
            {"azimuth": a, "below": [{"azimuth": a + 30, "elevation": 40}]},
            {"azimuth": b},
            {
                "azimuth": c,
                "above": [
                    {"azimuth": c, "elevation": 20},
                    {"azimuth": d, "elevation": 10},
                ],
            },
            {"azimuth": d},
        ],
    }


NORTH_FORMS = {
    "negative": [-90, -20, 30, 90],
    "past 360": [270, 340, 390, 450],
}


@pytest.mark.parametrize("form", ["negative", "past 360"])
@pytest.mark.parametrize(
    ("azimuth", "elevation", "expected"),
    [
        (260, 10, False),  # behind the wall, to the west
        (280, 10, True),  # under the balcony
        (280, 60, False),  # above the balcony
        (350, 60, True),  # open sky, either side of north
        (0, 60, True),
        (10, 60, True),
        (360, 60, True),
        (40, 25, True),  # above the house
        (40, 5, False),  # behind the house
        (100, 30, False),  # behind the wall, to the east
    ],
)
def test_window_facing_north(
    form: str, azimuth: float, elevation: float, expected: bool
) -> None:
    """A view across north works, written below 0 or past 360."""
    window = SunExposure(_north_window(NORTH_FORMS[form]))
    assert window.is_sunlit(azimuth, elevation) is expected


def test_view_past_360_without_crossing_north() -> None:
    """A view written entirely past 360 is the same as its 0..360 form."""
    shifted = SunExposure(
        {"orientation": 90, "openings": [{"azimuth": 420}, {"azimuth": 480}]}
    )
    assert shifted.is_sunlit(90, 10) is True
    assert shifted.is_sunlit(50, 10) is False
    assert shifted.is_sunlit(130, 10) is False


def test_full_circle_starting_off_north() -> None:
    """A full circle may start anywhere, e.g. -90 to 270."""
    plant = SunExposure(
        {
            "orientation": 0,
            "openings": [
                {"azimuth": -90, "above": [{"elevation": 10}]},
                {"azimuth": 90, "above": [{"elevation": 30}]},
                {"azimuth": 270},
            ],
        }
    )
    assert plant.is_sunlit(300, 15) is True  # first opening, as -60
    assert plant.is_sunlit(180, 15) is False
    assert plant.is_sunlit(270, 15) is True  # the end wraps to the start (-90)


def test_span_over_360_is_rejected() -> None:
    """Openings can't cover more than a full circle."""
    with pytest.raises(ValueError, match="360"):
        SunExposure(
            {"orientation": 0, "openings": [{"azimuth": -10}, {"azimuth": 355}]}
        )


def _same_exposure(a: SunExposure, b: SunExposure) -> None:
    """Both give the same result for the sun anywhere in the sky."""
    for azimuth in range(0, 360, 2):
        for elevation in range(1, 90, 3):
            assert a.is_sunlit(azimuth, elevation) == b.is_sunlit(azimuth, elevation), (
                azimuth,
                elevation,
            )


def test_relative_azimuths() -> None:
    """Azimuths relative to the orientation give the same window."""
    relative = SunExposure(LIVING_ROOM_RELATIVE)
    assert [o.start for o in relative.openings] == [120, 190, 205, 240]
    _same_exposure(relative, SunExposure(LIVING_ROOM))


def test_relative_and_absolute_mixed() -> None:
    """Relative and absolute azimuths can be mixed, also with an angle."""
    mixed = {
        "orientation": 180,
        "openings": [
            {
                "azimuth": 120,
                "above": FOREST,
                "below": [{"relative_azimuth": 0, "elevation": 50}],
            },
            {
                "relative_azimuth": 10,
                "below": [{"relative_azimuth": 10, "elevation": 62, "angle": 19.64}],
            },
            {"azimuth": 240},
        ],
    }
    absolute = {
        "orientation": 180,
        "openings": [
            {
                "azimuth": 120,
                "above": FOREST,
                "below": [{"azimuth": 180, "elevation": 50}],
            },
            {
                "azimuth": 190,
                "below": [{"azimuth": 190, "elevation": 62, "angle": 19.64}],
            },
            {"azimuth": 240},
        ],
    }
    _same_exposure(SunExposure(mixed), SunExposure(absolute))


@pytest.mark.parametrize(("orientation", "starts"), [(0, (-90, 90)), (350, (260, 440))])
def test_relative_azimuths_across_north(orientation: float, starts: tuple) -> None:
    """Relative azimuths aren't wrapped: the view crosses north as it is."""
    exposure = SunExposure(
        {
            "orientation": orientation,
            "openings": [
                {
                    "relative_azimuth": -90,
                    "below": [{"relative_azimuth": 0, "elevation": 40}],
                },
                {"relative_azimuth": 90},
            ],
        }
    )
    assert [o.start for o in exposure.openings] == list(starts)
    assert exposure.is_sunlit(orientation + 20, 30)
    assert not exposure.is_sunlit(orientation + 20, 50)
    assert not exposure.is_sunlit(orientation + 180, 30)


def test_relative_azimuths_follow_the_orientation() -> None:
    """Turning the window turns relatively given openings and edges with it."""
    turned = SunExposure({**LIVING_ROOM_RELATIVE, "orientation": 200})
    original = SunExposure(LIVING_ROOM_RELATIVE)
    for azimuth in range(120, 240, 3):
        for elevation in range(1, 90, 3):
            assert turned.is_sunlit(azimuth + 20, elevation) == original.is_sunlit(
                azimuth, elevation
            )
