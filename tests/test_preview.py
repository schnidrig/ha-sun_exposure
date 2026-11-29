"""Tests for the preview pictures (no Home Assistant needed)."""

import math
import xml.etree.ElementTree as ET

import pytest

from custom_components.sun_exposure.exposure import SunExposure
from custom_components.sun_exposure.preview import FisheyeView, WindowView, render

from .const import LIVING_ROOM, ROSE

SVG = "{http://www.w3.org/2000/svg}"


def _classes(svg: str, tag: str) -> list[str]:
    return [e.get("class", "") for e in ET.fromstring(svg).iter(f"{SVG}{tag}")]


def test_window_gets_the_window_view() -> None:
    """A window seen within MAX_VIEW to both sides is drawn as seen through it."""
    svg = render(SunExposure(LIVING_ROOM), "Living Room")
    assert "View out of the window" in ET.fromstring(svg).find(f"{SVG}title").text
    # obstacles from above (balcony, roof) and below (forest, neighbour)
    polygons = _classes(svg, "polygon")
    assert polygons.count("top") == 3
    assert polygons.count("low") == 3


def test_plant_all_around_gets_the_sky_chart() -> None:
    """Openings behind the wall plane can't be seen through a window: sky chart."""
    assert not WindowView.fits(SunExposure(ROSE))
    svg = render(SunExposure(ROSE), "Rose")
    assert "Sky chart" in ET.fromstring(svg).find(f"{SVG}title").text
    assert _classes(svg, "polygon").count("lit") == 5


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


def test_sky_chart_path() -> None:
    """In the sky chart too: thick only while the plant is in the sun."""
    exposure = SunExposure(ROSE)
    over_fields = [(az, 30.0) for az in range(140, 220)]  # above the 5° fields
    below_fields = [(az, 3.0) for az in range(140, 220)]  # under them
    assert "pathlit" in _classes(render(exposure, "w", path=over_fields), "polyline")
    shaded = _classes(render(exposure, "w", path=below_fields), "polyline")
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


def test_wide_window_gets_the_fisheye_view() -> None:
    """A window that sees up to 90° aside is shown as a wide-angle photo."""
    svg = render(SunExposure(WIDE), "Wide", sun=(250.0, 20.0))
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
