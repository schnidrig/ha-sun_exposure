"""Tests for tools/window_from_map.py: the geometry, without downloading anything."""

import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest

from custom_components.sun_exposure.exposure import (
    HorizontalEdge,
    InclinedEdge,
    SunExposure,
)

_PATH = Path(__file__).parent.parent / "tools" / "window_from_map.py"
_spec = importlib.util.spec_from_file_location("window_from_map", _PATH)
wfm = importlib.util.module_from_spec(_spec)
sys.modules["window_from_map"] = wfm
_spec.loader.exec_module(wfm)


def test_lv95_round_trip() -> None:
    """The approximate formulas agree with each other to well under a metre."""
    # swisstopo's example: 46°02'38.87" 8°43'49.79" -> 2 699 999.76 / 1 099 999.97
    e, n = wfm.wgs84_to_lv95(46 + 2 / 60 + 38.87 / 3600, 8 + 43 / 60 + 49.79 / 3600)
    assert e == pytest.approx(2699999.76, abs=1)
    assert n == pytest.approx(1099999.97, abs=1)
    lat, lon = wfm.lv95_to_wgs84(2655000, 1250000)
    assert wfm.wgs84_to_lv95(lat, lon) == pytest.approx((2655000, 1250000), abs=0.5)


def test_fit_recovers_an_inclined_edge() -> None:
    """A straight edge comes back as a line through the same great circle."""
    edge = InclinedEdge(
        240, [{"azimuth": 200, "elevation": 20}, {"azimuth": 260, "elevation": 10}]
    )
    az = np.arange(190.0, 280.0, 0.25)
    e = np.array([edge.elevation_at(a) for a in az])
    kind, params, err = wfm.fit(az, e, np.full_like(az, -90), np.full_like(az, 90))
    assert kind == "line"
    assert err < 0.01
    pts = wfm.points(kind, params, az[0], az[-1])
    again = InclinedEdge(240, pts)
    assert again.elevation_at(230) == pytest.approx(edge.elevation_at(230), abs=0.1)


def test_fit_prefers_a_horizontal_edge() -> None:
    """A balcony edge parallel to the wall is written as one point."""
    edge = HorizontalEdge(150, 150, 60)
    az = np.arange(80.0, 220.0, 0.25)
    e = np.array([edge.elevation_at(a) for a in az])
    kind, params, err = wfm.fit(
        az, e, np.full_like(az, -90), np.full_like(az, 90), False, 150
    )
    assert kind == "hline"
    assert wfm.points(kind, params, az[0], az[-1]) == [
        {"azimuth": 150.0, "elevation": 60.0}
    ]


def test_segment_keeps_a_horizontal_edge_before_a_corner() -> None:
    """Eaves parallel to the wall, then the roof's corner where the edge drops:
    the eaves stay one horizontal edge, even though a tilted line leaning into
    the corner would reach a little further within the tolerance."""
    eaves = HorizontalEdge(150, 150, 55)
    az = np.arange(90.0, 240.0, 0.25)
    e = np.array([eaves.elevation_at(a) for a in az])
    e = np.where(az > 228, e - (az - 228) * 3.0, e)  # past the corner
    sun = np.full_like(az, 0.0), np.full_like(az, 66.0)
    pieces = wfm.segment(az, e, *sun, 0.75, above=False, orientation=150)
    i, j, (kind, params, _) = pieces[0]
    assert kind == "hline"
    assert az[j] >= 228
    (point,) = wfm.points(kind, params, az[i], az[j])
    assert point["azimuth"] == 150.0
    assert point["elevation"] == pytest.approx(55.0, abs=0.75)


def test_loose_where_the_sun_never_is() -> None:
    """Below the sun's lowest elevation, the obstacle is followed loosely
    (for the previews): the error counts SUNLESS_SLACK times less."""
    az = np.arange(100.0, 200.0, 0.25)
    e = np.where(az < 150, 1.0, 8.0)  # a step, but only below the sun
    kind, params, err = wfm.fit(az, e, np.full_like(az, 10), np.full_like(az, 90))
    assert kind == "horizon"
    assert err == pytest.approx(3.5 / wfm.SUNLESS_SLACK)  # halfway: 4.5


def test_ray_box() -> None:
    assert wfm.ray_box(0, 0, 1, 0, -1, 2, -1, 1) == (0.0, 2.0)  # starts inside
    assert wfm.ray_box(-3, 0, 1, 0, -1, 2, -1, 1) == (2.0, 5.0)
    assert wfm.ray_box(-3, 5, 1, 0, -1, 2, -1, 1) is None


def _house() -> wfm.Building:
    """A house with its axis to the north: u north, v east."""
    b = wfm.Building(np.array([0.0, 0.0]), 0.0, 400.0, (-5.0, 5.0, -4.0, 4.0))
    b.boxes.append(wfm.Box(-6.0, 6.0, -5.0, 5.0, lambda v: 6.0 - 0.7 * abs(v)))
    b.boxes.append(wfm.slab_box(b, {"facing": 180, "depth": 1.0, "underside": 2.5}))
    return b


def test_walls_and_the_right_hand_side() -> None:
    b = _house()
    assert b.wall(185) == (180.0, "-u")
    assert b.wall(92) == (90.0, "+v")
    # a window in the south wall, 1 m to the right looking out (= west)
    win = wfm.place_window(
        b,
        {"name": "W", "facing": 180, "offset": 1, "width": 0.01, "bottom": 0, "top": 1},
    )
    u, v, _ = np.mean(win.points, axis=0)
    assert (u, v) == pytest.approx((-4.9, -1.0))
    assert win.orientation == 180


def test_overhead_balcony_and_roof() -> None:
    b = _house()
    # straight out of the south wall at the floor: the balcony edge, 1.1 m out
    el = b.overhead(-4.9, 0.0, 0.0, np.array([180.0]))[0]
    assert el == pytest.approx(math.degrees(math.atan2(2.5, 1.1)))
    # above the balcony: the roof edge, 1.1 m out, at 6 m
    el = b.overhead(-4.9, 0.0, 3.0, np.array([180.0]))[0]
    assert el == pytest.approx(math.degrees(math.atan2(3.0, 1.1)))
    # to the east, the eaves: 1 m beyond the wall, at 6 - 3.5 = 2.5 m
    el = b.overhead(0.0, 3.9, 1.0, np.array([90.0]))[0]
    assert el == pytest.approx(math.degrees(math.atan2(1.5, 1.1)))


def test_openings_from_limits() -> None:
    """A low horizon and a balcony give one opening with both limits."""
    orientation = 180.0
    az = np.round(np.arange(orientation - 89.75, orientation + 89.76, 0.25), 2)
    lower = np.full(len(az), 5.0)
    edge = HorizontalEdge(orientation, orientation, 55)
    upper = np.array([edge.elevation_at(a) for a in az])
    lo, hi = wfm.sun_range(47.0, 8.0, az)
    ops = wfm.openings(az, lower, upper, lo, hi, 0.5, orientation)
    assert len(ops) == 2
    assert ops[0]["above"] == [{"elevation": 5.0}]
    assert ops[0]["below"] == [{"azimuth": 180.0, "elevation": 55.0}]


def test_pv_string_parts_and_all_lit() -> None:
    """A PV string: several rectangles in the roof, lit only if all of it is."""
    b = _house()
    b.pitch, b.ridge = 35.0, 6.0
    spec = {
        "name": "PV",
        "roof": 90,
        "setback": -0.15,
        "parts": [
            {"along": 0, "height": 5.0, "width": 4.0, "length": 1.1},
            {"along": 1, "height": 4.0, "width": 2.0, "length": 1.1},
        ],
    }
    any_lit = wfm.place_window(b, spec)
    all_lit = wfm.place_window(b, {**spec, "sunlit": "all"})
    assert not any_lit.all_lit and all_lit.all_lit
    # points across both parts: 7 x 3 and 4 x 3
    assert len(all_lit.points) == 21 + 12
    zs = [z for _, _, z in all_lit.points]
    assert min(zs) < 4.0 < 5.0 < max(zs)
    # the further down, the higher the horizon (here: 410 m minus the level)
    flat = wfm.Grid(np.zeros((40, 40)), -10.0, 10.0)

    def far_of(level, azimuths):
        return np.full(len(azimuths), 410.0 - level)

    low_any, _ = wfm.limits(any_lit, b, flat, far_of, 5)
    low_all, _ = wfm.limits(all_lit, b, flat, far_of, 5)
    i = int(np.flatnonzero(all_lit.azimuths == 90.0)[0])
    assert low_any[i] == pytest.approx(410.0 - 400.0 - max(zs))
    assert low_all[i] == pytest.approx(410.0 - 400.0 - min(zs))


def _pv(sunlit, **first) -> dict:
    """Two rows of four modules, and two more below them."""
    return {
        "name": "PV",
        "roof": 90,
        "setback": -0.15,
        "sunlit": sunlit,
        "parts": [
            {"height": 5.0, "width": 6.8, "length": 2.2, "modules": [4, 2], **first},
            {"height": 4.0, "width": 3.4, "length": 1.1, "modules": [2, 1]},
        ],
    }


def test_pv_string_modules_lit() -> None:
    """Lit while enough modules are fully lit, whatever their area's share."""
    b = _house()
    b.pitch, b.ridge = 35.0, 6.0
    flat = wfm.Grid(np.zeros((40, 40)), -10.0, 10.0)

    def far_of(level, azimuths):  # the further down, the higher the horizon
        return np.full(len(azimuths), 410.0 - level)

    def low(sunlit):
        win = wfm.place_window(b, _pv(sunlit))
        lower, upper = wfm.limits(win, b, flat, far_of, 5)
        i = int(np.flatnonzero(win.azimuths == 90.0)[0])
        assert upper[i] == 90.0
        return lower[i]

    slope = np.sin(np.radians(35.0))
    # the lower edge of each row decides: the top one, the second, the third
    assert low(1) == low(4) == pytest.approx(10.0 - 5.0)
    assert low(5) == low(8) == pytest.approx(10.0 - 5.0 + 1.1 * slope)
    assert low(9) == low(10) == pytest.approx(10.0 - 4.0 + 0.55 * slope)
    win = wfm.place_window(b, _pv(5))
    assert len(set(win.modules)) == 10 and len(win.modules) == len(win.points)
    assert wfm.reach_text(win) == "all of at least 5 of the 10 modules"


def test_modules_limit_from_both_sides() -> None:
    """Each module needs all of its points; then the best ones are counted."""
    lowers = [[1.0], [4.0], [2.0], [3.0], [9.0], [0.0]]
    uppers = [[50.0], [40.0], [60.0], [70.0], [30.0], [80.0]]
    modules = [0, 0, 1, 1, 2, 2]
    for needed, expected in ((1, (3.0, 60.0)), (2, (4.0, 40.0)), (3, (9.0, 30.0))):
        low, high = wfm.modules_limit(lowers, uppers, modules, needed)
        assert (low[0], high[0]) == expected


@pytest.mark.parametrize("sunlit", [0, 11, 0.67, True, "most"])
def test_pv_string_bad_sunlit(sunlit) -> None:
    """Only any, all, or a number of modules it has."""
    b = _house()
    b.pitch, b.ridge = 35.0, 6.0
    with pytest.raises(SystemExit, match="sunlit"):
        wfm.place_window(b, _pv(sunlit))
    with pytest.raises(SystemExit, match="modules"):
        wfm.place_window(b, _pv(5, modules=None))


def test_measured_horizon() -> None:
    """Straight between the measured points; nothing outside them."""
    points = [{"azimuth": 120, "elevation": 20}, {"azimuth": 100, "elevation": 10}]
    el = wfm.measured(points, np.array([90.0, 100.0, 110.0, 120.0, 130.0]))
    assert list(el) == [-90.0, 10.0, 15.0, 20.0, -90.0]
    with pytest.raises(SystemExit):
        wfm.measured(points[:1], np.array([100.0]))


def test_pvgis_horizon(tmp_path: Path) -> None:
    """PVGIS counts from the south, east negative."""
    profile = [{"A": a, "H_hor": h} for a, h in ((-180, 1), (-90, 2), (0, 3), (90, 4))]
    lat, lon = 47.0, 11.0
    (tmp_path / f"pvgis_{lat:.4f}_{lon:.4f}.json").write_text(
        json.dumps({"outputs": {"horizon_profile": profile}})
    )
    az, el = wfm.pvgis_horizon(lat, lon, tmp_path)
    assert list(az) == [0, 90, 180, 270]  # north, east, south, west
    assert list(el) == [1, 2, 3, 4]


def test_gable_from_the_house_file() -> None:
    """Without map data, the roof comes from the house file, the walls
    centred on the location."""
    spec = {
        "axis": 90,
        "walls": {"length": 10.0, "width": 8.0},
        "roof": {
            "pitch": 30,
            "ridge": 7.5,
            "eaves": 0.8,
            "verges": {90: 0.9, 270: 0.5},
        },
    }
    b, _ = wfm.build_building(spec, None, None, 0.0, 0.0, lambda e, n: 0.0)
    assert b.pitch == 30 and b.ridge == 7.5
    u0, u1, v0, v1 = b.walls
    # walls centred on the location (the building's origin is the roof's centre)
    centre = b.world((u0 + u1) / 2, 0.0)
    assert centre == pytest.approx((0.0, 0.0), abs=1e-9)
    roof = b.boxes[0]
    assert (roof.u1 - u1, u0 - roof.u0) == pytest.approx((0.9, 0.5))
    assert (roof.v0, roof.v1) == pytest.approx((-4.8, 4.8))
    spec["roof"]["pitch"] = "auto"
    with pytest.raises(SystemExit, match="pitch"):
        wfm.build_building(spec, None, None, 0.0, 0.0, lambda e, n: 0.0)


def test_given_verges_end_the_roof(monkeypatch) -> None:
    """With both verges given, the roof ends there even where the lidar sees
    it longer; the walls stay where the lidar and the verges put them."""
    fitted = {
        "axis": 90.0,
        "centre": np.array([0.0, 0.0]),
        "pitch": 30.0,
        "ridge": 7.5,
        "u": (-6.0, 6.0),  # 12 m: 0.6 m longer than walls and verges
        "v": (-4.8, 4.8),
    }
    monkeypatch.setattr(wfm, "fit_gable", lambda *args: fitted)
    spec = {
        "walls": {"length": 10.0, "width": 8.0},
        "roof": {"verges": {90: 0.9, 270: 0.5}},
    }
    b, _ = wfm.build_building(spec, object(), None, 0.0, 0.0, lambda e, n: 0.0)
    u0, u1, _, _ = b.walls
    roof = b.boxes[0]
    assert (roof.u1 - u1, u0 - roof.u0) == pytest.approx((0.9, 0.5))
    assert (u0, u1) == pytest.approx((-5.2, 4.8))  # 0.3 of the 0.6 on each side
    # one verge given: the other takes the rest of the lidar's length
    spec["roof"]["verges"] = {90: 0.9}
    b, _ = wfm.build_building(spec, object(), None, 0.0, 0.0, lambda e, n: 0.0)
    roof = b.boxes[0]
    assert (roof.u0, roof.u1) == pytest.approx((-6.0, 6.0))


def test_limits_without_map_data() -> None:
    """Only the own building and the measured horizons block the sun."""
    b = _house()
    win = wfm.place_window(
        b,
        {
            "name": "W",
            "facing": 180,
            "width": 1,
            "bottom": 3,
            "top": 4,
            "horizon": [
                {"azimuth": 170, "elevation": 30},
                {"azimuth": 190, "elevation": 30},
            ],
        },
    )
    house = [{"azimuth": 120, "elevation": 5}, {"azimuth": 140, "elevation": 5}]
    lower, _ = wfm.limits(win, b, None, None, 400, house)
    at = dict(zip(win.azimuths, lower, strict=True))
    assert at[100.0] == -90 and at[130.0] == 5 and at[180.0] == 30


def test_window_facing_north_crosses_north() -> None:
    """A north wall's view goes on past 360, and the sun is found in it."""
    b = _house()
    win = wfm.place_window(
        b, {"name": "N", "facing": 0, "width": 1, "bottom": 1, "top": 2}
    )
    assert win.orientation == 0
    assert (win.azimuths[0], win.azimuths[-1]) == (270.25, 449.75)
    assert np.all(np.diff(win.azimuths) == pytest.approx(0.25))
    lo, hi = wfm.sun_range(47.0, 8.0, win.azimuths)
    # summer evenings: the sun sets in the north-west, around 300°
    i = int(np.flatnonzero(win.azimuths == 300.0)[0])
    assert 0 < lo[i] < hi[i] < 20
    # it never gets due north
    assert np.isnan(hi[int(np.flatnonzero(win.azimuths == 360.0)[0])])


def test_measured_horizon_across_north() -> None:
    """Points written past 360 (or below 0) match azimuths in either form."""
    points = [{"azimuth": 350, "elevation": 10}, {"azimuth": 370, "elevation": 20}]
    el = wfm.measured(points, np.array([340.0, 355.0, 5.0, 365.0, 15.0]))
    assert list(el) == [-90.0, 12.5, 17.5, 17.5, -90.0]


def test_openings_keep_where_the_sun_never_is() -> None:
    """The whole view is kept; where the sun never is, the fit still follows
    the obstacles (loosely), so the previews show them, not a wall."""
    orientation = 60.0
    start = (orientation - 89.75) % 360
    az = np.round(np.arange(start, start + 179.51, 0.25), 2)
    # a hill to the north (never any sun there), a low horizon elsewhere
    lower = np.where((az >= 360) & (az <= 390), 40.0, 5.0)
    upper = np.full(len(az), 90.0)
    lo, hi = wfm.sun_range(47.0, 8.0, az)
    ops = wfm.openings(az, lower, upper, lo, hi, 0.75, orientation)
    assert (ops[0]["azimuth"], ops[-1]["azimuth"]) == (330.2, 509.8)
    ex = SunExposure({"orientation": orientation, "openings": ops})
    hill = ex.opening_at(15).above.elevation_at(15)
    assert hill == pytest.approx(40, abs=0.75 * wfm.SUNLESS_SLACK)
    assert wfm.openings(az, np.full(len(az), 80.0), upper, lo, hi, 0.75, 60) == []


def test_grid_turned_to_true_north() -> None:
    """A raster whose grid north is off true north is read in local
    coordinates, true north up, around its centre."""
    data = np.zeros((20, 20))
    data[10, 15] = 1.0  # one pixel east of the middle (in the grid)
    grid = wfm.Grid(data, 0.0, 10.0, 0.5, (5.25, 4.75), north=90.0)
    # true north is the grid's east (grid azimuth 90°)
    e, n = grid.pixels(np.array(10), np.array(15))
    assert (e, n) == pytest.approx((0.0, 2.5))
    assert grid.at(0.0, 2.5) == pytest.approx(1.0)
    x, y = grid.native(*grid.local(3.0, 7.0))
    assert (x, y) == pytest.approx((3.0, 7.0))


def test_light_sensor_in_front_of_a_wall() -> None:
    """A point 1 m in front of the south wall, under the roof: it looks all
    round, and the house behind it blocks the whole sky to the north."""
    b = _house()
    b.boxes[0] = wfm.Box(-7.0, 7.0, -5.0, 5.0, lambda v: 6.0 - 0.7 * abs(v))
    win = wfm.place_window(
        b, {"name": "S", "facing": 180, "offset": 0, "out": 1.0, "height": 3.0}
    )
    assert win.outside and win.points == [(-6.0, 0.0, 3.0)]
    assert (win.azimuths[0], win.azimuths[-1]) == (0.0, 360.0)
    lower, upper = wfm.limits(win, b, None, None, 400)
    at = dict(zip(win.azimuths, zip(lower, upper, strict=True), strict=True))
    assert at[0.0][0] == 90  # the house
    assert at[180.0] == (-90, pytest.approx(math.degrees(math.atan2(3.0, 1.0))))
    # along the wall to the east: the ray stays out of the walls
    assert at[90.0][0] == -90


def test_post_beside_above_and_below() -> None:
    """A post 1.5 m in front of the south wall, from 2.5 m up to the roof."""
    b = _house()
    b.boxes[0] = wfm.Box(-7.0, 7.0, -5.0, 5.0, lambda v: 6.0 - 0.7 * abs(v))
    b.posts.append(
        wfm.place_post(
            b, {"facing": 180, "offset": -1.0, "out": 1.5, "size": 0.2, "bottom": 2.5}
        )
    )
    post = b.posts[0]
    assert (post.u0, post.u1, post.v0, post.v1) == pytest.approx((-6.6, -6.4, 0.9, 1.1))
    assert post.top == pytest.approx(6.0 - 0.7)  # the roof's underside there
    az = np.array([90.0, 180.0])
    beside = b.upright(-6.5, 0.0, 3.0, az)  # 0.9 m west of it, looking east
    assert beside[0][0] == pytest.approx(math.degrees(math.atan2(2.3, 0.9)))
    assert beside[0][1] == -90.0
    below = b.upright(-6.5, 0.0, 2.0, az)
    assert below[1][0] == pytest.approx(math.degrees(math.atan2(0.5, 1.1)))
    above = b.upright(-6.5, 0.0, 6.0, az)
    assert above[0][0] == pytest.approx(math.degrees(math.atan2(5.3 - 6.0, 0.9)))
    # a post the eye is in blocks nothing
    assert list(b.upright(-6.5, 1.0, 3.0, az)[0]) == [-90.0, -90.0]


def test_overhead_kept_where_the_sun_never_is() -> None:
    """A roof edge low over the horizon where the sun never gets (towards the
    north) stays in the openings, so the previews don't show open sky there;
    with nothing overhead, there's no limit."""
    orientation = 240.0
    az = np.round(np.arange(orientation - 89.75, orientation + 89.76, 0.25), 2)
    lower = np.full(len(az), 2.0)
    lo, hi = wfm.sun_range(47.0, 8.0, az)
    upper = np.where(az > 315, 0.5, 89.9)
    ops = wfm.openings(az, lower, upper, lo, hi, 0.75, orientation)
    last = ops[-2]
    assert last["azimuth"] > 310
    assert last["below"] == [{"elevation": 0.5}]
    open_sky = wfm.openings(
        az, lower, np.full(len(az), 89.9), lo, hi, 0.75, orientation
    )
    assert all("below" not in o for o in open_sky)


def test_profile_shapes() -> None:
    assert list(wfm.profile(2.0, 0, 4)(np.array([0.0, 3.0]))) == [2.0, 2.0]
    assert list(wfm.profile([4, 3], 0, 4)(np.array([0.0, 2.0, 4.0]))) == [4, 3.5, 3]
    gable = wfm.profile([2, 3, 2], 0, 4)(np.array([0.0, 1.0, 2.0, 4.0]))
    assert list(gable) == [2, 2.5, 3, 2]


def test_volume_blocks_from_the_side_and_from_above() -> None:
    """A garage 2-4 m in front of the south wall, 3 m high: seen from the
    wall, it blocks up to its top at its near side."""
    b = _house()
    b.volumes.append(
        wfm.place_volume(
            b, {"facing": 180, "along": [-2, 2], "out": [2, 4], "top": 3.0}
        )
    )
    vol = b.volumes[0]
    assert (vol.u0, vol.u1, vol.v0, vol.v1) == pytest.approx((-9.0, -7.0, -2.0, 2.0))
    a, top = b.solid(-5.0, 0.0, 1.0, np.array([180.0, 0.0]))[0]
    assert a[0] == pytest.approx(math.degrees(math.atan2(-1.0, 2.0)), abs=0.5)
    assert top[0] == pytest.approx(math.degrees(math.atan2(2.0, 2.0)), abs=0.5)
    assert a[1] > top[1]  # looking north: missed
    # one that reaches the lower limit raises it; the upper limit stays
    lower, upper, floating = wfm.merge_solid(
        np.array([0.0, 0.0]), np.array([60.0, 60.0]), [(a, top)]
    )
    assert lower[0] == pytest.approx(top[0]) and lower[1] == 0.0
    assert list(upper) == [60.0, 60.0] and not floating.any()


def test_floating_band_keeps_the_sunnier_gap() -> None:
    """A roof slab seen from below with open sky above and below it: the gap
    the sun passes through stays, the other is closed."""
    a, b = np.full(3, 20.0), np.full(3, 30.0)
    sun = (np.array([0.0, 32.0, np.nan]), np.array([15.0, 60.0, np.nan]))
    lower, upper, lost = wfm.merge_solid(
        np.full(3, 5.0), np.full(3, 70.0), [(a, b)], sun
    )
    assert list(lower) == [5.0, 30.0, 5.0]  # sun low; sun high; never sun
    assert list(upper) == [20.0, 70.0, 20.0]
    assert not lost.any()
    # sun on both sides: the bigger share stays, and the loss is reported
    lower, upper, lost = wfm.merge_solid(
        np.array([5.0]),
        np.array([70.0]),
        [(a[:1], b[:1])],
        (np.array([10.0]), np.array([65.0])),
    )
    assert (lower[0], upper[0], lost[0]) == (30.0, 70.0, True)
    # with the house roof just above it, it joins the upper limit
    lower, upper, lost = wfm.merge_solid(
        np.array([5.0]), np.array([28.0]), [(a[:1], b[:1])]
    )
    assert (upper[0], lost[0]) == (20.0, False)


def _balcony_window(**spec):
    """A south window under the balcony (1 m deep, underside 2.5 m) of the
    test house, with its openings fitted."""
    b = _house()
    spec = {"name": "W", "facing": 180, "width": 1.2, "bottom": 0.3, "top": 2.2, **spec}
    win = wfm.place_window(b, spec)
    lo, hi = wfm.sun_range(47.0, 8.0, win.azimuths)
    horizon = [{"azimuth": 80, "elevation": 3}, {"azimuth": 280, "elevation": 3}]
    lower, upper = wfm.limits(win, b, None, None, 400, horizon, (lo, hi))
    ops = wfm.openings(win.azimuths, lower, upper, lo, hi, 0.5, win.orientation)
    config = {"name": "W", "orientation": win.orientation, "openings": ops}
    return b, win, spec, config


def test_heights_and_edge_distance() -> None:
    """Glass and sill from the plans, and the balcony's distance from the
    glass (1 m deep, the glass 0.1 m behind the wall's face)."""
    b, win, spec, config = _balcony_window(room_floor=0.1)
    wfm.add_heights(config, win, b, spec)
    assert config["glass_height"] == 1.9
    assert config["sill_height"] == 0.2
    assert "depth" not in config  # a setting of the device, not the window
    assert list(config)[-1] == "openings"
    ops = config["openings"]
    straight_out = next(
        o
        for o, nxt in zip(ops, ops[1:], strict=False)
        if o["azimuth"] <= 180 < nxt["azimuth"]
    )
    # straight out, the balcony's edge is 1.1 m from the glass
    assert straight_out["below"][0]["distance"] == pytest.approx(1.1, abs=0.02)
    # the integration takes it: every edge lies above the glass
    ex = SunExposure(config)
    assert ex.heights.glass == 1.9


def test_edge_distance_for_a_window_across_north() -> None:
    """A north window's openings run past 360 (270..450): the distance is
    still taken straight out, under the roof edge 1.1 m from the glass."""
    b, win, spec, config = _balcony_window(facing=0)
    wfm.add_heights(config, win, b, spec)
    ops = config["openings"]
    assert ops[0]["azimuth"] < 360 < ops[-1]["azimuth"]
    straight_out = next(
        o
        for o, nxt in zip(ops, ops[1:], strict=False)
        if o["azimuth"] <= 360 < nxt["azimuth"]
    )
    assert straight_out["below"][0]["distance"] == pytest.approx(1.1, abs=0.02)
    SunExposure(config)


def test_no_heights_for_roof_windows_and_sensors() -> None:
    b = _house()
    b.pitch, b.ridge = 35.0, 6.0
    sensor = wfm.place_window(
        b, {"name": "Lux", "facing": 180, "out": 1.0, "height": 3.0}
    )
    config = {"name": "Lux", "orientation": 180.0, "openings": []}
    wfm.add_heights(config, sensor, b, {})
    assert "glass_height" not in config


def test_roof_window_keeps_its_own_horizon() -> None:
    """The measured horizon of a roof window isn't lost (it used to land in
    another field)."""
    b = _house()
    b.pitch, b.ridge = 35.0, 6.0
    horizon = [{"azimuth": 120, "elevation": 10}, {"azimuth": 140, "elevation": 10}]
    win = wfm.place_window(
        b,
        {
            "name": "R",
            "roof": 90,
            "height": 4.0,
            "width": 0.8,
            "length": 1.0,
            "horizon": horizon,
        },
    )
    assert win.horizon == horizon
    assert win.outside is False


def test_volume_beside_the_ray_parallel_to_an_axis() -> None:
    """Straight out of a wall the ray runs parallel to the house's axis: a
    volume beside it must not block (it used to, at exactly that azimuth)."""
    b = _house()
    # a patio roof on the south wall, 3 to 6 m to the west of the window
    b.volumes.append(
        wfm.place_volume(
            b, {"facing": 180, "along": [3.0, 6.0], "out": [0, 3.0], "top": 2.5}
        )
    )
    az = np.array([179.75, 180.0, 180.25])
    ((low, high),) = b.solid(-4.9, 0.0, 0.0, az)
    assert np.all(low == np.inf) and np.all(high == -np.inf)
    # and in front of the window it still blocks
    ((low, high),) = b.solid(-4.9, -4.5, 0.0, az)
    assert np.all(np.isfinite(low))


def test_volume_overhead_blocks_an_eye_under_it() -> None:
    """A table under a patio roof (underside 2.5 m): the roof blocks the sky
    above it, from the edge it looks out under."""
    b = _house()
    b.volumes.append(
        wfm.place_volume(
            b,
            {
                "facing": 180,
                "along": [3.0, 6.0],
                "out": [0, 3.0],
                "bottom": 2.5,
                "top": 2.8,
            },
        )
    )
    vol = b.volumes[0]
    pu, pv = (vol.u0 + vol.u1) / 2, (vol.v0 + vol.v1) / 2  # its middle
    az = np.array([180.0, 90.0])
    ((low, high),) = b.solid(pu, pv, 0.75, az)
    # straight out: 1.5 m to the roof's edge, 1.75 m below it
    assert low[0] == pytest.approx(math.degrees(math.atan2(1.75, 1.5)), abs=1.0)
    assert high[0] == pytest.approx(90.0)
    # an eye in the roof itself still sees nothing of it
    ((low, high),) = b.solid(pu, pv, 2.6, az)
    assert np.all(low > high)


def test_position_and_facade_for_awnings() -> None:
    """A wall window's position in its facade's frame (docs/awnings-measuring.md),
    and one facade per wall: the first on its own, the others placed on it
    (their wall's centre from the first wall's centre)."""
    b, win, spec, config = _balcony_window(offset=1.0, setback=0.2, room_floor=0.1)
    facades: dict = {}
    wfm.add_position(config, win, b, spec, facades, {})
    assert config["glass_width"] == 1.2
    assert config["position"] == {
        "facade": "Facade 180",
        "offset": 1.0,
        "setback": 0.2,
        "level": 0.1,
    }
    facade = facades["Facade 180"]
    assert facade["orientation"] == 180
    assert "placed" not in facade  # the first one
    # a second window on the same wall shares it; a name from house.yaml
    other: dict = {}
    names = {180: "Garden front"}
    wfm.add_position(other, win, b, spec, facades, names)
    assert other["position"]["facade"] == "Garden front"
    # a window on the east wall: its facade placed on the first one. The
    # east wall's centre is 4 m east and 5 m north of the south wall's:
    # looking out of the south wall, 4 m to the left and 5 m behind it
    east_spec = {"name": "E", "facing": 90, "width": 1.0, "bottom": 0.3, "top": 2.0}
    east_win = wfm.place_window(b, east_spec)
    wfm.add_position({}, east_win, b, east_spec, facades, {})
    assert facades["Facade 90"]["placed"] == {
        "facade": "Facade 180",
        "offset": -4.0,
        "out": -5.0,
    }
    east_facade = facades["Facade 90"]
    # the result is valid for the integration
    from custom_components.sun_exposure.schema import FACADE_SCHEMA, WINDOW_SCHEMA

    FACADE_SCHEMA(facade)
    FACADE_SCHEMA(east_facade)
    WINDOW_SCHEMA({**config, "glass_height": 1.9, "sill_height": 0.2})
