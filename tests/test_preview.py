"""Tests for the preview pictures (no Home Assistant needed)."""

import math
import xml.etree.ElementTree as ET

import pytest

from custom_components.sun_exposure.exposure import SunExposure
from custom_components.sun_exposure.preview import (
    MAX_VIEW,
    FisheyeView,
    WindowView,
    render,
)

from .const import LIVING_ROOM, LIVING_ROOM_RELATIVE, ROSE

SVG = "{http://www.w3.org/2000/svg}"


def _classes(svg: str, tag: str) -> list[str]:
    return [e.get("class", "") for e in ET.fromstring(svg).iter(f"{SVG}{tag}")]


def test_flat_view() -> None:
    """The flat view shows the obstacles of each opening, and walls aside."""
    svg = render(SunExposure(LIVING_ROOM), "Living Room")
    assert "View out of the window" in ET.fromstring(svg).find(f"{SVG}title").text
    # obstacles from above (balcony, roof) and below (forest, neighbour)
    polygons = _classes(svg, "polygon")
    assert polygons.count("top") == 3
    assert polygons.count("low") == 3
    assert _classes(svg, "rect").count("wall") == 2


def test_plant_all_around_flat_view_is_cropped() -> None:
    """Openings all around: the flat view shows what's in front, without walls."""
    svg = render(SunExposure(ROSE), "Rose")
    assert "wall" not in _classes(svg, "rect")
    # facing north: the houses (0-45°), the trees (260-360°) and the hedge
    # from 45°; the fields and the shed are behind
    labels = {e.text for e in ET.fromstring(svg).iter(f"{SVG}text")}
    assert {t for t in labels if t and t.isdigit()} == {"1", "2", "5"}


def test_plant_all_around_gets_the_sky_chart() -> None:
    """Openings behind the wall plane: the sky chart replaces the fisheye view."""
    svg = render(SunExposure(ROSE), "Rose", wide=True)
    assert "Sky chart" in ET.fromstring(svg).find(f"{SVG}title").text
    assert _classes(svg, "polygon").count("lit") == 5
    over_fields = [(az, 30.0) for az in range(140, 220)]  # above the 5° fields
    below_fields = [(az, 3.0) for az in range(140, 220)]  # under them
    lit = render(SunExposure(ROSE), "Rose", wide=True, path=over_fields)
    assert "pathlit" in _classes(lit, "polyline")
    shaded = render(SunExposure(ROSE), "Rose", wide=True, path=below_fields)
    assert "pathlit" not in _classes(shaded, "polyline")


@pytest.mark.parametrize(
    ("config", "wide"),
    [(LIVING_ROOM, False), (LIVING_ROOM, True), (ROSE, True)],
)
def test_full_hours_are_marked(config: dict, wide: bool) -> None:
    """Each full hour on the path gets a dot and its time, if it's in the picture."""
    hours = [
        ("09:00", (140.0, 15.0)),
        ("12:00", (180.0, 25.0)),
        ("23:00", (180.0, -30.0)),  # below the horizon
    ]
    svg = render(SunExposure(config), "w", wide=wide, hours=hours)
    assert _classes(svg, "circle").count("hour") == 2
    labels = [e.text for e in ET.fromstring(svg).iter(f"{SVG}text")]
    assert "09:00" in labels
    assert "12:00" in labels
    assert "23:00" not in labels


def test_path_is_thick_only_while_lit() -> None:
    """Under the balcony (50°) the sun shines in; above it it doesn't."""
    exposure = SunExposure(LIVING_ROOM)
    low = [(az, 20.0) for az in range(130, 180)]
    high = [(az, 55.0) for az in range(130, 180)]
    assert "pathlit" in _classes(render(exposure, "w", path=low), "polyline")
    shaded = _classes(render(exposure, "w", path=high), "polyline")
    assert "path" in shaded
    assert "pathlit" not in shaded


def test_path_above_the_view_is_left_out() -> None:
    """A sun higher than the top of the picture isn't drawn along its edge."""
    exposure = SunExposure(LIVING_ROOM)
    above = [(az, 85.0) for az in range(130, 231)]
    assert "path" not in _classes(render(exposure, "w", path=above), "polyline")


def test_wide_path() -> None:
    """In the wide view too: thick only while the sun shines in."""
    exposure = SunExposure(LIVING_ROOM)
    low = [(az, 20.0) for az in range(130, 180)]
    high = [(az, 55.0) for az in range(130, 180)]
    assert "pathlit" in _classes(render(exposure, "w", wide=True, path=low), "polyline")
    shaded = _classes(render(exposure, "w", wide=True, path=high), "polyline")
    assert "path" in shaded
    assert "pathlit" not in shaded


@pytest.mark.parametrize(
    ("sun", "shown"),
    [
        ((160.0, 20.0), True),  # in the window
        ((160.0, -5.0), False),  # below the horizon
        ((20.0, 20.0), False),  # behind the house
    ],
)
def test_sun_dot(sun: tuple[float, float], shown: bool) -> None:
    """The sun is drawn where it is, if it's in the picture at all."""
    svg = render(SunExposure(LIVING_ROOM), "Living Room", sun=sun)
    assert ("sun" in _classes(svg, "circle")) is shown


def test_view_across_north() -> None:
    """Azimuths are relative to the orientation, also across north."""
    window = {
        "orientation": 350,
        "openings": [{"azimuth": 300, "above": [{"elevation": 5}]}, {"azimuth": 359}],
    }
    view = WindowView(SunExposure(window))
    assert view.x(300) < view.x(350) < view.x(359) < view.x(10)
    assert view.visible(10)
    assert not view.visible(180)


def test_names_are_escaped() -> None:
    """A window name with markup characters still gives valid SVG."""
    ET.fromstring(render(SunExposure(LIVING_ROOM), "Tom & Jerry <3>"))


WIDE = {  # sees 80° to the left and 90° to the right, like most real windows
    "orientation": 240,
    "openings": [
        {
            "azimuth": 160,
            "above": [{"elevation": 2}],
            "below": [{"azimuth": 240, "elevation": 60}],
        },
        {"azimuth": 279, "above": [{"azimuth": 279, "elevation": 12}]},
        {"azimuth": 330},
    ],
}


def test_wide_view() -> None:
    """The wide view shows everything in front of the wall."""
    svg = render(SunExposure(WIDE), "Wide", wide=True, sun=(250.0, 20.0))
    title = ET.fromstring(svg).find(f"{SVG}title").text
    assert "View out of the window (wide angle)" in title
    polygons = _classes(svg, "polygon")
    assert polygons.count("top") == 1
    assert polygons.count("low") == 2
    assert polygons.count("wall") == 1  # only on the left: the view ends at 90°
    assert "sun" in _classes(svg, "circle")


def test_fisheye_projection() -> None:
    """Horizon on the bottom edge, zenith at the top, the wall plane on the arc."""
    view = FisheyeView(SunExposure(WIDE), radius=100, x0=0, top=0)
    assert view.project(240, 0) == pytest.approx((100, 100))  # straight out
    assert view.project(240, 90) == pytest.approx((100, 0))  # zenith
    assert view.project(150, 0) == pytest.approx((0, 100))  # along the wall
    for elevation in (10, 45, 80):
        x, y = view.project(330, elevation)
        assert math.hypot(x - 100, y - 100) == pytest.approx(100)
    assert view.project(200, 0)[1] == pytest.approx(100)  # horizon is straight
    assert not view.inside((100.0, 20.0))  # behind the wall


def test_flat_view_is_cropped() -> None:
    """A window that sees 90° aside is cut off at MAX_VIEW in the flat view."""
    view = WindowView(SunExposure(WIDE))
    assert view.span == MAX_VIEW
    svg = render(SunExposure(WIDE), "Wide")
    # the walls at 160° (80° left) and 330° (90° right) are outside the picture
    assert "wall" not in _classes(svg, "rect")
    texts = [e.text for e in ET.fromstring(svg).iter(f"{SVG}text")]
    assert "279°" in texts  # boundaries inside are labelled
    assert "160°" not in texts and "330°" not in texts  # cropped ones aren't


NORTH = {
    "orientation": 0,
    "openings": [
        {"azimuth": 300, "above": [{"elevation": 5}]},
        {"azimuth": 380, "above": [{"elevation": 10}]},
        {"azimuth": 420},
    ],
}


@pytest.mark.parametrize("wide", [False, True])
def test_window_facing_north(wide: bool) -> None:
    """A view across north is drawn whole, labelled with compass directions."""
    svg = render(SunExposure(NORTH), "North", wide=wide)
    assert _classes(svg, "polygon").count("low") == 2
    labels = {e.text for e in ET.fromstring(svg).iter(f"{SVG}text")}
    assert {"300°", "20°", "60°"} <= labels
    assert "380°" not in labels


def test_sky_chart_across_north() -> None:
    """A plant's view from 270 round to 270: the sun path crosses 0° unbroken."""
    plant = SunExposure(
        {
            "orientation": 0,
            "openings": [
                {"azimuth": 270, "above": [{"elevation": 5}]},
                {"azimuth": 630},
            ],
        }
    )
    path = [(az % 360, 20.0) for az in range(330, 391, 2)]  # 330° to 30°
    svg = render(plant, "Plant", wide=True, path=path, sun=(10.0, 20.0))
    assert "Sky chart" in ET.fromstring(svg).find(f"{SVG}title").text
    lines = [
        e
        for e in ET.fromstring(svg).iter(f"{SVG}polyline")
        if e.get("class") == "pathlit"
    ]
    assert len(lines) == 1  # one piece, no jump across the chart
    xs = [float(p.split(",")[0]) for p in lines[0].get("points").split()]
    assert xs == sorted(xs)
    assert "sun" in _classes(svg, "circle")


def test_sky_chart_closed_where_limits_cross() -> None:
    """A sensor under the eaves: where the obstacle above is lower than the
    one below, the chart shows no open sky."""
    sensor = SunExposure(
        {
            "orientation": 240,
            "openings": [
                {
                    "azimuth": 0,
                    "above": [{"elevation": 20}],
                    "below": [{"elevation": 10}],
                },
                {"azimuth": 180, "above": [{"elevation": 5}]},
                {"azimuth": 360},
            ],
        }
    )
    svg = render(sensor, "Sensor", wide=True)
    skies = [
        e for e in ET.fromstring(svg).iter(f"{SVG}polygon") if e.get("class") == "lit"
    ]
    assert len(skies) == 2
    ys = [{float(p.split(",")[1]) for p in e.get("points").split()} for e in skies]
    assert len(ys[0]) == 1  # closed: the polygon has no height
    assert len(ys[1]) == 2  # open from 5° up


def _arc(az0: float, az1: float, peak: float) -> list[tuple[float, float]]:
    """A sun path from rising at az0 to setting at az1, highest halfway."""
    return [
        (az0 + (az1 - az0) * i / 60, peak * math.sin(math.pi * i / 60))
        for i in range(61)
    ]


# Sun paths at about 47° N: December, the equinox, June
YEAR = [
    ("Dec", _arc(127, 233, 20)),
    ("Mar · Sep", _arc(90, 270, 43)),
    ("Jun", _arc(54, 306, 66)),
]


@pytest.mark.parametrize(
    ("config", "wide"),
    [(LIVING_ROOM, False), (LIVING_ROOM, True), (ROSE, True), (NORTH, False)],
)
def test_year_paths(config: dict, wide: bool) -> None:
    """The year's paths: a band under the obstacles, labelled lines over them."""
    svg = render(SunExposure(config), "w", wide=wide, year=YEAR)
    root = ET.fromstring(svg)
    classes = [e.get("class", "") for e in root.iter()]
    assert "yband" in classes
    assert "ypath" in classes
    # the band lies under the obstacles, the lines over them
    if "low" in classes:
        assert classes.index("yband") < classes.index("low")
        assert classes.index("ypath") > classes.index("low")
    labels = {e.text for e in root.iter(f"{SVG}text") if e.get("class") == "ylabel"}
    assert labels <= {"Dec", "Mar · Sep", "Jun"}
    assert labels


def test_no_year_paths_by_default() -> None:
    """Without the year's paths, the picture is as before."""
    svg = render(SunExposure(LIVING_ROOM), "w")
    classes = {e.get("class") for e in ET.fromstring(svg).iter()}
    assert not classes & {"yband", "ypath", "ylabel"}


def test_year_band_behind_a_north_window() -> None:
    """Facing north, the band passes behind the wall between morning and
    evening: two separate parts, not one across the picture."""
    from custom_components.sun_exposure.preview import _clip_strip, _year_band

    parts = _clip_strip(_year_band(YEAR), 0, 75)
    assert len(parts) == 2
    for part in parts:
        sides = {math.copysign(1, (a + 180) % 360 - 180) for a, _e in part}
        assert len(sides) == 1  # each on one side of north


def test_year_labels_keep_clear() -> None:
    """Labels of lines ending close together don't overlap."""
    from custom_components.sun_exposure.preview import _label_box, _overlaps

    close = [(f"L{i}", _arc(120 + i, 240 + i, 10 + i)) for i in range(5)]
    svg = render(SunExposure(LIVING_ROOM), "w", year=close)
    boxes = [
        _label_box(float(e.get("x")), float(e.get("y")), e.text, e.get("text-anchor"))
        for e in ET.fromstring(svg).iter(f"{SVG}text")
        if e.get("class") == "ylabel"
    ]
    assert len(boxes) == 5
    assert not any(_overlaps(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1 :])


def test_year_path_just_outside_the_flat_view() -> None:
    """A path that only passes just beyond the flat view's side is left out."""
    view = WindowView(SunExposure(LIVING_ROOM))
    edge = view.orientation + view.span + 2  # within the margin, outside
    year = [("Dec", [(edge, 5.0), (edge + 1, 4.0)]), *YEAR[1:]]
    svg = render(SunExposure(LIVING_ROOM), "w", year=year)
    labels = {e.text for e in ET.fromstring(svg).iter(f"{SVG}text")}
    assert "Dec" not in labels
    assert "Mar · Sep" in labels


@pytest.mark.parametrize("wide", [False, True])
def test_relative_azimuths_draw_the_same(wide: bool) -> None:
    """A window with relative azimuths draws exactly as the absolute one."""
    assert render(
        SunExposure(LIVING_ROOM_RELATIVE), "Living Room", wide=wide
    ) == render(SunExposure(LIVING_ROOM), "Living Room", wide=wide)
