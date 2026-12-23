"""Generate the figures in docs/ that are computed rather than drawn by hand.

window-view.svg and sky-chart.svg are computed from the example window in
tests/const.py with the integration's own geometry, so they always show what
the sensor really does. preview.svg is the integration's own preview image
(image.<name>_view) of that window, preview-summer.svg the same in August,
and quick-start.svg that of the crude window the quick start makes.
real-view.svg illustrates what you'd see out of that window, in the preview's
projection. measuring.svg is the same view with the readings of the
measuring example in measuring.md. profile-angle.svg is a 3D sketch of the
profile angle.
open-limit*.svg show the clear-sky open limit of that window
with heights, computed with open_limit(): partly closed, 100 % under the
balcony, and measured on a desk. heights.svg shows the heights of a window
(glass, sill, an edge's distance). slats.svg shows slatted blinds tilted
just enough for the profile angle. math.svg, azimuth-elevation.svg and
great-circle.svg are fixed 3D constructions. The awnings add-on's figures
(awning-*.svg) come from docs/awning_figures.py. Run from the repo root after
changing the example or the geometry:

    .venv/bin/python docs/make_figures.py
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
import math
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import astral  # noqa: E402
import astral.sun  # noqa: E402

from custom_components.sun_exposure.config_flow import (  # noqa: E402
    QUICK_START_OPENINGS,
)
from custom_components.sun_exposure.exposure import (  # noqa: E402
    Limit,
    SunExposure,
)
from custom_components.sun_exposure.preview import (  # noqa: E402
    YEAR_DAYS,
    WindowView,
    render,
)
from tests.const import LIVING_ROOM  # noqa: E402

LATITUDE = 47.0  # for the sun paths only
FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

COMMON_STYLE = """
.bg{fill:#ffffff}.fg{fill:#1f2328}.muted{fill:#59636e}
.sect{stroke:#59636e;stroke-width:1.5;stroke-dasharray:6 4}
.badge{fill:#8c6a4f}.badget{fill:#ffffff;font-weight:700;font-size:12px}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}
@media (prefers-color-scheme: dark){
  .bg{fill:#0d1117}.fg{fill:#e6edf3}.muted{fill:#9198a1}
  .sect{stroke:#9198a1}
  .badge{fill:#c69c72}.badget{fill:#0d1117}
}
"""

# The configured points of the example's edges (tests/const.py), marked as dots
POINTS = [(180, 50), (190, 62), (235, 40), (205, 12), (235, 20)]

# Shared key: badge number -> (config, meaning)
KEY = [
    ("above: [{ elevation: 3 }]", "forest far away: the horizon at 3°"),
    (
        "below: [{ azimuth: 180, elevation: 50 }]",
        "balcony edge: a horizontal line through one point",
    ),
    (
        "below: [{ azimuth: 190, elevation: 62 }, { azimuth: 235, elevation: 40 }]",
        "own roof edge: an inclined line through two points"
        " (or one point with angle: 19.6)",
    ),
    (
        "above: [{ azimuth: 205, elevation: 12 }, { azimuth: 235, elevation: 20 }]",
        "neighbour's roof edge: inclined the other way"
        " (or one point with angle: -22.6)",
    ),
]


def frange(a: float, b: float, step: float) -> list[float]:
    """Inclusive float range."""
    n = round((b - a) / step)
    return [a + i * step for i in range(n + 1)]


def text(px: float, py: float, s: str, cls: str = "fg", **attrs: str) -> str:
    """SVG text element; attribute names use _ for -."""
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    return f'<text class="{cls}" x="{px:.1f}" y="{py:.1f}"{extra}>{s}</text>'


def badge(px: float, py: float, n: int) -> list[str]:
    """Numbered marker."""
    return [
        f'<circle class="badge" cx="{px:.1f}" cy="{py:.1f}" r="10"/>',
        text(px, py + 4, str(n), "badget", text_anchor="middle"),
    ]


def key_rows(x0: float, y0: float) -> list[str]:
    """The numbered key below a figure."""
    parts = []
    for n, (conf, meaning) in enumerate(KEY, 1):
        row = y0 + (n - 1) * 34
        parts += badge(x0, row, n)
        parts.append(text(x0 + 18, row - 2, conf, "mono fg"))
        parts.append(text(x0 + 18, row + 13, meaning, "muted", font_size="12"))
    return parts


def svg(width: int, height: int, title: str, style: str, parts: list[str]) -> str:
    """Wrap parts in an svg element."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" font-family="{FONT}" font-size="13">\n'
        f"<title>{title}</title>\n<style>{COMMON_STYLE}{style}</style>\n"
        f'<rect class="bg" width="{width}" height="{height}"/>\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )


def pts(points: Iterable[tuple[float, float]]) -> str:
    """SVG points attribute."""
    return " ".join(f"{px:.1f},{py:.1f}" for px, py in points)


def sun_path(declination: float) -> list[tuple[float, float]]:
    """(azimuth, elevation) of the sun over a day, above the horizon."""
    lat, dec = math.radians(LATITUDE), math.radians(declination)
    out = []
    for h in frange(-180, 180, 0.5):
        ha = math.radians(h)
        el = math.asin(
            math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(ha)
        )
        az = math.atan2(
            math.sin(ha), math.cos(ha) * math.sin(lat) - math.tan(dec) * math.cos(lat)
        )
        out.append((math.degrees(az) + 180, math.degrees(el)))
    return [(a, e) for a, e in out if e >= 0]


def runs(points, keep) -> list[list[tuple[float, float]]]:
    """Split points into consecutive runs where keep(point) is true."""
    out, cur = [], []
    for p in points:
        if keep(p):
            cur.append(p)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def limits(exposure: SunExposure) -> dict[str, Limit]:
    """The example's four limits, by name."""
    at = exposure.opening_at
    return {
        "forest": at(120).above,
        "balcony": at(120).below,
        "roof": at(190).below,
        "neighbour": at(205).above,
    }


# --------------------------------------------------------------------------
# View through the window


def window_view(exposure: SunExposure) -> str:
    """What you see looking out of the window, edges as they appear.

    The picture itself is the integration's own preview (WindowView); this
    adds the example's names, badges and key.
    """
    bounds = [opening.start for opening in exposure.openings]
    lim = limits(exposure)
    width, height = 760, 620
    x0, x1, base = 70, 720, 410  # plot left/right, y of the horizon (elevation 0)
    top = 96
    view = WindowView(
        exposure, span=66, x0=x0, top=top, height=base - top, plot_width=x1 - x0
    )
    left = exposure.orientation - view.span

    # CSS class of each opening's obstacle above (below limit) and below it
    obstacle = {
        (0, "below"): "balcony",
        (1, "below"): "roof",
        (2, "below"): "roof",
        (2, "above"): "house",
    }
    parts = view.scene(lambda i, side: obstacle.get((i, side), "forest"))
    parts += view.elevation_lines()
    parts += view.scales()
    # the configured points of the edges (KEY), on the lines they define
    parts += view.points(POINTS)

    # Obstacle names
    def at(limit: str, az: float) -> tuple[float, float]:
        return view.x(az), view.y(az, lim[limit].elevation_at(az))

    u = view.x

    parts.append(
        text((x0 + u(bounds[0])) / 2, 230, "fin/wall", "wallt", text_anchor="middle")
    )
    parts.append(
        text((u(bounds[-1]) + x1) / 2, 230, "fin/wall", "wallt", text_anchor="middle")
    )
    parts.append(
        text(
            u(150),
            at("balcony", left)[1] - 14,
            "balcony",
            "obstt",
            text_anchor="middle",
        )
    )
    parts.append(text(u(218), top + 24, "own roof", "obstt", text_anchor="middle"))
    parts.append(
        text(
            u(224),
            at("neighbour", 224)[1] - 12,
            "neighbour's house",
            "obstt",
            text_anchor="middle",
        )
    )
    parts.append(
        text(
            u(145),
            at("forest", left)[1] - 26,
            "forest (far away)",
            "obstt",
            text_anchor="middle",
        )
    )

    # Badges on the edges

    parts += badge(*at("forest", 165), 1)
    parts += badge(*at("balcony", 172), 2)
    parts += badge(*at("roof", 225), 3)
    parts += badge(*at("neighbour", 211), 4)

    parts.append(
        text(16, 24, "View out of the window", "fg", font_weight="600", font_size="15")
    )
    parts.append(
        text(
            16,
            44,
            "as if photographed straight out through the glass: horizontal "
            "edges stay horizontal, sloping ones stay straight",
            "muted",
        )
    )
    parts.append(
        text(
            (x0 + x1) / 2,
            base + 42,
            "← east (left)           straight out: 180°           west (right) →",
            "muted",
            text_anchor="middle",
        )
    )
    parts += key_rows(x0 + 10, base + 76)

    style = """
.sky{fill:#ddf4ff}.frame{fill:none;stroke:#818b98;stroke-width:1.5}
.out{stroke:#0969da;stroke-width:1;stroke-dasharray:2 4}
.tick{stroke:#818b98;stroke-width:1}
.wall{fill:#afb8c1}.wallt{fill:#424a53;font-weight:600}
.balcony{fill:#c9ced4;stroke:#818b98;stroke-width:1.5}
.roof{fill:#c4704b;stroke:#8e4b2e;stroke-width:1.5}
.house{fill:#e6dbd1;stroke:#8c6a4f;stroke-width:1.5}
.forest{fill:#4c8a46;stroke:#2f5e2b;stroke-width:1}
.obstt{fill:#1f2328;font-weight:600}.forestt{fill:#ffffff;font-size:11px}
.elev{stroke:#0969da;stroke-opacity:.55;stroke-width:1;stroke-dasharray:1 3;fill:none}
.elevt{fill:#0969da;font-size:11px}.pt{fill:#1f2328}
@media (prefers-color-scheme: dark){
  .elev{stroke:#4493f8}.elevt{fill:#4493f8}.pt{fill:#e6edf3}
  .sky{fill:#0c2d6b}.frame{stroke:#656c76}
  .out{stroke:#4493f8}.tick{stroke:#656c76}
  .wall{fill:#3d444d}.wallt{fill:#d1d9e0}
  .balcony{fill:#59636e;stroke:#9198a1}
  .roof{fill:#8e4b2e;stroke:#c4704b}
  .house{fill:#3b3128;stroke:#c69c72}
  .forest{fill:#2f5e2b;stroke:#4c8a46}
  .obstt{fill:#e6edf3}
}
"""
    return svg(
        width, height, "View out of the window: obstacles and openings", style, parts
    )


# --------------------------------------------------------------------------
# The real view: an illustration of what you'd see out of the window

# Colours of a clear winter day. A picture of the world, so unlike the
# diagrams it looks the same in light and dark mode.
REAL_STYLE = """
.board{stroke:#4e3826;stroke-width:1.2}.rafter{stroke:#35241a;stroke-width:7}
.joint{stroke:#8d9296;stroke-width:1}.fascia{fill:none;stroke-linejoin:round}
.window{fill:#5d7486;stroke:#f4efe6;stroke-width:2}
.bar{stroke:#f4efe6;stroke-width:1.2}
.reveal{stroke:#8f877b;stroke-width:3}.outline{fill:none;stroke:#818b98}
"""
MEASURE_STYLE = """
.mline{stroke:#ffffff;stroke-width:1.5;stroke-dasharray:6 5;stroke-opacity:.85}
.mdot{fill:#e8590c;stroke:#ffffff;stroke-width:2}
.mtext{fill:#ffffff;font-weight:600;font-size:13px;paint-order:stroke;
  stroke:#1f2328;stroke-width:3px;stroke-linejoin:round}
.phone{fill:none;stroke:#1f2328;stroke-width:9}
.screen{fill:none;stroke:#ffffff;stroke-width:1.5}
.cross{stroke:#e8590c;stroke-width:2}
.readout{fill:#1f2328;fill-opacity:.8}
.readt{fill:#ffffff;font-weight:600;font-size:13px}
"""

# The readings in measuring.md's example: where the view changes, and the
# points on each edge, as (azimuth, elevation); None: a horizon
MEASURED_POINTS = [
    (150, 3, "forest 3°"),
    (180, 50, "180° · 50°"),
    (190, 62, "190° · 62°"),
    (235, 40, "235° · 40°"),
    (205, 12, "205° · 12°"),
    (235, 20, "235° · 20°"),
]
PHONE_AT = (205, 12)  # the point the phone sights


def real_view(
    exposure: SunExposure, day: datetime, hour: int, measured: bool = False
) -> str:
    """The view out of the example window at a full hour of a day.

    With `measured`, the readings of measuring.md's example are drawn on it:
    the azimuths where the view changes, the points on each edge, and a phone
    sighting one of them.

    Every outline is a limit or an opening boundary in WindowView's projection,
    so each obstacle covers exactly the sky it blocks for the sensor; what's
    drawn within the outlines is made up. WindowView ends at the horizon; the
    ground below it is added here.
    """
    bounds = [opening.start for opening in exposure.openings]
    lim = limits(exposure)
    width, height = 760, 556 if measured else 530
    x0, x1, top, base = 20, 740, 66, 426  # base: y of the horizon
    bottom = 514
    view = WindowView(
        exposure, span=66, x0=x0, top=top, height=base - top, plot_width=x1 - x0
    )
    o = exposure.orientation
    left, right = o - view.span, o + view.span
    # where lines running straight away from the wall meet
    vx, vy = view.x(o), float(base)
    rnd = random.Random(1)  # the same trees on every run

    def poly(points: Iterable[tuple[float, float]], fill: str, extra: str = "") -> str:
        return f'<polygon fill="{fill}" points="{pts(points)}"{extra}/>'

    def line(a: tuple[float, float], b: tuple[float, float], cls: str) -> str:
        return (
            f'<line class="{cls}" x1="{a[0]:.1f}" y1="{a[1]:.1f}" '
            f'x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>'
        )

    def rect(
        left_x: float, y: float, w: float, h: float, fill: str, extra: str = ""
    ) -> str:
        return (
            f'<rect x="{left_x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="{fill}"{extra}/>'
        )

    def outward(px: float, py: float, factor: float) -> tuple[float, float]:
        """Along the line from the vanishing point through (px, py)."""
        return vx + (px - vx) * factor, vy + (py - vy) * factor

    def band(edge: list[tuple[float, float]], dy: float, fill: str) -> str:
        """A strip along an edge, dy pixels thick (negative: above it)."""
        return poly([*edge, *((px, py + dy) for px, py in reversed(edge))], fill)

    def clip(name: str, points: list[tuple[float, float]]) -> str:
        return f'<clipPath id="{name}"><polygon points="{pts(points)}"/></clipPath>'

    def gradient(name: str, *stops: str) -> str:
        """A vertical gradient, top to bottom."""
        inner = "".join(
            f'<stop offset="{i / (len(stops) - 1):.2f}" stop-color="{c}"/>'
            for i, c in enumerate(stops)
        )
        return (
            f'<linearGradient id="{name}" x1="0" y1="0" x2="0" y2="1">'
            f"{inner}</linearGradient>"
        )

    # The outlines, from the integration's geometry
    balcony = view.edge(lim["balcony"], bounds[0], bounds[1])
    roof = view.edge(lim["roof"], bounds[1], bounds[-1])
    house = view.edge(lim["neighbour"], bounds[2], bounds[-1])
    balcony_area = [(balcony[0][0], top), *balcony, (balcony[-1][0], top)]
    roof_area = [(roof[0][0], top), *roof, (roof[-1][0], top)]
    # The house's right end is the nearer one: its eave is level and only rises in
    # the picture because it comes closer. So the eave's line meets the horizon
    # at a vanishing point, where all the wall's other level lines meet too.
    (ex0, ey0), (ex1, ey1) = house[0], house[-1]
    eave = (base - ey1) - (base - ey0)
    eave /= ex1 - ex0  # rise per pixel to the right
    hvx = ex0 - (base - ey0) / eave

    def wall(px: float, level: float) -> tuple[float, float]:
        """On the house wall at px: level 1 is the eave, 0 the eye's height."""
        return px, base - level * eave * (px - hvx)

    def strip(low: float, high: float, a: float, b: float) -> list[tuple[float, float]]:
        """The wall between two levels, from px a to b."""
        return [wall(a, high), wall(b, high), wall(b, low), wall(a, low)]

    foot = -0.45  # level of the wall's foot, below the eye
    house_area = [*house, wall(ex1, foot), wall(ex0, foot)]

    sun_az, sun_el = sun_position(day + timedelta(hours=hour))
    sx = view.x(sun_az)
    sy = view.y(sun_az, sun_el)

    parts = [
        "<defs>",
        gradient("air", "#3f78b5", "#83addb", "#dce9f2"),
        gradient("snow", "#dfe8f1", "#f6f8fb"),
        gradient("soffit", "#9da2a6", "#c6c8c8"),
        gradient("wood", "#5c412d", "#8a6546"),
        '<radialGradient id="glow">'
        '<stop offset="0" stop-color="#fffbe6" stop-opacity="1"/>'
        '<stop offset="0.18" stop-color="#fff1b8" stop-opacity="0.75"/>'
        '<stop offset="1" stop-color="#fff1b8" stop-opacity="0"/>'
        "</radialGradient>",
        clip("frame", [(x0, top), (x1, top), (x1, bottom), (x0, bottom)]),
        clip("balcony", balcony_area),
        clip("roof", roof_area),
        clip("house", house_area),
        "</defs>",
        '<g clip-path="url(#frame)">',
        rect(x0, top, x1 - x0, base - top, "url(#air)"),
        f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="70" fill="url(#glow)"/>',
        f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="8" fill="#fffdf2"/>',
        rect(x0, base, x1 - x0, bottom - base, "url(#snow)"),
    ]

    # Forest: a hazy mass up to below the horizon limit, and spruces whose tips
    # reach it
    mass = [
        (view.x(az), view.y(az, lim["forest"].elevation_at(az) * 0.55))
        for az in frange(left, right, 0.5)
    ]
    parts.append(poly([(x0, base + 3), *mass, (x1, base + 3)], "#4d6670"))
    for shade, lowest in (("#3d565a", 0.75), ("#2c4440", 0.62)):
        px = x0 + rnd.uniform(0, 4)
        while px < x1:
            # invert view.x to get the azimuth of this tree
            az = o + math.degrees(math.atan((px - x0) / view.k - view.umax))
            limit_y = view.y(az, lim["forest"].elevation_at(az))
            tall = (base - limit_y) * rnd.uniform(lowest, 1.0)
            half = tall * rnd.uniform(0.24, 0.36)
            tip = base + 2 - (tall + 2)
            tree = [(px, tip)]
            for step, spread in ((0.4, 0.55), (0.7, 0.8), (1.0, 1.0)):
                y = tip + (tall + 2) * step
                tree.append((px + half * spread, y))
                if step < 1:
                    tree.append((px + half * spread * 0.45, y - 1))
            tree += [(2 * px - a, b) for a, b in reversed(tree[1:])]
            parts.append(poly(tree, shade))
            px += rnd.uniform(3.5, 8)

    # The neighbour's house: the facade, windows, and the eave, whose top is
    # the limit
    parts += [
        poly(house_area, "#d9c3a3"),
        '<g clip-path="url(#house)">',
        poly(strip(foot, 1, ex0, ex0 + 5), "#b39c7e"),
        poly(strip(foot, foot + 0.12, ex0, ex1), "#8d8378"),
    ]

    # Equally spaced along the wall. Seen at an angle, a distance along the
    # wall goes with 1 / (px - hvx): farther windows are narrower and closer.
    near, far = 1 / (ex1 - hvx), 1 / (ex0 - hvx)

    def along(t: float) -> float:
        """px of the point a fraction t along the wall, from its far end."""
        return hvx + 1 / (far + (near - far) * t)

    columns = 5
    for n in range(columns):
        a, mid, b = (along((n + f) / columns) for f in (0.25, 0.52, 0.79))
        for low, high in ((-0.17, 0.17), (0.37, 0.7)):
            parts.append(
                f'<polygon class="window" points="{pts(strip(low, high, a, b))}"/>'
            )
            parts.append(line(wall(mid, low), wall(mid, high), "bar"))
    parts += [
        poly(strip(0.84, 1, ex0, ex1), "#7a3f2c"),
        poly(strip(0.93, 1, ex0, ex1), "#f4f7fa"),  # snow on the roof
        "</g>",
    ]

    # The balcony above: a concrete underside with joints running away from
    # the wall, and the front edge of the slab along the limit
    parts += [poly(balcony_area, "url(#soffit)"), '<g clip-path="url(#balcony)">']
    edge_y = balcony[-1][1]
    for px in range(-200, 1000, 85):
        parts.append(line((px, edge_y), outward(px, edge_y, 4), "joint"))
    parts += [
        band(balcony, -17, "#d8d6d1"),
        band(balcony, -4, "#6f7377"),  # drip edge
        "</g>",
    ]

    # The own roof: the boarded underside of the overhang, its rafters, and
    # the verge board along the limit
    parts += [poly(roof_area, "url(#wood)"), '<g clip-path="url(#roof)">']
    for px, py in roof[::5]:
        parts.append(line((px, py), outward(px, py, 4), "board"))
    for px, py in roof[8::24]:
        parts.append(line((px, py), outward(px, py, 4), "rafter"))
    parts += [
        band(roof, -15, "#4a3022"),
        band(roof, -4, "#8f969c"),  # metal flashing
        "</g>",
    ]

    # The walls left and right, outside the first and last opening boundary;
    # the reveal marks their front edge
    for a, b, inner in (
        (x0, view.x(bounds[0]), view.x(bounds[0])),
        (view.x(bounds[-1]), x1, view.x(bounds[-1])),
    ):
        parts.append(rect(a, top, b - a, bottom - top, "#bdb3a3"))
        for _ in range(260):  # rough plaster
            parts.append(
                f'<circle cx="{rnd.uniform(a, b):.1f}" '
                f'cy="{rnd.uniform(top, bottom):.1f}" r="1.1" fill="#a79d8e"/>'
            )
        parts.append(line((inner, top), (inner, bottom), "reveal"))

    if measured:
        parts += measured_marks(view, bounds, bottom)
    parts += [
        "</g>",
        f'<rect class="outline" x="{x0}" y="{top}" width="{x1 - x0}" '
        f'height="{bottom - top}"/>',
    ]
    if measured:
        parts += [
            text(
                view.x(az),
                bottom + 20,
                f"{az:g}°",
                "fg",
                text_anchor="middle",
                font_weight="600",
            )
            for az in bounds
        ]
        parts += [
            text(
                16,
                24,
                "Measuring the example window",
                "fg",
                font_weight="600",
                font_size="15",
            ),
            text(
                16,
                44,
                "the azimuths where the view changes (below), and points on the"
                " edges as azimuth · elevation",
                "muted",
            ),
        ]
        title = "Measuring the example window: azimuths and points on the edges"
    else:
        parts += [
            text(16, 24, "The real view", "fg", font_weight="600", font_size="15"),
            text(
                16,
                44,
                f"out of the example window on {day:%-d %B} at {hour:02d}:00, "
                f"with the sun at azimuth {sun_az:.0f}°, elevation {sun_el:.0f}°",
                "muted",
            ),
        ]
        title = "The view out of the example window on a December morning"
    style = REAL_STYLE + (MEASURE_STYLE if measured else "")
    return svg(width, height, title, style, parts)


def measured_marks(view: WindowView, bounds: list[float], bottom: float) -> list[str]:
    """measuring.md's readings on the real view, and the phone taking one."""
    parts = []
    for az in bounds:
        x = view.x(az)
        parts.append(
            f'<line class="mline" x1="{x:.1f}" y1="{view.top}" x2="{x:.1f}"'
            f' y2="{bottom}"/>'
        )
    # the phone, upright, its camera's crosshair on one point
    px, py = view.x(PHONE_AT[0]), view.y(*PHONE_AT)
    w, h = 118, 210
    parts += [
        f'<rect class="phone" x="{px - w / 2:.1f}" y="{py - h * 0.42:.1f}"'
        f' width="{w}" height="{h}" rx="18"/>',
        f'<line class="cross" x1="{px - 22:.1f}" y1="{py:.1f}" x2="{px + 22:.1f}"'
        f' y2="{py:.1f}"/>',
        f'<line class="cross" x1="{px:.1f}" y1="{py - 22:.1f}" x2="{px:.1f}"'
        f' y2="{py + 22:.1f}"/>',
        f'<circle class="screen" cx="{px:.1f}" cy="{py:.1f}" r="12"/>',
        f'<rect class="readout" x="{px - w / 2 + 10:.1f}" y="{py + h * 0.58 - 44:.1f}"'
        f' width="{w - 20}" height="32" rx="6"/>',
        text(
            px,
            py + h * 0.58 - 23,
            f"{PHONE_AT[0]}° · {PHONE_AT[1]}°",
            "readt",
            text_anchor="middle",
        ),
    ]
    for az, el, label in MEASURED_POINTS:
        if (az, el) == PHONE_AT:
            continue
        x, y = view.x(az), view.y(az, el)
        parts += [
            f'<circle class="mdot" cx="{x:.1f}" cy="{y:.1f}" r="5"/>',
            text(x + 9, y - 8, label, "mtext"),
        ]
    return parts


# --------------------------------------------------------------------------
# Sky chart: azimuth x elevation


def sky_chart(exposure: SunExposure) -> str:
    """Limits, open sky and sun paths on an azimuth/elevation chart.

    The open sky is coloured like the sky in the preview, under the grid.
    """
    bounds = [opening.start for opening in exposure.openings]
    lim = limits(exposure)
    az_min, az_max, el_max = 105.0, 255.0, 70.0
    width, height = 760, 610
    x0, x1, y0, y1 = 64, 736, 410, 108

    def x(az: float) -> float:
        return x0 + (az - az_min) / (az_max - az_min) * (x1 - x0)

    def y(el: float) -> float:
        return y0 - min(max(el, 0.0), el_max) / el_max * (y0 - y1)

    def line(points: Iterable[tuple[float, float]], cls: str) -> str:
        return (
            f'<polyline class="{cls}" points="{pts((x(a), y(e)) for a, e in points)}"/>'
        )

    parts: list[str] = []
    for el in frange(0, el_max, 10):
        parts.append(
            f'<line class="grid" x1="{x0}" y1="{y(el)}" x2="{x1}" y2="{y(el)}"/>'
        )
        parts.append(text(x0 - 8, y(el) + 4, f"{el:.0f}°", "muted", text_anchor="end"))
    for az in frange(110, 250, 10):
        parts.append(
            f'<line class="grid" x1="{x(az)}" y1="{y0}" x2="{x(az)}" y2="{y1}"/>'
        )
        if az % 30 == 0:
            parts.append(
                text(x(az), y0 + 18, f"{az:.0f}°", "muted", text_anchor="middle")
            )
    parts.append(f'<line class="axis" x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}"/>')
    parts.append(
        text(
            (x0 + x1) / 2,
            y0 + 38,
            "azimuth (E 90° · S 180° · W 270°)",
            "muted",
            text_anchor="middle",
        )
    )
    parts.append(
        text(
            18,
            (y0 + y1) / 2,
            "elevation",
            "muted",
            text_anchor="middle",
            transform=f"rotate(-90 18 {(y0 + y1) / 2})",
        )
    )

    for a, b in ((az_min, bounds[0]), (bounds[-1], az_max)):
        parts.append(
            f'<rect class="never" x="{x(a)}" y="{y1}" width="{x(b) - x(a)}" '
            f'height="{y0 - y1}"/>'
        )

    sky: list[str] = []
    for start, end in zip(bounds, bounds[1:], strict=False):
        above = exposure.opening_at(start).above
        below = exposure.opening_at(start).below
        azs = frange(start, end, 0.5)
        lo = [above.elevation_at(a) if above else 0.0 for a in azs]
        hi = [below.elevation_at(a) if below else el_max for a in azs]
        poly = list(zip(azs, lo, strict=True)) + list(zip(azs, hi, strict=True))[::-1]
        sky.append(
            f'<polygon class="lit" points="{pts((x(a), y(e)) for a, e in poly)}"/>'
        )
        for limit in (above, below):
            if limit:
                parts.append(line([(a, limit.elevation_at(a)) for a in azs], "limit"))

    parts = sky + parts
    for i, az in enumerate(bounds):
        parts.append(
            f'<line class="sect" x1="{x(az)}" y1="{y0}" x2="{x(az)}" y2="{y1 - 8}"/>'
        )
        parts.append(
            text(x(az), y1 - 14, f"{az:.0f}°", "mono fg", text_anchor="middle")
        )
        if i + 1 < len(bounds):
            mid = (az + bounds[i + 1]) / 2
            parts.append(
                text(
                    x(mid),
                    y1 - 30 - 18 * (i % 2),
                    f"opening {i + 1}",
                    "fg",
                    text_anchor="middle",
                    font_weight="600",
                )
            )
    parts.append(
        text(
            (x(az_min) + x(bounds[0])) / 2,
            y1 + 16,
            "wall",
            "muted",
            text_anchor="middle",
        )
    )
    parts.append(
        text(
            (x(bounds[-1]) + x(az_max)) / 2,
            y1 + 16,
            "wall",
            "muted",
            text_anchor="middle",
        )
    )

    sunlit: Callable[[tuple[float, float]], bool] = lambda p: exposure.is_sunlit(*p)  # noqa: E731
    for decl, label, label_az, dy in (
        (23.44, "21 June", 150, -10),
        (0.0, "21 March / September", 142, 20),
        (-23.44, "21 December", 180, 20),
    ):
        path = [(a, e) for a, e in sun_path(decl) if az_min <= a <= az_max]
        parts.append(line(path, "path"))
        for run in runs(path, sunlit):
            parts.append(line(run, "pathlit"))
        el = min(path, key=lambda p: abs(p[0] - label_az))[1]
        parts.append(
            text(
                x(label_az),
                y(el) + dy,
                label,
                "patht",
                text_anchor="middle",
                font_weight="600",
            )
        )

    for az, el in POINTS:
        parts.append(f'<circle class="pt" cx="{x(az):.1f}" cy="{y(el):.1f}" r="4"/>')
    for n, (name, az) in enumerate(
        (("forest", 140), ("balcony", 150), ("roof", 222), ("neighbour", 220)), 1
    ):
        parts += badge(x(az), y(lim[name].elevation_at(az)), n)

    parts.append(
        text(
            16,
            24,
            "Sky chart: azimuth × elevation, as sun.sun reports them",
            "fg",
            font_weight="600",
            font_size="15",
        )
    )
    parts.append(
        text(
            16,
            44,
            f"blue: open sky, sensor on · orange: sun paths at {LATITUDE:.0f}° N,"
            " thick while the sensor is on",
            "muted",
        )
    )
    parts += key_rows(x0 + 2, y0 + 66)

    style = """
.grid{stroke:#d1d9e0;stroke-width:1}.axis{stroke:#818b98;stroke-width:1.5}
.never{fill:#818b98;fill-opacity:.14}
.lit{fill:#ddf4ff}
.limit{stroke:#8c6a4f;stroke-width:2.5;fill:none}.pt{fill:#8c6a4f}
.path{stroke:#e8590c;stroke-width:1.5;fill:none;stroke-dasharray:5 4}
.pathlit{stroke:#e8590c;stroke-width:4;fill:none;stroke-linecap:round}
.patht{fill:#c4470a}
@media (prefers-color-scheme: dark){
  .grid{stroke:#262c36}.axis{stroke:#656c76}
  .never{fill:#9198a1;fill-opacity:.12}
  .lit{fill:#0c2d6b}
  .limit{stroke:#c69c72}.pt{fill:#c69c72}
  .path,.pathlit{stroke:#ff8c42}.patht{fill:#ff9d5c}
}
"""
    return svg(width, height, "Sky chart: open sky and sun paths", style, parts)


# --------------------------------------------------------------------------
# The math: an inclined edge in a plane parallel to the window wall


def math_figure() -> str:
    """3D construction behind the inclined line (Line in exposure.py)."""
    width, height = 900, 600
    k = 54.0
    origin = (110.0, 470.0)
    # 3D axes: n out of the window, s along the wall, z up
    axis_n, axis_s, axis_z = (0.55 * k, -0.42 * k), (0.95 * k, 0.32 * k), (0.0, -k)
    p, lat, h0, gamma = 4.0, 5.0, 4.3, 26.0
    h_gamma = math.tan(math.radians(gamma)) * lat
    h1 = h0 - h_gamma  # h'

    type P3 = tuple[float, float, float]

    def pr(q: P3) -> tuple[float, float]:
        n, s_, z = q
        return (
            origin[0] + n * axis_n[0] + s_ * axis_s[0] + z * axis_z[0],
            origin[1] + n * axis_n[1] + s_ * axis_s[1] + z * axis_z[1],
        )

    def add(a: P3, b: P3, f: float = 1.0) -> P3:
        return (a[0] + f * b[0], a[1] + f * b[1], a[2] + f * b[2])

    def sub(a: P3, b: P3) -> P3:
        return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

    def unit(a: P3) -> P3:
        m = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
        return (a[0] / m, a[1] / m, a[2] / m)

    W: P3 = (0, 0, 0)  # window  # noqa: N806
    F0: P3 = (p, 0, 0)  # foot straight out  # noqa: N806
    F: P3 = (p, lat, 0)  # foot of the measured point  # noqa: N806
    L: P3 = (0, lat, 0)  # window, shifted along the wall (side view)  # noqa: N806
    S0: P3 = (p, 0, h0)  # edge straight out  # noqa: N806
    P: P3 = (p, lat, h1)  # point on the edge at azimuth alpha  # noqa: N806
    Q: P3 = (p, 0, h1)  # height h' straight out  # noqa: N806

    def seg(a: P3, b: P3, cls: str) -> str:
        (x1, y1), (x2, y2) = pr(a), pr(b)
        xy = f'x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"'
        return f'<line class="{cls}" {xy}/>'

    def poly(points: list[P3], cls: str) -> str:
        return f'<polygon class="{cls}" points="{pts(pr(q) for q in points)}"/>'

    def arc(
        v: P3,
        a: P3,
        b: P3,
        r: float,
        label: str,
        cls: str,
        lr: float = 1.45,
        dx: float = 0,
        dy: float = 0,
    ) -> list[str]:
        ua, ub = unit(sub(a, v)), unit(sub(b, v))
        line = []
        for t in frange(0, 1, 0.05):
            d = unit(add((ua[0] * (1 - t), ua[1] * (1 - t), ua[2] * (1 - t)), ub, t))
            line.append(pr(add(v, d, r)))
        mid = unit(add(ua, ub))
        lx, ly = pr(add(v, mid, r * lr))
        return [
            f'<polyline class="arc {cls}" points="{pts(line)}"/>',
            text(lx + dx, ly + 5 + dy, label, f"angle {cls}", text_anchor="middle"),
        ]

    def label(
        q: P3,
        s_: str,
        cls: str = "len",
        dx: float = 0,
        dy: float = 0,
        anchor: str = "middle",
    ) -> str:
        x, y = pr(q)
        return text(x + dx, y + dy, s_, cls, text_anchor=anchor)

    def mid(a: P3, b: P3) -> P3:
        return add(a, sub(b, a), 0.5)

    parts: list[str] = []
    # Planes
    parts.append(poly([W, F0, F, L], "hplane"))
    parts.append(poly([F0, F, P, S0], "vplane"))
    # Window frame in the wall (n = 0)
    parts.append(
        poly(
            [(0, -0.55, -0.7), (0, 0.55, -0.7), (0, 0.55, 0.7), (0, -0.55, 0.7)],
            "frame",
        )
    )
    # The edge, a bit longer than the construction
    e = sub(P, S0)
    parts.append(seg(add(S0, e, -0.15), add(P, e, 0.3), "edge"))
    # Dimension line for h0, offset to the left of the vertical straight out
    d0, d1 = add(F0, (0, -0.55, 0)), add(S0, (0, -0.55, 0))
    parts.append(seg(d0, d1, "dim"))
    for q in (d0, d1):
        parts.append(seg(add(q, (0, -0.12, 0)), add(q, (0, 0.12, 0)), "dim"))
    # Construction lines
    parts += [
        seg(W, F0, "base"),
        seg(F0, F, "base"),
        seg(W, F, "base"),
        seg(W, L, "aux"),
        seg(L, F, "aux"),
        seg(F0, Q, "height"),
        seg(Q, S0, "hgamma"),
        seg(F, P, "height"),
        seg(Q, P, "aux"),
        seg(W, S0, "sight"),
        seg(W, P, "sight"),
        seg(L, P, "sight2"),
    ]
    # Angles
    parts += arc(W, F0, F, 1.25, "α", "a-alpha", lr=1.5)
    parts += arc(W, F0, S0, 1.1, "ε₀", "a-eps0", lr=1.5, dx=-4)
    parts += arc(W, F, P, 2.1, "ε", "a-eps", lr=1.28)
    parts += arc(L, F, P, 1.15, "ε′", "a-epsp", lr=1.55)
    parts += arc(P, Q, S0, 1.0, "γ", "a-gamma", lr=1.5)
    # Points
    for q in (W, F0, F, S0, P, Q, L):
        x, y = pr(q)
        parts.append(f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="3"/>')
    # Lengths
    parts += [
        label(mid(W, F0), "p", dx=-10, dy=-6),
        label(mid(F0, F), "l", dx=6, dy=-8),
        label(mid(W, F), "r", dx=4, dy=18),
        label(mid(L, F), "p", dx=8, dy=18),
        label(mid(W, L), "l", dx=-4, dy=18),
        label(mid(F0, Q), "h′", dx=14, dy=4),
        label(mid(Q, S0), "h", dx=10, dy=4),
        text(pr(mid(Q, S0))[0] + 14, pr(mid(Q, S0))[1] + 8, "γ", "len sub"),
        label(mid(d0, d1), "h₀", dx=-12, dy=4, anchor="end"),
        label(mid(F, P), "h′", dx=14, dy=4),
    ]
    # Point names
    parts += [
        label(W, "window", "pt", dx=-12, dy=26, anchor="end"),
        label(L, "window, seen", "pt", dx=-10, dy=22, anchor="end"),
        label(L, "from the side", "pt", dx=-10, dy=38, anchor="end"),
        label(add(P, e, 0.3), "the edge", "edget", dx=10, dy=4, anchor="start"),
    ]
    vx, vy = pr(add(mid(F0, P), (0, -0.2, 1.8)))
    parts.append(text(vx, vy, "vertical plane,", "planet", text_anchor="middle"))
    parts.append(
        text(vx, vy + 15, "parallel to the wall", "planet", text_anchor="middle")
    )
    hx, hy = pr(add(mid(W, F), (-0.9, 0.9, 0)))
    parts.append(text(hx, hy, "horizontal plane", "planet", text_anchor="middle"))
    parts.append(text(hx, hy + 15, "at window height", "planet", text_anchor="middle"))

    # Legend
    lx, ly = 600, 110
    legend = [
        ("α", "a-alpha", "azimuth from straight out: azimuth − orientation"),
        ("γ", "a-gamma", "slope of the edge in its plane"),
        ("ε₀", "a-eps0", "elevation of the edge straight out"),
        ("ε′", "a-epsp", "profile angle: elevation seen from the side"),
        ("ε", "a-eps", "true elevation (what sun.sun reports)"),
    ]
    parts.append(text(lx, ly - 26, "Angles", "fg", font_weight="600"))
    for i, (sym, cls, desc) in enumerate(legend):
        y = ly + i * 42
        parts.append(text(lx, y, sym, f"angle {cls}", font_size="16"))
        words = desc.split(": ") if ": " in desc else [desc]
        parts.append(text(lx + 30, y, words[0], "fg"))
        if len(words) > 1:
            parts.append(text(lx + 30, y + 16, words[1], "muted", font_size="12"))
        elif "(" in desc:
            pass
    parts.append(text(lx, ly + 5 * 42 + 4, "Lengths", "fg", font_weight="600"))
    lens = [
        ("p", "distance from the window to the plane"),
        ("l", "distance along the plane: l = p · tan α"),
        ("r", "horizontal distance: r = p / cos α"),
    ]
    for i, (sym, desc) in enumerate(lens):
        y = ly + 5 * 42 + 30 + i * 24
        parts.append(text(lx, y, sym, "len", font_size="15"))
        parts.append(text(lx + 30, y, desc, "fg", font_size="12"))

    parts.append(
        text(
            16,
            24,
            "The math: an inclined edge, seen from the window",
            "fg",
            font_weight="600",
            font_size="15",
        )
    )
    parts.append(
        text(
            16,
            44,
            "the edge lies in a vertical plane parallel to the window "
            "wall; p cancels out of every formula",
            "muted",
        )
    )

    style = """
.hplane{fill:#818b98;fill-opacity:.10;stroke:#818b98;stroke-width:1}
.vplane{fill:#c4704b;fill-opacity:.12;stroke:#c4704b;stroke-width:1;stroke-opacity:.6}
.frame{fill:#ddf4ff;stroke:#0969da;stroke-width:2}
.edge{stroke:#a8552f;stroke-width:4;stroke-linecap:round}
.edget{fill:#a8552f;font-weight:600}
.base{stroke:#424a53;stroke-width:1.5}
.aux{stroke:#818b98;stroke-width:1.2;stroke-dasharray:4 4}
.height{stroke:#424a53;stroke-width:1.5}
.hgamma{stroke:#a8552f;stroke-width:2}
.sight{stroke:#0969da;stroke-width:1.5}
.sight2{stroke:#8250df;stroke-width:1.5;stroke-dasharray:6 3}
.dot{fill:#1f2328}
.arc{fill:none;stroke-width:2}
.a-alpha{stroke:#1a7f37;fill:#1a7f37}.a-gamma{stroke:#a8552f;fill:#a8552f}
.a-eps0{stroke:#0969da;fill:#0969da}.a-eps{stroke:#0550ae;fill:#0550ae}
.a-epsp{stroke:#8250df;fill:#8250df}
.arc.a-alpha,.arc.a-gamma,.arc.a-eps0,.arc.a-eps,.arc.a-epsp{fill:none}
.angle{stroke:none;font-weight:700;font-size:15px}
.len{fill:#1f2328;font-style:italic;font-size:14px}
.sub{font-size:10px}
.dim{stroke:#59636e;stroke-width:1}
.pt{fill:#0969da;font-weight:600}
.planet{fill:#59636e;font-size:12px;font-style:italic}
@media (prefers-color-scheme: dark){
  .hplane{fill:#9198a1;fill-opacity:.10;stroke:#656c76}
  .vplane{fill:#e0895f;fill-opacity:.12;stroke:#e0895f}
  .frame{fill:#0c2d6b;stroke:#4493f8}
  .edge{stroke:#e0895f}.edget{fill:#e0895f}
  .base,.height{stroke:#d1d9e0}.aux{stroke:#656c76}
  .hgamma{stroke:#e0895f}
  .sight{stroke:#4493f8}.sight2{stroke:#a371f7}
  .dot{fill:#e6edf3}
  .a-alpha{stroke:#3fb950;fill:#3fb950}.a-gamma{stroke:#e0895f;fill:#e0895f}
  .a-eps0{stroke:#4493f8;fill:#4493f8}.a-eps{stroke:#79c0ff;fill:#79c0ff}
  .a-epsp{stroke:#a371f7;fill:#a371f7}
  .arc.a-alpha,.arc.a-gamma,.arc.a-eps0,.arc.a-eps,.arc.a-epsp{fill:none}
  .len{fill:#e6edf3}.dim{stroke:#9198a1}
  .pt{fill:#4493f8}.planet{fill:#9198a1}
}
"""
    return svg(
        width, height, "The math: an inclined edge seen from the window", style, parts
    )


# --------------------------------------------------------------------------
# Azimuth and elevation: a house, the sun and the angles at the window


def azimuth_elevation_figure() -> str:
    """3D sketch of azimuth and elevation, seen from a window."""
    width, height = 760, 540
    k = 46.0
    origin = (420.0, 330.0)  # the window
    # 3D axes: x east, y north, z up; seen from the south-east, from above
    ax_x, ax_y, ax_z = (0.90 * k, 0.36 * k), (0.62 * k, -0.40 * k), (0.0, -k)
    sun_az, sun_el, sun_dist = 225.0, 38.0, 6.4

    type P3 = tuple[float, float, float]

    def pr(q: P3) -> tuple[float, float]:
        x, y, z = q
        return (
            origin[0] + x * ax_x[0] + y * ax_y[0] + z * ax_z[0],
            origin[1] + x * ax_x[1] + y * ax_y[1] + z * ax_z[1],
        )

    def poly(points: list[P3], cls: str) -> str:
        return f'<polygon class="{cls}" points="{pts(pr(q) for q in points)}"/>'

    def line(points: list[P3], cls: str) -> str:
        return f'<polyline class="{cls}" points="{pts(pr(q) for q in points)}"/>'

    def at(
        q: P3,
        s_: str,
        cls: str,
        dx: float = 0,
        dy: float = 0,
        anchor: str = "middle",
        **attrs: str,
    ) -> str:
        x, y = pr(q)
        return text(x + dx, y + dy, s_, cls, text_anchor=anchor, **attrs)

    def horizontal(az: float, r: float) -> P3:
        a = math.radians(az)
        return (r * math.sin(a), r * math.cos(a), 0.0)

    ground, eave, ridge = -2.6, 1.5, 3.3
    parts: list[str] = []
    # Ground
    parts.append(
        poly(
            [(-7, -5, ground), (5, -5, ground), (5, 6, ground), (-7, 6, ground)],
            "ground",
        )
    )
    # House with a gable roof, the window in the south wall (y = 0)
    hw, depth = 2.6, 4.0
    parts.append(
        poly(
            [
                (hw, 0, ground),
                (hw, depth, ground),
                (hw, depth, eave),
                (hw, depth / 2, ridge),
                (hw, 0, eave),
            ],
            "side",
        )
    )
    parts.append(
        poly(
            [(-hw, 0, ground), (hw, 0, ground), (hw, 0, eave), (-hw, 0, eave)], "front"
        )
    )
    parts.append(
        poly(
            [
                (-hw - 0.3, -0.4, eave - 0.27),
                (hw + 0.3, -0.4, eave - 0.27),
                (hw + 0.3, depth / 2, ridge),
                (-hw - 0.3, depth / 2, ridge),
            ],
            "roof",
        )
    )
    parts.append(
        poly(
            [(-0.6, 0, -0.75), (0.6, 0, -0.75), (0.6, 0, 0.75), (-0.6, 0, 0.75)],
            "glass",
        )
    )
    parts.append(
        poly(
            [(1.3, 0, ground), (2.0, 0, ground), (2.0, 0, -0.9), (1.3, 0, -0.9)], "door"
        )
    )

    # Compass at window height
    r_c = 3.4
    circle = [horizontal(a, r_c) for a in frange(0, 360, 4)]
    parts.append(line(circle, "compass"))
    for az, name, dx, dy in (
        (0, "N 0°", 16, 10),
        (90, "E 90°", 22, 4),
        (180, "S 180°", 0, 18),
        (270, "W 270°", -24, 2),
    ):
        parts.append(
            line([horizontal(az, r_c - 0.2), horizontal(az, r_c + 0.2)], "tick")
        )
        parts.append(at(horizontal(az, r_c + 0.45), name, "dir", dx=dx, dy=dy))
    parts.append(line([(0, 0, 0), horizontal(0, r_c)], "north"))

    # The sun, its ray, and its direction on the horizontal plane
    a, e = math.radians(sun_az), math.radians(sun_el)
    sun: P3 = (
        sun_dist * math.cos(e) * math.sin(a),
        sun_dist * math.cos(e) * math.cos(a),
        sun_dist * math.sin(e),
    )
    foot: P3 = (sun[0], sun[1], 0.0)
    parts.append(
        line([(0, 0, 0), horizontal(sun_az, sun_dist * math.cos(e) + 0.6)], "azline")
    )
    parts.append(line([sun, foot], "drop"))

    # Azimuth arc: from north, clockwise
    r_a = 1.9
    parts.append(line([horizontal(t, r_a) for t in frange(0, sun_az, 3)], "arc-az"))
    (tx, ty), (bx, by) = pr(horizontal(sun_az, r_a)), pr(horizontal(sun_az - 6, r_a))
    d = math.hypot(tx - bx, ty - by)
    vx, vy = (tx - bx) / d, (ty - by) / d
    parts.append(
        f'<path class="head-az" d="M{tx + vx * 4:.1f} {ty + vy * 4:.1f} '
        f"L{tx - vx * 10 - vy * 6:.1f} {ty - vy * 10 + vx * 6:.1f} "
        f'L{tx - vx * 10 + vy * 6:.1f} {ty - vy * 10 - vx * 6:.1f} Z"/>'
    )
    parts.append(at(horizontal(150, r_a + 0.5), "azimuth", "lab-az", dy=8))
    parts.append(at(horizontal(150, r_a + 0.5), f"{sun_az:.0f}°", "lab-az", dy=24))

    # Elevation arc: from the horizontal up to the sun
    r_e = 2.4
    h = (math.sin(a), math.cos(a), 0.0)
    arc_e = [
        (
            r_e * math.cos(math.radians(t)) * h[0],
            r_e * math.cos(math.radians(t)) * h[1],
            r_e * math.sin(math.radians(t)),
        )
        for t in frange(0, sun_el, 2)
    ]
    parts.append(line(arc_e, "arc-el"))
    mid = math.radians(sun_el / 2)
    lab: P3 = (
        (r_e + 0.5) * math.cos(mid) * h[0],
        (r_e + 0.5) * math.cos(mid) * h[1],
        (r_e + 0.5) * math.sin(mid),
    )
    parts.append(at(lab, "elevation", "lab-el", anchor="end", dx=-8, dy=0))
    parts.append(at(lab, f"{sun_el:.0f}°", "lab-el", anchor="end", dx=-8, dy=16))

    # Sunray, drawn from the sun to the window
    sx, sy = pr(sun)
    wx, wy = pr((0, 0, 0))
    length = math.hypot(sx - wx, sy - wy)
    ux, uy = (wx - sx) / length, (wy - sy) / length
    parts.append(
        f'<line class="ray" x1="{sx + ux * 26:.1f}" y1="{sy + uy * 26:.1f}" '
        f'x2="{wx - ux * 6:.1f}" y2="{wy - uy * 6:.1f}"/>'
    )
    hx, hy = wx - ux * 6, wy - uy * 6
    parts.append(
        f'<path class="rayhead" d="M{hx:.1f} {hy:.1f} '
        f"L{hx - ux * 14 - uy * 6:.1f} {hy - uy * 14 + ux * 6:.1f} "
        f'L{hx - ux * 14 + uy * 6:.1f} {hy - uy * 14 - ux * 6:.1f} Z"/>'
    )
    for i in range(12):
        t = math.radians(i * 30)
        parts.append(
            f'<line class="sunray" x1="{sx + 23 * math.cos(t):.1f}" '
            f'y1="{sy + 23 * math.sin(t):.1f}" x2="{sx + 31 * math.cos(t):.1f}" '
            f'y2="{sy + 31 * math.sin(t):.1f}"/>'
        )
    parts.append(f'<circle class="sun" cx="{sx:.1f}" cy="{sy:.1f}" r="18"/>')
    parts.append(
        text(sx, sy - 40, "sun", "lab-sun", font_weight="600", text_anchor="middle")
    )
    rx, ry = sx + 0.38 * (wx - sx), sy + 0.38 * (wy - sy)
    parts.append(text(rx - 6, ry + 24, "sunray", "lab-sun", text_anchor="middle"))

    parts.append(f'<circle class="win" cx="{wx:.1f}" cy="{wy:.1f}" r="4"/>')
    parts.append(at((0.6, 0, -0.75), "window", "lab-win", anchor="start", dx=6, dy=16))

    parts.append(
        text(
            16,
            24,
            "Azimuth and elevation, seen from the window",
            "fg",
            font_weight="600",
            font_size="15",
        )
    )
    parts.append(
        text(
            16,
            44,
            "azimuth: compass direction of the sun, clockwise from "
            "north · elevation: height above the horizon",
            "muted",
        )
    )

    style = """
.ground{fill:#4c8a46;fill-opacity:.12;stroke:none}
.front{fill:#eff2f5;stroke:#818b98;stroke-width:1.5}
.side{fill:#d8dee4;stroke:#818b98;stroke-width:1.5}
.roof{fill:#c4704b;stroke:#8e4b2e;stroke-width:1.5}
.glass{fill:#ddf4ff;stroke:#0969da;stroke-width:2}
.door{fill:#afb8c1;stroke:#818b98;stroke-width:1}
.compass{fill:none;stroke:#59636e;stroke-width:1.2;stroke-dasharray:5 4}
.tick{fill:none;stroke:#59636e;stroke-width:2}
.north{fill:none;stroke:#59636e;stroke-width:1.5}
.dir{fill:#424a53;font-weight:600;font-size:12px}
.azline{fill:none;stroke:#1a7f37;stroke-width:1.5;stroke-dasharray:6 4}
.drop{fill:none;stroke:#818b98;stroke-width:1.2;stroke-dasharray:3 4}
.arc-az{fill:none;stroke:#1a7f37;stroke-width:2.5}
.head-az{fill:#1a7f37}
.dir,.lab-az,.lab-el,.lab-sun,.lab-win{paint-order:stroke;stroke:#ffffff;stroke-width:4px;stroke-linejoin:round}
.lab-az{fill:#1a7f37;font-weight:700}
.arc-el{fill:none;stroke:#8250df;stroke-width:2.5}
.lab-el{fill:#8250df;font-weight:700}
.ray{stroke:#e8590c;stroke-width:3}
.rayhead{fill:#e8590c}
.sun{fill:#f2b600;stroke:#e8590c;stroke-width:1.5}
.sunray{stroke:#e8590c;stroke-width:2;stroke-linecap:round}
.lab-sun{fill:#c4470a}
.win{fill:#0969da}
.lab-win{fill:#0969da;font-weight:600}
@media (prefers-color-scheme: dark){
  .ground{fill:#4c8a46;fill-opacity:.15}
  .front{fill:#262c36;stroke:#9198a1}
  .side{fill:#1c2128;stroke:#9198a1}
  .roof{fill:#8e4b2e;stroke:#c4704b}
  .glass{fill:#0c2d6b;stroke:#4493f8}
  .door{fill:#3d444d;stroke:#656c76}
  .compass,.tick,.north{stroke:#9198a1}
  .dir{fill:#d1d9e0}
  .azline,.arc-az{stroke:#3fb950}.lab-az{fill:#3fb950}.head-az{fill:#3fb950}
  .dir,.lab-az,.lab-el,.lab-sun,.lab-win{stroke:#0d1117}
  .arc-el{stroke:#a371f7}.lab-el{fill:#a371f7}
  .drop{stroke:#656c76}
  .ray,.sunray{stroke:#ff8c42}.rayhead{fill:#ff8c42}
  .sun{fill:#f2cc60;stroke:#ff8c42}.lab-sun{fill:#ff9d5c}
  .win{fill:#4493f8}.lab-win{fill:#4493f8}
}
"""
    return svg(
        width, height, "Azimuth and elevation, seen from the window", style, parts
    )


# --------------------------------------------------------------------------
# Great circle: the plane through the window and an edge, and its normal


def profile_angle_figure(alpha: float = 45.0, elevation: float = 30.0) -> str:
    """3D sketch of the profile angle, seen from outside: the sun's ray, its
    foot on the horizontal and its projection onto the vertical plane straight
    out of the window span a box with right angles at its corners."""
    width, height = 680, 510
    k = 135.0
    origin = (345.0, 312.0)  # the window: the middle of the sill
    # Window coordinates: x along the wall, y straight out (towards the
    # viewer), z up; the viewer stands outside, turned by phi, looking down
    phi, tilt = math.radians(-25.0), 0.38
    ax_x = (math.cos(phi) * k, tilt * math.sin(phi) * k)
    ax_y = (-math.sin(phi) * k, tilt * math.cos(phi) * k)
    ax_z = (0.0, -k)
    a, e = math.radians(alpha), math.radians(elevation)
    pa = math.atan(math.tan(e) / math.cos(a))
    profile = math.degrees(pa)

    type P3 = tuple[float, float, float]

    def pr(q: P3) -> tuple[float, float]:
        x, y, z = q
        return (
            origin[0] + x * ax_x[0] + y * ax_y[0] + z * ax_z[0],
            origin[1] + x * ax_x[1] + y * ax_y[1] + z * ax_z[1],
        )

    def add(p: P3, q: P3, f: float = 1.0) -> P3:
        return (p[0] + f * q[0], p[1] + f * q[1], p[2] + f * q[2])

    def line3(p: P3, q: P3, cls: str) -> str:
        (x1, y1), (x2, y2) = pr(p), pr(q)
        return seg(cls, x1, y1, x2, y2)

    def poly(points: list[P3], cls: str) -> str:
        return f'<polygon class="{cls}" points="{pts(pr(q) for q in points)}"/>'

    def wedge(u: P3, v: P3, angle: float, radius: float, cls: str) -> list[str]:
        """Filled sector at the window from unit u towards unit v (v ⟂ u)."""
        rim = []
        for t in frange(0, angle, 1):
            c, s_ = math.cos(math.radians(t)), math.sin(math.radians(t))
            rim.append(
                (
                    radius * (c * u[0] + s_ * v[0]),
                    radius * (c * u[1] + s_ * v[1]),
                    radius * (c * u[2] + s_ * v[2]),
                )
            )
        return [
            poly([(0.0, 0.0, 0.0), *rim], f"{cls}-f"),
            f'<polyline class="{cls}" points="{pts(pr(q) for q in rim)}"/>',
        ]

    def corner(p: P3, u: P3, v: P3, size: float = 0.2) -> str:
        """Right-angle mark at p between the unit directions u and v."""
        q = [add(p, u, size), add(add(p, u, size), v, size), add(p, v, size)]
        return f'<polyline class="right" points="{pts(pr(c) for c in q)}"/>'

    def label(q: P3, s_: str, cls: str, dx: float = 0, dy: float = 0, anchor="middle"):
        x, y = pr(q)
        return text(x + dx, y + dy, s_, cls, text_anchor=anchor)

    r = 3.0  # distance to the sun, drawn; the sun is to the left (x < 0)
    sx_, sy_, sz_ = -math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)
    sun: P3 = (sx_ * r, sy_ * r, sz_ * r)
    foot: P3 = (sun[0], sun[1], 0.0)  # straight below the sun
    side: P3 = (0.0, sun[1], sun[2])  # the sun projected onto the side plane
    base: P3 = (0.0, sun[1], 0.0)  # straight out, below that
    win: P3 = (0.0, 0.0, 0.0)
    out = sun[1] + 0.6
    top = side[2] + 0.4
    left, right = sun[0] - 0.35, 0.5
    uy, uz = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    mx, my, mz = (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0)
    hor = (-math.sin(a), math.cos(a), 0.0)  # towards the foot
    hor_m = (math.sin(a), -math.cos(a), 0.0)

    parts = [
        # the wall (plane y = 0) and the glass, behind everything
        poly([(left, 0, 0), (right, 0, 0), (right, 0, 1.0), (left, 0, 1.0)], "wall"),
        poly([(-0.3, 0, 0), (0.3, 0, 0), (0.3, 0, 0.8), (-0.3, 0, 0.8)], "glass"),
        # the horizontal through the sill, in front of the window
        poly([(left, 0, 0), (right, 0, 0), (right, out, 0), (left, out, 0)], "hplane"),
        # the vertical plane straight out of the window: the side view
        poly([win, (0, out, 0), (0, out, top), (0, 0, top)], "splane"),
        # the box: foot and projection
        line3(win, (0, out, 0), "axis"),
        line3(win, foot, "aux"),
        line3(base, foot, "aux"),
        line3(foot, sun, "aux"),
        line3(base, side, "aux"),
        line3(sun, side, "proj"),
        # the angles, each in its own plane
        *wedge(uy, mx, alpha, 0.9, "ang-a"),
        *wedge(hor, uz, elevation, 1.5, "ang-e"),
        *wedge(uy, uz, profile, 1.15, "ang-p"),
        # right angles
        corner(base, my, mx),  # on the horizontal: straight out ⟂ along the wall
        corner(foot, hor_m, uz),  # the sun stands straight above its foot
        corner(base, my, uz),  # the projection stands straight above the base
        corner(side, mx, mz),  # projected straight across onto the side plane
        # the rays
        line3(win, side, "pray"),
        line3(win, sun, "ray"),
    ]
    x, y = pr(sun)
    parts.append(f'<circle class="sun" cx="{x:.1f}" cy="{y:.1f}" r="14"/>')
    x, y = pr(win)
    parts.append(f'<circle class="win" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
    x, y = pr(side)
    parts.append(f'<circle class="ppt" cx="{x:.1f}" cy="{y:.1f}" r="3.5"/>')

    def on(u: P3, v: P3, angle: float, radius: float) -> P3:
        c, s_ = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return tuple(radius * (c * u[i] + s_ * v[i]) for i in range(3))  # type: ignore[return-value]

    parts += [
        label(on(uy, mx, alpha / 2, 0.9), f"α {alpha:g}°", "lab-a", dy=20),
        label(
            on(hor, uz, elevation / 2, 1.5),
            f"ε {elevation:g}°",
            "lab-e",
            dx=-8,
            anchor="end",
        ),
        label(
            on(uy, uz, profile / 2, 1.15),
            f"ε′ {profile:.1f}°",
            "lab-p",
            dx=16,
            anchor="start",
        ),
        label(sun, "sun", "fg", dx=20, dy=5, anchor="start"),
        label((-0.3, 0, 0.8), "window", "lab-win", dx=-6, dy=-4, anchor="end"),
        label((0, out, 0), "straight out", "muted", dx=8, dy=14, anchor="start"),
        label((left, out, 0), "horizontal", "lab-hor", dx=10, dy=-8, anchor="start"),
        label(
            (0, out, top),
            "side view: the vertical",
            "lab-plane",
            dx=10,
            dy=4,
            anchor="start",
        ),
        label(
            (0, out, top),
            "plane straight out",
            "lab-plane",
            dx=10,
            dy=19,
            anchor="start",
        ),
        label(
            (0, out, top), "of the window", "lab-plane", dx=10, dy=34, anchor="start"
        ),
        text(
            16,
            24,
            "Profile angle: the sun seen from the side",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            44,
            "the sun's elevation as it appears in a side view of the window",
            "muted",
        ),
    ]
    style = """
.wall{fill:#eff2f5;stroke:#818b98;stroke-width:1}
.glass{fill:#ddf4ff;stroke:#0969da;stroke-width:2}
.hplane{fill:#1a7f37;fill-opacity:.05;stroke:#1a7f37;stroke-width:1;stroke-opacity:.4}
.splane{fill:#8250df;fill-opacity:.08;stroke:#8250df;stroke-width:1;stroke-opacity:.5}
.axis{stroke:#57606a;stroke-width:1.2}
.aux{stroke:#818b98;stroke-width:1.2;stroke-dasharray:4 4}
.proj{stroke:#8250df;stroke-width:1.4;stroke-dasharray:2 3}
.right{fill:none;stroke:#57606a;stroke-width:1.2}
.ray{stroke:#e8590c;stroke-width:2.5}
.pray{stroke:#8250df;stroke-width:2.5}
.sun{fill:#f2b600;stroke:#e8590c;stroke-width:1.5}
.ang-a{fill:none;stroke:#1a7f37;stroke-width:2}.ang-a-f{fill:#1a7f37;fill-opacity:.22}
.ang-e{fill:none;stroke:#e8590c;stroke-width:2}.ang-e-f{fill:#e8590c;fill-opacity:.22}
.ang-p{fill:none;stroke:#8250df;stroke-width:2}.ang-p-f{fill:#8250df;fill-opacity:.22}
.lab-a{fill:#1a7f37;font-weight:700}.lab-e{fill:#e8590c;font-weight:700}
.lab-p{fill:#8250df;font-weight:700}
.win{fill:#0969da}.lab-win{fill:#0969da;font-weight:600}
.lab-plane{fill:#8250df;font-size:12px;font-style:italic}
.lab-hor{fill:#1a7f37;font-size:12px;font-style:italic}
.ppt{fill:#8250df}
.lab-a,.lab-e,.lab-p,.lab-plane{paint-order:stroke;stroke:#ffffff;stroke-width:4px;stroke-linejoin:round}
@media (prefers-color-scheme: dark){
  .wall{fill:#1c2128;stroke:#656c76}
  .glass{fill:#0c2d6b;stroke:#4493f8}
  .hplane{fill:#3fb950;stroke:#3fb950}.lab-hor{fill:#3fb950}
  .splane{fill:#a371f7;stroke:#a371f7}
  .axis,.right{stroke:#9198a1}
  .aux{stroke:#656c76}
  .proj,.pray{stroke:#a371f7}
  .ray{stroke:#ff8c42}.sun{fill:#f2cc60;stroke:#ff8c42}
  .ang-a{stroke:#3fb950}.ang-a-f{fill:#3fb950}.lab-a{fill:#3fb950}
  .ang-e{stroke:#ff8c42}.ang-e-f{fill:#ff8c42}.lab-e{fill:#ff8c42}
  .ang-p{stroke:#a371f7}.ang-p-f{fill:#a371f7}.lab-p,.lab-plane,.ppt{fill:#a371f7}
  .win{fill:#4493f8}.lab-win{fill:#4493f8}
  .lab-a,.lab-e,.lab-p,.lab-plane{stroke:#0d1117}
}
"""
    return svg(width, height, "Profile angle: the sun seen from the side", style, parts)


def great_circle_figure() -> str:
    """3D sketch of d1, d2, the edge plane, its normal n and the slope gamma."""
    width, height = 860, 560
    k = 54.0
    origin = (190.0, 420.0)  # the window
    # Window coordinates: x along the wall, y straight out, z up
    ax_x, ax_y, ax_z = (0.80 * k, 0.34 * k), (0.78 * k, -0.30 * k), (0.0, -k)
    p, h0, gamma = 4.0, 2.4, 20.0
    tg = math.tan(math.radians(gamma))

    type P3 = tuple[float, float, float]

    def pr(q: P3) -> tuple[float, float]:
        x, y, z = q
        return (
            origin[0] + x * ax_x[0] + y * ax_y[0] + z * ax_z[0],
            origin[1] + x * ax_x[1] + y * ax_y[1] + z * ax_z[1],
        )

    def add(a: P3, b: P3, f: float = 1.0) -> P3:
        return (a[0] + f * b[0], a[1] + f * b[1], a[2] + f * b[2])

    def unit(a: P3) -> P3:
        m = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
        return (a[0] / m, a[1] / m, a[2] / m)

    def cross3(a: P3, b: P3) -> P3:
        return (
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        )

    def edge(t: float) -> P3:
        return (t, p, h0 - t * tg)

    def seg(a: P3, b: P3, cls: str) -> str:
        (x1, y1), (x2, y2) = pr(a), pr(b)
        xy = f'x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"'
        return f'<line class="{cls}" {xy}/>'

    def arrow(a: P3, b: P3, cls: str) -> list[str]:
        (x1, y1), (x2, y2) = pr(a), pr(b)
        d = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        bx, by = x2 - ux * 12, y2 - uy * 12
        return [
            f'<line class="{cls}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" '
            f'y2="{by:.1f}"/>',
            f'<path class="{cls}-head" d="M{x2:.1f} {y2:.1f} L{bx - uy * 6:.1f} '
            f'{by + ux * 6:.1f} L{bx + uy * 6:.1f} {by - ux * 6:.1f} Z"/>',
        ]

    def at(
        q: P3, s_: str, cls: str, dx: float = 0, dy: float = 0, anchor: str = "middle"
    ) -> str:
        x, y = pr(q)
        return text(x + dx, y + dy, s_, cls, text_anchor=anchor)

    win: P3 = (0.0, 0.0, 0.0)
    P1, P2 = edge(3.4), edge(-1.4)  # noqa: N806
    d1, d2 = unit(P1), unit(P2)
    n = unit(cross3(d1, d2))

    parts: list[str] = []
    # Wall with the window (plane y = 0)
    wall = [(-2.2, 0, -1.4), (4.0, 0, -1.4), (4.0, 0, 0.9), (-2.2, 0, 0.9)]
    parts.append(f'<polygon class="wall" points="{pts(pr(q) for q in wall)}"/>')
    glass = [(-0.5, 0, -0.6), (0.5, 0, -0.6), (0.5, 0, 0.6), (-0.5, 0, 0.6)]
    parts.append(f'<polygon class="glass" points="{pts(pr(q) for q in glass)}"/>')
    # The plane through the window and the edge
    a_, b_ = edge(-2.2), edge(4.3)
    parts.append(
        f'<polygon class="eplane" points="{pts(pr(q) for q in [win, a_, b_])}"/>'
    )
    # The edge, and the slope gamma against a horizontal line along the wall
    parts.append(seg(a_, b_, "edge"))
    s0 = edge(0.0)
    parts.append(seg(s0, (2.4, p, h0), "aux"))
    arc = [
        add(s0, unit((1.0, 0.0, -math.tan(math.radians(t)))), 1.6)
        for t in frange(0, gamma, 1)
    ]
    parts.append(f'<polyline class="arc-g" points="{pts(pr(q) for q in arc)}"/>')
    parts.append(
        at(
            add(s0, unit((1.0, 0.0, -math.tan(math.radians(gamma / 2)))), 2.05),
            "γ",
            "lab-g",
            dy=5,
        )
    )
    # Points on the edge, the directions to them
    parts.append(seg(win, P1, "sight"))
    parts.append(seg(win, P2, "sight"))
    parts += arrow(win, add(win, d1, 2.4), "vec-d")
    parts += arrow(win, add(win, d2, 2.4), "vec-d")
    for q in (P1, P2):
        x, y = pr(q)
        parts.append(f'<circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
    parts.append(at(add(win, d1, 2.4), "d₁", "lab-d", dx=6, dy=22))
    parts.append(at(add(win, d2, 2.4), "d₂", "lab-d", dx=-14, dy=-2))
    parts.append(at(P1, "point 1", "lab-pt", dx=10, dy=16, anchor="start"))
    parts.append(at(P2, "point 2", "lab-pt", dx=-10, dy=-8, anchor="end"))
    # Normal, drawn from a point on the plane, at right angles to two lines in it
    foot = add(win, edge(0.6), 0.62)
    in_plane = (unit(edge(0.6)), unit((1.0, 0.0, -tg)))
    for d_ in in_plane:
        sq = [add(foot, d_, 0.3), add(add(foot, d_, 0.3), n, 0.3), add(foot, n, 0.3)]
        parts.append(f'<polyline class="right" points="{pts(pr(q) for q in sq)}"/>')
    parts.append(seg(add(foot, in_plane[1], -0.7), add(foot, in_plane[1], 0.7), "inpl"))
    parts += arrow(foot, add(foot, n, 3.2), "vec-n")
    parts.append(
        at(add(foot, n, 3.2), "n = d₁ × d₂", "lab-n", dx=10, dy=-4, anchor="start")
    )
    # Axes
    for vec, name, dx, dy in (
        ((2.0, 0, 0), "x  along the wall", 6, 18),
        ((0, 1.8, 0), "y  straight out", -40, -12),
        ((0, 0, 1.6), "z  up", 8, -2),
    ):
        parts += arrow(win, vec, "axis")
        parts.append(at(vec, name, "lab-axis", dx=dx, dy=dy, anchor="start"))
    x, y = pr(win)
    parts.append(f'<circle class="win" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
    parts.append(at((-0.5, 0, -0.6), "window", "lab-win", dx=-6, dy=16, anchor="end"))
    parts.append(at(b_, "the edge", "lab-edge", dx=10, dy=6, anchor="start"))
    pc = add(add(win, P1, 0.58), P2, 0.20)
    parts.append(at(pc, "plane through", "lab-plane"))
    parts.append(at(pc, "window and edge", "lab-plane", dy=15))

    # Legend
    lx, ly = 620, 420
    parts.append(text(lx, ly, "d₁, d₂", "lab-d"))
    parts.append(
        text(lx + 52, ly, "directions from the window", "muted", font_size="12")
    )
    parts.append(
        text(lx + 52, ly + 15, "to two points on the edge", "muted", font_size="12")
    )
    parts.append(text(lx, ly + 44, "n", "lab-n"))
    parts.append(
        text(lx + 52, ly + 44, "normal of the plane,", "muted", font_size="12")
    )
    parts.append(
        text(lx + 52, ly + 59, "at right angles to both", "muted", font_size="12")
    )
    parts.append(text(lx, ly + 88, "γ", "lab-g"))
    parts.append(
        text(lx + 52, ly + 88, "slope of the edge along", "muted", font_size="12")
    )
    parts.append(
        text(lx + 52, ly + 103, "the wall (for angle)", "muted", font_size="12")
    )

    parts.append(
        text(
            16,
            24,
            "The plane through the window and an edge",
            "fg",
            font_weight="600",
            font_size="15",
        )
    )
    parts.append(
        text(
            16,
            44,
            "every direction d in the plane has d · n = 0; that "
            "gives the edge's elevation at any azimuth",
            "muted",
        )
    )

    style = """
.wall{fill:#eff2f5;stroke:#818b98;stroke-width:1}
.glass{fill:#ddf4ff;stroke:#0969da;stroke-width:2}
.eplane{fill:#8250df;fill-opacity:.10;stroke:#8250df;stroke-width:1;stroke-opacity:.5}
.edge{stroke:#a8552f;stroke-width:4;stroke-linecap:round}
.lab-edge{fill:#a8552f;font-weight:600}
.aux{stroke:#818b98;stroke-width:1.2;stroke-dasharray:4 4}
.arc-g{fill:none;stroke:#a8552f;stroke-width:2}
.lab-g{fill:#a8552f;font-weight:700;font-size:16px}
.sight{stroke:#0969da;stroke-width:1.2;stroke-dasharray:5 4}
.vec-d{stroke:#0969da;stroke-width:2.5}.vec-d-head{fill:#0969da}
.lab-d{fill:#0969da;font-weight:700;font-size:15px}
.vec-n{stroke:#8250df;stroke-width:2.5}.vec-n-head{fill:#8250df}
.lab-n{fill:#8250df;font-weight:700;font-size:15px}
.right{fill:none;stroke:#8250df;stroke-width:1.2}
.inpl{stroke:#8250df;stroke-width:1;stroke-dasharray:2 3}
.axis{stroke:#424a53;stroke-width:1.8}.axis-head{fill:#424a53}
.lab-axis{fill:#424a53;font-weight:600;font-size:12px}
.pt{fill:#a8552f}.lab-pt{fill:#59636e;font-size:12px}
.win{fill:#0969da}.lab-win{fill:#0969da;font-weight:600}
.lab-plane{fill:#8250df;font-size:12px;font-style:italic}
.lab-axis,.lab-d,.lab-n,.lab-g,.lab-plane,.lab-pt{paint-order:stroke;stroke:#ffffff;stroke-width:4px;stroke-linejoin:round}
@media (prefers-color-scheme: dark){
  .wall{fill:#1c2128;stroke:#656c76}
  .glass{fill:#0c2d6b;stroke:#4493f8}
  .eplane{fill:#a371f7;stroke:#a371f7}
  .edge{stroke:#e0895f}.lab-edge,.lab-g{fill:#e0895f}.arc-g{stroke:#e0895f}
  .aux{stroke:#656c76}
  .sight,.vec-d{stroke:#4493f8}.vec-d-head{fill:#4493f8}.lab-d{fill:#4493f8}
  .vec-n,.right,.inpl{stroke:#a371f7}.vec-n-head{fill:#a371f7}.lab-n,.lab-plane{fill:#a371f7}
  .axis{stroke:#d1d9e0}.axis-head{fill:#d1d9e0}.lab-axis{fill:#d1d9e0}
  .pt{fill:#e0895f}.lab-pt{fill:#9198a1}
  .win{fill:#4493f8}.lab-win{fill:#4493f8}
  .lab-axis,.lab-d,.lab-n,.lab-g,.lab-plane,.lab-pt{stroke:#0d1117}
}
"""
    return svg(width, height, "The plane through the window and an edge", style, parts)


# --------------------------------------------------------------------------
# The preview image, as Home Assistant shows it


def sun_position(when: datetime) -> tuple[float, float]:
    """(azimuth, elevation) of the sun at LATITUDE, longitude 0."""
    observer = astral.Observer(latitude=LATITUDE, longitude=0.0)
    return astral.sun.azimuth(observer, when), astral.sun.elevation(observer, when)


def year_paths(year: int) -> list[tuple[str, list[tuple[float, float]]]]:
    """The sun's path on a day in each month, at 47° N, as the preview shows them."""
    return [
        (
            label,
            [
                p
                for p in (
                    sun_position(datetime(year, month, day, tzinfo=UTC) + i * step)
                    for i in range(24 * 12 + 1)
                )
                if p[1] > -1
            ],
        )
        for label, month, day in YEAR_DAYS
        for step in [timedelta(minutes=5)]
    ]


def preview_figure(
    exposure: SunExposure, day: datetime, hour: int, name: str = "Living Room"
) -> str:
    """image.<name>_view at a full hour of a day, at 47° N.

    The time is local solar time (longitude 0, UTC), so 12:00 is noon.
    """
    times = [day + timedelta(minutes=5 * i) for i in range(24 * 12 + 1)]
    path = [p for p in map(sun_position, times) if p[1] > 0]
    hours = [
        (f"{h:02d}:00", sun_position(day + timedelta(hours=h)))
        for h in range(24)
        if sun_position(day + timedelta(hours=h))[1] > 0
    ]
    sun = sun_position(day + timedelta(hours=hour))
    caption = (
        f"{day:%-d %B}, {hour:02d}:00,"
        f" sun at azimuth {sun[0]:.0f}°, elevation {sun[1]:.0f}°"
    )
    return render(
        exposure,
        name,
        path=path,
        hours=hours,
        sun=sun,
        caption=caption,
        year=year_paths(day.year),
    )


# The Living Room's heights in docs/describing-a-window.md, "Heights", with
# its balcony 1.4 m out (its edge 50° up from the bottom of the glass, so
# 2.57 m above the floor)
OPEN_LIMIT_HEIGHTS = {"glass_height": 1.4, "sill_height": 0.9}
BALCONY_DISTANCE = 1.4
DESK = (0.1, 1.4)  # from and to, metres from the glass


def open_limit_figure(
    elevation: float, depth: float, measuring: float = 0.0, title: str = ""
) -> str:
    """Side view of the clear-sky open limit, computed with open_limit().

    The example window with its heights, the sun straight out at
    `elevation`, and the device's settings `depth` and `measuring` (with a
    desk at that height, if it isn't 0): the blind comes down to the open
    limit, so that the sun reaches `depth` into the room and no further, or
    stays up where the balcony already shades enough.
    """
    window = {k: v for k, v in LIVING_ROOM.items() if k != "platform"}
    openings = [dict(o) for o in window["openings"]]
    openings[0]["below"] = [{**openings[0]["below"][0], "distance": BALCONY_DISTANCE}]
    exposure = SunExposure({**window, "openings": openings, **OPEN_LIMIT_HEIGHTS})
    exposure.set_room(depth, measuring)
    limit = exposure.open_limit(180, elevation)
    tan = math.tan(math.radians(elevation))
    glass, sill = OPEN_LIMIT_HEIGHTS["glass_height"], OPEN_LIMIT_HEIGHTS["sill_height"]
    edge = sill + BALCONY_DISTANCE * math.tan(math.radians(50))  # floor up
    lit = edge - BALCONY_DISTANCE * tan  # its shadow line on the glass, floor up
    opened = sill + glass * limit / 100  # bottom of the blind
    entering = min(opened, lit)  # the highest ray that gets in
    open_all = limit >= 100

    def reach(h: float) -> float:
        """How far a ray through the glass at h gets in, at the measuring
        height (on the floor below it, if it's lower)."""
        return (h - measuring) / tan if h >= measuring else h / tan

    width, height = 680, 410
    gx, floor, scale = 360.0, 340.0, 100.0  # the glass, the floor, px per metre

    def at(d: float, h: float) -> tuple[float, float]:
        """A point d metres from the glass (positive: into the room) and h
        metres above the floor."""
        return gx - d * scale, floor - h * scale

    def x(d: float) -> float:
        return at(d, 0)[0]

    def y(h: float) -> float:
        return at(0, h)[1]

    def line(cls: str, a: tuple[float, float], b: tuple[float, float]) -> str:
        return (
            f'<line class="{cls}" x1="{a[0]:.1f}" y1="{a[1]:.1f}"'
            f' x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>'
        )

    def along(start: tuple[float, float], label: str, cls: str) -> str:
        """A label running up along a ray, from `start`, just above it."""
        return (
            f'<text class="{cls}" font-size="12" transform="translate({start[0]:.1f}'
            f' {start[1] - 5:.1f}) rotate({-elevation})">{label}</text>'
        )

    def landing(h: float) -> tuple[float, float]:
        """Where the ray through the glass at h comes down."""
        return at(reach(h), measuring if h >= measuring else 0)

    style = """
.room{fill:#eff2f5}.wall{fill:#818b98}.ground{stroke:#818b98;stroke-width:2}
.glass{stroke:#0969da;stroke-width:4}.glasst{fill:#0969da}
.blind{fill:#59636e}.slat{stroke:#eff2f5;stroke-width:1}
.slab{fill:#8c6a4f}.obstt{fill:#7a5a40}
.desk{fill:#a4886d}
.lit{fill:#f2b600;fill-opacity:.3}
.sun{fill:#f2b600;stroke:#e8590c;stroke-width:1.5}
.sunray{stroke:#e8590c;stroke-width:2;fill:none}
.shadow{stroke:#7a5a40;stroke-width:1.5;stroke-dasharray:6 4;fill:none}
.would{stroke:#e8590c;stroke-width:1.5;stroke-dasharray:3 4;fill:none}
.dim{stroke:#1f2328;stroke-width:1.2;fill:none}
.dimt{fill:#1f2328;font-weight:600}
@media (prefers-color-scheme: dark){
  .room{fill:#151b23}.wall{fill:#656c76}.ground{stroke:#656c76}
  .glass{stroke:#4493f8}.glasst{fill:#4493f8}
  .blind{fill:#9198a1}.slat{stroke:#151b23}
  .slab{fill:#c69c72}.obstt{fill:#d8b48e}
  .desk{fill:#8a6f55}
  .lit{fill:#f2cc60;fill-opacity:.22}
  .sun{fill:#f2cc60;stroke:#ff8c42}
  .sunray,.would{stroke:#ff8c42}.shadow{stroke:#d8b48e}
  .dim{stroke:#e6edf3}.dimt{fill:#e6edf3}
}
"""
    top = 2.8  # the ceiling, metres above the floor
    parts = [
        f'<rect class="room" x="0" y="{y(top):.1f}" width="{gx - 6:.1f}"'
        f' height="{floor - y(top):.1f}"/>',
        # the wall above and below the glass
        f'<rect class="wall" x="{gx - 6:.1f}" y="{y(top):.1f}" width="12"'
        f' height="{y(sill + glass) - y(top):.1f}"/>',
        f'<rect class="wall" x="{gx - 6:.1f}" y="{y(sill):.1f}" width="12"'
        f' height="{floor - y(sill):.1f}"/>',
        # the balcony slab
        f'<rect class="slab" x="{gx + 6:.1f}" y="{y(edge) - 12:.1f}"'
        f' width="{x(-BALCONY_DISTANCE) - gx - 6:.1f}" height="12"/>',
        f'<line class="ground" x1="0" y1="{floor}" x2="{width}" y2="{floor}"/>',
    ]
    # sunlight in the room, between the rays through the sill and the
    # highest one that gets in: above the desk, and below it to the floor
    if measuring > 0 and entering > measuring:
        low = max(sill, measuring)
        sunlit = [[at(0, low), at(0, entering), landing(entering), landing(low)]]
        if sill < measuring:
            sunlit.append(
                [at(0, sill), at(0, measuring), at(measuring / tan, 0), landing(sill)]
            )
    else:
        sunlit = [[at(0, sill), at(0, entering), landing(entering), landing(sill)]]
    parts += [f'<polygon class="lit" points="{pts(p)}"/>' for p in sunlit]
    if measuring > 0:
        a, b = DESK
        parts += [
            f'<rect class="desk" x="{x(b):.1f}" y="{y(measuring):.1f}"'
            f' width="{x(a) - x(b):.1f}" height="6"/>',
            f'<rect class="desk" x="{x(b) + 4:.1f}" y="{y(measuring):.1f}"'
            f' width="5" height="{floor - y(measuring):.1f}"/>',
            f'<rect class="desk" x="{x(a) - 9:.1f}" y="{y(measuring):.1f}"'
            f' width="5" height="{floor - y(measuring):.1f}"/>',
        ]

    # the sun, on the highest ray that gets in
    # as far out as fits: at most 2.6 m, and below the top of the drawing
    out = min(2.6, ((floor - 32) / scale - entering) / tan)
    sun = at(-out, entering + out * tan)
    parts.append(f'<circle class="sun" cx="{sun[0]:.1f}" cy="{sun[1]:.1f}" r="14"/>')
    parts.append(line("sunray", (sun[0] - 16, sun[1] + 16 * tan), landing(entering)))
    parts.append(line("sunray", at(0, sill), landing(sill)))
    if not open_all:
        # the ray over the balcony edge: its shadow line on the glass
        parts.append(
            line("shadow", at(-(width - gx) / scale, lit + 3.2 * tan), at(0, lit))
        )
        parts.append(along(at(-0.3, lit + 0.3 * tan), "shadow line", "obstt"))
        # without the blind the sun would come in up to the shadow line
        parts.append(line("would", at(0.12, lit - 0.12 * tan), landing(lit)))
        if measuring > 0:
            parts.append(
                text(
                    x(reach(lit)) - 6,
                    y(measuring) - 8,
                    f"without the blind: {reach(lit):.1f} m",
                    "muted",
                    text_anchor="end",
                    font_size="12",
                )
            )
        else:
            parts.append(
                along(
                    at(reach(lit) - 0.15, 0.15 * tan),
                    f"without the blind, {reach(lit):.1f} m into the room",
                    "muted",
                )
            )
    else:
        parts.append(along(at(-0.3, lit + 0.3 * tan), "over the balcony", "obstt"))
    # the glass, and the blind on its inside
    parts.append(line("glass", at(0, sill), at(0, sill + glass)))
    bx = gx - 14
    if open_all:
        parts.append(
            f'<rect class="blind" x="{bx - 4:.1f}" y="{y(sill + glass) - 14:.1f}"'
            f' width="12" height="14" rx="2"/>'
        )
    else:
        parts.append(
            f'<rect class="blind" x="{bx:.1f}" y="{y(sill + glass):.1f}" width="6"'
            f' height="{y(opened) - y(sill + glass):.1f}"/>'
        )
        parts += [
            f'<line class="slat" x1="{bx:.1f}" y1="{yy:.1f}" x2="{bx + 6:.1f}"'
            f' y2="{yy:.1f}"/>'
            for yy in frange(y(sill + glass) + 6, y(opened) - 3, 6)
        ]

    # the open limit, on the outside of the glass
    dx = gx + 22
    if open_all:
        mid = y(0.45)
        parts += [
            text(dx + 8, mid - 2, "open limit 100 %", "dimt"),
            text(dx + 8, mid + 14, "the balcony shades enough:", "muted"),
            text(dx + 8, mid + 30, "the blind may stay up", "muted"),
        ]
    else:
        mid = y((sill + opened) / 2)
        parts += [
            f'<path class="dim" d="M{dx} {y(sill):.1f} V{y(opened):.1f}'
            f' M{dx - 4} {y(sill):.1f} h8 M{dx - 4} {y(opened):.1f} h8"/>',
            text(dx + 8, mid - 2, f"open limit {limit:.0f} %", "dimt"),
            text(dx + 8, mid + 14, "of the glass, from the bottom", "muted"),
        ]
    # the depth, at the measuring height (under the floor for 0)
    dy = floor + 22 if measuring == 0 else y(measuring) + 18
    end = x(depth)
    parts.append(
        f'<path class="dim" d="M{gx} {dy:.1f} H{end:.1f}'
        f' M{gx} {dy - 4:.1f} v8 M{end:.1f} {dy - 4:.1f} v8"/>'
    )
    where = (
        "measured on the floor (Measuring height 0)"
        if measuring == 0
        else f"measured on the desk (Measuring height {measuring:g} m)"
    )
    label_x = (gx + end) / 2 if measuring == 0 else x(sum(DESK) / 2)
    parts += [
        text(label_x, floor + 40, f"Depth {depth:g} m", "dimt", text_anchor="middle"),
        text(label_x, floor + 56, where, "muted", text_anchor="middle", font_size="12"),
    ]
    if open_all:
        parts.append(
            text(
                x(reach(entering)) - 6,
                floor - 8 if measuring == 0 else y(measuring) - 8,
                f"the sun gets {reach(entering):.2f} m in",
                "muted",
                text_anchor="end",
                font_size="12",
            )
        )

    # labels
    parts += [
        text(16, 26, title, font_weight="600", font_size="15"),
        text(
            16,
            46,
            f"the sun {elevation:g}° high; glass {glass:g} m, sill {sill:g} m,"
            f" balcony {BALCONY_DISTANCE:g} m out",
            "muted",
        ),
        text(gx + 14, y(edge) - 20, "balcony", "obstt", font_weight="600"),
        text(gx - 20, y(top) + 20, "room", "muted", text_anchor="end"),
        text(width - 16, floor - 10, "outside", "muted", text_anchor="end"),
    ]
    if not open_all:
        parts.append(
            text(
                gx - 20,
                y((opened + sill + glass) / 2),
                "blind",
                "fg",
                text_anchor="end",
                font_weight="600",
            )
        )
    else:
        parts.append(
            text(
                gx - 22,
                y(sill + glass) - 2,
                "blind, up",
                "fg",
                text_anchor="end",
                font_weight="600",
            )
        )
    if measuring > 0:
        parts.append(
            text(x(DESK[1]) - 6, y(measuring) + 22, "desk", "muted", text_anchor="end")
        )
    return svg(width, height, title, style, parts)


def heights_figure() -> str:
    """Side view of the heights in a window's description: glass_height,
    sill_height and an edge's distance, for the example window's balcony."""
    glass, sill = OPEN_LIMIT_HEIGHTS["glass_height"], OPEN_LIMIT_HEIGHTS["sill_height"]
    angle = 50.0  # the balcony edge's elevation (tests/const.py)
    edge = sill + BALCONY_DISTANCE * math.tan(math.radians(angle))  # floor up
    top = 2.8  # the ceiling
    width, height = 680, 410
    gx, floor, scale = 330.0, 395.0, 100.0

    def at(d: float, h: float) -> tuple[float, float]:
        """d metres from the glass (positive: into the room), h above the floor."""
        return gx - d * scale, floor - h * scale

    def x(d: float) -> float:
        return at(d, 0)[0]

    def y(h: float) -> float:
        return at(0, h)[1]

    style = """
.room{fill:#eff2f5}.wall{fill:#818b98}.ground{stroke:#818b98;stroke-width:2}
.glass{stroke:#0969da;stroke-width:4}.glasst{fill:#0969da}
.slab{fill:#8c6a4f}.obstt{fill:#7a5a40}
.ray{stroke:#7a5a40;stroke-width:1.5;stroke-dasharray:6 4;fill:none}
.ext{stroke:#59636e;stroke-width:1;stroke-dasharray:2 3}
.dim{stroke:#1f2328;stroke-width:1.2;fill:none}
.dimt{fill:#1f2328;font-weight:600}
@media (prefers-color-scheme: dark){
  .room{fill:#151b23}.wall{fill:#656c76}.ground{stroke:#656c76}
  .glass{stroke:#4493f8}.glasst{fill:#4493f8}
  .slab{fill:#c69c72}.obstt{fill:#d8b48e}
  .ray{stroke:#d8b48e}.ext{stroke:#9198a1}
  .dim{stroke:#e6edf3}.dimt{fill:#e6edf3}
}
"""

    def vdim(px: float, h1: float, h2: float) -> str:
        """A vertical dimension line at px from h1 to h2 metres."""
        return (
            f'<path class="dim" d="M{px:.1f} {y(h1):.1f} V{y(h2):.1f}'
            f' M{px - 4:.1f} {y(h1):.1f} h8 M{px - 4:.1f} {y(h2):.1f} h8"/>'
        )

    def ext(a: tuple[float, float], b: tuple[float, float]) -> str:
        return (
            f'<line class="ext" x1="{a[0]:.1f}" y1="{a[1]:.1f}"'
            f' x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>'
        )

    corner = at(-BALCONY_DISTANCE, edge)  # the balcony's outer lower edge
    bottom = at(0, sill)  # the bottom of the glass
    dx = x(0.45)  # the chained dimension, inside the room
    dy = y(edge) - 36  # the distance, above the balcony
    r = 56  # the elevation's arc
    rad = math.radians(angle)
    parts = [
        f'<rect class="room" x="0" y="{y(top):.1f}" width="{gx - 6:.1f}"'
        f' height="{floor - y(top):.1f}"/>',
        f'<rect class="wall" x="{gx - 6:.1f}" y="{y(top):.1f}" width="12"'
        f' height="{y(sill + glass) - y(top):.1f}"/>',
        f'<rect class="wall" x="{gx - 6:.1f}" y="{y(sill):.1f}" width="12"'
        f' height="{floor - y(sill):.1f}"/>',
        f'<rect class="slab" x="{gx + 6:.1f}" y="{y(edge) - 12:.1f}"'
        f' width="{corner[0] - gx - 6:.1f}" height="12"/>',
        f'<line class="ground" x1="0" y1="{floor}" x2="{width}" y2="{floor}"/>',
        f'<line class="glass" x1="{gx}" y1="{y(sill):.1f}" x2="{gx}"'
        f' y2="{y(sill + glass):.1f}"/>',
        # sill_height and glass_height, chained, inside the room
        ext(at(0, sill), (dx - 8, y(sill))),
        ext(at(0, sill + glass), (dx - 8, y(sill + glass))),
        vdim(dx, 0, sill),
        vdim(dx, sill, sill + glass),
        text(dx - 12, y(sill / 2) + 4, "sill_height", "dimt", text_anchor="end"),
        text(
            dx - 12,
            y(sill / 2) + 20,
            f"{sill:g} m, floor to glass",
            "muted",
            text_anchor="end",
            font_size="12",
        ),
        text(
            dx - 12,
            y(sill + glass / 2) + 4,
            "glass_height",
            "dimt",
            text_anchor="end",
        ),
        text(
            dx - 12,
            y(sill + glass / 2) + 20,
            f"{glass:g} m, bottom to top",
            "muted",
            text_anchor="end",
            font_size="12",
        ),
        # distance: horizontally from the glass to the edge
        ext((gx, y(sill + glass)), (gx, dy - 8)),
        ext(corner, (corner[0], dy - 8)),
        f'<path class="dim" d="M{gx} {dy:.1f} H{corner[0]:.1f}'
        f' M{gx} {dy - 4:.1f} v8 M{corner[0]:.1f} {dy - 4:.1f} v8"/>',
        text(
            (gx + corner[0]) / 2,
            dy - 10,
            f"distance {BALCONY_DISTANCE:g} m",
            "dimt",
            text_anchor="middle",
        ),
        # the edge's elevation, seen from the bottom of the glass
        f'<line class="ray" x1="{bottom[0]:.1f}" y1="{bottom[1]:.1f}"'
        f' x2="{corner[0]:.1f}" y2="{corner[1]:.1f}"/>',
        ext(bottom, (bottom[0] + r + 14, bottom[1])),
        f'<path class="dim" d="M{bottom[0] + r:.1f} {bottom[1]:.1f}'
        f" A{r} {r} 0 0 0 {bottom[0] + r * math.cos(rad):.1f}"
        f' {bottom[1] - r * math.sin(rad):.1f}"/>',
        text(bottom[0] + r + 8, bottom[1] - 30, f"elevation {angle:g}°", "dimt"),
        text(
            bottom[0] + r + 8,
            bottom[1] - 14,
            "from the bottom of the glass",
            "muted",
            font_size="12",
        ),
        # labels
        text(16, 26, "The heights of a window", font_weight="600", font_size="15"),
        text(
            16,
            46,
            "side view; measured at the glass, without the frame",
            "muted",
        ),
        text(corner[0] + 10, y(edge) - 2, "balcony", "obstt", font_weight="600"),
        text(gx + 12, y(sill + glass) - 6, "glass", "glasst", font_weight="600"),
        text(16, y(top) + 20, "room", "muted"),
        text(width - 16, floor - 10, "outside", "muted", text_anchor="end"),
    ]
    return svg(
        width, height, "The heights of a window: glass, sill and distance", style, parts
    )


SLAT_RATIO = 0.85  # slat spacing / slat width, typical for external blinds


def seg(cls: str, x1: float, y1: float, x2: float, y2: float, extra: str = "") -> str:
    """SVG line element."""
    return (
        f'<line class="{cls}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}"'
        f' y2="{y2:.1f}"{extra}/>'
    )


def slat_tilt(profile: float, ratio: float = SLAT_RATIO) -> float:
    """The smallest tilt (degrees from flat, the outer edge down) at which
    slats keep out a sun at `profile`: the ray past the outer edge of one
    slat just meets the inner edge of the slat below."""
    cos = ratio * math.cos(math.radians(profile))
    return max(0.0, math.degrees(math.asin(min(cos, 1.0))) - profile)


def slats_figure(profiles: tuple[float, float] = (30, 20)) -> str:
    """Side view of slatted blinds tilted just enough to keep the sun out,
    for two profile angles."""
    width, height, panel = 680, 505, 340
    w = 84.0  # slat width, px
    pitch = w * SLAT_RATIO
    style = """
.slatl{stroke:#59636e;stroke-width:6;stroke-linecap:round}
.rail{stroke:#d0d7de;stroke-width:2}
.sunray{stroke:#e8590c;stroke-width:2;fill:none}
.cut{stroke:#e8590c;stroke-width:1.5;stroke-dasharray:5 4;fill:none}
.sun{fill:#f2b600;stroke:#e8590c;stroke-width:1.5}
.day{fill:#0969da;fill-opacity:.08}
.angle{stroke:#1f2328;stroke-width:1.2;fill:none}
.angt{fill:#1f2328;font-weight:600}
.sep{stroke:#d0d7de;stroke-width:1}
@media (prefers-color-scheme: dark){
  .slatl{stroke:#9198a1}.rail{stroke:#30363d}
  .sunray,.cut{stroke:#ff8c42}.sun{fill:#f2cc60;stroke:#ff8c42}
  .day{fill:#4493f8;fill-opacity:.12}
  .angle{stroke:#e6edf3}.angt{fill:#e6edf3}.sep{stroke:#30363d}
}
"""
    parts = [
        text(
            16,
            26,
            "Slats tilted just enough to keep the sun out",
            font_weight="600",
            font_size="15",
        ),
        text(
            16,
            46,
            "side view of a slatted blind; the lower the sun, the more the slats close",
            "muted",
        ),
        f'<line class="sep" x1="{panel}" y1="70" x2="{panel}" y2="{height - 10}"/>',
    ]
    for i, profile in enumerate(profiles):
        x0 = i * panel
        cx = x0 + 150
        tilt = slat_tilt(profile)
        e, b = math.radians(profile), math.radians(tilt)
        a, h = w / 2 * math.cos(b), w / 2 * math.sin(b)  # half the slat, across/down
        ys = [175 + k * pitch for k in range(4)]
        ray = (math.cos(e), -math.sin(e))  # towards the sun, in screen coordinates

        def to_edge(
            px: float, py: float, right: float = x0 + panel - 12, ray=ray
        ) -> tuple[float, float]:
            """Back along the ray towards the sun, to the panel's right edge
            or the top of the drawing, whichever comes first."""
            t = min((right - px) / ray[0], (py - 112) / -ray[1])
            return px + t * ray[0], py + t * ray[1]

        parts.append(
            f'<line class="rail" x1="{cx}" y1="140" x2="{cx}" y2="{ys[-1] + 40}"/>'
        )
        # the open gaps between the slats: daylight and the view out
        for y1, y2 in zip(ys, ys[1:], strict=False):
            gap = [
                (cx - a, y1 - h),
                (cx + a, y1 + h),
                (cx + a, y2 + h),
                (cx - a, y2 - h),
            ]
            parts.append(f'<polygon class="day" points="{pts(gap)}"/>')
        # sun rays ending on the slats' top surfaces
        for y in ys:
            for t in (0.15, 0.6):
                px, py = cx + t * a, y + t * h - 3
                sx, sy = to_edge(px, py)
                parts.append(seg("sunray", sx, sy, px, py))
        # the ray that just doesn't get through: past the outer edge of one
        # slat to the inner edge of the next one down
        ox, oy = cx + a, ys[1] + h
        ix, iy = cx - a, ys[2] - h
        sx, sy = to_edge(ox, oy)
        parts.append(seg("cut", sx, sy, ix, iy))
        for y in ys:
            parts.append(seg("slatl", cx - a, y - h, cx + a, y + h))
        # the sun
        sun = to_edge(cx + 0.15 * a, ys[0] + 0.15 * h - 3, x0 + panel - 30)
        parts.append(
            f'<circle class="sun" cx="{sun[0]:.1f}" cy="{sun[1]:.1f}" r="13"/>'
        )
        # the profile angle, at the lowest ray, and the tilt, at the lowest slat
        r = 46
        px, py = cx + 0.6 * a, ys[-1] + 0.6 * h - 3
        ex, ey = px + r, py
        rx, ry = px + r * ray[0], py + r * ray[1]
        parts += [
            seg("angle", px, py, px + r + 14, py, ' stroke-dasharray="3 3"'),
            f'<path class="angle" d="M{ex:.1f} {ey:.1f} A{r} {r} 0 0 0'
            f' {rx:.1f} {ry:.1f}"/>',
            text(px, py + 30, f"profile angle {profile:g}°", "angt"),
        ]
        y = ys[-1]
        if tilt > 1:
            r2 = 34
            lx, ly = cx - a, y - h
            parts += [
                seg("angle", lx, ly, lx + r2 + 12, ly, ' stroke-dasharray="3 3"'),
                f'<path class="angle" d="M{lx + r2:.1f} {ly:.1f} A{r2} {r2} 0 0 1'
                f' {lx + r2 * math.cos(b):.1f} {ly + r2 * math.sin(b):.1f}"/>',
            ]
        parts += [
            text(x0 + 24, ys[-1] + 74, f"slats tilted {tilt:.0f}°", "angt"),
            text(
                x0 + 24,
                ys[-1] + 92,
                "no sun gets through the gaps,",
                "muted",
                font_size="12",
            ),
            text(
                x0 + 24,
                ys[-1] + 108,
                "daylight and the view still do",
                "muted",
                font_size="12",
            ),
            text(x0 + 24, 86, "room", "muted"),
            text(x0 + panel - 16, 86, "outside", "muted", text_anchor="end"),
        ]
    return svg(
        width,
        height,
        "Slats tilted just enough to keep the sun out, at two profile angles",
        style,
        parts,
    )


def main() -> None:
    """Write the generated figures."""
    exposure = SunExposure(LIVING_ROOM)
    docs = Path(__file__).parent
    for name, content in (
        ("window-view.svg", window_view(exposure)),
        ("sky-chart.svg", sky_chart(exposure)),
        ("real-view.svg", real_view(exposure, datetime(2026, 12, 21, tzinfo=UTC), 11)),
        (
            "measuring.svg",
            real_view(exposure, datetime(2026, 12, 21, tzinfo=UTC), 11, measured=True),
        ),
        (
            "open-limit.svg",
            open_limit_figure(35, 2.0, title="The blind comes down to the open limit"),
        ),
        (
            "open-limit-balcony.svg",
            open_limit_figure(
                40, 2.0, title="The balcony shades enough: open limit 100 %"
            ),
        ),
        (
            "open-limit-desk.svg",
            open_limit_figure(
                35, 1.0, 0.75, title="Depth measured on a desk: Measuring height 0.75 m"
            ),
        ),
        ("heights.svg", heights_figure()),
        ("slats.svg", slats_figure()),
        ("math.svg", math_figure()),
        ("azimuth-elevation.svg", azimuth_elevation_figure()),
        ("great-circle.svg", great_circle_figure()),
        ("profile-angle.svg", profile_angle_figure()),
        # winter: under the balcony all morning; summer: only through the gap
        # between the balcony and the roof, around noon
        (
            "preview.svg",
            preview_figure(exposure, datetime(2026, 12, 21, tzinfo=UTC), 11),
        ),
        (
            "preview-summer.svg",
            preview_figure(exposure, datetime(2026, 8, 15, tzinfo=UTC), 13),
        ),
        (
            "quick-start.svg",
            # facing east, where the sun never gets to half of the view
            preview_figure(
                SunExposure({"orientation": 90, "openings": QUICK_START_OPENINGS}),
                datetime(2026, 9, 21, tzinfo=UTC),
                9,
                "Kitchen",
            ),
        ),
    ):
        (docs / name).write_text(content)
        print(f"wrote docs/{name}")
    # The awnings add-on's figures (docs/awning_figures.py)
    from docs.awning_figures import figures as awning_figures  # noqa: PLC0415

    for name, content in awning_figures(svg, text, sun_position):
        (docs / name).write_text(content)
        print(f"wrote docs/{name}")


if __name__ == "__main__":
    main()
