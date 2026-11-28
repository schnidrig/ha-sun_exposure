"""Sun exposure geometry: is a window lit for a given sun azimuth/elevation.

Pure computation, no Home Assistant dependencies.

A window is described by its orientation (azimuth perpendicular to the window)
and a list of openings. Each opening starts at an azimuth and lasts until the
next one; the last opening is only an end marker. Within an opening, the sun
must be above the `above` limit and below the `below` limit (either may be
missing). A limit is given by points:

- one point without azimuth: follows the horizon at that elevation (Horizon)
- one point with azimuth: a horizontal edge parallel to the window wall
  through that point (HLine), e.g. a balcony
- two points, or one point with an `angle`: a straight edge (Line), e.g. a
  roof edge. With an angle, the second point is not needed (and ignored).

Seen from the window, every straight edge lies on a great circle of the sky:
the intersection of the sky with the plane through the window and the edge.
HLine and Line store that plane's normal vector and compute the edge's
elevation at any azimuth from it, so they work in every direction.

`orientation` matters only for HLine (the edge runs parallel to the window
wall) and for `angle` (the slope of the edge in the view through the window,
a projection onto the window plane where x = tan(azimuth - orientation) and
y = tan(profile angle); positive falls towards larger azimuths). Two points
describe an edge independently of the orientation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
import logging
import math
from typing import Any

_LOGGER = logging.getLogger(__name__)

type Point = Mapping[str, float]
type Vector = tuple[float, float, float]

# Along the window wall, towards larger azimuths (window coordinates)
ALONG_WALL: Vector = (1.0, 0.0, 0.0)


def direction(delta: float, elevation: float) -> Vector:
    """Unit vector towards an azimuth (relative to straight out) and elevation.

    Window coordinates: x along the wall towards larger azimuths, y straight
    out of the window, z up. Angles in degrees.
    """
    d, e = math.radians(delta), math.radians(elevation)
    return (math.cos(e) * math.sin(d), math.cos(e) * math.cos(d), math.sin(e))


def cross(a: Vector, b: Vector) -> Vector:
    """Cross product."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


class SunExposureLimit(ABC):
    """Sun exposure limit definition."""

    def __init__(self, orientation: float) -> None:
        """Initialize.

        - orientation: orientation of window i.e. azimuth perpendicular to window
        """
        self._orientation = orientation

    @abstractmethod
    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Calculate the elevation of the limit at given azimuth."""


class Horizon(SunExposureLimit):
    """Limit following horizon on specific elevation."""

    def __init__(self, orientation: float, elevation: float) -> None:
        """Initialize."""
        super().__init__(orientation)
        self.elevation = elevation

    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Return the constant elevation."""
        return self.elevation


class StraightEdge(SunExposureLimit):
    """A straight edge, i.e. a great circle through the window's sky.

    Subclasses set the normal of the plane through the window and the edge.
    """

    def _set_plane(self, normal: Vector) -> None:
        length = math.sqrt(sum(c * c for c in normal))
        if length < 1e-9:
            raise ValueError("the points don't define an edge (same direction)")
        if abs(normal[2]) < 1e-9 * length:
            raise ValueError(
                "the edge would look vertical from the window"
                " (e.g. two points at the same azimuth)"
            )
        self.normal: Vector = normal
        _LOGGER.debug("edge plane normal: %s", normal)

    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Return the elevation of the edge at the given azimuth.

        The direction (cos e sin d, cos e cos d, sin e) lies in the edge's
        plane when its dot product with the normal is zero.
        """
        d = math.radians(azimuth - self._orientation)
        nx, ny, nz = self.normal
        return math.degrees(math.atan(-(nx * math.sin(d) + ny * math.cos(d)) / nz))


class HLine(StraightEdge):
    """A horizontal edge parallel to the window wall.

    E. g. a balcony partially shading a window.
    """

    def __init__(self, orientation: float, elevation: float, azimuth: float) -> None:
        """Initialize.

        - orientation: orientation of window i.e. azimuth perpendicular to window
        - elevation: elevation of a point on the horizontal line
        - azimuth: azimuth of the same point on the horizontal line
        """
        super().__init__(orientation)
        point = direction(azimuth - orientation, elevation)
        self._set_plane(cross(point, ALONG_WALL))


class Line(StraightEdge):
    """A straight edge through two points, or one point and a slope.

    E. g. an oblique roof partially shading a window.
    """

    def __init__(self, orientation: float, line: Sequence[Point]) -> None:
        """Initialize.

        - orientation: azimuth perpendicular to window
        - line: two points on the line, e.g.
            [{ azimuth: 195, elevation: 64}, { azimuth: 245, elevation: 38}]
          or one point with the slope in the window view, e.g.
            [{ azimuth: 195, elevation: 64, angle: 40}]
        """
        super().__init__(orientation)
        first = direction(line[0]["azimuth"] - orientation, line[0]["elevation"])
        angle = line[0].get("angle")
        if angle is not None:
            # The edge runs parallel to the window wall, sloping by `angle`
            other: Vector = (1.0, 0.0, -math.tan(math.radians(angle)))
        else:
            other = direction(line[1]["azimuth"] - orientation, line[1]["elevation"])
        self._set_plane(cross(first, other))


class SunExposure:
    """Sun exposure of one window."""

    def __init__(self, config: Mapping[str, Any]) -> None:
        """Initialize from a config with `orientation` and `openings`."""
        self.config = config
        self.openings: dict[float, dict[str, SunExposureLimit | None]] = {}
        self.orientation: float = config["orientation"]
        self._parseSunOpenings(config["openings"])

    def _parseSunOpenings(self, openings: Sequence[Mapping[str, Any]]) -> None:
        """Parse openings definition and generate SunExposureLimit objects."""
        for opening_config in openings:
            opening: dict[str, SunExposureLimit | None] = {}
            for limit in ("above", "below"):
                if opening_config.get(limit) is None:
                    # stop marker, no more sections
                    opening[limit] = None
                elif (
                    len(opening_config[limit]) == 2
                    or opening_config[limit][0].get("angle") is not None
                ):
                    # two points, or a point and an angle, define a line
                    opening[limit] = Line(self.orientation, opening_config[limit])
                elif opening_config[limit][0].get("azimuth") is None:
                    # no azimuth: follow the horizon at a specific elevation
                    opening[limit] = Horizon(
                        self.orientation, opening_config[limit][0]["elevation"]
                    )
                else:
                    # only one point means its a horizontal line
                    opening[limit] = HLine(
                        self.orientation,
                        opening_config[limit][0]["elevation"],
                        opening_config[limit][0]["azimuth"],
                    )
            self.openings[opening_config["azimuth"]] = opening

    def isSunlit(self, azimuth: float, elevation: float) -> bool:
        """Determine if window is currently exposed to sun."""
        _LOGGER.debug("%s-%s", azimuth, elevation)
        if float(elevation) <= 0:
            # Below the horizon the sun can't shine in, whatever the limits
            return False
        sections = sorted(self.openings)
        section = None
        for i in sections:
            if float(i) > float(azimuth):
                break
            section = i
        _LOGGER.debug("section: %s of %s", section, sections)
        if section is None or section == sections[-1]:
            return False
        sunlit = True
        if (above := self.openings[section].get("above")) is not None:
            e1 = above.getElevationAtAzimuth(azimuth)
            _LOGGER.debug("above: %s>%s", elevation, e1)
            sunlit = float(elevation) > e1
        if (below := self.openings[section].get("below")) is not None:
            e2 = below.getElevationAtAzimuth(azimuth)
            _LOGGER.debug("below: %s<%s", elevation, e2)
            sunlit = sunlit and (float(elevation) < e2)
        return sunlit
