"""Where things are: the facade frame, for awnings (optional add-on).

Pure computation, no Home Assistant, like exposure.py. Only awnings and
the windows and areas under them use it; windows on their own don't.

Positions are given per facade, as on building plans:

- a facade is one outer wall: its `orientation` (the azimuth straight out
  of it) and a reference point on its outer face, chosen by the user (its
  centre, say, or a corner)
- `offset`: along the facade from the reference point, in metres, positive
  to the right looking out
- `out`: out from the outer face (negative: behind it, e.g. the glass
  set back in the wall)
- heights: above one zero for the whole house, the ground floor's floor
  (±0.00); things lower are negative

Everything is converted into one frame for the whole house, the world
frame, in metres: x east, y north, z up. A facade's `origin` says where its
reference point lies in it. Facades without an origin are put at (0, 0):
that's fine for things on the same facade, but things on two facades can
only be related if both have an origin (has_origin).

Directions to the sun in the world frame: exposure.direction with the
orientation 0 (north), i.e. direction(azimuth, elevation).
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from .exposure import Vector


def right(orientation: float) -> tuple[float, float]:
    """Unit vector (east, north) along a wall facing `orientation`, to the
    right looking out."""
    a = math.radians(orientation)
    return (math.cos(a), -math.sin(a))


def outward(orientation: float) -> tuple[float, float]:
    """Unit vector (east, north) straight out of a wall facing `orientation`."""
    a = math.radians(orientation)
    return (math.sin(a), math.cos(a))


@dataclass(frozen=True)
class Facade:
    """One outer wall, with its reference point."""

    name: str
    orientation: float
    origin: tuple[float, float] | None = None

    @property
    def has_origin(self) -> bool:
        """Whether its reference point is placed in the world frame."""
        return self.origin is not None

    def point(self, offset: float, out: float, z: float) -> Vector:
        """A point given on this facade, in the world frame."""
        east, north = self.origin or (0.0, 0.0)
        r, o = right(self.orientation), outward(self.orientation)
        return (
            east + offset * r[0] + out * o[0],
            north + offset * r[1] + out * o[1],
            z,
        )

    def local(self, point: Vector) -> tuple[float, float, float]:
        """A world point as (offset, out, z) on this facade."""
        east, north = self.origin or (0.0, 0.0)
        dx, dy = point[0] - east, point[1] - north
        r, o = right(self.orientation), outward(self.orientation)
        return (dx * r[0] + dy * r[1], dx * o[0] + dy * o[1], point[2])


def related(first: Facade, second: Facade) -> bool:
    """Whether things on these two facades can be placed relative to each
    other: the same facade, or both with an origin."""
    return first.name == second.name or (first.has_origin and second.has_origin)
