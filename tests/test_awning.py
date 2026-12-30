"""Tests for the awning geometry (awning.py, placement.py), without Home Assistant."""

from __future__ import annotations

import math

import pytest

from custom_components.sun_exposure.awning import (
    MIN_GAIN,
    STRATEGY_ARMS_FIRST,
    STRATEGY_VALANCE_FIRST,
    AreaTarget,
    Awning,
    AwningResult,
    AwningShade,
    EdgePoint,
    WindowTarget,
    check_polygon,
    grid,
    polygon_area,
)
from custom_components.sun_exposure.awning_manager import facades_of
from custom_components.sun_exposure.exposure import SunExposure
from custom_components.sun_exposure.placement import Facade, related

SOUTH = Facade("South", 180)
VIEW = [{"azimuth": 90}, {"azimuth": 270}]


def awning(
    facade: Facade = SOUTH,
    offset: float = 0.0,
    level: float = 0.0,
    width: float = 4.0,
    edge: list[EdgePoint] | None = None,
    valance_drop: float = 0.0,
    name: str = "Awning",
) -> Awning:
    """A terrace awning: cassette 2.6 m, 3 m out with its edge at 2.0 m."""
    return Awning(
        name,
        facade,
        offset=offset,
        level=level,
        width=width,
        mount_height=2.6,
        valance_height=0.2,
        edge=edge or [EdgePoint(100, 3.0, 2.0)],
        valance_drop=valance_drop,
    )


def window(
    name: str = "Window",
    facade: Facade = SOUTH,
    offset: float = 0.0,
    level: float = 0.0,
    orientation: float = 180,
    setback: float = 0.0,
    depth: float = 0.0,
) -> WindowTarget:
    """A window 1.2 m wide, glass from 0.4 to 2.2 m above its floor."""
    exposure = SunExposure(
        {
            "orientation": orientation,
            "openings": [{"azimuth": orientation - 90}, {"azimuth": orientation + 90}],
            "glass_height": 1.8,
            "sill_height": 0.4,
        }
    )
    exposure.set_room(depth, 0.0)
    return WindowTarget(
        name,
        exposure,
        facade,
        offset=offset,
        setback=setback,
        level=level,
        glass_width=1.2,
    )


def table(corners=((-1.0, 1.0), (1.0, 1.0), (1.0, 2.5), (-1.0, 2.5)), **kwargs):
    """A table 2 x 1.5 m, 0.75 m high, 1 to 2.5 m out."""
    return AreaTarget("Table", SOUTH, level=0.0, height=0.75, corners=corners, **kwargs)


def shade(awnings, targets, links) -> AwningShade:
    return AwningShade(
        {a.name: a for a in awnings}, {t.name: t for t in targets}, links
    )


# --- the edge ---------------------------------------------------------------


def test_edge_is_linear_between_measured_positions():
    sagging = awning(edge=[EdgePoint(50, 1.6, 2.2), EdgePoint(100, 3.0, 1.9)])
    assert sagging.edge_at(0) == (0.0, 2.4)  # below the cassette by the valance
    assert sagging.edge_at(25) == pytest.approx((0.8, 2.3))
    assert sagging.edge_at(50) == pytest.approx((1.6, 2.2))
    assert sagging.edge_at(75) == pytest.approx((2.3, 2.05))
    assert sagging.edge_at(120) == pytest.approx((3.0, 1.9))


@pytest.mark.parametrize(
    ("edge", "drop", "message"),
    [
        ([EdgePoint(80, 2.5, 2.0)], 0, "fully extended"),
        ([EdgePoint(50, 2.0, 2.2), EdgePoint(100, 1.8, 2.0)], 0, "further out"),
        ([EdgePoint(50, 1.5, 1.9), EdgePoint(100, 3.0, 2.1)], 0, "must not rise"),
        ([EdgePoint(100, 3.0, 2.5)], 0, "must not rise"),
        ([EdgePoint(100, 3.0, 0.3)], 0.5, "below the ground"),
    ],
)
def test_impossible_edges_are_refused(edge, drop, message):
    with pytest.raises(ValueError, match=message):
        awning(edge=edge, valance_drop=drop)


# --- the clear-sky extension -------------------------------------------------


def closed_form(height: float, elevation: float) -> float:
    """The position at which the edge (2.4 m at 0 %, 2.0 m at 3 m out) is
    seen from a point on the wall at `height` with the sun straight out."""
    tan_e = math.tan(math.radians(elevation))
    # edge(p) = 2.4 - 0.004 p is seen at height + 0.03 p tan_e
    return (2.4 - height) / (0.004 + 0.03 * tan_e)


@pytest.mark.parametrize("elevation", [35, 40, 50])
def test_straight_out_matches_the_closed_form(elevation):
    target = window()
    result = shade([awning()], [target], {"Awning": ["Window"]}).clear_sky(
        180, elevation
    )
    lowest = min(point.height for point in target.points)  # the lowest sample row
    expected = closed_form(lowest, elevation)
    assert result.awnings["Awning"].extension == pytest.approx(expected, abs=0.5)
    assert result.awnings["Awning"].extension >= expected - 1e-6  # the safe side
    assert result.awnings["Awning"].deciding == "Window"


def test_no_sun_on_the_target_needs_nothing():
    calc = shade([awning()], [window()], {"Awning": ["Window"]})
    assert calc.clear_sky(0, 30).awnings["Awning"].extension == 0  # behind the wall
    assert calc.clear_sky(180, -2).awnings["Awning"].extension == 0  # night


def test_depth_leaves_the_lower_glass_alone():
    """With a depth, only the upper glass lets the sun in too far."""
    deep = shade([awning()], [window(depth=1.5)], {"Awning": ["Window"]})
    none = shade([awning()], [window(depth=0)], {"Awning": ["Window"]})
    assert (
        0
        < deep.clear_sky(180, 40).awnings["Awning"].extension
        < (none.clear_sky(180, 40).awnings["Awning"].extension)
    )


def test_low_sun_is_insufficient_and_needs_full_extension():
    result = shade([awning()], [window()], {"Awning": ["Window"]}).clear_sky(180, 5)
    assert result.awnings["Awning"].extension == 100
    assert result.awnings["Awning"].insufficient == ["Window"]
    assert result.targets["Window"].insufficient


def test_sun_from_the_side_moves_the_shadow():
    """Sun from the west (to the right, looking out of a south wall): the
    window at the right end of the awning needs more than the one at the left."""
    left = window("Left", offset=-1.4)
    right_end = window("Right", offset=1.4)
    result = shade(
        [awning()], [left, right_end], {"Awning": ["Left", "Right"]}
    ).clear_sky(230, 40)
    targets = result.awnings["Awning"].targets
    assert targets.get("Right", 100) > targets["Left"]
    assert result.awnings["Awning"].deciding == "Right"
    assert result.awnings["Awning"].extension == max(targets.values())


def test_a_valance_matters_only_for_low_sun():
    motorised = awning(valance_drop=0.6)
    calc = shade([motorised], [window()], {"Awning": ["Window"]})
    high = calc.clear_sky(180, 50).awnings["Awning"]
    assert high.valance == 0 and 0 < high.extension < 100
    low = calc.clear_sky(180, 12).awnings["Awning"]
    assert low.extension == 100 and low.valance > 0


def test_valance_first_never_extends_further():
    motorised = awning(valance_drop=0.6)
    calc = shade([motorised], [window()], {"Awning": ["Window"]})
    for elevation in (15, 25, 35, 50):
        arms = calc.clear_sky(180, elevation, {"Awning": STRATEGY_ARMS_FIRST})
        valance = calc.clear_sky(180, elevation, {"Awning": STRATEGY_VALANCE_FIRST})
        assert valance.awnings["Awning"].extension <= arms.awnings["Awning"].extension
        assert valance.awnings["Awning"].valance == 100


def test_a_lowered_valance_hangs_in_front_of_the_cassette_with_the_awning_in():
    """In, the awning shades nothing, unless its motorised valance is down:
    then the valance hangs from the cassette, down by the fixed valance and
    the drop. A fixed valance has no drop to give."""
    motorised = awning(valance_drop=1.0)
    assert motorised.quads(0, 0) == []
    (valance,) = motorised.quads(0, 100)
    assert valance.corner[2] == pytest.approx(2.6 - 0.2 - 1.0)
    assert valance.v[2] == pytest.approx(1.2)
    assert awning().quads(0, 100) == []


def _under_a_roof(az, el, corners):
    """The awning with a 1 m motorised valance and a table under a roof
    behind it (the awning hangs from the roof's front), sun from the side."""
    item = awning(valance_drop=1.0)
    table_under = AreaTarget("Table", SOUTH, level=0.0, height=0.75, corners=corners)
    calc = shade([item], [table_under], {"Awning": ["Table"]})
    needing = table_under.needing(az, el)
    assert needing
    sun = _sun(az, el)

    def shaded(setting):
        """The share of the table's sunlit part in shade at a setting."""
        hits = sum(
            item.shades(table_under.points[i].world, sun, *setting) for i in needing
        )
        return hits / len(needing)

    return calc, shaded


def test_the_valance_alone_when_further_out_the_sun_gets_past():
    """Low sun from the side, the table close behind the awning: fully out,
    the sun gets past the valance's end; in, with the valance down, it
    keeps it all off. Both strategies take that."""
    corners = ((-0.4, -1.5), (0.4, -1.5), (0.4, -1.1), (-0.4, -1.1))
    calc, shaded = _under_a_roof(225, 30, corners)
    assert shaded((100, 100)) < 0.5
    for strategy in (STRATEGY_ARMS_FIRST, STRATEGY_VALANCE_FIRST):
        result = calc.clear_sky(225, 30, {"Awning": strategy}).awnings["Awning"]
        assert (result.extension, result.valance) == (0, 100)
        assert not result.insufficient
        assert result.helps
        assert shaded((0, 100)) == 1


def test_arms_first_brings_the_arms_back_in_on_the_grid():
    """Fully out isn't enough, a little out with the valance down is: arms
    first takes the least of the grid's positions that does, not a few %
    less."""
    corners = ((-0.4, -2.0), (0.4, -2.0), (0.4, -1.6), (-0.4, -1.6))
    calc, shaded = _under_a_roof(215, 15, corners)
    assert shaded((100, 100)) < 0.5
    result = calc.clear_sky(215, 15).awnings["Awning"]
    assert not result.insufficient
    assert result.valance == 100
    assert 0 < result.extension < 100
    assert result.extension % 5 == 0
    assert shaded((result.extension, 100)) == 1
    assert shaded((result.extension - 5, 100)) < 1


def test_not_enough_takes_the_setting_that_shades_the_most():
    """No setting keeps the sun off the whole table: the awning takes the
    one that shades the most, here part way out with the valance down,
    clearly more than fully out."""
    corners = ((-1.5, -2.5), (1.5, -2.5), (1.5, -0.5), (-1.5, -0.5))
    calc, shaded = _under_a_roof(230, 25, corners)
    result = calc.clear_sky(230, 25).awnings["Awning"]
    assert result.insufficient == ["Table"]
    setting = (result.extension, result.valance)
    assert setting != (100, 100)
    assert shaded(setting) >= shaded((100, 100)) + 0.05
    assert shaded(setting) >= shaded((0, 100))


def test_out_of_reach_is_not_enough():
    """Low sun gets in under the awning at every position: the table isn't
    reached at all, and is reported as not enough, not as needing nothing.
    Out of the sun, or switched off, it isn't."""
    calc = shade([awning()], [table()], {"Awning": ["Table"]})
    result = calc.clear_sky(180, 5)
    assert result.targets["Table"].needing
    assert result.awnings["Awning"].gains["Table"] == 0
    assert result.awnings["Awning"].insufficient == ["Table"]
    assert result.awnings["Awning"].extension == 0
    assert not calc.clear_sky(0, 5).awnings["Awning"].insufficient
    off = shade([awning()], [table(active=False)], {"Awning": ["Table"]})
    assert not off.clear_sky(180, 5).awnings["Awning"].insufficient


def test_needed_with_the_valance_alone():
    """Extension 0 with the valance down is still the awning at work."""
    assert AwningResult(extension=0, valance=100, gains={"Table": 1.0}).helps
    assert not AwningResult(extension=0, valance=0, gains={"Table": 1.0}).helps


def test_both_strategies_shade_the_window_fully():
    motorised = awning(valance_drop=0.6)
    calc = shade([motorised], [window()], {"Awning": ["Window"]})
    for strategy in (STRATEGY_ARMS_FIRST, STRATEGY_VALANCE_FIRST):
        result = calc.clear_sky(180, 20, {"Awning": strategy}).awnings["Awning"]
        assert not result.insufficient
        position = {"Awning": (result.extension, result.valance)}
        assert calc.lit_top("Window", 180, 20, position) == 0


def test_a_window_under_two_awnings_is_shared():
    """Two awnings side by side, the window under both: each extends no
    further than alone, and together they shade it."""
    west = awning(offset=-1.5, width=3, name="West")
    east = awning(offset=1.5, width=3, name="East")
    target = window(offset=0)
    together = shade([west, east], [target], {"West": ["Window"], "East": ["Window"]})
    result = together.clear_sky(160, 40)
    for name, alone_awning in (("West", west), ("East", east)):
        alone = shade([alone_awning], [window()], {name: ["Window"]}).clear_sky(160, 40)
        assert result.awnings[name].extension <= alone.awnings[name].extension
    assert not result.targets["Window"].insufficient
    positions = {name: (r.extension, r.valance) for name, r in result.awnings.items()}
    needing = target.needing(160, 40)
    assert needing
    assert all(
        together._shaded("Window", target.points[i].world, _sun(160, 40), positions)
        for i in needing
    )


def _sun(azimuth, elevation):
    from custom_components.sun_exposure.awning import sun_vector

    return sun_vector(azimuth, elevation)


def test_required_share_picks_the_cheapest_points():
    full = shade([awning()], [table()], {"Awning": ["Table"]}).clear_sky(200, 45)
    half = shade([awning()], [table(required=0.5)], {"Awning": ["Table"]}).clear_sky(
        200, 45
    )
    assert 0 < half.awnings["Awning"].extension < full.awnings["Awning"].extension


def test_an_inactive_area_doesnt_count():
    result = shade([awning()], [table(active=False)], {"Awning": ["Table"]}).clear_sky(
        180, 45
    )
    assert result.awnings["Awning"].extension == 0


def test_window_and_area_at_the_same_time():
    calc = shade([awning()], [window(), table()], {"Awning": ["Window", "Table"]})
    result = calc.clear_sky(180, 45).awnings["Awning"]
    assert set(result.targets) == {"Window", "Table"}
    assert result.extension == max(result.targets.values())


def test_an_area_behind_a_hedge_needs_nothing():
    hedged = table(
        openings=[{"azimuth": 90, "above": [{"elevation": 60}]}, {"azimuth": 270}]
    )
    result = shade([awning()], [hedged], {"Awning": ["Table"]}).clear_sky(180, 45)
    assert result.awnings["Awning"].extension == 0
    assert not hedged.lit(180, 45)


def test_an_l_shaped_area():
    corners = [(-1.0, 1.0), (1.0, 1.0), (1.0, 2.5), (0.0, 2.5), (0.0, 1.8), (-1.0, 1.8)]
    area = table(corners=corners)
    assert polygon_area(corners) == pytest.approx(2.3)
    assert not any(x < 0 and y > 1.8 for x, y in grid(corners))  # the cut-out
    result = shade([awning()], [area], {"Awning": ["Table"]}).clear_sky(180, 45)
    assert 0 < result.awnings["Awning"].extension <= 100


@pytest.mark.parametrize(
    ("corners", "message"),
    [
        ([(0, 0), (1, 0)], "at least 3"),
        ([(0, 0), (1, 0), (2, 0)], "no area"),
        ([(0, 0), (1, 1), (1, 0), (0, 1)], "cross"),
    ],
)
def test_impossible_areas_are_refused(corners, message):
    with pytest.raises(ValueError, match=message):
        check_polygon(corners)


# --- placement --------------------------------------------------------------


def test_the_same_window_on_a_facade_placed_on_another():
    """A window given on a second facade (same wall, its reference point 2 m
    to the right) gives the same result as given on the awning's facade."""
    first = Facade("South", 180)
    # 2 m to the right looking out of a south wall is 2 m west
    second = Facade("South, west part", 180, origin=(-2.0, 0.0), placed_on="South")
    on_first = window(facade=first, offset=2.5)
    on_second = window(facade=second, offset=0.5)
    a = awning(facade=first, offset=2.0)
    one = shade([a], [on_first], {"Awning": ["Window"]}).clear_sky(200, 40)
    two = shade([a], [on_second], {"Awning": ["Window"]}).clear_sky(200, 40)
    assert one.awnings["Awning"].extension == two.awnings["Awning"].extension > 0


def test_facades_not_placed_on_each_other_cant_be_related():
    other = Facade("West", 270)
    with pytest.raises(ValueError, match="place one facade on the other"):
        shade(
            [awning()], [window(facade=other, orientation=200)], {"Awning": ["Window"]}
        )


def _facade(name, orientation, **kwargs):
    return {"kind": "facade", "name": name, "orientation": orientation, **kwargs}


def test_a_facade_placed_on_another():
    """Placed on another facade, a facade's reference point is offset and
    out from that one's, in that one's directions: on a wall facing SSE,
    1 m to the right and 2.5 m out is 0.03 east and 2.69 south."""
    facades = facades_of(
        [
            _facade("Wall", 157.5),
            _facade(
                "Patio roof",
                157.5,
                placed={"facade": "Wall", "offset": 1.0, "out": 2.5},
            ),
        ]
    )
    roof = facades["Patio roof"]
    assert roof.origin == pytest.approx((0.0328, -2.6924), abs=1e-4)
    assert roof.plan == facades["Wall"].plan == "Wall"  # the wall's ground plan
    # A point given on the roof is the same point given on the wall
    on_roof = roof.point(0.5, 1.0, 2.0)
    on_wall = facades["Wall"].point(1.5, 3.5, 2.0)
    assert on_roof == pytest.approx(on_wall)


def test_facades_placed_on_one_without_an_origin_are_related():
    """A chain of placements makes one ground plan, also without origins;
    a facade outside it can't be related to them."""
    facades = facades_of(
        [
            _facade("South", 180),
            _facade("Roof", 180, placed={"facade": "South", "out": 2.0}),
            _facade("Beam", 180, placed={"facade": "Roof", "offset": -1.0}),
            _facade("West", 270),
        ]
    )
    assert facades["Roof"].origin == pytest.approx((0.0, -2.0))
    assert facades["Beam"].origin == pytest.approx((1.0, -2.0))  # right = west
    assert related(facades["South"], facades["Beam"])
    assert related(facades["Roof"], facades["Beam"])
    assert not related(facades["West"], facades["Roof"])


def test_a_placement_that_cant_be_followed_counts_as_none():
    """Placed on a facade that doesn't exist, or in a loop: not placed."""
    facades = facades_of(
        [
            _facade("Lost", 180, placed={"facade": "Nowhere", "out": 2.0}),
            _facade("A", 180, placed={"facade": "B"}),
            _facade("B", 180, placed={"facade": "A"}),
        ]
    )
    assert facades["Lost"].origin == (0.0, 0.0) and facades["Lost"].plan == "Lost"
    assert {facades["A"].plan, facades["B"].plan} <= {"A", "B"}


def test_an_awning_on_a_placed_facade_shades_the_window_behind():
    """An awning hanging from a patio roof (its own facade, placed 1 m out
    from the wall) shades the window on the wall, as one on the wall's own
    ground plan, 1 m out, does."""
    placed = facades_of(
        [
            _facade("South", 180),
            _facade("Roof", 180, placed={"facade": "South", "out": 1.0}),
        ]
    )
    assert placed["Roof"].origin == pytest.approx((0.0, -1.0))
    assert placed["Roof"].plan == "South"
    links = {"Awning": ["Window"]}
    one = shade(
        [awning(facade=placed["Roof"])], [window(facade=placed["South"])], links
    ).clear_sky(180, 50)
    assert one.awnings["Awning"].extension > 0


def test_a_terrace_in_a_corner():
    """The documented example of two facades at 90°: East placed on South at
    the inner corner. Each window is under its own wall's awning, the
    Kitchen can't be under South's (it faces away), and the table shares
    both."""
    from custom_components.sun_exposure.awning import check_layout
    from custom_components.sun_exposure.awning_manager import area_of, awning_of
    from docs.awning_figures import _window
    from tests.const import (
        CORNER_EAST,
        CORNER_EAST_AWNING,
        CORNER_KITCHEN,
        CORNER_LIVING_ROOM,
        CORNER_SOUTH,
        CORNER_SOUTH_AWNING,
        CORNER_TABLE,
    )

    facades = facades_of([CORNER_SOUTH, CORNER_EAST])
    assert facades["East"].origin == pytest.approx((0.0, 0.0))
    assert related(facades["South"], facades["East"])
    south = awning_of(CORNER_SOUTH_AWNING, facades["South"])
    east = awning_of(CORNER_EAST_AWNING, facades["East"])
    living = _window(CORNER_LIVING_ROOM, facades["South"])
    kitchen = _window(CORNER_KITCHEN, facades["East"])
    table = area_of(CORNER_TABLE, facades["South"])
    with pytest.raises(ValueError, match="faces away"):
        check_layout(south, kitchen)
    # The table's corner nearest the house, 1 m east of the corner and 1 m
    # out from South, is on East 1 m to the right (south) and 1 m out
    near = facades["East"].local(facades["South"].point(-1, 1, 0))
    assert near[:2] == pytest.approx((1.0, 1.0))
    calc = shade(
        [south, east],
        [living, kitchen, table],
        {"South Awning": ["Living Room", "Table"], "East Awning": ["Kitchen", "Table"]},
    )
    # Mid-morning: both awnings take a part of the table
    result = calc.clear_sky(140, 45)
    assert set(result.targets["Table"].by) == {"South Awning", "East Awning"}
    # Afternoon: the sun is behind the east-facing wall, the Kitchen needs none
    assert result.awnings["East Awning"].targets.get("Kitchen", 0) > 0
    assert calc.clear_sky(200, 55).targets["Kitchen"].needing == 0


def test_a_window_facing_away_is_refused():
    with pytest.raises(ValueError, match="faces away"):
        shade([awning()], [window(orientation=0)], {"Awning": ["Window"]})


def test_levels_move_everything_together():
    """Upstairs: window and awning 2.8 m higher give the same result."""
    ground = shade([awning()], [window()], {"Awning": ["Window"]}).clear_sky(180, 40)
    upstairs = shade(
        [awning(level=2.8)], [window(level=2.8)], {"Awning": ["Window"]}
    ).clear_sky(180, 40)
    assert ground.awnings["Awning"].extension == upstairs.awnings["Awning"].extension


def test_a_terrace_a_step_down():
    """The awning's ground 0.15 m below the floor: its edge is 0.15 m lower,
    so it needs less extension than on the floor's level."""
    level = shade([awning()], [window()], {"Awning": ["Window"]}).clear_sky(180, 40)
    lower = shade([awning(level=-0.15)], [window()], {"Awning": ["Window"]}).clear_sky(
        180, 40
    )
    assert lower.awnings["Awning"].extension < level.awnings["Awning"].extension


def test_a_set_back_window_needs_less():
    flush = shade([awning()], [window()], {"Awning": ["Window"]}).clear_sky(180, 40)
    back = shade([awning()], [window(setback=0.3)], {"Awning": ["Window"]}).clear_sky(
        180, 40
    )
    assert back.awnings["Awning"].extension < flush.awnings["Awning"].extension


# --- live -------------------------------------------------------------------


def test_lit_top_matches_the_shadow_line():
    calc = shade([awning()], [window()], {"Awning": ["Window"]})
    top = calc.lit_top("Window", 180, 40, {"Awning": (30, 0)})
    # edge at 30 %: 0.9 m out, 2.28 m high; its shadow on the wall
    expected = 2.28 - 0.9 * math.tan(math.radians(40)) - 0.4
    assert top == pytest.approx(expected, abs=0.01)
    assert calc.lit_top("Window", 180, 40, {}) is None  # position unknown: none


def test_lit_top_takes_the_worst_column():
    """Sun from the side: one end of the glass gets more shade; the top of
    the lit glass is that of the column that gets the least."""
    narrow = awning(width=1.6)
    calc = shade([narrow], [window()], {"Awning": ["Window"]})
    top = calc.lit_top("Window", 230, 40, {"Awning": (100, 0)})
    straight = calc.lit_top("Window", 180, 40, {"Awning": (100, 0)})
    assert top > straight


def _gap(allowed: float = 0.0):
    """A window behind two awnings with a 20 cm gap in front of its middle."""
    target = window()
    target.allow(allowed)
    left = awning(offset=-1.1, width=2.0, name="Left")
    right = awning(offset=1.1, width=2.0, name="Right")
    return shade([left, right], [target], {"Left": ["Window"], "Right": ["Window"]})


def test_a_gap_between_awnings_lights_a_strip():
    """Without a tolerance, the strip of sun through the gap lets the sun
    to the top of the glass, and the awnings can't shade the window
    enough: both go fully out."""
    calc = _gap()
    out = {"Left": (100, 0), "Right": (100, 0)}
    assert calc.lit_top("Window", 180, 40, out) == pytest.approx(
        calc.targets["Window"].glass
    )
    result = calc.clear_sky(180, 40)
    assert result.targets["Window"].insufficient
    assert result.awnings["Left"].extension == 100
    assert result.awnings["Right"].extension == 100


def test_sun_allowed_on_the_glass_ignores_the_gap():
    """With 20 % allowed, the strip is ignored: the lit glass ends where the
    awnings' shadow does, and they extend only as far as needed."""
    calc = _gap(0.2)
    out = {"Left": (100, 0), "Right": (100, 0)}
    single = shade([awning()], [window()], {"Awning": ["Window"]})
    assert calc.lit_top("Window", 180, 40, out) == pytest.approx(
        single.lit_top("Window", 180, 40, {"Awning": (100, 0)}), abs=0.02
    )
    result = calc.clear_sky(180, 40)
    assert not result.targets["Window"].insufficient
    assert 0 < result.awnings["Left"].extension < 100
    assert 0 < result.awnings["Right"].extension < 100


def test_sun_allowed_is_a_share_of_the_width():
    """Less allowed than the strip is wide (2 of 12 columns): still lit."""
    calc = _gap(0.1)
    out = {"Left": (100, 0), "Right": (100, 0)}
    assert calc.lit_top("Window", 180, 40, out) == pytest.approx(
        calc.targets["Window"].glass
    )


def test_open_limit_with_awning():
    target = window(depth=1.0)
    calc = shade([awning()], [target], {"Awning": ["Window"]})
    without = target.exposure.open_limit(180, 40)
    out = target.exposure.open_limit(
        180, 40, lit_top=calc.lit_top("Window", 180, 40, {"Awning": (100, 0)})
    )
    assert without < 100
    assert out == 100  # fully out, the awning keeps the sun within the depth


def test_open_limit_with_all_the_glass_shaded():
    """Without a depth the sill is above the allowed height; if the awning
    shades all the glass, no sun gets in, so the blind may stay open."""
    target = window()
    calc = shade([awning()], [target], {"Awning": ["Window"]})
    top = calc.lit_top("Window", 180, 70, {"Awning": (100, 0)})
    assert top == 0
    assert target.exposure.open_limit(180, 70) == 0
    assert target.exposure.open_limit(180, 70, lit_top=top) == 100


def test_shade_on_an_area():
    calc = shade([awning()], [table()], {"Awning": ["Table"]})
    assert calc.shade("Table", 180, 70, {}) == 0
    assert calc.shade("Table", 180, 70, {"Awning": (100, 0)}) == 100
    assert 0 < calc.shade("Table", 180, 70, {"Awning": (80, 0)}) < 100
    # at 45° the sun gets under the front bar onto the far edge of the table
    assert 0 < calc.shade("Table", 180, 45, {"Awning": (100, 0)}) < 100
    assert calc.shade("Table", 0, 45, {}) == 100  # sun behind the house


# --- ahead of time and the preview ------------------------------------------


@pytest.mark.parametrize(
    ("azimuth", "elevation"), [(180, 45), (200, 30), (150, 15), (100, 20), (0, 30)]
)
def test_needed_is_what_the_clear_sky_result_says(azimuth, elevation):
    """needed() (for the calendar) says what the clear-sky result says,
    with every area counted as active."""
    calc = shade(
        [awning()], [window(), table(active=False)], {"Awning": ["Window", "Table"]}
    )
    expected = calc.clear_sky(azimuth, elevation, all_active=True)
    assert calc.needed("Awning", azimuth, elevation) == (
        expected.awnings["Awning"].helps
    )


def test_needed_ignores_tiny_gains():
    """A table that sticks out beside the awning: fully out, it shades only
    the strip under its end. The extension says 100, but under 10 % of the
    sunlit table isn't worth it."""
    beside = table(corners=((1.8, 1.0), (4.0, 1.0), (4.0, 2.5), (1.8, 2.5)))
    calc = shade([awning()], [beside], {"Awning": ["Table"]})
    result = calc.clear_sky(180, 60).awnings["Awning"]
    assert result.extension == 100
    assert 0 < result.gains["Table"] < MIN_GAIN
    assert not result.helps
    assert not calc.needed("Awning", 180, 60)
    # A little further under the awning, it is worth it
    under = table(corners=((1.5, 1.0), (4.0, 1.0), (4.0, 2.5), (1.5, 2.5)))
    calc = shade([awning()], [under], {"Awning": ["Table"]})
    result = calc.clear_sky(180, 60).awnings["Awning"]
    assert result.gains["Table"] >= MIN_GAIN
    assert calc.needed("Awning", 180, 60)


def test_least_shade_worth_extending_is_the_awnings():
    """min_gain per awning: 0 makes it needed whenever it extends."""
    beside = table(corners=((1.8, 1.0), (4.0, 1.0), (4.0, 2.5), (1.8, 2.5)))
    eager = awning()
    eager.min_gain = 0.0
    calc = shade([eager], [beside], {"Awning": ["Table"]})
    assert calc.needed("Awning", 180, 60)
    eager.min_gain = 0.5
    assert not calc.needed("Awning", 180, 60)


def test_one_target_with_a_gain_is_enough():
    """The awning shades the window well and the table beside it hardly:
    needed, for the window."""
    beside = table(corners=((1.8, 1.0), (4.0, 1.0), (4.0, 2.5), (1.8, 2.5)))
    calc = shade([awning()], [window(), beside], {"Awning": ["Window", "Table"]})
    result = calc.clear_sky(180, 40).awnings["Awning"]
    assert result.gains["Window"] >= MIN_GAIN
    assert result.helps


def test_needed_counts_inactive_areas():
    calc = shade([awning()], [table(active=False)], {"Awning": ["Table"]})
    assert calc.clear_sky(180, 45).awnings["Awning"].extension == 0
    assert calc.needed("Awning", 180, 45)
    assert not calc.needed("Awning", 180, -5)


def test_shadow_straight_out():
    """Sun straight out at 45°: the shadow on the ground ends the edge's
    height (2 m) closer to the wall than the edge (3 m out), and is as wide
    as the awning."""
    from custom_components.sun_exposure.awning_preview import shadow

    shapes = shadow(awning(), (100, 0), (180, 45), 0.0)
    assert len(shapes) == 2  # the valance's and the fabric's
    offsets = [offset for shape in shapes for offset, _ in shape]
    outs = [out for shape in shapes for _, out in shape]
    assert min(offsets) == pytest.approx(-2.0)
    assert max(offsets) == pytest.approx(2.0)
    assert max(outs) == pytest.approx(1.0)
    assert shadow(awning(), (0, 0), (180, 45), 0.0) == []
    assert shadow(awning(), (100, 0), (180, -1), 0.0) == []


def test_render_awning():
    """The preview is SVG with both views; the table is partly in shade
    with the awning out and a high sun."""
    from xml.etree import ElementTree

    from custom_components.sun_exposure.awning_preview import render_awning

    calc = shade([awning()], [window(), table()], {"Awning": ["Window", "Table"]})
    body = render_awning(
        awning(),
        list(calc.targets.values()),
        position=(100, 0),
        clear=(80, 0),
        sun=(180, 60),
        caption="noon",
    )
    ElementTree.fromstring(body)
    assert "From above" in body
    assert "From the side, through the middle" in body
    assert 'class="pshade"' in body
    assert 'class="awclear"' in body
    assert "out 100 %" in body
    unknown = render_awning(
        awning(), [], position=None, clear=None, sun=(180, -5), caption=""
    )
    assert "position unknown" in unknown
    assert "sun below the horizon" in unknown
    assert 'class="shadow' not in unknown


def _plan_frame_and_shadow(body: str):
    """The top view's frame (its clip rectangle) and its shadow's points."""
    from xml.etree import ElementTree

    ns = {"s": "http://www.w3.org/2000/svg"}
    root = ElementTree.fromstring(body)
    rect = root.find(".//s:clipPath[@id='plan']/s:rect", ns)
    frame = [float(rect.get(k)) for k in ("x", "y", "width", "height")]
    points = [
        tuple(float(v) for v in pair.split(","))
        for polygon in root.iterfind(".//s:polygon[@class='shadowpart']", ns)
        for pair in polygon.get("points").split()
    ]
    return frame, points


def _beside_the_awning(body: str) -> tuple[float, float]:
    """The space in the top view left and right of the awning, in pixels."""
    from xml.etree import ElementTree

    ns = {"s": "http://www.w3.org/2000/svg"}
    (x, _, width, _), _ = _plan_frame_and_shadow(body)
    rect = ElementTree.fromstring(body).find(".//s:rect[@class='awtop']", ns)
    left = float(rect.get("x"))
    return left - x, x + width - left - float(rect.get("width"))


def test_preview_widens_on_the_shadows_side():
    """Morning sun from the left looking out: the shadow falls to the
    right, and the view widens to the right only. Evening sun the other way
    round. Straight out, there is nothing to widen."""
    from custom_components.sun_exposure.awning_preview import render_awning

    calc = shade([awning()], [window(), table()], {"Awning": ["Window", "Table"]})
    targets = list(calc.targets.values())

    def render(sun, position=(100, 0)):
        return render_awning(awning(), targets, position=position, clear=None, sun=sun)

    # The facade faces south (180°): sun at 120° is on the left looking out
    left, right = _beside_the_awning(render((120, 20)))
    assert right > 3 * left
    left, right = _beside_the_awning(render((240, 20)))
    assert left > 3 * right
    assert (
        _plan_frame_and_shadow(render((180, 60)))[0]
        == _plan_frame_and_shadow(render((180, 60), position=None))[0]
    )


def test_side_view_says_when_the_shadow_falls_beside_the_awning():
    """Low sun from the side: the shadow of the middle falls beyond the
    awning's end, and the side view's title says so; with the sun
    straight out, or a little to the side, or no shadow drawn (the awning
    in, or where it is not known), it doesn't."""
    from custom_components.sun_exposure.awning_preview import render_awning

    calc = shade([awning()], [window(), table()], {"Awning": ["Window", "Table"]})
    targets = list(calc.targets.values())

    def title(sun, position=(100, 0)):
        body = render_awning(awning(), targets, position=position, clear=None, sun=sun)
        return "the shadow falls beside it" in body

    assert title((110, 20))
    assert title((250, 20))
    # No shadow drawn: nothing to say
    assert not title((110, 20), position=None)
    assert not title((110, 20), position=(0, 0))
    assert not title((180, 60))
    assert not title((200, 50))
    assert not title((110, -5))
    # A lowered valance hangs lower: its shadow shifts less
    motorised = awning(valance_drop=1.0)

    def lowered(drop):
        body = render_awning(
            motorised, targets, position=(100, drop), clear=None, sun=(110, 35)
        )
        return "the shadow falls beside it" in body

    assert lowered(0)
    assert not lowered(100)


def test_preview_does_not_widen_for_a_shadow_on_the_wall():
    """Low sun in front, a little from the side: the shadow is thrown back
    behind the wall's face, onto the wall, and cut off; the view doesn't
    widen for it."""
    from custom_components.sun_exposure.awning_preview import render_awning

    calc = shade([awning()], [window(), table()], {"Awning": ["Window", "Table"]})
    targets = list(calc.targets.values())
    for sun in ((210, 8), (150, 8)):
        body = render_awning(awning(), targets, position=(100, 0), clear=None, sun=sun)
        none = render_awning(awning(), targets, position=None, clear=None, sun=sun)
        assert _plan_frame_and_shadow(body)[0] == _plan_frame_and_shadow(none)[0]


def test_preview_widens_only_so_far():
    """Sun just above the horizon: the shadow is tens of metres long; the
    view stops two widths beyond each end, so the awning stays readable:
    at least a fifth of the view (4 m of 4 + 2 x 8 m)."""
    from xml.etree import ElementTree

    from custom_components.sun_exposure.awning_preview import render_awning

    ns = {"s": "http://www.w3.org/2000/svg"}
    body = render_awning(awning(), [], position=(100, 0), clear=None, sun=(110, 2))
    root = ElementTree.fromstring(body)
    (x, _, width, _), points = _plan_frame_and_shadow(body)
    assert max(px for px, _ in points) > x + width or min(px for px, _ in points) < x
    drawn = float(root.find(".//s:rect[@class='awtop']", ns).get("width"))
    assert drawn >= width / 5 - 0.5


def test_preview_draws_the_house_wall_behind_a_balcony_awning():
    """An awning on a balcony's posts, 1.4 m in front of the wall with the
    window: the house wall is drawn 1.4 m behind the cassette, which hangs
    from a post; on its own facade the wall is at the cassette."""
    from custom_components.sun_exposure.awning_preview import render_awning, wall_out

    wall = Facade("South", 180)
    balcony = Facade("Balcony", 180, (0.0, -1.4), "South")  # south: out is -north
    hung = awning(facade=balcony)
    glass = window(facade=wall)
    assert wall_out(hung, [glass]) == pytest.approx(-1.4)
    assert wall_out(hung, []) == 0.0
    assert wall_out(awning(), [window()]) == 0.0
    # a target on another wall doesn't move it
    east = Facade("East", 90, (5.0, 0.0), "South")
    assert wall_out(hung, [window(facade=east, orientation=90)]) == 0.0
    calc = shade([hung], [glass], {"Awning": ["Window"]})
    body = render_awning(
        hung, list(calc.targets.values()), position=(100, 0), clear=None, sun=(180, 30)
    )
    assert 'class="post"' in body
    assert 'class="shadow"' in body
    plain = render_awning(
        awning(), [window()], position=(100, 0), clear=None, sun=(180, 30)
    )
    assert 'class="post"' not in plain
