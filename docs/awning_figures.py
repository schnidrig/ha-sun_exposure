"""The figures of the awnings add-on (docs/awnings*.md), for make_figures.py.

All of them are drawn from the awnings example in tests/const.py (the same
as the YAML in docs/awnings.md), with the integration's own geometry:

- awning-preview.svg: the awning's preview image (image.<awning>_preview)
  on 21 June at noon, the awning at 60 %, its clear-sky extension dashed
- awning-edge.svg: from the side, what to measure: the levels, the
  cassette, the valance, and its lower edge at 50 and 100 %
- awning-plan.svg: from above, the facade's frame: the reference point,
  offset and out, the windows' glass, the awning and the table's corners
- awning-facades.svg: two facades, the house wall with a window, and a
  patio roof in front of it with the awning, placed on the wall's facade
- awning-corner.svg: two facades at 90°, a terrace in the inner corner of
  an L-shaped house, an awning on each wall and the table under both
- awning-area.svg: the table, from above with the form's rectangle (its
  middle, near side, width and depth) and the corners they give, and from
  the side with its level and height
- awning-gap.svg: the glass of a window behind two awnings with a gap, the
  top of the lit glass in each column, and what Sun allowed on the glass
  leaves out
"""

from __future__ import annotations

from datetime import UTC, datetime
import math

from custom_components.sun_exposure.awning import (
    LIT_TOP_COLUMNS,
    AreaTarget,
    Awning,
    AwningShade,
    WindowTarget,
    sun_vector,
)
from custom_components.sun_exposure.awning_manager import (
    area_of,
    awning_of,
    facade_of,
    facades_of,
)
from custom_components.sun_exposure.awning_preview import render_awning
from custom_components.sun_exposure.exposure import SunExposure
from custom_components.sun_exposure.placement import Facade
from tests.const import (
    CORNER_EAST,
    CORNER_EAST_AWNING,
    CORNER_KITCHEN,
    CORNER_LIVING_ROOM,
    CORNER_SOUTH,
    CORNER_SOUTH_AWNING,
    CORNER_TABLE,
    TERRACE_AWNING,
    TERRACE_FACADE,
    TERRACE_KITCHEN,
    TERRACE_LIVING_ROOM,
    TERRACE_TABLE,
)

STYLE = """
.room{fill:#eff2f5}.wall{fill:#818b98}.ground{stroke:#818b98;stroke-width:2}
.glass{stroke:#0969da;stroke-width:4;stroke-linecap:round}.glasst{fill:#0969da}
.aw{fill:#f2b866;fill-opacity:.35;stroke:#9a6416;stroke-width:2}
.awline{stroke:#9a6416;stroke-width:3;fill:none;stroke-linecap:round}
.awhalf{stroke:#9a6416;stroke-width:2;fill:none;stroke-dasharray:6 4}
.awt{fill:#9a6416}
.roof{fill:#818b98;fill-opacity:.15;stroke:#818b98;stroke-width:1;stroke-dasharray:4 3}
.area{fill:#a8c49a;fill-opacity:.5;stroke:#4c7a43;stroke-width:1.5}.areat{fill:#4c7a43}
.edge{fill:#e8590c}
.ext{stroke:#59636e;stroke-width:1;stroke-dasharray:2 3}
.dim{stroke:#1f2328;stroke-width:1.2;fill:none}
.dimt{fill:#1f2328;font-weight:600}
.axis{stroke:#1f2328;stroke-width:1.5;fill:none}.axish{fill:#1f2328}
.lit{fill:#f59e0b;fill-opacity:.75}.shaded{fill:#818b98;fill-opacity:.35}
.frame{fill:none;stroke:#1f2328;stroke-width:2}
.col{stroke:#1f2328;stroke-width:1;stroke-dasharray:2 3}
.colout{stroke:#cf222e;stroke-width:2}
.top{stroke:#cf222e;stroke-width:2;stroke-dasharray:6 4}
.topt{fill:#cf222e;font-weight:600}
.top0{stroke:#1f2328;stroke-width:2;stroke-dasharray:6 4}
@media (prefers-color-scheme: dark){
  .room{fill:#151b23}.wall{fill:#656c76}.ground{stroke:#656c76}
  .glass{stroke:#4493f8}.glasst{fill:#4493f8}
  .aw{fill:#b7791f;stroke:#f2b866}.awline,.awhalf{stroke:#f2b866}.awt{fill:#f2b866}
  .area{fill:#2f5e2b;stroke:#6fa864}.areat{fill:#6fa864}
  .edge{fill:#ff8c42}.ext{stroke:#9198a1}
  .dim{stroke:#e6edf3}.dimt{fill:#e6edf3}
  .axis{stroke:#e6edf3}.axish{fill:#e6edf3}
  .frame{stroke:#e6edf3}.col{stroke:#e6edf3}.top0{stroke:#e6edf3}
  .colout,.top{stroke:#ff7b72}.topt{fill:#ff7b72}
}
"""


def _window(config: dict, facade: Facade) -> WindowTarget:
    exposure = SunExposure(config)
    exposure.set_room(0.0, 0.0)
    position = config["position"]
    return WindowTarget(
        config["name"],
        exposure,
        facade,
        offset=position["offset"],
        setback=position["setback"],
        level=position["level"],
        glass_width=config["glass_width"],
    )


def terrace() -> tuple[Awning, list[WindowTarget | AreaTarget], AwningShade]:
    """The example: the awning, its targets, and all of it computed together."""
    facade = facade_of(TERRACE_FACADE)
    awning = awning_of(TERRACE_AWNING, facade)
    targets = [
        _window(TERRACE_LIVING_ROOM, facade),
        _window(TERRACE_KITCHEN, facade),
        area_of(TERRACE_TABLE, facade),
    ]
    shade = AwningShade(
        {awning.name: awning},
        {t.name: t for t in targets},
        {awning.name: [t.name for t in targets]},
    )
    return awning, targets, shade


def preview_figure(sun_position) -> str:
    """The awning's own preview image, on 21 June at noon (47° N)."""
    awning, targets, shade = terrace()
    sun = sun_position(datetime(2026, 6, 21, 12, tzinfo=UTC))
    result = shade.clear_sky(*sun).awnings[awning.name]
    return render_awning(
        awning,
        targets,
        position=(60.0, 0.0),
        clear=(result.extension, result.valance),
        sun=sun,
        caption="21 June, 12:00",
    )


# --- drawing helpers ----------------------------------------------------------


def _line(cls: str, a: tuple[float, float], b: tuple[float, float]) -> str:
    return (
        f'<line class="{cls}" x1="{a[0]:.1f}" y1="{a[1]:.1f}"'
        f' x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>'
    )


def _rect(cls: str, x: float, y: float, w: float, h: float) -> str:
    return (
        f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}"'
        f' width="{w:.1f}" height="{h:.1f}"/>'
    )


def _vdim(x: float, y1: float, y2: float) -> str:
    return (
        f'<path class="dim" d="M{x:.1f} {y1:.1f} V{y2:.1f}'
        f' M{x - 4:.1f} {y1:.1f} h8 M{x - 4:.1f} {y2:.1f} h8"/>'
    )


def _hdim(y: float, x1: float, x2: float) -> str:
    return (
        f'<path class="dim" d="M{x1:.1f} {y:.1f} H{x2:.1f}'
        f' M{x1:.1f} {y - 4:.1f} v8 M{x2:.1f} {y - 4:.1f} v8"/>'
    )


def _arrow(a: tuple[float, float], b: tuple[float, float]) -> list[str]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    head = [
        b,
        (b[0] - 9 * ux + 4.5 * uy, b[1] - 9 * uy - 4.5 * ux),
        (b[0] - 9 * ux - 4.5 * uy, b[1] - 9 * uy + 4.5 * ux),
    ]
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in head)
    return [_line("axis", a, b), f'<polygon class="axish" points="{points}"/>']


# --- from the side: what to measure ------------------------------------------


def edge_figure(svg, text) -> str:
    """Side view of the example awning, with what to measure."""
    awning, targets, _ = terrace()
    window = targets[0]
    level = awning.level
    cassette = level + awning.mount_height
    scale = 112.0
    left, top = 150.0, 70.0
    x_min, z_max = -1.1, 2.95

    def at(out: float, z: float) -> tuple[float, float]:
        return left + (out - x_min) * scale, top + (z_max - z) * scale

    width, height = 900, 500
    ground_y = at(0, level)[1]
    floor_y = at(0, 0.0)[1]
    wall_out = -0.3
    sill = window.level + window.sill
    glass_top = sill + window.glass
    parts: list[str] = []
    # The room, the wall (with the glass in it) and the ground
    room_l = at(x_min, 0)[0]
    parts += [
        _rect(
            "room",
            room_l,
            at(0, z_max)[1],
            at(wall_out, 0)[0] - room_l,
            floor_y - at(0, z_max)[1],
        ),
        _rect(
            "wall",
            at(wall_out, 0)[0],
            at(0, z_max)[1],
            0.3 * scale,
            at(0, sill)[1] - at(0, z_max)[1],
        ),
        f'<rect class="wall" x="{at(wall_out, 0)[0]:.1f}" y="{at(0, sill)[1]:.1f}"'
        f' width="{0.3 * scale:.1f}" height="{ground_y + 14 - at(0, sill)[1]:.1f}"/>',
        _line("ground", (room_l, floor_y), at(wall_out, 0.0)),
        _line("ground", at(0, level), (width - 20, ground_y)),
    ]
    # The glass, set back in the wall: drawn over the wall's opening
    gx = at(-0.15, 0)[0]
    parts += [
        f'<rect class="room" x="{at(wall_out, 0)[0]:.1f}" y="{at(0, glass_top)[1]:.1f}"'
        f' width="{0.3 * scale:.1f}" height="{window.glass * scale:.1f}"/>',
        _line("glass", (gx, at(0, sill)[1]), (gx, at(0, glass_top)[1])),
        text(gx - 10, at(0, glass_top)[1] + 18, "glass", "glasst", text_anchor="end"),
    ]
    # The awning fully out (solid) and at 50 % (dashed)
    for position, cls in ((50, "awhalf"), (100, "awline")):
        out, h = awning.edge_at(position)
        edge, bar = level + h, level + h + awning.valance_height
        path = " ".join(
            f"{x:.1f},{y:.1f}"
            for x, y in (at(0, cassette), at(out, bar), at(out, edge))
        )
        parts.append(f'<polyline class="{cls}" points="{path}"/>')
        ex, ey = at(out, edge)
        parts.append(f'<circle class="edge" cx="{ex:.1f}" cy="{ey:.1f}" r="5"/>')
    cx, cy = at(0, cassette)
    parts.append(
        f'<rect class="aw" x="{cx - 6:.1f}" y="{cy - 9:.1f}" width="14" height="18"/>'
    )
    parts.append(text(cx + 14, cy - 12, "cassette", "awt"))
    # The dimensions
    out100, h100 = awning.edge_at(100)
    out50, h50 = awning.edge_at(50)
    e100, e50 = at(out100, level + h100), at(out50, level + h50)
    # mount height, inside the room, from the terrace
    mx = at(-0.75, 0)[0]
    parts += [
        _line("ext", (mx - 8, ground_y), at(wall_out, level)),
        _line("ext", (mx - 8, cy), (cx - 6, cy)),
        _vdim(mx, ground_y, cy),
        text(
            mx - 8,
            (ground_y + cy) / 2,
            f"mount_height {awning.mount_height:g}",
            "dimt",
            text_anchor="end",
        ),
    ]
    # out and height of the lower edge, at 100 % and at 50 %
    for (ex, ey), out, h, below, name in (
        (e100, out100, h100, 26, "100 %"),
        (e50, out50, h50, 52, "50 %"),
    ):
        hy = ground_y + below
        parts += [
            _line("ext", (ex, ey + 6), (ex, hy + 6)),
            _line("ext", (cx, ground_y), (cx, hy + 6)),
            _hdim(hy, cx, ex),
            text((cx + ex) / 2, hy - 6, f"out {out:g}", "dimt", text_anchor="middle"),
        ]
        vx = ex + 34
        parts += [
            _line("ext", (ex + 6, ey), (vx + 6, ey)),
            _vdim(vx, ground_y, ey),
            text(vx + 8, (ground_y + ey) / 2 + 4, f"height {h:g}", "dimt"),
            text(
                ex - 10,
                ey + 20,
                f"lower edge at {name}",
                "awt",
                font_size="12",
                text_anchor="end",
            ),
        ]
    # valance height, at 100 %
    bar100 = at(out100, level + h100 + awning.valance_height)
    vx = e100[0] + 100
    parts += [
        _line("ext", (bar100[0] + 4, bar100[1]), (vx + 6, bar100[1])),
        _vdim(vx, e100[1], bar100[1]),
        text(
            vx + 8,
            (e100[1] + bar100[1]) / 2 + 4,
            f"valance_height {awning.valance_height:g}",
            "dimt",
        ),
    ]
    # The levels
    parts += [
        text(
            room_l + 8,
            floor_y - 8,
            "±0.00: the ground floor's floor",
            "muted",
            font_size="12",
        ),
        text(
            width - 24,
            ground_y - 8,
            f"terrace: level {level:g}",
            "muted",
            font_size="12",
            text_anchor="end",
        ),
        text(room_l + 8, at(0, z_max)[1] + 18, "room", "muted"),
        text(width - 24, at(0, z_max)[1] + 18, "outside", "muted", text_anchor="end"),
        text(
            16,
            26,
            "What to measure: the valance's lower edge, out from the wall and up"
            " from the ground",
            "fg",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "At a few positions: the arms and the fabric sag, more the further out."
            " The awning's heights are above the ground below it.",
            "muted",
            font_size="12",
        ),
    ]
    return svg(width, height, "What to measure for an awning", STYLE, parts)


# --- from above: the facade's frame ------------------------------------------


def plan_figure(svg, text) -> str:
    """Top view of the example: reference point, offset, out, the glass, the
    awning and the table's corners."""
    awning, targets, _ = terrace()
    living, kitchen, table = targets
    scale = 96.0
    left, top = 70.0, 84.0
    x_min, out_max = -3.3, 3.4

    def at(offset: float, out: float) -> tuple[float, float]:
        return left + (offset - x_min) * scale, top + (out_max - out) * scale

    width, height = 760, 520
    parts: list[str] = []
    wall_top, wall_bottom = at(0, 0)[1], at(0, -0.3)[1]
    parts.append(_rect("room", 0, wall_bottom, width, height - wall_bottom))
    parts.append(_rect("wall", 0, wall_top, width, wall_bottom - wall_top))
    # The awning, fully out
    a, b = (
        at(awning.offset - awning.width / 2, awning.edge_at(100)[0]),
        at(awning.offset + awning.width / 2, 0),
    )
    parts.append(_rect("aw", a[0], a[1], b[0] - a[0], b[1] - a[1]))
    parts.append(
        text(
            a[0] + 10,
            a[1] + 20,
            f"{awning.name}: offset {awning.offset:g}, width {awning.width:g},"
            f" {awning.edge_at(100)[0]:g} m out at 100 %",
            "awt",
        )
    )
    # The table
    corners = [at(x, y) for x, y in table.corners]
    parts.append(
        '<polygon class="area" points="'
        + " ".join(f"{x:.1f},{y:.1f}" for x, y in corners)
        + '"/>'
    )
    for (x, y), (offset, out) in zip(corners, table.corners, strict=True):
        anchor = "end" if offset < 0 else "start"
        dx = -8 if offset < 0 else 8
        dy = -8 if out > 1.5 else 18
        parts.append(
            text(
                x + dx,
                y + dy,
                f"({offset:g}, {out:g})",
                "areat",
                font_size="12",
                text_anchor=anchor,
            )
        )
    cx = (corners[0][0] + corners[1][0]) / 2
    parts.append(
        text(
            cx,
            (corners[0][1] + corners[2][1]) / 2 + 5,
            "Table",
            "areat",
            text_anchor="middle",
            font_weight="600",
        )
    )
    # The glass, set back in the wall
    for window, config in ((living, TERRACE_LIVING_ROOM), (kitchen, TERRACE_KITCHEN)):
        p = config["position"]
        half = config["glass_width"] / 2
        g1, g2 = (
            at(p["offset"] - half, -p["setback"]),
            at(p["offset"] + half, -p["setback"]),
        )
        parts.append(_line("glass", g1, g2))
        parts.append(
            text(
                (g1[0] + g2[0]) / 2,
                wall_bottom + 22,
                f"{window.name}: offset {p['offset']:g}, glass"
                f" {config['glass_width']:g}",
                "glasst",
                text_anchor="middle",
                font_size="12",
            )
        )
    # The reference point and the axes
    rx, ry = at(0, 0)
    parts += [
        f'<circle class="edge" cx="{rx:.1f}" cy="{ry:.1f}" r="6"/>',
        text(
            rx + 10,
            wall_bottom + 46,
            "reference point: the middle of the wall's outer face",
            "fg",
            font_size="12",
        ),
    ]
    parts += _arrow((rx, ry), at(1.0, 0))
    parts += _arrow((rx, ry), at(0, 0.9))
    parts += [
        text(at(1.0, 0)[0] + 6, ry - 6, "offset", "fg", font_weight="600"),
        text(rx + 8, at(0, 0.9)[1] + 4, "out", "fg", font_weight="600"),
    ]
    # offset of the living room's glass, and the table's distance out
    lx = at(TERRACE_LIVING_ROOM["position"]["offset"], 0)[0]
    dy = wall_bottom + 70
    parts += [
        _line("ext", (lx, wall_bottom), (lx, dy + 6)),
        _line("ext", (rx, ry), (rx, dy + 6)),
        _hdim(dy, lx, rx),
        text(
            (lx + rx) / 2,
            dy - 6,
            f"offset {TERRACE_LIVING_ROOM['position']['offset']:g}",
            "dimt",
            text_anchor="middle",
        ),
    ]
    near = at(table.corners[1][0], table.corners[1][1])
    vx = near[0] + 56
    parts += [
        _line("ext", near, (vx + 6, near[1])),
        _vdim(vx, ry, near[1]),
        text(vx + 8, (ry + near[1]) / 2 + 4, f"out {table.corners[1][1]:g}", "dimt"),
    ]
    parts += [
        text(
            16,
            26,
            "Where things are: along the facade (offset) and out from it",
            "fg",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "Seen from above, the facade faces up the page (south). Offsets are"
            " positive to the right as you look out.",
            "muted",
            font_size="12",
        ),
        text(8, wall_top - 8, "the wall's outer face", "muted", font_size="12"),
    ]
    return svg(width, height, "The facade's frame, from above", STYLE, parts)


# --- two facades: one placed on the other ------------------------------------

# A house wall facing south, 10 m long, its reference point in the middle. In
# front, a patio roof on posts 2.5 m out, with the awning hanging from it: a
# facade of its own, placed on the wall's, its reference point the middle post.
FACADES_PLACED = {"facade": "South", "offset": -1.0, "out": 2.5}
FACADES = facades_of(
    [
        {"kind": "facade", "name": "South", "orientation": 180},
        {
            "kind": "facade",
            "name": "Patio roof",
            "orientation": 180,
            "placed": FACADES_PLACED,
        },
    ]
)
FACADES_ROOF_LENGTH = 6.0
FACADES_AWNING = {"offset": 0.5, "width": 4.0, "out": 3.0}  # on Patio roof
FACADES_WINDOW = {"offset": -0.5, "glass_width": 1.6, "setback": 0.15}  # on South


def _num(value: float) -> str:
    """A number as in the text: a real minus sign."""
    return f"{value:g}".replace("-", "\u2212")


def facades_figure(svg, text) -> str:
    """From above: the house wall and a patio roof in front of it, placed on
    the wall's facade by offset and out; the awning on the patio roof, the
    window on the wall behind it."""
    south, roof = FACADES["South"], FACADES["Patio roof"]
    scale = 50.0
    left, top = 40.0, 96.0
    e_min, n_max = -6.2, 1.6

    def on(facade, offset: float, out: float) -> tuple[float, float]:
        east, north, _ = facade.point(offset, out, 0.0)
        return left + (east - e_min) * scale, top + (n_max - north) * scale

    width, height = 760, 520
    parts: list[str] = []
    # The house: the wall along its outer face, the rooms behind it
    a, b = on(south, 5, -1.6), on(south, -5, 0)
    parts.append(_rect("wall", a[0], a[1], b[0] - a[0], b[1] - a[1]))
    a, b = on(south, 4.7, -1.6), on(south, -4.7, -0.3)
    parts.append(_rect("room", a[0], a[1], b[0] - a[0], b[1] - a[1]))
    parts.append(
        text(
            b[0] - 10,
            a[1] + 22,
            "the house",
            "muted",
            font_size="12",
            text_anchor="end",
        )
    )
    # The patio roof and its posts
    half = FACADES_ROOF_LENGTH / 2
    r1, r2 = on(roof, half, 0), on(roof, -half, 0)
    w0 = on(south, 0, 0)[1]
    parts.append(
        f'<rect class="roof" x="{r1[0]:.1f}" y="{w0:.1f}"'
        f' width="{r2[0] - r1[0]:.1f}" height="{r1[1] - w0:.1f}"/>'
    )
    for x in (r1[0], (r1[0] + r2[0]) / 2, r2[0]):
        parts.append(_rect("wall", x - 5, r1[1] - 5, 10, 10))
    parts.append(
        text(r1[0] + 8, w0 + 20, "patio roof on posts", "muted", font_size="12")
    )
    # The awning, hanging from the patio roof, fully out
    aw = FACADES_AWNING
    c1 = on(roof, aw["offset"] - aw["width"] / 2, 0)
    c2 = on(roof, aw["offset"] + aw["width"] / 2, aw["out"])
    x0, x1 = sorted((c1[0], c2[0]))
    y0, y1 = sorted((c1[1], c2[1]))
    parts.append(_rect("aw", x0, y0, x1 - x0, y1 - y0))
    parts.append(
        text(
            x0 + 8,
            y1 - 30,
            "Awning on Patio roof:",
            "awt",
            font_size="12",
            font_weight="600",
        )
    )
    parts.append(
        text(
            x0 + 8,
            y1 - 14,
            f"offset {_num(aw['offset'])}, {aw['width']:g} wide, {aw['out']:g} out",
            "awt",
            font_size="12",
        )
    )
    # The window on South, set back in the wall
    w = FACADES_WINDOW
    g1 = on(south, w["offset"] - w["glass_width"] / 2, -w["setback"])
    g2 = on(south, w["offset"] + w["glass_width"] / 2, -w["setback"])
    parts.append(_line("glass", g1, g2))
    gm = on(south, w["offset"], -w["setback"])
    parts.append(
        text(
            g2[0],
            gm[1] - 22,
            f"Window on South: offset {_num(w['offset'])}",
            "glasst",
            font_size="12",
            font_weight="600",
        )
    )
    # Each facade's reference point, and its own offset and out
    for facade, label, dx, dy in (
        (
            south,
            "South, facing 180°: measured from the wall's middle",
            -24,
            -50,
        ),
        (roof, "Patio roof, facing 180°: measured from the middle post", 14, -28),
    ):
        rx, ry = on(facade, 0, 0)
        parts += _arrow((rx, ry), on(facade, 1.0, 0))
        parts += _arrow((rx, ry), on(facade, 0, 0.8))
        ox, oy = on(facade, 1.0, 0)
        ux, uy = on(facade, 0, 0.8)
        parts += [
            f'<circle class="edge" cx="{rx:.1f}" cy="{ry:.1f}" r="6"/>',
            text(ox - 4, oy - 8, "offset", "fg", font_size="12", text_anchor="end"),
            text(ux + 8, uy + 4, "out", "fg", font_size="12"),
            *(
                text(
                    rx + dx,
                    ry + dy + 16 * n,
                    line,
                    "edge",
                    font_size="12",
                    font_weight="600" if n == 0 else "400",
                    text_anchor="end" if dx < 0 else "start",
                )
                for n, line in enumerate(label.split(": "))
            ),
        ]
    # The placement: offset and out of the patio roof's reference point,
    # measured from the wall's
    sx, sy = on(south, 0, 0)
    px, py = on(roof, 0, 0)
    xd = on(roof, -half - 0.8, 0)[0]
    yd = on(south, 0, FACADES_PLACED["out"] + FACADES_AWNING["out"] + 0.5)[1]
    parts += [
        _line("ext", (sx, sy), (sx, yd + 6)),
        _line("ext", (px, py), (px, yd + 6)),
        _hdim(yd, sx, px),
        text(
            (sx + px) / 2,
            yd + 18,
            f"offset {_num(FACADES_PLACED['offset'])}",
            "dimt",
            text_anchor="middle",
            font_size="12",
        ),
        _line("ext", on(south, -5, 0), (xd + 6, sy)),
        _line("ext", r2, (xd + 6, py)),
        _vdim(xd, sy, py),
        text(
            xd + 8,
            (sy + py) / 2 + 4,
            f"out {_num(FACADES_PLACED['out'])}",
            "dimt",
            font_size="12",
        ),
    ]
    # North arrow
    nx, ny = width - 40, 100
    parts += _arrow((nx, ny + 34), (nx, ny))
    parts.append(text(nx, ny - 6, "N", "fg", text_anchor="middle", font_weight="600"))
    parts += [
        text(
            16,
            26,
            "Two facades: the patio roof placed on the wall",
            "fg",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "Each facade keeps its own offset and out. The patio roof's"
            " reference point is measured from the wall's:",
            "muted",
            font_size="12",
        ),
        text(
            16,
            62,
            "along the wall (offset, positive to the right looking out)"
            " and out from it, as with a tape.",
            "muted",
            font_size="12",
        ),
    ]
    return svg(width, height, "Two facades: one placed on the other", STYLE, parts)


# --- two facades at 90°: a terrace in a corner -------------------------------


def corner_figure(svg, text) -> str:
    """From above: the inner corner of an L-shaped house, the two facades
    measured from it, an awning on each wall and the table under both."""
    facades = facades_of([CORNER_SOUTH, CORNER_EAST])
    south, east = facades["South"], facades["East"]
    scale = 50.0
    left, top = 30.0, 96.0
    e_min, n_max = -3.2, 2.4

    def at(e: float, n: float) -> tuple[float, float]:
        return left + (e - e_min) * scale, top + (n_max - n) * scale

    def on(facade, offset: float, out: float) -> tuple[float, float]:
        e, n, _ = facade.point(offset, out, 0.0)
        return at(e, n)

    def poly(cls: str, points) -> str:
        return (
            f'<polygon class="{cls}" points="'
            + " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
            + '"/>'
        )

    width, height = 760, 600
    parts: list[str] = []
    # The house, an L: the wall band along the terrace, the rooms behind
    house = [(-3.2, 2.4), (9.6, 2.4), (9.6, 0), (0, 0), (0, -6.4), (-3.2, -6.4)]
    rooms = [
        (-3.2, 2.4),
        (9.6, 2.4),
        (9.6, 0.3),
        (-0.3, 0.3),
        (-0.3, -6.4),
        (-3.2, -6.4),
    ]
    parts.append(poly("wall", [at(*p) for p in house]))
    parts.append(poly("room", [at(*p) for p in rooms]))
    # The awnings, fully out
    for config, facade in ((CORNER_SOUTH_AWNING, south), (CORNER_EAST_AWNING, east)):
        aw = awning_of(config, facade)
        c1 = on(facade, aw.offset - aw.width / 2, 0)
        c2 = on(facade, aw.offset + aw.width / 2, aw.edge_at(100)[0])
        x0, x1 = sorted((c1[0], c2[0]))
        y0, y1 = sorted((c1[1], c2[1]))
        parts.append(_rect("aw", x0, y0, x1 - x0, y1 - y0))
        lines = [
            f"{aw.name} on {facade.name}:",
            f"offset {_num(aw.offset)}, {aw.width:g} wide,",
            f"{aw.edge_at(100)[0]:g} out",
        ]
        for n, line in enumerate(lines):
            parts.append(
                text(
                    x1 - 8 if facade is south else x0 + 8,
                    y1 - 46 + 16 * n,
                    line,
                    "awt",
                    font_size="12",
                    font_weight="600" if n == 0 else "400",
                    text_anchor="end" if facade is south else "start",
                )
            )
    # The table, under both
    table = area_of(CORNER_TABLE, south)
    parts.append(poly("area", [on(south, x, y) for x, y in table.corners]))
    tx = sum(on(south, x, y)[0] for x, y in table.corners) / 4
    ty = sum(on(south, x, y)[1] for x, y in table.corners) / 4
    parts.append(
        text(tx, ty + 5, "Table", "areat", text_anchor="middle", font_weight="600")
    )
    # The windows
    for config, facade in ((CORNER_LIVING_ROOM, south), (CORNER_KITCHEN, east)):
        p, half = config["position"], config["glass_width"] / 2
        parts.append(
            _line(
                "glass",
                on(facade, p["offset"] - half, -p["setback"]),
                on(facade, p["offset"] + half, -p["setback"]),
            )
        )
    lx, ly = on(south, CORNER_LIVING_ROOM["position"]["offset"], -0.5)
    parts.append(
        text(
            lx,
            ly + 4,
            "Living Room",
            "glasst",
            font_size="12",
            text_anchor="middle",
            font_weight="600",
        )
    )
    kx, ky = on(east, CORNER_KITCHEN["position"]["offset"], 0.3)
    parts.append(
        text(
            at(-1.15, 0)[0],
            ky + 4,
            "Kitchen",
            "glasst",
            font_size="12",
            text_anchor="end",
            font_weight="600",
        )
    )
    # Where they are: offsets from the corner
    cx, cy = at(0, 0)
    yd = at(0, 0.95)[1]
    parts += [
        _line("ext", (cx, cy), (cx, yd - 6)),
        _line("ext", (lx, cy), (lx, yd - 6)),
        _hdim(yd, cx, lx),
        text(
            (cx + lx) / 2,
            yd - 6,
            _num(CORNER_LIVING_ROOM["position"]["offset"]),
            "glasst",
            text_anchor="middle",
            font_size="12",
        ),
    ]
    xd = at(-0.95, 0)[0]
    parts += [
        _line("ext", (cx, cy), (xd - 6, cy)),
        _line("ext", (cx, ky), (xd - 6, ky)),
        _vdim(xd, cy, ky),
        text(
            xd - 6,
            (cy + ky) / 2 + 4,
            _num(CORNER_KITCHEN["position"]["offset"]),
            "glasst",
            text_anchor="end",
            font_size="12",
        ),
    ]
    # The reference point of both
    parts += [
        f'<circle class="edge" cx="{cx:.1f}" cy="{cy:.1f}" r="7"/>',
        text(cx - 10, cy - 8, "C", "edge", font_weight="600", text_anchor="end"),
    ]
    sx, sy = at(5.6, 1.95)
    parts += [
        text(
            sx,
            sy - 16,
            "South, facing 180°: offsets from C,",
            "edge",
            font_size="12",
            font_weight="600",
            text_anchor="middle",
        ),
        text(
            sx,
            sy,
            "to the right looking out (west): negative along here",
            "edge",
            font_size="12",
            text_anchor="middle",
        ),
    ]
    ex, ey = at(-3.0, -3.6)
    for n, line in enumerate(
        [
            "East, facing 90°:",
            "placed on South",
            "at offset 0, out 0;",
            "offsets from C,",
            "to the right (south)",
        ]
    ):
        parts.append(
            text(
                ex,
                ey + 16 * n,
                line,
                "edge",
                font_size="12",
                font_weight="600" if n == 0 else "400",
            )
        )
    parts.append(
        text(at(5.5, -5.6)[0], at(0, -5.6)[1], "terrace", "muted", font_size="12")
    )
    # North arrow
    nx, ny = width - 40, 100
    parts += _arrow((nx, ny + 34), (nx, ny))
    parts.append(text(nx, ny - 6, "N", "fg", text_anchor="middle", font_weight="600"))
    parts += [
        text(
            16,
            26,
            "Two facades at 90°: a terrace in a corner",
            "fg",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "Both facades are measured from the inner corner C, so East is"
            " placed on South at offset 0, out 0.",
            "muted",
            font_size="12",
        ),
        text(
            16,
            62,
            "Each window is under its own wall's awning; the table is under both.",
            "muted",
            font_size="12",
        ),
    ]
    return svg(width, height, "Two facades at 90°: a terrace in a corner", STYLE, parts)


# --- an area: the table, from above and from the side ------------------------


def area_figure(svg, text) -> str:
    """The example's table: from above, the rectangle of the form (offset of
    its middle, out of its near side, width, depth) and its corners; from the
    side, its level and height."""
    corners = TERRACE_TABLE["corners"]
    offsets = [c["offset"] for c in corners]
    outs = [c["out"] for c in corners]
    middle = (min(offsets) + max(offsets)) / 2
    near, far = min(outs), max(outs)
    span = max(offsets) - min(offsets)
    level, height = TERRACE_TABLE["level"], TERRACE_TABLE["height"]
    width, fig_height = 900, 470
    parts: list[str] = []

    # From above: the wall at the bottom, looking out up the page
    scale = 90.0
    left, top = 40.0, 96.0
    x_min, out_max = -2.6, 2.75

    def at(offset: float, out: float) -> tuple[float, float]:
        return left + (offset - x_min) * scale, top + (out_max - out) * scale

    wall_top, wall_bottom = at(0, 0)[1], at(0, -0.3)[1]
    plan_right = at(2.6, 0)[0]
    parts += [
        _rect("room", left, wall_bottom, plan_right - left, 40),
        _rect("wall", left, wall_top, plan_right - left, wall_bottom - wall_top),
        '<polygon class="area" points="'
        + " ".join(
            f"{x:.1f},{y:.1f}" for x, y in (at(c["offset"], c["out"]) for c in corners)
        )
        + '"/>',
    ]
    tx, ty = at(middle, (near + far) / 2)
    parts.append(
        text(
            tx,
            ty + 5,
            TERRACE_TABLE["name"],
            "areat",
            text_anchor="middle",
            font_weight="600",
        )
    )
    for c in corners:
        x, y = at(c["offset"], c["out"])
        right = c["offset"] > middle
        parts.append(
            text(
                x + (8 if right else -8),
                y + (18 if c["out"] == near else -8),
                f"({_num(c['offset'])}, {c['out']:g})",
                "areat",
                font_size="12",
                text_anchor="start" if right else "end",
            )
        )
    # The reference point, offset and out
    rx, ry = at(0, 0)
    parts += [f'<circle class="edge" cx="{rx:.1f}" cy="{ry:.1f}" r="6"/>']
    parts += _arrow((rx, ry), at(0.8, 0))
    parts += _arrow((rx, ry), at(0, 0.7))
    parts += [
        text(at(0.8, 0)[0] + 6, ry - 6, "offset", "fg", font_size="12"),
        text(rx - 8, at(0, 0.55)[1], "out", "fg", font_size="12", text_anchor="end"),
    ]
    # The rectangle's four values
    yw = at(0, far + 0.3)[1]
    xl, xr = at(min(offsets), 0)[0], at(max(offsets), 0)[0]
    parts += [
        _line("ext", at(min(offsets), far), (xl, yw - 6)),
        _line("ext", at(max(offsets), far), (xr, yw - 6)),
        _hdim(yw, xl, xr),
        text(
            (xl + xr) / 2,
            yw - 6,
            f"width {span:g}",
            "dimt",
            text_anchor="middle",
            font_size="12",
        ),
    ]
    xd = at(max(offsets) + 0.45, 0)[0]
    parts += [
        _line("ext", at(max(offsets), near), (xd + 6, at(0, near)[1])),
        _line("ext", at(max(offsets), far), (xd + 6, at(0, far)[1])),
        _vdim(xd, at(0, near)[1], at(0, far)[1]),
        text(
            xd + 8,
            at(0, (near + far) / 2)[1] + 4,
            f"depth {far - near:g}",
            "dimt",
            font_size="12",
        ),
    ]
    xo = at(min(offsets) - 0.45, 0)[0]
    parts += [
        _line("ext", at(min(offsets), near), (xo - 6, at(0, near)[1])),
        _vdim(xo, wall_top, at(0, near)[1]),
        text(
            xo - 8,
            at(0, near / 2)[1] + 4,
            f"out {near:g}",
            "dimt",
            font_size="12",
            text_anchor="end",
        ),
        text(
            xo - 8,
            at(0, near / 2)[1] + 20,
            "the near side",
            "muted",
            font_size="12",
            text_anchor="end",
        ),
    ]
    mx = at(middle, 0)[0]
    parts += [
        f'<line class="ext" x1="{mx:.1f}" y1="{ry:.1f}" x2="{mx:.1f}"'
        f' y2="{at(0, near)[1]:.1f}"/>',
        text(
            mx + 6,
            at(0, near)[1] + 38,
            f"offset {_num(middle)}: the middle",
            "dimt",
            font_size="12",
        ),
    ]
    parts += [
        text(
            left,
            wall_bottom + 22,
            "the wall's outer face, the reference point in its middle",
            "muted",
            font_size="12",
        ),
        text(left, 70, "From above", "fg", font_weight="600"),
    ]

    # From the side: a cut through the table, the wall on the left
    s2 = 95.0
    left2, base = 560.0, 380.0
    z_min = -0.35

    def side(out: float, z: float) -> tuple[float, float]:
        return left2 + out * s2, base - (z - z_min) * s2

    floor_y, ground_y = side(0, 0)[1], side(0, level)[1]
    top_y = side(0, level + height)[1]
    parts += [
        _rect(
            "wall",
            left2 - 0.3 * s2,
            side(0, 2.2)[1],
            0.3 * s2,
            base + 10 - side(0, 2.2)[1],
        ),
        _rect(
            "room",
            left2 - 0.3 * s2 - 60,
            side(0, 2.2)[1],
            60,
            floor_y - side(0, 2.2)[1],
        ),
        _line("ground", (left2 - 0.3 * s2 - 60, floor_y), (left2 - 0.3 * s2, floor_y)),
        _line("ground", side(0, level), (width - 20, ground_y)),
        # the table top and its legs
        _line("awline", side(near, level + height), side(far, level + height)),
        _line("ext", side(near + 0.1, level), side(near + 0.1, level + height)),
        _line("ext", side(far - 0.1, level), side(far - 0.1, level + height)),
        f'<rect class="area" x="{side(near, 0)[0]:.1f}" y="{top_y - 5:.1f}"'
        f' width="{(far - near) * s2:.1f}" height="10"/>',
    ]
    xh = side(far + 0.4, 0)[0]
    parts += [
        _line("ext", side(far, level + height), (xh + 6, top_y)),
        _vdim(xh, ground_y, top_y),
        text(
            xh + 8,
            (ground_y + top_y) / 2 + 4,
            f"height {height:g}",
            "dimt",
            font_size="12",
        ),
        text(
            xh + 8,
            (ground_y + top_y) / 2 + 20,
            "the table top",
            "muted",
            font_size="12",
        ),
    ]
    xl2 = side(0.35, 0)[0]
    parts += [
        _line("ext", (left2 - 0.3 * s2, floor_y), (xl2 + 6, floor_y)),
        _vdim(xl2, floor_y, ground_y),
        text(
            xl2 + 8,
            ground_y + 22,
            f"level {_num(level)}: the terrace",
            "dimt",
            font_size="12",
        ),
        text(left2 - 0.3 * s2 - 56, floor_y - 6, "±0.00", "muted", font_size="12"),
        text(left2 - 0.3 * s2 - 60, 70, "From the side", "fg", font_weight="600"),
    ]
    parts += [
        text(
            16,
            26,
            f"An area: the {TERRACE_TABLE['name'].lower()} on the terrace",
            "fg",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "The form's rectangle: the offset of its middle, how far out its"
            " near side is, its width and its depth.",
            "muted",
            font_size="12",
        ),
    ]
    return svg(width, fig_height, "An area, from above and from the side", STYLE, parts)


# --- a gap between two awnings -------------------------------------------------


def gap_figure(svg, text) -> str:
    """The glass of a window 2 m wide behind two awnings with a 20 cm gap in
    front of its middle, the sun high in the south: lit where the strip
    through the gap reaches, and the top of the lit glass in 12 columns."""
    facade = facade_of(TERRACE_FACADE)
    config = {
        **TERRACE_KITCHEN,
        "name": "Lounge",
        "glass_height": 2.0,
        "position": {"facade": "South", "offset": 0.0, "setback": 0.15, "level": 0},
        "glass_width": 2.0,
    }
    window = _window(config, facade)
    edge = TERRACE_AWNING
    west = awning_of({**edge, "name": "West", "offset": -1.35, "width": 2.5}, facade)
    east = awning_of({**edge, "name": "East", "offset": 1.35, "width": 2.5}, facade)
    sun = sun_vector(190, 60)
    positions = {west.name: (100.0, 0.0), east.name: (100.0, 0.0)}

    def shaded(across: float, up: float) -> bool:
        point = window.at(across, up)
        return any(a.shades(point, sun, *positions[a.name]) for a in (west, east))

    def lit_top(across: float) -> float:
        if not shaded(across, window.glass):
            return window.glass
        if shaded(across, 0.0):
            return 0.0
        low, high = 0.0, window.glass
        for _ in range(12):
            middle = (low + high) / 2
            if shaded(across, middle):
                high = middle
            else:
                low = middle
        return high

    scale = 170.0
    gx, gy = 110.0, 110.0
    gw, gh = window.glass_width * scale, window.glass * scale
    width, height = 760, int(gy + gh + 120)

    def y(up: float) -> float:
        return gy + gh - up * scale

    parts: list[str] = []
    steps = 200
    for i in range(steps):
        across = (i + 0.5) / steps
        top = lit_top(across)
        x = gx + i * gw / steps
        w = gw / steps + 0.4
        parts.append(_rect("lit", x, y(top), w, top * scale))
        parts.append(_rect("shaded", x, gy, w, (window.glass - top) * scale))
    parts.append(_rect("frame", gx, gy, gw, gh))
    tops = [lit_top(across) for across in LIT_TOP_COLUMNS]
    order = sorted(range(len(tops)), key=lambda i: -tops[i])
    allowed = 0.1
    skip = math.floor(allowed * len(tops) + 1e-9)
    left_out = set(order[:skip])
    for i, across in enumerate(LIT_TOP_COLUMNS):
        x = gx + across * gw
        cls = "colout" if i in left_out else "col"
        parts.append(_line(cls, (x, gy - 8), (x, gy + gh + 8)))
    with_none = max(tops)
    with_allowed = sorted(tops, reverse=True)[skip]
    parts += [
        _line("top0", (gx - 14, y(with_none)), (gx + gw + 14, y(with_none))),
        text(
            gx + gw + 20,
            y(with_none) + 4,
            "top of the lit glass, 0 % allowed",
            "fg",
            font_weight="600",
        ),
        _line("top", (gx - 14, y(with_allowed)), (gx + gw + 14, y(with_allowed))),
        text(
            gx + gw + 20,
            y(with_allowed) + 4,
            f"with {allowed * 100:.0f} % allowed",
            "topt",
        ),
        text(
            gx + gw + 20,
            y(with_allowed) + 22,
            "the worst column left out,",
            "muted",
            font_size="12",
        ),
        text(
            gx + gw + 20,
            y(with_allowed) + 38,
            "the next one decides",
            "muted",
            font_size="12",
        ),
        text(
            gx + gw / 2,
            gy + gh + 30,
            "12 columns across the glass; red: left out",
            "muted",
            font_size="12",
            text_anchor="middle",
        ),
        text(
            gx + gw / 2,
            gy - 18,
            "the strip of sun through the gap",
            "fg",
            text_anchor="middle",
            font_size="12",
        ),
        text(
            16,
            26,
            "A gap between two awnings: a strip of sun on the glass",
            "fg",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "A window 2 m wide behind two awnings with a 20 cm gap, both fully out,"
            " the sun high in the south (190°, 60°).",
            "muted",
            font_size="12",
        ),
        text(
            16,
            64,
            "Amber: lit, through the gap in the fabric (top) and in the valances"
            " (lower down). Grey: in the awnings' shade.",
            "muted",
            font_size="12",
        ),
    ]
    return svg(width, height, "A gap between two awnings", STYLE, parts)


def figures(svg, text, sun_position) -> list[tuple[str, str]]:
    """The awning figures: (file name, SVG)."""
    return [
        ("awning-preview.svg", preview_figure(sun_position)),
        ("awning-edge.svg", edge_figure(svg, text)),
        ("awning-plan.svg", plan_figure(svg, text)),
        ("awning-facades.svg", facades_figure(svg, text)),
        ("awning-corner.svg", corner_figure(svg, text)),
        ("awning-area.svg", area_figure(svg, text)),
        ("awning-gap.svg", gap_figure(svg, text)),
    ]
