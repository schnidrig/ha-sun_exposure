"""Awnings: how far to extend them, and how much they shade (optional add-on).

Pure computation, no Home Assistant, like exposure.py. Everything is in the
world frame of placement.py (x east, y north, z up from ±0.00).

An awning (Awning) is described by where it hangs (its facade, the offset of
its centre, the level of the ground below it), its width, the height of its
cassette, its valance, and the lower edge of the valance measured at a few
cover positions (EdgePoint). The arms and the fabric sag under their own
weight, more the further they extend, so the edge is measured rather than
computed from a pitch. Between the measured positions it's linear; position
0 (in) is the cassette. A motorised valance can drop further below the
fixed edge (valance_drop).

At a position, the awning shades with two flat rectangles: the valance,
hanging from the front bar, and the fabric, from the cassette to the top of
the bar. A point is in its shade if the ray from the point to the sun
crosses one of them.

Its targets (Target) are what it should keep in shade: the glass of windows
(WindowTarget: only the part that lets the sun in beyond the window's depth,
exposure.SunExposure.shade_band) and areas on the terrace (AreaTarget: a
polygon at a height, with its own view of the sky). Each is a set of sample
points.

AwningShade computes all awnings together, so that a target under several
awnings is shared between them:

- clear-sky: for each point that needs shade and each awning over it, the
  least extension that shades the point. The point goes to the awning that
  needs the least. Of a target's points, the cheapest `required` share is
  chosen; each awning extends to the largest need among its chosen points.
- needed: the clear-sky extension is above 0, and fully out the awning
  would shade at least its min_gain (Least shade worth extending, default
  MIN_GAIN) of the sunlit part of one of its targets (not for the few
  points it reaches of low sun from the side).
- live: from the awnings' current positions, how much of each target is in
  shade, and for windows the top of the lit glass (for the open limit with
  awning).

With a motorised valance, the strategy says which goes first: the arms
(STRATEGY_ARMS_FIRST: extend as far as needed, lower the valance only when
fully out) or the valance (STRATEGY_VALANCE_FIRST: lower it fully, then
extend as far as still needed).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
import math
from typing import Any

from .exposure import SunExposure, Vector, direction
from .placement import Facade, related, right

STRATEGY_ARMS_FIRST = "arms_first"
STRATEGY_VALANCE_FIRST = "valance_first"
STRATEGIES = (STRATEGY_ARMS_FIRST, STRATEGY_VALANCE_FIRST)

# Bisection steps for an extension or a drop (100 % / 2^9: about 0.2 %), and
# for a height on the glass (2 m / 2^8: under 1 cm)
_STEPS = 9
_HEIGHT_STEPS = 8
_EPSILON = 1e-9

# The view of an area without openings: the half of the sky in front of
# its facade
DEFAULT_AREA_VIEW: list[dict[str, float]] = [
    {"relative_azimuth": -90},
    {"relative_azimuth": 90},
]

# About this many sample points per target
WINDOW_COLUMNS = 12
WINDOW_ROWS = 12
AREA_POINTS = 200

# Columns across the glass, as fractions of its width, for the top of the lit
# glass (the edges a little inside); each stands for 1/12 of the width
LIT_TOP_COLUMNS = tuple(0.02 + 0.96 * i / 11 for i in range(12))

# An awning is needed only if, fully out, it would shade at least this share
# of the sunlit part of one of its targets (by default; a setting per awning)
MIN_GAIN = 0.1

# (extension %, valance drop %)
type Need = tuple[float, float]


def _add(a: Vector, b: Vector) -> Vector:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vector, b: Vector) -> Vector:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(a: Vector, k: float) -> Vector:
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a: Vector, b: Vector) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vector, b: Vector) -> Vector:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def sun_vector(azimuth: float, elevation: float) -> Vector:
    """Unit vector to the sun in the world frame."""
    return direction(azimuth, elevation)


@dataclass(frozen=True)
class Quad:
    """A flat rectangle: a corner and its two sides u and v, at right angles."""

    corner: Vector
    u: Vector
    v: Vector

    def hit(self, point: Vector, sun: Vector) -> bool:
        """Does the ray from the point towards the sun cross the rectangle?

        A ray that only touches an edge counts as crossing.
        """
        normal = _cross(self.u, self.v)
        facing = _dot(sun, normal)
        if abs(facing) < _EPSILON:
            return False
        t = _dot(_sub(self.corner, point), normal) / facing
        if t <= 1e-6:
            return False
        on_plane = _sub(_add(point, _scale(sun, t)), self.corner)
        a = _dot(on_plane, self.u) / _dot(self.u, self.u)
        b = _dot(on_plane, self.v) / _dot(self.v, self.v)
        return -1e-6 <= a <= 1 + 1e-6 and -1e-6 <= b <= 1 + 1e-6


@dataclass(frozen=True)
class EdgePoint:
    """The valance's lower edge at one cover position.

    position: cover position in % (100: fully out); out: metres out from
    the wall's outer face; height: metres above the ground below the awning.
    """

    position: float
    out: float
    height: float


def _bisect(test: Callable[[float], bool], high: float = 100.0) -> float:
    """The smallest x in 0..high for which test(x) holds, rounded up to
    0.1; test(high) must hold, and test must stay true above that x."""
    low = 0.0
    if test(low):
        return 0.0
    for _ in range(_STEPS):
        middle = (low + high) / 2
        if test(middle):
            high = middle
        else:
            low = middle
    return min(math.ceil(high * 10 - 1e-6) / 10, 100.0)


class Awning:
    """One awning: where it hangs and the shape of its edge."""

    def __init__(
        self,
        name: str,
        facade: Facade,
        *,
        offset: float,
        level: float,
        width: float,
        mount_height: float,
        valance_height: float,
        edge: Sequence[EdgePoint],
        valance_drop: float = 0.0,
        min_gain: float = MIN_GAIN,
    ) -> None:
        """Check the description and keep it. Raises ValueError if the edge
        can't be an awning's (see check_edge). min_gain: the least share of
        a target's sunlit part it must be able to shade to be needed."""
        self.name = name
        self.min_gain = min_gain
        self.facade = facade
        self.offset = offset
        self.level = level
        self.width = width
        self.mount_height = mount_height
        self.valance_height = valance_height
        self.valance_drop = valance_drop
        self.edge = sorted(edge, key=lambda point: point.position)
        check_edge(self.edge, mount_height, valance_height, valance_drop)
        # Position 0: the lower edge of the valance just below the cassette
        self._table = [(0.0, 0.0, mount_height - valance_height)] + [
            (p.position, p.out, p.height) for p in self.edge
        ]
        r = right(facade.orientation)
        self._along: Vector = (r[0] * width, r[1] * width, 0.0)

    @property
    def orientation(self) -> float:
        """The awning's orientation: its facade's."""
        return self.facade.orientation

    @property
    def motorised(self) -> bool:
        """Whether its valance can drop further."""
        return self.valance_drop > 0

    def edge_at(self, position: float) -> tuple[float, float]:
        """(out, height above the ground) of the valance's lower edge at a
        cover position, linear between the measured positions."""
        position = min(max(position, 0.0), 100.0)
        for (p0, out0, h0), (p1, out1, h1) in zip(
            self._table, self._table[1:], strict=False
        ):
            if position <= p1:
                k = (position - p0) / (p1 - p0)
                return (out0 + k * (out1 - out0), h0 + k * (h1 - h0))
        _, out, height = self._table[-1]
        return out, height

    def quads(self, position: float, drop: float = 0.0) -> list[Quad]:
        """The awning's shading rectangles at a cover position (%) and a
        valance drop (% of valance_drop). None while it's in."""
        if position <= 0:
            return []
        out, height = self.edge_at(position)
        edge = (
            self.level + height - self.valance_drop * min(max(drop, 0.0), 100.0) / 100
        )
        bar = self.level + height + self.valance_height
        cassette = self.level + self.mount_height
        left = self.offset - self.width / 2
        valance = Quad(
            self.facade.point(left, out, edge), self._along, (0.0, 0.0, bar - edge)
        )
        start = self.facade.point(left, 0.0, cassette)
        fabric = Quad(
            start, self._along, _sub(self.facade.point(left, out, bar), start)
        )
        return [valance, fabric]

    def shades(
        self, point: Vector, sun: Vector, position: float, drop: float = 0.0
    ) -> bool:
        """Is the point in the awning's shade at this position and drop?"""
        return any(quad.hit(point, sun) for quad in self.quads(position, drop))

    def need(self, point: Vector, sun: Vector, strategy: str) -> Need | None:
        """The least (extension, drop) that shades the point; None if the
        awning can't shade it at all."""
        if not self.motorised:
            if not self.shades(point, sun, 100):
                return None
            return (_bisect(lambda p: self.shades(point, sun, p)), 0.0)
        if strategy == STRATEGY_VALANCE_FIRST:
            if not self.shades(point, sun, 100, 100):
                return None
            return (_bisect(lambda p: self.shades(point, sun, p, 100)), 100.0)
        if self.shades(point, sun, 100):
            return (_bisect(lambda p: self.shades(point, sun, p)), 0.0)
        if self.shades(point, sun, 100, 100):
            return (100.0, _bisect(lambda d: self.shades(point, sun, 100, d)))
        return None

    def full(self, strategy: str) -> Need:
        """Fully out, the valance down if it can drop: the most it can do."""
        return (100.0, 100.0 if self.motorised else 0.0)


def check_edge(
    edge: Sequence[EdgePoint],
    mount_height: float,
    valance_height: float,
    valance_drop: float = 0.0,
) -> None:
    """Refuse an edge that can't be an awning's (ValueError).

    The positions increase up to 100 (fully out, required); the edge goes
    further out with each, and never rises again (more extension must never
    shade less); it stays below the cassette and, with the valance down,
    above the ground.
    """
    if not edge:
        raise ValueError("the edge needs at least the fully extended position")
    positions = [point.position for point in edge]
    if positions[-1] != 100:
        raise ValueError("the edge needs the fully extended position (100 %)")
    if any(b <= a for a, b in zip(positions, positions[1:], strict=False)):
        raise ValueError("each position of the edge may be given only once")
    if positions[0] <= 0:
        raise ValueError("the positions of the edge must be above 0 %")
    outs = [point.out for point in edge]
    if outs[0] <= 0 or any(b <= a for a, b in zip(outs, outs[1:], strict=False)):
        raise ValueError("the edge must go further out at each larger position")
    heights = [mount_height - valance_height] + [point.height for point in edge]
    if any(b > a + 1e-9 for a, b in zip(heights, heights[1:], strict=False)):
        raise ValueError(
            "the edge must not rise as the awning extends (and starts below"
            " the cassette, by the valance's height)"
        )
    if heights[-1] - valance_drop < 0:
        raise ValueError("the valance would reach below the ground")


@dataclass(frozen=True)
class TargetPoint:
    """A sample point of a target, in the world frame; for a window, also
    its height above the room's floor."""

    world: Vector
    height: float = 0.0


class Target(ABC):
    """Something to keep in shade: sample points, and which need shade."""

    name: str
    points: list[TargetPoint]
    required: float = 1.0  # share of the points that need shade, 0..1
    active: bool = True

    @abstractmethod
    def needing(self, azimuth: float, elevation: float) -> list[int]:
        """Indices of the points that the sun reaches and that need shade."""


class WindowTarget(Target):
    """A window's glass, where the window's position puts it.

    Needs the window's heights (glass, sill) and glass_width. Only the part
    of the glass that lets the sun in beyond the window's depth needs shade
    (SunExposure.shade_band), so the window's own openings, balcony and
    depth all count. All of it is required, less the share `allowed` (0..1,
    Sun allowed on the glass): a narrow strip of sun, through the gap
    between two awnings say, is ignored up to that share.
    """

    def __init__(
        self,
        name: str,
        exposure: SunExposure,
        facade: Facade,
        *,
        offset: float,
        setback: float,
        level: float,
        glass_width: float,
        allowed: float = 0.0,
    ) -> None:
        """Place the glass and its sample points."""
        heights = exposure.heights
        if not heights.complete or glass_width <= 0:
            raise ValueError(
                f"{name}: a window under an awning needs its glass and sill"
                " heights and its glass width"
            )
        self.name = name
        self.exposure = exposure
        self.facade = facade
        self.level = level
        self.glass_width = glass_width
        self.allow(allowed)
        r = right(exposure.orientation)  # the glass follows the window
        self._along: Vector = (r[0], r[1], 0.0)
        self._centre = facade.point(offset, -setback, 0.0)
        assert heights.glass is not None and heights.sill is not None
        self.glass = heights.glass
        self.sill = heights.sill
        # On the edges of the glass too: its bottom row decides how far out
        self.points = [
            TargetPoint(
                self.at(i / (WINDOW_COLUMNS - 1), j / (WINDOW_ROWS - 1) * self.glass),
                self.sill + j / (WINDOW_ROWS - 1) * self.glass,
            )
            for i in range(WINDOW_COLUMNS)
            for j in range(WINDOW_ROWS)
        ]

    def allow(self, allowed: float) -> None:
        """Set the share of the glass that may get sun (0..1)."""
        self.allowed = min(max(allowed, 0.0), 1.0)
        self.required = 1.0 - self.allowed

    def at(self, across: float, up: float) -> Vector:
        """A point of the glass: `across` its width (0 left, 1 right, looking
        out) and `up` metres above its bottom."""
        s = (across - 0.5) * self.glass_width
        return (
            self._centre[0] + s * self._along[0],
            self._centre[1] + s * self._along[1],
            self.level + self.sill + up,
        )

    def needing(self, azimuth: float, elevation: float) -> list[int]:
        """The points in the band of glass that lets the sun in too deep."""
        band = self.exposure.shade_band(azimuth, elevation)
        if band is None:
            return []
        low, high = band
        return [i for i, point in enumerate(self.points) if low <= point.height <= high]


class AreaTarget(Target):
    """An area on the terrace: a polygon at a height, with its own view."""

    def __init__(
        self,
        name: str,
        facade: Facade,
        *,
        level: float,
        height: float,
        corners: Sequence[tuple[float, float]],
        openings: Sequence[Mapping[str, Any]] | None = None,
        required: float = 1.0,
        active: bool = True,
    ) -> None:
        """Place the area and its sample points. corners: (offset, out) on
        its facade. Raises ValueError for a polygon that isn't one."""
        check_polygon(corners)
        self.name = name
        self.facade = facade
        self.corners = list(corners)
        self.required = required
        self.active = active
        self.view = SunExposure(
            {
                "orientation": facade.orientation,
                "openings": list(openings or DEFAULT_AREA_VIEW),
            }
        )
        z = level + height
        self.points = [
            TargetPoint(facade.point(x, y, z)) for x, y in grid(self.corners)
        ]

    def needing(self, azimuth: float, elevation: float) -> list[int]:
        """All points while the sun reaches the area, else none."""
        if not self.view.is_sunlit(azimuth, elevation):
            return []
        return list(range(len(self.points)))

    def lit(self, azimuth: float, elevation: float) -> bool:
        """Does the sun reach the area (without any awning)?"""
        return self.view.is_sunlit(azimuth, elevation)


def polygon_area(corners: Sequence[tuple[float, float]]) -> float:
    """The area of a polygon (shoelace formula), always positive."""
    return abs(
        sum(
            x0 * y1 - x1 * y0
            for (x0, y0), (x1, y1) in zip(
                corners, [*corners[1:], corners[0]], strict=True
            )
        )
        / 2
    )


def _segments_cross(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    """Do the segments ab and cd cross (properly, not just touch)?"""

    def side(
        p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]
    ) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2 = side(c, d, a), side(c, d, b)
    d3, d4 = side(a, b, c), side(a, b, d)
    return d1 * d2 < 0 and d3 * d4 < 0


def check_polygon(corners: Sequence[tuple[float, float]]) -> None:
    """Refuse corners that don't make an area (ValueError): fewer than 3,
    no area, or edges that cross."""
    if len(corners) < 3:
        raise ValueError("an area needs at least 3 corners")
    edges = list(zip(corners, [*corners[1:], corners[0]], strict=True))
    for i, (a, b) in enumerate(edges):
        for j in range(i + 2, len(edges)):
            if i == 0 and j == len(edges) - 1:
                continue  # neighbours across the start
            c, d = edges[j]
            if _segments_cross(a, b, c, d):
                raise ValueError("the edges of the area cross")
    if polygon_area(corners) < 1e-4:
        raise ValueError("the corners of the area enclose no area")


def inside(point: tuple[float, float], corners: Sequence[tuple[float, float]]) -> bool:
    """Is the point inside the polygon (even-odd rule)?"""
    x, y = point
    result = False
    for (x0, y0), (x1, y1) in zip(corners, [*corners[1:], corners[0]], strict=True):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            result = not result
    return result


def grid(
    corners: Sequence[tuple[float, float]], count: int = AREA_POINTS
) -> list[tuple[float, float]]:
    """About `count` points spread evenly inside a polygon (cell centres of
    a square grid); at least its centre of mass."""
    spacing = math.sqrt(polygon_area(corners) / count)
    xs = [x for x, _ in corners]
    ys = [y for _, y in corners]
    points = [
        (x0 + (i + 0.5) * spacing, y0 + (j + 0.5) * spacing)
        for x0, y0 in [(min(xs), min(ys))]
        for i in range(math.ceil((max(xs) - x0) / spacing))
        for j in range(math.ceil((max(ys) - y0) / spacing))
    ]
    points = [p for p in points if inside(p, corners)]
    if not points:
        points = [(sum(xs) / len(xs), sum(ys) / len(ys))]
    return points


@dataclass
class AwningResult:
    """What one awning should do under a clear sky.

    extension: cover position %; valance: drop % (0 up); targets: the
    extension each of its targets needs from it; deciding: the target that
    needs the most; insufficient: its targets that even fully out it (with
    the others) can't shade enough; gains: for each target that needs
    shade, the share of its sunlit part the awning could shade fully out;
    min_gain: the awning's, for helps.
    """

    extension: float = 0.0
    valance: float = 0.0
    targets: dict[str, float] = field(default_factory=dict)
    deciding: str | None = None
    insufficient: list[str] = field(default_factory=list)
    gains: dict[str, float] = field(default_factory=dict)
    min_gain: float = MIN_GAIN

    @property
    def helps(self) -> bool:
        """Whether it's needed: it extends, and fully out it shades a
        meaningful part (min_gain) of one of its targets."""
        return self.extension > 0 and any(
            gain >= self.min_gain - _EPSILON for gain in self.gains.values()
        )


@dataclass
class TargetResult:
    """How a target fares under a clear sky: how many of its points need
    shade, and whether its awnings can give it enough."""

    needing: int = 0
    total: int = 0
    insufficient: bool = False
    by: dict[str, float] = field(default_factory=dict)


@dataclass
class ClearSky:
    """The clear-sky result of all awnings and targets at one moment."""

    awnings: dict[str, AwningResult] = field(default_factory=dict)
    targets: dict[str, TargetResult] = field(default_factory=dict)


# Where an awning is now: (cover position %, valance drop %)
type Position = tuple[float, float]


class AwningShade:
    """All awnings and their targets, computed together."""

    def __init__(
        self,
        awnings: Mapping[str, Awning],
        targets: Mapping[str, Target],
        links: Mapping[str, Sequence[str]],
    ) -> None:
        """links: for each awning, the names of its targets. Raises
        ValueError for a target on a facade that can't be related to the
        awning's, or a window facing away from it."""
        self.awnings = dict(awnings)
        self.targets = dict(targets)
        self.under: dict[str, list[str]] = {}
        for name, target_names in links.items():
            awning = self.awnings[name]
            for target_name in target_names:
                target = self.targets.get(target_name)
                if target is None:
                    continue
                check_layout(awning, target)
                self.under.setdefault(target_name, []).append(name)

    def clear_sky(
        self,
        azimuth: float,
        elevation: float,
        strategies: Mapping[str, str] | None = None,
        *,
        all_active: bool = False,
    ) -> ClearSky:
        """Each awning's clear-sky extension and valance, with the targets
        shared per point (module docstring). all_active: count areas that
        are switched off too (for the calendar: geometry ahead of time)."""
        strategies = strategies or {}
        result = ClearSky(
            awnings={
                name: AwningResult(min_gain=awning.min_gain)
                for name, awning in self.awnings.items()
            },
        )
        if elevation <= 0:
            return result
        sun = sun_vector(azimuth, elevation)
        for name, target in self.targets.items():
            over = self.under.get(name)
            if not over:
                continue
            outcome = TargetResult(total=len(target.points))
            result.targets[name] = outcome
            if not target.active and not all_active:
                continue
            needing = target.needing(azimuth, elevation)
            outcome.needing = len(needing)
            if not needing:
                continue
            best: list[tuple[str, Need] | None] = []
            can_help: set[str] = set()
            reach = dict.fromkeys(over, 0)  # points each awning can shade
            for index in needing:
                point = target.points[index].world
                cheapest: tuple[str, Need] | None = None
                for awning_name in over:
                    awning = self.awnings[awning_name]
                    need = awning.need(
                        point, sun, strategies.get(awning_name, STRATEGY_ARMS_FIRST)
                    )
                    if need is None:
                        continue
                    can_help.add(awning_name)
                    reach[awning_name] += 1
                    if cheapest is None or need < cheapest[1]:
                        cheapest = (awning_name, need)
                best.append(cheapest)
            for awning_name, points in reach.items():
                result.awnings[awning_name].gains[name] = points / len(needing)
            count = math.ceil(target.required * len(needing) - 1e-9)
            chosen = sorted(
                best, key=lambda item: (item is None, item[1] if item else (0.0, 0.0))
            )[:count]
            needs: dict[str, Need] = {}
            for item in chosen:
                if item is None:
                    continue
                awning_name, (extension, drop) = item
                old = needs.get(awning_name, (0.0, 0.0))
                needs[awning_name] = (max(old[0], extension), max(old[1], drop))
            if any(item is None for item in chosen):
                outcome.insufficient = True
                for awning_name in can_help:
                    awning = self.awnings[awning_name]
                    needs[awning_name] = awning.full(
                        strategies.get(awning_name, STRATEGY_ARMS_FIRST)
                    )
            for awning_name, (extension, drop) in needs.items():
                outcome.by[awning_name] = extension
                awning_result = result.awnings[awning_name]
                awning_result.targets[name] = extension
                if outcome.insufficient:
                    awning_result.insufficient.append(name)
                if extension > awning_result.extension:
                    awning_result.extension = extension
                    awning_result.deciding = name
                awning_result.valance = max(awning_result.valance, drop)
        return result

    def needed(
        self,
        awning: str,
        azimuth: float,
        elevation: float,
        strategies: Mapping[str, str] | None = None,
    ) -> bool:
        """Whether the awning is needed under a clear sky (AwningResult.helps:
        it extends and shades a meaningful part of a target), every area
        counted as active. Quick while
        none of its targets needs shade: then the extensions aren't
        computed at all."""
        if elevation <= 0:
            return False
        if not any(
            self.targets[name].needing(azimuth, elevation)
            for name, over in self.under.items()
            if awning in over
        ):
            return False
        result = self.clear_sky(azimuth, elevation, strategies, all_active=True)
        return result.awnings[awning].helps

    def _shaded(
        self, target: str, point: Vector, sun: Vector, positions: Mapping[str, Position]
    ) -> bool:
        return any(
            self.awnings[name].shades(point, sun, *positions[name])
            for name in self.under.get(target, [])
            if name in positions
        )

    def shade(
        self,
        target: str,
        azimuth: float,
        elevation: float,
        positions: Mapping[str, Position],
    ) -> float:
        """The share of a target in shade now (%), from anything: its view,
        or its awnings at their current positions. Awnings whose position
        isn't known count as in."""
        item = self.targets[target]
        needing = item.needing(azimuth, elevation) if elevation > 0 else []
        if not item.points:
            return 100.0
        if not needing:
            return 100.0
        sun = sun_vector(azimuth, elevation)
        lit = sum(
            1
            for index in needing
            if not self._shaded(target, item.points[index].world, sun, positions)
        )
        return round((1 - lit / len(item.points)) * 100, 1)

    def lit_top(
        self,
        window: str,
        azimuth: float,
        elevation: float,
        positions: Mapping[str, Position],
    ) -> float | None:
        """The top of the glass the window's awnings leave lit now (metres
        above the bottom of the glass), in the worst column across the
        glass, leaving out the worst columns up to the window's allowed
        share of its width; None if it has no awnings or the sun is down."""
        target = self.targets.get(window)
        if not isinstance(target, WindowTarget) or elevation <= 0:
            return None
        if not any(name in positions for name in self.under.get(window, [])):
            return None
        sun = sun_vector(azimuth, elevation)

        def shaded(across: float, up: float) -> bool:
            return self._shaded(window, target.at(across, up), sun, positions)

        tops: list[float] = []
        for across in LIT_TOP_COLUMNS:
            if not shaded(across, target.glass):
                tops.append(target.glass)
                continue
            if shaded(across, 0.0):
                tops.append(0.0)
                continue
            low, high = 0.0, target.glass
            for _ in range(_HEIGHT_STEPS):
                middle = (low + high) / 2
                if shaded(across, middle):
                    high = middle
                else:
                    low = middle
            tops.append(high)
        tops.sort(reverse=True)
        skip = math.floor(target.allowed * len(tops) + 1e-9)
        return tops[min(skip, len(tops) - 1)]


def check_layout(awning: Awning, target: Target) -> None:
    """Refuse a target that can't be placed under the awning (ValueError):
    on a facade that can't be related to the awning's, or a window facing
    away from it."""
    facade = target.facade if isinstance(target, (WindowTarget, AreaTarget)) else None
    if facade is not None and not related(awning.facade, facade):
        raise ValueError(
            f"{target.name} is on the facade {facade.name}, {awning.name} on"
            f" {awning.facade.name}: give both facades an origin to relate them"
        )
    if isinstance(target, WindowTarget):
        turned = (target.exposure.orientation - awning.orientation + 180) % 360 - 180
        if abs(turned) >= 90:
            raise ValueError(f"{target.name} faces away from the awning {awning.name}")
