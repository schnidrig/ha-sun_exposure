"""Sun exposure geometry: does the sun shine through a window?

Pure computation, with no Home Assistant dependencies, so it can be tested on
its own; docs/make_figures.py also uses it to draw the figures in the docs.

Vocabulary (docs/describing-a-window.md explains it with pictures):

- azimuth: compass direction, in degrees clockwise from north
  (0 north, 90 east, 180 south, 270 west)
- elevation: angle above the horizon, in degrees
- orientation: the azimuth straight out of the window, perpendicular to the wall
- opening: a range of azimuths in which the same obstacles block the sun. An
  opening is given by the azimuth where it starts and lasts until the next one
  starts; the last opening only marks where the view ends. Opening azimuths
  increase and may run below 0 or past 360, so a view can cross north (e.g.
  -60 to 60, or 300 to 420, for a window facing north); the whole view spans
  at most 360 degrees.
- limit: the edge of an obstacle. Within an opening, the sun has to be above
  the `above` limit and below the `below` limit. Both are optional.

A limit has one of three shapes, chosen by the points that describe it:

- Horizon (one point without azimuth): a constant elevation in every
  direction, for things far away such as hills or a forest.
- HorizontalEdge (one point with azimuth): a horizontal edge parallel to the
  window wall, such as a balcony.
- InclinedEdge (two points, or one point with an `angle`): any straight edge,
  such as the edge of a roof.

Horizontal and inclined edges are both straight edges. Seen from the window, a
straight edge lies on a great circle of the sky: the plane through the window
and the edge cuts the sky along it. StraightEdge stores the normal vector of
that plane and gets the edge's elevation at any azimuth from it. docs/math.md
derives this.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math
from typing import Any

# A point as written in the configuration: {"azimuth": ..., "elevation": ...},
# optionally with "angle". The azimuth is missing for a horizon.
type Point = Mapping[str, float]

# A 3D vector in window coordinates, the frame used for all vectors here:
#   x: along the wall, towards larger azimuths (to the right, looking out)
#   y: straight out of the window
#   z: up
type Vector = tuple[float, float, float]

ALONG_WALL: Vector = (1.0, 0.0, 0.0)

# Below this, a normal vector counts as zero or as horizontal (see StraightEdge).
_EPSILON = 1e-9


def direction(delta: float, elevation: float) -> Vector:
    """Unit vector pointing to a direction in the sky.

    `delta` is the azimuth relative to straight out of the window
    (azimuth - orientation), `elevation` the angle above the horizon, both in
    degrees. The horizontal part of the vector has length cos(elevation) and
    points `delta` degrees to the right of straight out; the vertical part is
    sin(elevation).
    """
    d, e = math.radians(delta), math.radians(elevation)
    return (math.cos(e) * math.sin(d), math.cos(e) * math.cos(d), math.sin(e))


def cross(a: Vector, b: Vector) -> Vector:
    """Cross product: a vector at right angles to both a and b."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


class Limit(ABC):
    """The edge of an obstacle, as an elevation for every azimuth."""

    @abstractmethod
    def elevation_at(self, azimuth: float) -> float:
        """Return the edge's elevation, in degrees, at the given azimuth."""


@dataclass(frozen=True)
class Horizon(Limit):
    """An obstacle at the same elevation in every direction, e.g. a far forest.

    This is a small circle of the sky, not a great circle, so unlike the
    straight edges it doesn't depend on the window's orientation, and it
    curves in the view through the window.
    """

    elevation: float

    def elevation_at(self, azimuth: float) -> float:
        """Return the constant elevation, whatever the azimuth."""
        return self.elevation


class StraightEdge(Limit):
    """A straight edge, described by the plane through the window and the edge.

    Every direction from the window to a point on the edge lies in that plane,
    so the edge appears on the sky as (part of) the great circle where the
    plane cuts it. The plane goes through the window, so its normal vector n
    is all that's needed: a direction d lies on the edge exactly when
    d . n = 0. Subclasses compute n from the configured points.
    """

    def __init__(self, orientation: float, normal: Vector) -> None:
        """Store the plane's normal, after checking that it describes an edge.

        - orientation: the window's orientation; the normal is in window
          coordinates, so azimuths are converted relative to it
        - normal: normal vector of the plane through the window and the edge
        """
        length = math.sqrt(sum(c * c for c in normal))
        if length < _EPSILON:
            # The two directions were (almost) the same: they span no plane.
            raise ValueError("the points don't define an edge (same direction)")
        if abs(normal[2]) < _EPSILON * length:
            # A horizontal normal means a vertical plane: the edge would look
            # vertical from the window, and has no single elevation per
            # azimuth. Happens for two points at the same azimuth.
            raise ValueError(
                "the edge would look vertical from the window"
                " (e.g. two points at the same azimuth)"
            )
        self.orientation = orientation
        self.normal = normal

    def elevation_at(self, azimuth: float) -> float:
        """Return the edge's elevation at the given azimuth.

        Solve d . n = 0 for the elevation e of the direction
        d = (cos e sin a, cos e cos a, sin e), with a relative to straight out:

            cos e (nx sin a + ny cos a) + nz sin e = 0
            tan e = -(nx sin a + ny cos a) / nz

        There is no tan(a) or 1/cos(a) in this, so it works in every
        direction, including along the window wall.
        """
        a = math.radians(azimuth - self.orientation)
        nx, ny, nz = self.normal
        return math.degrees(math.atan(-(nx * math.sin(a) + ny * math.cos(a)) / nz))


class HorizontalEdge(StraightEdge):
    """A horizontal edge parallel to the window wall, e.g. a balcony.

    One point on the edge is enough: the edge runs from there along the wall,
    so the plane is spanned by the direction to the point and ALONG_WALL. Its
    profile angle (its elevation seen from the side) is the same in every
    direction.
    """

    def __init__(self, orientation: float, azimuth: float, elevation: float) -> None:
        """Build the edge through the point at (azimuth, elevation)."""
        point = direction(azimuth - orientation, elevation)
        super().__init__(orientation, cross(point, ALONG_WALL))


class InclinedEdge(StraightEdge):
    """Any straight edge, e.g. the edge of a roof.

    Given by two points on it, or by one point and the edge's slope `angle`.
    The angle is the slope as seen in the view through the window, i.e. of an
    edge running parallel to the wall: positive falls towards larger azimuths.
    For the gable edge of a pitched roof above the window, it's the roof pitch.
    """

    def __init__(self, orientation: float, points: Sequence[Point]) -> None:
        """Build the edge from its configured points.

        - two points: the plane is spanned by the directions to both
        - one point with "angle": the plane is spanned by the direction to the
          point and the edge's own direction, which runs along the wall and
          drops by tan(angle) per unit (a second point, if given, is ignored)
        """
        first = points[0]
        towards_first = direction(first["azimuth"] - orientation, first["elevation"])
        angle = first.get("angle")
        if angle is not None:
            other: Vector = (1.0, 0.0, -math.tan(math.radians(angle)))
        else:
            second = points[1]
            other = direction(second["azimuth"] - orientation, second["elevation"])
        super().__init__(orientation, cross(towards_first, other))


def make_limit(points: Sequence[Point] | None, orientation: float) -> Limit | None:
    """Turn the configured points of a limit into a Limit (None if not given)."""
    if not points:
        return None
    first = points[0]
    if len(points) == 2 or first.get("angle") is not None:
        return InclinedEdge(orientation, points)
    if first.get("azimuth") is None:
        return Horizon(first["elevation"])
    return HorizontalEdge(orientation, first["azimuth"], first["elevation"])


@dataclass(frozen=True)
class Opening:
    """A range of azimuths with the same obstacles, from `start` to the next one."""

    start: float
    above: Limit | None = None  # blocks the sun from below
    below: Limit | None = None  # blocks the sun from above

    def admits(self, azimuth: float, elevation: float) -> bool:
        """Is a sun at (azimuth, elevation) between this opening's limits?

        Strictly between: a sun exactly on an edge counts as blocked.
        """
        if self.above is not None and elevation <= self.above.elevation_at(azimuth):
            return False
        return self.below is None or elevation < self.below.elevation_at(azimuth)


class SunExposure:
    """The sun exposure of one window (or of a plant, with openings all around)."""

    def __init__(self, config: Mapping[str, Any]) -> None:
        """Build the openings from a validated config.

        The config has `orientation` and `openings`; each opening has an
        `azimuth` and optional `above` and `below` points. Raises ValueError
        for points that don't describe a possible edge.
        """
        self.orientation: float = config["orientation"]
        # Sorted by start azimuth; the last opening only marks the end.
        self.openings: list[Opening] = sorted(
            (
                Opening(
                    start=opening["azimuth"],
                    above=make_limit(opening.get("above"), self.orientation),
                    below=make_limit(opening.get("below"), self.orientation),
                )
                for opening in config["openings"]
            ),
            key=lambda opening: opening.start,
        )
        self._starts = [opening.start for opening in self.openings]
        if self._starts[-1] - self._starts[0] > 360:
            raise ValueError("the openings span more than 360°")

    def opening_at(self, azimuth: float) -> Opening | None:
        """Return the opening the azimuth falls into, or None outside the view.

        That's the last opening starting at or before the azimuth, unless that
        is the end marker (or there is none, before the first opening). The
        azimuth is first turned by whole circles into the 360° from the first
        opening's start, since the openings may lie outside 0..360.
        """
        first = self._starts[0]
        azimuth = first + (azimuth - first) % 360
        index = bisect_right(self._starts, azimuth) - 1
        if index < 0 or index == len(self.openings) - 1:
            return None
        return self.openings[index]

    def is_sunlit(self, azimuth: float, elevation: float) -> bool:
        """Does the sun at (azimuth, elevation) shine through the window?"""
        if elevation <= 0:
            # Below the horizon the sun can't shine in, whatever the limits.
            return False
        opening = self.opening_at(azimuth)
        return opening is not None and opening.admits(azimuth, elevation)
