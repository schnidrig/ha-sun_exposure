"""The preview of an awning (optional add-on): from above and from the side.

Pure computation, no Home Assistant, like preview.py; image.py serves it as
the awning's Preview image. Everything is drawn in the frame of the
awning's facade (placement.py): along the wall (offset, to the right
looking out), out from it, and heights above ±0.00.

- From above: the house wall at the bottom, out going up. The awning where it is
  now (filled), the clear-sky extension (dashed outline), the windows'
  glass, the areas with their sample points (lit or in the awning's shade),
  the awning's shadow on the ground, and an arrow from the sun. The view
  widens to the side where the shadow falls in front of the wall (sun from
  the side), up to two widths beyond that end and three reaches out.
- From the side: a section through the awning's middle. The house wall, the
  ground, the windows' glass and the areas at their heights, the awning
  where it is now and at the clear-sky extension (dashed), and its shadow
  (the sun's rays past the cassette and the valance's lower edge, at the
  profile angle). Sun from the side is drawn by its profile angle, as for a
  window's open limit (docs/shading.md). When the sun is so far to the
  side that the shadow of the middle falls beyond the awning's end, the
  title says so: the shade drawn there isn't on the cut.

The house wall is where the windows and areas are given from: the nearest
of their facades behind the cassette that runs parallel to the awning's. An
awning whose own facade is in front of the house (cassettes on a balcony's
posts, under a patio roof) then hangs from a post, and the house behind it
is drawn where it is. Without such a facade, the awning's own is the wall.

Only this awning is drawn; a target under two awnings also gets the other's
shade, which its own entities count.
"""

from __future__ import annotations

from collections.abc import Sequence
import math

from .awning import AreaTarget, Awning, Target, WindowTarget, sun_vector
from .exposure import Vector
from .preview import XY, pts, svg, tag, text

type Sun = tuple[float, float]
type Position = tuple[float, float]

WIDTH = 560.0
MARGIN = 24.0
PLAN_HEIGHT = 300.0  # at most
SECTION_HEIGHT = 230.0  # at most

STYLE = """
.aw{fill:#f2b866;fill-opacity:.85;stroke:#9a6416;stroke-width:1.5}
.awtop{fill:#f2b866;fill-opacity:.3;stroke:#9a6416;stroke-width:2}
.awline{stroke:#9a6416;stroke-width:3;fill:none;stroke-linecap:round}
.awclear{stroke:#9a6416;stroke-width:1.5;stroke-dasharray:6 4;fill:none}
.shadow{fill:#59636e;fill-opacity:.22}
.shadowg{opacity:.22}.shadowpart{fill:#59636e}
.glass{stroke:#0969da;stroke-width:4;stroke-linecap:round}
.area{fill:#a8c49a;fill-opacity:.35;stroke:#4c7a43;stroke-width:1.5}
.plit{fill:#e8590c}.pshade{fill:#59636e;fill-opacity:.6}
.ray{stroke:#e8590c;stroke-width:1;stroke-dasharray:3 3;fill:none}
.ground{stroke:#6e7781;stroke-width:2}
.post{stroke:#6e7781;stroke-width:4;stroke-linecap:round}
.arrow{stroke:#e8590c;stroke-width:2;fill:none}
.arrowhead{fill:#e8590c}
@media (prefers-color-scheme: dark){
  .aw,.awtop{fill:#b7791f;stroke:#f2b866}.awline,.awclear{stroke:#f2b866}
  .shadow{fill:#9198a1;fill-opacity:.25}
  .shadowg{opacity:.25}.shadowpart{fill:#9198a1}
  .glass{stroke:#4493f8}
  .area{fill:#2f5e2b;stroke:#6fa864}
  .plit{fill:#ff8c42}.pshade{fill:#9198a1}
  .ray,.arrow{stroke:#ff8c42}.arrowhead{fill:#ff8c42}
  .ground,.post{stroke:#9198a1}
}
"""


def _on_plane(point: Vector, sun: Vector, z: float) -> Vector:
    """Where the ray from the sun through the point meets the plane at z."""
    t = (point[2] - z) / sun[2]
    return (point[0] - sun[0] * t, point[1] - sun[1] * t, z)


def shadow(awning: Awning, position: Position, sun: Sun, z: float) -> list[list[XY]]:
    """The awning's shadow on the plane at height z: the shadow of each of
    its rectangles, as (offset, out) on its facade; none while it's in or
    the sun is down."""
    if sun[1] <= 0:
        return []
    vector = sun_vector(*sun)
    shapes: list[list[XY]] = []
    for quad in awning.quads(*position):
        shape: list[XY] = []
        for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
            corner = tuple(
                quad.corner[i] + a * quad.u[i] + b * quad.v[i] for i in range(3)
            )
            offset, out, _ = awning.facade.local(_on_plane(corner, vector, z))
            shape.append((offset, out))
        shapes.append(shape)
    return shapes


def _local(awning: Awning, point: Vector) -> tuple[float, float, float]:
    return awning.facade.local(point)


def _glass(awning: Awning, window: WindowTarget) -> tuple[XY, XY, float, float]:
    """A window's glass: its ends (offset, out) and its bottom and top."""
    left = _local(awning, window.at(0.0, 0.0))
    right = _local(awning, window.at(1.0, 0.0))
    top = _local(awning, window.at(0.5, window.glass))
    return (left[0], left[1]), (right[0], right[1]), left[2], top[2]


def wall_out(awning: Awning, targets: Sequence[Target]) -> float:
    """How far out the house wall is on the awning's facade (0 or less):
    the nearest facade of the windows and areas behind the cassette that
    runs parallel to the awning's, else the awning's own facade."""
    outs = [0.0] if not targets else []
    for target in targets:
        facade = getattr(target, "facade", None)
        if facade is None:
            continue
        turn = (facade.orientation - awning.facade.orientation + 180) % 360 - 180
        if abs(turn) > 0.5:
            continue  # another wall, not behind this awning
        out = _local(awning, facade.point(0.0, 0.0, 0.0))[1]
        if out <= 1e-6:
            outs.append(min(out, 0.0))
    return max(outs) if outs else 0.0


def _corners(awning: Awning, area: AreaTarget) -> tuple[list[XY], float]:
    """An area's corners as (offset, out) on the awning's facade, and its
    height above ±0.00."""
    z = area.points[0].world[2] if area.points else 0.0
    corners = [_local(awning, area.facade.point(x, y, z))[:2] for x, y in area.corners]
    return corners, z


class _Scale:
    """Metres to pixels in one view: x to the right, y up the page."""

    def __init__(
        self,
        xs: Sequence[float],
        ys: Sequence[float],
        left: float,
        top: float,
        width: float,
        height: float,
    ) -> None:
        self.x0, x1 = min(xs), max(xs)
        y0, self.y1 = min(ys), max(ys)
        self.k = min(width / max(x1 - self.x0, 0.1), height / max(self.y1 - y0, 0.1))
        self.left, self.top = left, top
        self.width = (x1 - self.x0) * self.k
        self.height = (self.y1 - y0) * self.k

    def __call__(self, x: float, y: float) -> XY:
        return (self.left + (x - self.x0) * self.k, self.top + (self.y1 - y) * self.k)


def _arrow(start: XY, end: XY) -> list[str]:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    head = [
        end,
        (end[0] - 9 * ux + 5 * uy, end[1] - 9 * uy - 5 * ux),
        (end[0] - 9 * ux - 5 * uy, end[1] - 9 * uy + 5 * ux),
    ]
    return [
        tag("line", "arrow", x1=start[0], y1=start[1], x2=end[0], y2=end[1]),
        tag("polygon", "arrowhead", points=pts(head)),
    ]


def _in_front(shape: Sequence[XY], wall: float) -> list[XY]:
    """The part of a polygon in front of the wall (y >= wall)."""
    kept: list[XY] = []
    for i, (x1, y1) in enumerate(shape):
        x0, y0 = shape[i - 1]
        if (y0 >= wall) != (y1 >= wall):
            t = (wall - y0) / (y1 - y0)
            kept.append((x0 + t * (x1 - x0), wall))
        if y1 >= wall:
            kept.append((x1, y1))
    return kept


def _plan(
    awning: Awning,
    targets: Sequence[Target],
    position: Position | None,
    clear: Position | None,
    sun: Sun,
    top: float,
) -> tuple[list[str], float]:
    """The view from above; returns its parts and its bottom."""
    half = awning.width / 2
    reach = awning.edge_at(100)[0]
    wall = wall_out(awning, targets)
    xs = [awning.offset - half - 0.5, awning.offset + half + 0.5]
    ys = [wall - 0.6, reach + 0.5]
    windows = [t for t in targets if isinstance(t, WindowTarget)]
    areas = [t for t in targets if isinstance(t, AreaTarget)]
    for window in windows:
        left, right, _, _ = _glass(awning, window)
        xs += [left[0], right[0]]
        ys += [left[1], right[1]]
    for area in areas:
        corners, _ = _corners(awning, area)
        xs += [c[0] for c in corners]
        ys += [c[1] + 0.3 for c in corners]
    up = sun[1] > 0
    shapes = (
        shadow(awning, position, sun, awning.level)
        if position is not None and up
        else []
    )
    # Sun from the side, or low: the shadow falls beside the awning or far
    # out. The view takes in the part in front of the wall (behind it, it's
    # on the wall and cut off), on whichever side it falls, up to two widths
    # beyond each end and three reaches out (a sun just above the horizon
    # would shrink the rest to nothing); beyond that it's cut off.
    side = 2 * awning.width
    for shape in shapes:
        seen = _in_front(shape, wall)
        xs += [
            min(max(x, awning.offset - half - side), awning.offset + half + side)
            for x, _ in seen
        ]
        ys += [min(y, 3 * reach) for _, y in seen]
    scale = _Scale(xs, ys, MARGIN, top, WIDTH - 2 * MARGIN, PLAN_HEIGHT)
    p = scale
    x0, x1 = scale.x0, scale.x0 + scale.width / scale.k
    parts = [
        '<clipPath id="plan"><rect '
        f'x="{scale.left:.1f}" y="{top:.1f}" width="{scale.width:.1f}" '
        f'height="{scale.height:.1f}"/></clipPath>',
        '<g clip-path="url(#plan)">',
    ]
    vector = sun_vector(*sun)
    if shapes:
        # Drawn opaque in a translucent group: where the two overlap, the
        # shadow isn't darker
        parts.append('<g class="shadowg">')
        parts += [
            tag("polygon", "shadowpart", points=pts(p(*c) for c in shape))
            for shape in shapes
        ]
        parts.append("</g>")
    for area in areas:
        corners, _ = _corners(awning, area)
        parts.append(tag("polygon", "area", points=pts(p(*c) for c in corners)))
        lit = up and area.lit(*sun)
        for point in area.points:
            offset, out, _ = _local(awning, point.world)
            shaded = (
                position is not None
                and lit
                and awning.shades(point.world, vector, *position)
            )
            if lit:
                cx, cy = p(offset, out)
                parts.append(
                    tag("circle", "pshade" if shaded else "plit", cx=cx, cy=cy, r=1.6)
                )
    # The house wall
    a, b = p(x0, wall), p(x1, wall - 0.6)
    parts.append(
        tag("rect", "wall", x=a[0], y=a[1], width=b[0] - a[0], height=b[1] - a[1])
    )
    for window in windows:
        left, right, _, _ = _glass(awning, window)
        (ax, ay), (bx, by) = p(*left), p(*right)
        parts.append(tag("line", "glass", x1=ax, y1=ay, x2=bx, y2=by))
    if clear is not None and clear[0] > 0:
        out = awning.edge_at(clear[0])[0]
        a, b = p(awning.offset - half, out), p(awning.offset + half, 0.0)
        parts.append(
            tag(
                "rect", "awclear", x=a[0], y=a[1], width=b[0] - a[0], height=b[1] - a[1]
            )
        )
    if position is not None and position[0] > 0:
        out = awning.edge_at(position[0])[0]
        a, b = p(awning.offset - half, out), p(awning.offset + half, 0.0)
        parts.append(
            tag("rect", "awtop", x=a[0], y=a[1], width=b[0] - a[0], height=b[1] - a[1])
        )
    else:
        a, b = p(awning.offset - half, 0.12), p(awning.offset + half, 0.0)
        parts.append(
            tag("rect", "aw", x=a[0], y=a[1], width=b[0] - a[0], height=b[1] - a[1])
        )
    parts.append("</g>")
    # Where the sun comes from: an arrow towards the middle of the awning
    if up:
        dx, dy, _ = (
            _local(awning, vector)[i] - _local(awning, (0.0, 0.0, 0.0))[i]
            for i in range(3)
        )
        flat = math.hypot(dx, dy)
        if flat > 1e-6:
            centre = p(awning.offset, reach / 2)
            ux, uy = dx / flat, -dy / flat  # page y points down
            start = (centre[0] + ux * 90, centre[1] + uy * 90)
            end = (centre[0] + ux * 40, centre[1] + uy * 40)
            parts += _arrow(start, end)
    parts.append(text(scale.left, top - 6, "From above", "muted", font_size="12"))
    return parts, top + scale.height


def _section(
    awning: Awning,
    targets: Sequence[Target],
    position: Position | None,
    clear: Position | None,
    sun: Sun,
    top: float,
) -> tuple[list[str], float]:
    """The section through the awning's middle; its parts and its bottom."""
    reach = awning.edge_at(100)[0]
    cassette = awning.level + awning.mount_height
    wall = wall_out(awning, targets)
    xs = [wall - 0.8, reach + 0.6]
    zs = [min(awning.level, 0.0) - 0.2, cassette + 0.5]
    windows = [t for t in targets if isinstance(t, WindowTarget)]
    areas = [t for t in targets if isinstance(t, AreaTarget)]
    glass = [_glass(awning, w) for w in windows]
    for left, right, bottom, high in glass:
        xs += [left[1], right[1]]
        zs += [bottom, high]
    plates = []
    for area in areas:
        corners, z = _corners(awning, area)
        outs = [c[1] for c in corners]
        plates.append((min(outs), max(outs), z))
        xs.append(max(outs) + 0.3)
        zs.append(z)
    p = _Scale(xs, zs, MARGIN, top, WIDTH - 2 * MARGIN, SECTION_HEIGHT)
    x1 = p.x0 + p.width / p.k
    parts: list[str] = []

    def surface(at: Position) -> tuple[XY, XY, XY]:
        """Cassette, top of the bar and lower edge, as (out, z)."""
        out, height = awning.edge_at(at[0])
        edge = awning.level + height - awning.valance_drop * at[1] / 100
        bar = awning.level + height + awning.valance_height
        return (0.0, cassette), (out, bar), (out, edge)

    # The shadow in the section: rays past the cassette and the lower edge
    vector = sun_vector(*sun)
    offset_axis = awning.facade.local(vector)
    origin = awning.facade.local((0.0, 0.0, 0.0))
    s_out, s_z = offset_axis[1] - origin[1], offset_axis[2] - origin[2]

    def land(point: XY) -> tuple[XY, bool]:
        """Follow the ray through a point away from the sun to the ground
        or the house wall: where it lands, and whether on the wall."""
        t_ground = (point[1] - awning.level) / s_z
        t_wall = (point[0] - wall) / s_out
        if t_ground <= t_wall:
            return (point[0] - s_out * t_ground, awning.level), False
        return (wall, point[1] - s_z * t_wall), True

    if position is not None and awning.quads(*position) and sun[1] > 0 and s_out > 1e-6:
        top_point, bar, edge = surface(position)
        # Between the rays past the lower edge and past the cassette
        hit, edge_on_wall = land(edge)
        back, cassette_on_wall = land(top_point)
        polygon = [top_point, bar, edge, hit]
        if cassette_on_wall and not edge_on_wall:
            polygon.append((wall, awning.level))
        if back != top_point:
            polygon.append(back)
        parts.append(tag("polygon", "shadow", points=pts(p(*c) for c in polygon)))
        far = (edge[0] + s_out * 3, edge[1] + s_z * 3)
        (ax, ay), (bx, by) = p(*far), p(*hit)
        parts.append(tag("line", "ray", x1=ax, y1=ay, x2=bx, y2=by))
    # Ground and house wall, and the post the cassette hangs from if the
    # wall is further back
    (ax, ay), (bx, by) = p(wall, awning.level), p(x1, awning.level)
    parts.append(tag("line", "ground", x1=ax, y1=ay, x2=bx, y2=by))
    a, b = p(wall - 0.6, cassette + 0.5), p(wall, min(awning.level, 0.0) - 0.2)
    parts.append(
        tag("rect", "wall", x=a[0], y=a[1], width=b[0] - a[0], height=b[1] - a[1])
    )
    if wall < -0.05:
        (ax, ay), (bx, by) = p(0.0, awning.level), p(0.0, cassette)
        parts.append(tag("line", "post", x1=ax, y1=ay, x2=bx, y2=by))
    for left, right, bottom, high in glass:
        out = (left[1] + right[1]) / 2
        (ax, ay), (bx, by) = p(out, bottom), p(out, high)
        parts.append(tag("line", "glass", x1=ax, y1=ay, x2=bx, y2=by))
    for low, high, z in plates:
        a, b = p(low, z), p(high, z)
        parts.append(
            tag("rect", "area", x=a[0], y=a[1] - 3, width=b[0] - a[0], height=6)
        )
    if clear is not None and (clear[0] > 0 or clear[1] > 0):
        parts.append(
            tag("polyline", "awclear", points=pts(p(*c) for c in surface(clear)))
        )
    shown = position if position is not None else (0.0, 0.0)
    parts.append(tag("polyline", "awline", points=pts(p(*c) for c in surface(shown))))
    cx, cy = p(0.0, cassette)
    parts.append(tag("rect", "aw", x=cx - 4, y=cy - 6, width=10, height=12))
    title = "From the side, through the middle"
    if _beside(awning, position, sun):
        title += ": the shadow falls beside it, see from above"
    parts.append(text(p.left, top - 6, title, "muted", font_size="12"))
    return parts, top + p.height


def _beside(awning: Awning, position: Position | None, sun: Sun) -> bool:
    """Sun from the side: the shadow of the awning's middle falls beyond its
    end, so the cut through the middle (drawn by the profile angle) shows
    shade there is not. Judged at the valance's lower edge, where the
    shadow shifts least; only while the side view draws a shadow (the
    position known, the awning out or its valance down)."""
    if sun[1] <= 0 or position is None or not awning.quads(*position):
        return False
    vector = sun_vector(*sun)
    along = awning.facade.local(vector)[0] - awning.facade.local((0.0, 0.0, 0.0))[0]
    drop = awning.valance_drop * position[1] / 100 if awning.motorised else 0.0
    height = awning.edge_at(position[0])[1] - drop
    return abs(height * along / vector[2]) > awning.width / 2


def _valance(awning: Awning, at: Position) -> str:
    """A motorised valance's drop, for the caption."""
    if not awning.motorised:
        return ""
    return f", valance {at[1]:.0f} % down"


def render_awning(
    awning: Awning,
    targets: Sequence[Target],
    *,
    position: Position | None,
    clear: Position | None,
    sun: Sun,
    caption: str = "",
) -> str:
    """The awning's preview as SVG.

    position: where it is now (cover position %, valance drop %), None if
    not known; clear: its clear-sky extension and valance; sun: (azimuth,
    elevation) now.
    """
    parts = [text(16, 24, awning.name, "fg", font_weight="600", font_size="15")]
    status = []
    if position is None:
        status.append("position unknown")
    else:
        status.append(f"out {position[0]:.0f} %" + _valance(awning, position))
    if clear is not None:
        status.append(f"clear sky {clear[0]:.0f} %" + _valance(awning, clear))
    if sun[1] <= 0:
        status.append("sun below the horizon")
    parts.append(
        text(
            16, 42, " · ".join([caption, *status]).strip(" ·"), "muted", font_size="12"
        )
    )
    plan, bottom = _plan(awning, targets, position, clear, sun, 76)
    parts += plan
    section, bottom = _section(awning, targets, position, clear, sun, bottom + 40)
    parts += section
    parts.append(
        text(
            16,
            bottom + 22,
            "filled: now · dashed: clear-sky extension · grey: its shadow"
            " · dots: the areas, lit or in its shade",
            "muted",
            font_size="11",
        )
    )
    return svg(WIDTH, bottom + 34, f"{awning.name}: preview", STYLE, parts)
