"""Sun exposure geometry: does the sun shine through a window?

Pure computation, with no Home Assistant dependencies, so it can be tested on
its own; docs/make_figures.py also uses it to draw the figures in the docs.

Vocabulary (docs/how-it-works.md explains it with pictures):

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
- relative azimuth: instead of `azimuth`, an opening or a point may give
  `relative_azimuth`, degrees from the orientation (positive towards larger
  azimuths, to the right looking out). It's resolved here, as orientation +
  relative_azimuth, without wrapping, so -60 to 60 on a window facing north
  is -60° to 60°. The config keeps what the user wrote.
- limit: the edge of an obstacle. Within an opening, the sun has to be above
  the `above` limit and below the `below` limit. Both are optional.

A limit has one of three shapes, chosen by the points that describe it:

- Horizon (one point without azimuth): a constant elevation in every
  direction, for things far away such as hills or a forest.
- HorizontalEdge (one point with azimuth): a horizontal edge parallel to the
  window wall, such as a balcony.
- InclinedEdge (two points, or one point with an `angle`): any straight edge,
  such as the edge of a roof.

Optionally, a window also has heights (glass, sill) and each edge that
limits from above a distance from the glass; its device's settings say how
deep the sun may reach into the room. From these, open_limit() says how much
of the glass, from the bottom, may stay uncovered so that direct sun reaches
at most that depth (docs/math.md, "Clear-sky open limit").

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
from dataclasses import dataclass, replace
import math
from typing import Any

# A point as written in the configuration: {"azimuth": ..., "elevation": ...},
# optionally with "angle"; "relative_azimuth" may stand for "azimuth". The
# azimuth is missing for a horizon.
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


def resolve_azimuth(item: Mapping[str, Any], orientation: float) -> float | None:
    """The absolute azimuth of an opening or a point (None: neither given).

    `azimuth` as it is, or `relative_azimuth` added to the orientation.
    """
    if (azimuth := item.get("azimuth")) is not None:
        return float(azimuth)
    if (relative := item.get("relative_azimuth")) is not None:
        return orientation + float(relative)
    return None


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
        towards_first = direction(
            _azimuth(first, orientation) - orientation, first["elevation"]
        )
        angle = first.get("angle")
        if angle is not None:
            other: Vector = (1.0, 0.0, -math.tan(math.radians(angle)))
        else:
            second = points[1]
            other = direction(
                _azimuth(second, orientation) - orientation, second["elevation"]
            )
        super().__init__(orientation, cross(towards_first, other))


def _azimuth(point: Mapping[str, Any], orientation: float) -> float:
    """The absolute azimuth of an opening or point that must have one."""
    azimuth = resolve_azimuth(point, orientation)
    if azimuth is None:
        raise ValueError("a point of a straight edge needs an azimuth")
    return azimuth


def _distance(points: Sequence[Point] | None) -> float | None:
    """The `distance` on the first point of a limit, if any."""
    if not points:
        return None
    distance = points[0].get("distance")
    return None if distance is None else float(distance)


def make_limit(points: Sequence[Point] | None, orientation: float) -> Limit | None:
    """Turn the configured points of a limit into a Limit (None if not given)."""
    if not points:
        return None
    first = points[0]
    if len(points) == 2 or first.get("angle") is not None:
        return InclinedEdge(orientation, points)
    azimuth = resolve_azimuth(first, orientation)
    if azimuth is None:
        return Horizon(first["elevation"])
    return HorizontalEdge(orientation, azimuth, first["elevation"])


def profile_angle(orientation: float, azimuth: float, elevation: float) -> float | None:
    """The sun's profile angle (degrees): its elevation seen from the side.

    tan ε′ = tan ε / cos α, with α the azimuth relative to straight out
    (docs/math.md). None while the sun is 90° or more to the side (behind
    the wall), where it isn't defined.
    """
    a, e = math.radians(azimuth - orientation), math.radians(elevation)
    if math.cos(a) <= _EPSILON:
        return None
    return math.degrees(math.atan2(math.sin(e), math.cos(e) * math.cos(a)))


@dataclass(frozen=True)
class Heights:
    """A window's heights, in metres, for the open limit.

    glass, sill: height of the glass, and of its bottom above the floor
    (None: not given). depth: how far direct sun may reach into the room;
    measuring: the height at which that depth is measured (0: the floor).
    Those two aren't in the window's config: they're settings of its device
    (number.py), applied with SunExposure.set_room.
    """

    glass: float | None = None
    sill: float | None = None
    depth: float = 0.0
    measuring: float = 0.0

    @property
    def complete(self) -> bool:
        """Whether the glass and sill heights are known."""
        return self.glass is not None and self.sill is not None


@dataclass(frozen=True)
class Opening:
    """A range of azimuths with the same obstacles, from `start` to the next one."""

    start: float
    above: Limit | None = None  # blocks the sun from below
    below: Limit | None = None  # blocks the sun from above
    # Horizontal distance from the glass to the `below` edge (metres), if given
    below_distance: float | None = None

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
        `azimuth` (or `relative_azimuth`) and optional `above` and `below`
        points. Raises ValueError for points that don't describe a possible
        edge.
        """
        self.orientation: float = config["orientation"]
        # Sorted by start azimuth; the last opening only marks the end.
        self.openings: list[Opening] = sorted(
            (
                Opening(
                    start=_azimuth(opening, self.orientation),
                    above=make_limit(opening.get("above"), self.orientation),
                    below=make_limit(opening.get("below"), self.orientation),
                    below_distance=_distance(opening.get("below")),
                )
                for opening in config["openings"]
            ),
            key=lambda opening: opening.start,
        )
        self._starts = [opening.start for opening in self.openings]
        if self._starts[-1] - self._starts[0] > 360:
            raise ValueError("the openings span more than 360°")
        self.heights = Heights(
            glass=config.get("glass_height"),
            sill=config.get("sill_height"),
        )
        self._check_edges_above_glass()

    def set_room(self, depth: float, measuring: float) -> None:
        """How far direct sun may reach into the room, and at what height
        that's measured (metres), for the open limit."""
        self.heights = replace(self.heights, depth=depth, measuring=measuring)

    def _check_edges_above_glass(self) -> None:
        """An edge from above with a distance must lie above the glass.

        Measured from the bottom of the glass (the worst case), the edge is
        p · tan ε′ above it, where ε′ is its profile angle. That's checked at
        both ends of its opening (ε′ changes monotonically in between).
        """
        glass = self.heights.glass
        if glass is None:
            return
        for opening, end in zip(self.openings, self._starts[1:], strict=False):
            if opening.below is None or opening.below_distance is None:
                continue
            for azimuth in (opening.start, end):
                height = self._edge_height(opening, azimuth)
                if height is not None and height < glass - 1e-6:
                    raise ValueError(
                        f"the edge from above of the opening at {opening.start:g}° is"
                        f" only {height:.2f} m above the bottom of the glass at"
                        f" {azimuth:g}°, but the glass is {glass:g} m high; check"
                        " its distance, or the glass height"
                    )

    def _edge_height(self, opening: Opening, azimuth: float) -> float | None:
        """Height of an opening's `below` edge above the bottom of the glass,
        seen at an azimuth (None if it can't be told)."""
        if opening.below is None or opening.below_distance is None:
            return None
        # Relative to straight out, in -180..180 (openings may run past 360,
        # e.g. 330..510 for a window facing 60), and not exactly along the
        # wall, where the profile angle isn't defined
        delta = (azimuth - self.orientation + 180) % 360 - 180
        delta = max(-89.9, min(89.9, delta))
        edge = profile_angle(
            0, delta, opening.below.elevation_at(self.orientation + delta)
        )
        if edge is None:
            return None
        return opening.below_distance * math.tan(math.radians(edge))

    def profile_angle(self, azimuth: float, elevation: float) -> float | None:
        """The sun's profile angle relative to the window (None: behind it)."""
        return profile_angle(self.orientation, azimuth, elevation)

    def open_limit(
        self, azimuth: float, elevation: float, lit_top: float | None = None
    ) -> float:
        """How much of the glass, from the bottom, may stay uncovered (in %)
        so that direct sun reaches at most `depth` into the room.

        100 while the sun doesn't shine in, or stays within the depth (e.g.
        a balcony already shades the upper glass). Without the glass and
        sill heights, the whole glass counts as lit: 0 while the sun shines
        in. docs/math.md explains the geometry.

        lit_top (metres above the bottom of the glass): something else, such
        as an awning, shades the glass above it (awning.py).
        """
        if not self.is_sunlit(azimuth, elevation):
            return 100.0
        heights = self.heights
        sun = self.profile_angle(azimuth, elevation)
        if not heights.complete or sun is None:
            return 0.0
        assert heights.glass is not None and heights.sill is not None
        tan_sun = math.tan(math.radians(sun))
        lit = self._lit(azimuth, tan_sun)
        if lit_top is not None:
            lit = min(lit, max(lit_top, 0.0))
        allowed = self._allowed(tan_sun)
        if lit <= 0 or heights.sill + lit <= allowed:
            # No glass lit (something shades all of it), or none too high
            return 100.0
        return min(max((allowed - heights.sill) / heights.glass * 100, 0.0), 100.0)

    def _lit(self, azimuth: float, tan_sun: float) -> float:
        """The lit part of the glass, from its bottom (metres): up to the
        shadow line of the edge from above, at most the whole glass."""
        assert self.heights.glass is not None
        lit = self.heights.glass
        opening = self.opening_at(azimuth)
        edge = None if opening is None else self._edge_height(opening, azimuth)
        if opening is not None and edge is not None:
            assert opening.below_distance is not None
            shadow = edge - opening.below_distance * tan_sun
            lit = min(lit, max(shadow, 0.0))
        return lit

    def _allowed(self, tan_sun: float) -> float:
        """Sun entering at height h reaches the measuring height at a depth
        of (h - measuring) / tan ε′: at most `depth` up to this height."""
        return self.heights.measuring + self.heights.depth * tan_sun

    def shade_band(
        self, azimuth: float, elevation: float
    ) -> tuple[float, float] | None:
        """The part of the glass that lets the sun in beyond the depth, as
        heights above the floor (from, to); None if there is none.

        That's the part an awning has to shade: what the open limit would
        cover, without the part an edge from above already shades. Needs
        the glass and sill heights (None without them).
        """
        heights = self.heights
        if not heights.complete or not self.is_sunlit(azimuth, elevation):
            return None
        sun = self.profile_angle(azimuth, elevation)
        if sun is None:
            return None
        assert heights.sill is not None
        tan_sun = math.tan(math.radians(sun))
        low = max(heights.sill, self._allowed(tan_sun))
        high = heights.sill + self._lit(azimuth, tan_sun)
        return (low, high) if high > low else None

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
