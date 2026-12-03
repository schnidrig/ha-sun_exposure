"""Pictures of a window: the view out of it, with today's sun.

Pure computation, with no Home Assistant dependencies, like exposure.py.
image.py serves render() as the window's two preview images, and
docs/make_figures.py draws docs/window-view.svg on top of WindowView.

Pictures of a window, drawn from its own limits; the views out of the window
are cropped to what they can show, whatever lies outside is cut off:

- WindowView: what you see looking out, as on a photo taken straight out of
  the window. A direction at azimuth a (relative to straight out) and
  elevation e appears at x = tan(a), y = tan(e) / cos(a), the tangent of its
  profile angle, so straight edges stay straight (see docs/describing-a-window.md,
  "The view out of the window"). That reaches infinity at 90° from straight out, so
  it's cropped at MAX_VIEW to either side.
- FisheyeView: the same view as a wide-angle photo (stereographic
  projection). The whole sky in front of the wall fits in a half disc: the
  horizon is its straight bottom edge, the zenith the top of the arc, the
  wall plane (90° to either side) the arc itself. Straight edges become
  gentle arcs.
- SkyChart: azimuth across, elevation up, the numbers sun.sun reports. It
  takes the fisheye's place for openings that reach behind the wall plane
  (more than 90° to a side), e.g. a plant's all around.

All of them show today's sun path, with a dot and the time at each full hour.
They can also show the year's sun paths, faintly, behind today's: a band
between the lowest and the highest path of the year, under the obstacles, so
it shows where the sky is open to the sun at some time of year, and a thin
line for a day in each month, over the obstacles, labelled at one end.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from html import escape
from itertools import pairwise
import math

from .exposure import Horizon, Limit, SunExposure, direction

# (azimuth, elevation) of the sun, in degrees
type Sun = tuple[float, float]
type XY = tuple[float, float]

# The flat window view is cropped at this many degrees from straight out (it
# reaches infinity at 90°); the fisheye view at the wall plane, 90°. Openings
# beyond that get a sky chart instead of the fisheye view.
MAX_VIEW = 75.0
MAX_FISHEYE = 90.0

# Degrees of wall shown beyond the first and last opening boundary
MARGIN = 8.0

FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

# Classes shared by both pictures. The colours follow the viewer's light or
# dark mode (prefers-color-scheme), which in an <img> is the browser's setting.
STYLE = """
.bg{fill:#ffffff}.fg{fill:#1f2328}.muted{fill:#59636e}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}
.sect{stroke:#59636e;stroke-width:1.5;stroke-dasharray:6 4;fill:none}
.tick{stroke:#818b98;stroke-width:1}
.sky{fill:#ddf4ff}.frame{fill:none;stroke:#818b98;stroke-width:1.5}
.out{stroke:#0969da;stroke-width:1;stroke-dasharray:2 4;fill:none}
.wall{fill:#afb8c1}
.top{fill:#c9ced4;stroke:#6e7781;stroke-width:1.5}
.low{fill:#a8c49a;stroke:#4c7a43;stroke-width:1.5}
.path{stroke:#e8590c;stroke-width:1.5;fill:none;stroke-dasharray:5 4}
.pathlit{stroke:#e8590c;stroke-width:4;fill:none;stroke-linecap:round}
.sun{fill:#ffb000;stroke:#c4470a;stroke-width:2}
.circle{stroke:#818b98;stroke-width:1;stroke-dasharray:1 4;fill:none}
.grid{stroke:#d1d9e0;stroke-width:1}.axis{stroke:#818b98;stroke-width:1.5}
.never{fill:#818b98;fill-opacity:.14}
.lit{fill:#ddf4ff}
.limit{stroke:#8c6a4f;stroke-width:2.5;fill:none}
.hour{fill:#c4470a}.hourt{fill:#c4470a;font-size:10px;font-weight:600}
.elev{stroke:#0969da;stroke-opacity:.55;stroke-width:1;stroke-dasharray:1 3;fill:none}
.elevt{fill:#0969da;font-size:11px}.pt{fill:#8c6a4f}
.yband{fill:#fdf0c4}
.ypath{stroke:#c4470a;stroke-opacity:.4;stroke-width:1;fill:none}
.ylabel{fill:#c4470a;fill-opacity:.75;font-size:10px}
@media (prefers-color-scheme: dark){
  .bg{fill:#0d1117}.fg{fill:#e6edf3}.muted{fill:#9198a1}
  .sect{stroke:#9198a1}.tick{stroke:#656c76}
  .sky{fill:#0c2d6b}.frame{stroke:#656c76}.out{stroke:#4493f8}
  .wall{fill:#3d444d}
  .top{fill:#59636e;stroke:#9198a1}
  .low{fill:#2f5e2b;stroke:#6fa864}
  .path,.pathlit{stroke:#ff8c42}
  .sun{fill:#ffcc33;stroke:#ff8c42}
  .elev{stroke:#4493f8}.elevt{fill:#4493f8}.pt{fill:#c69c72}
  .grid{stroke:#262c36}.axis{stroke:#656c76}
  .never{fill:#9198a1;fill-opacity:.12}
  .lit{fill:#0c2d6b}
  .limit{stroke:#c69c72}
  .hour{fill:#ff9d5c}.hourt{fill:#ff9d5c}
  .yband{fill:#2b3445}
  .ypath{stroke:#ff9d5c;stroke-opacity:.4}.ylabel{fill:#ff9d5c}
}
"""


# --------------------------------------------------------------------------
# SVG helpers


def frange(a: float, b: float, step: float) -> list[float]:
    """Inclusive float range from a to b, in steps of about `step`."""
    n = max(1, math.ceil(abs(b - a) / step - 1e-9))
    return [a + (b - a) * i / n for i in range(n + 1)]


def scale_ticks(
    lo: float, hi: float, pos: Callable[[float], float], min_gap: float
) -> tuple[list[int], list[int]]:
    """Ticks every 10° from lo to hi, and finer ones where those are far apart.

    pos gives a value's position in pixels. Each 10° interval is split in
    steps of 5°, 2° or 1°, the finest that keeps neighbouring ticks at least
    min_gap apart; on scales that stretch outwards (tan), that fills the
    sides with labels. Returns (the 10° ticks, the finer ones).
    """
    major = list(range(math.ceil(lo / 10) * 10, math.floor(hi / 10) * 10 + 1, 10))
    minor: list[int] = []
    for start in range(math.floor(lo / 10) * 10, math.ceil(hi / 10) * 10, 10):
        for step in (1, 2, 5):
            values = range(start, start + 11, step)
            if all(
                abs(pos(b) - pos(a)) >= min_gap
                for a, b in pairwise(values)
                if lo <= a and b <= hi
            ):
                minor += [v for v in values[1:-1] if lo <= v <= hi]
                break
    return major, minor


def tag(name: str, cls: str, **attrs: float | str) -> str:
    """An empty SVG element; numbers are rounded, attribute names use _ for -."""
    extra = "".join(
        f' {k.replace("_", "-")}="{v:.1f}"'
        if isinstance(v, float | int)
        else f' {k.replace("_", "-")}="{v}"'
        for k, v in attrs.items()
    )
    return f'<{name} class="{cls}"{extra}/>'


def pts(points: Iterable[XY]) -> str:
    """SVG points attribute."""
    return " ".join(f"{px:.1f},{py:.1f}" for px, py in points)


def text(px: float, py: float, s: str, cls: str = "fg", **attrs: str) -> str:
    """SVG text element; attribute names use _ for -."""
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    return f'<text class="{cls}" x="{px:.1f}" y="{py:.1f}"{extra}>{escape(s)}</text>'


def svg(width: float, height: float, title: str, style: str, parts: list[str]) -> str:
    """Wrap parts in an svg element with a background."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'height="{height:.0f}" font-family="{FONT}" font-size="13">\n'
        f"<title>{escape(title)}</title>\n<style>{STYLE}{style}</style>\n"
        f'<rect class="bg" width="{width:.0f}" height="{height:.0f}"/>\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )


def runs[T](items: Iterable[T], keep: Callable[[T], bool]) -> list[list[T]]:
    """Split items into consecutive runs where keep(item) is true."""
    out: list[list[T]] = []
    cur: list[T] = []
    for item in items:
        if keep(item):
            cur.append(item)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


type HourMark = tuple[str, Sun]  # ("14:00", sun position at 14:00)


def hour_marks(
    marks: Iterable[HourMark],
    inside: Callable[[Sun], bool],
    position: Callable[[float, float], XY],
) -> list[str]:
    """A small dot and the time at each full hour on the sun path."""
    parts: list[str] = []
    for label, sun in marks:
        if inside(sun):
            px, py = position(*sun)
            parts.append(tag("circle", "hour", cx=px, cy=py, r=3))
            parts.append(text(px, py - 7, label, "hourt", text_anchor="middle"))
    return parts


type YearPath = tuple[str, Sequence[Sun]]  # ("Jan · Nov", the sun that day)

# The days of the year's sun paths, lowest to highest (in the north): one in
# each month, when the sun takes the same path as a month as far from the
# solstice on the other side (21 January as 21 November)
YEAR_DAYS = (
    ("Dec", 12, 21),
    ("Jan · Nov", 1, 21),
    ("Feb · Oct", 2, 20),
    ("Mar · Sep", 3, 20),
    ("Apr · Aug", 4, 20),
    ("May · Jul", 5, 21),
    ("Jun", 6, 21),
)

# The id of the clip path that keeps the year's paths in the picture
YEAR_CLIP = "year-clip"


def _year_band(year: Sequence[YearPath]) -> list[Sun]:
    """The sky between the year's first and last sun path, as a polygon.

    One path forwards, the other backwards; the sun below the horizon is
    put on it, so the two are joined along the horizon. Empty if either
    path is (polar night).
    """
    if len(year) < 2 or not year[0][1] or not year[-1][1]:
        return []
    return [(a, max(e, 0.0)) for a, e in [*year[-1][1], *reversed(year[0][1])]]


def _clip_strip(
    polygon: Sequence[Sun], orientation: float, span: float
) -> list[list[Sun]]:
    """A polygon on the sky cut to the directions within `span` of straight out.

    Its edges are first split into steps of at most 1° of azimuth, so the
    cut is simple: no edge can cross the strip. Where the polygon leaves on
    one side and comes back on the other, it went round behind the window:
    the parts in front are separate polygons. The cut follows the strip's
    edges in steps of 2° of elevation, so it stays on them in projections
    that bend them.
    """
    if not polygon:
        return []
    rel: list[Sun] = []
    for (a0, e0), (a1, e1) in pairwise([*polygon, polygon[0]]):
        r0 = _relative(a0, orientation)
        d = (a1 - a0 + 180) % 360 - 180
        n = max(1, math.ceil(abs(d)))
        rel += [
            ((r0 + d * i / n + 180) % 360 - 180, e0 + (e1 - e0) * i / n)
            for i in range(n)
        ]
    out: list[Sun] = []
    for p, q in pairwise([*rel, rel[0]]):
        p_in, q_in = abs(p[0]) <= span, abs(q[0]) <= span
        if p_in:
            out.append(p)
        if p_in != q_in:
            edge = math.copysign(span, (q if p_in else p)[0])
            t = (edge - p[0]) / (q[0] - p[0])
            out.append((edge, p[1] + (q[1] - p[1]) * t))
    if not out:
        return []

    def round_behind(i: int) -> bool:
        p, q = out[i], out[(i + 1) % len(out)]
        return abs(p[0]) == span and q[0] == -p[0]

    cuts = [i for i in range(len(out)) if round_behind(i)]
    if cuts:
        start = cuts[0] + 1
        out = out[start:] + out[:start]
        cuts = [(i - start) % len(out) for i in cuts]
    pieces = [out[a + 1 : b + 1] for a, b in pairwise([-1, *sorted(cuts)])]
    if not cuts:
        pieces = [out]
    result = []
    for piece in pieces:
        edged: list[Sun] = []
        for p, q in pairwise([*piece, piece[0]]):
            edged.append(p)
            if abs(p[0]) == span and q[0] == p[0]:
                edged += [(p[0], e) for e in frange(p[1], q[1], 2)[1:-1]]
        result.append([(orientation + r, e) for r, e in edged])
    return result


# Size of a year label (10px), to keep them apart: width per character, height
LABEL_CHAR = 5.6
LABEL_HEIGHT = 11.0

type Box = tuple[float, float, float, float]  # x0, y0, x1, y1


def _label_box(px: float, py: float, label: str, anchor: str) -> Box:
    """The box a label takes, at its baseline point and anchor."""
    w = LABEL_CHAR * len(label)
    left = {"start": px, "middle": px - w / 2, "end": px - w}[anchor]
    return left, py - LABEL_HEIGHT + 2, left + w, py + 2


def _overlaps(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _today_boxes(hours: Iterable[XY], sun: XY | None) -> list[Box]:
    """What the year's labels keep clear of: today's hour labels, the sun now."""
    boxes = [_label_box(px, py - 7, "00:00", "middle") for px, py in hours]
    if sun is not None:
        boxes.append((sun[0] - 11, sun[1] - 11, sun[0] + 11, sun[1] + 11))
    return boxes


def year_layer(
    clip: str,
    band: Sequence[Sequence[XY]],
    lines: Sequence[tuple[str, Sequence[Sequence[XY]]]],
    within: Callable[[XY], bool],
    place: Callable[[XY], tuple[float, float, str, bool]],
    avoid: Sequence[Box] = (),
    band_clip: str | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """The year's sun paths, drawn: (the band, the lines, their labels).

    - clip: an SVG shape without class, the picture's outline
    - band: the band's parts, projected
    - lines: (label, runs of projected points) for each path
    - within: is a point in the picture?
    - place: where a label goes for a line ending at a point: x, y, the text
      anchor, and whether that's outside the picture (and so free)
    - avoid: boxes the labels keep clear of (_today_boxes)
    - band_clip: SVG shapes to cut the band to, if not the picture's outline
      (the sky chart's open sky)

    Each line is labelled at the end of its longest run, the evening end if
    that's in the picture, else the morning end. A label inside the picture
    moves up until it's clear of the others and of today's hour labels.
    """
    under = [f'<clipPath id="{YEAR_CLIP}">{clip}</clipPath>']
    band_id = YEAR_CLIP
    if band_clip is not None:
        band_id = f"{YEAR_CLIP}-band"
        under.append(f'<clipPath id="{band_id}">{band_clip}</clipPath>')
    if band:
        under.append(
            f'<g clip-path="url(#{band_id})">'
            + "".join(tag("polygon", "yband", points=pts(part)) for part in band)
            + "</g>"
        )
    paths: list[str] = []
    labels: list[str] = []
    taken = list(avoid)
    for label, all_runs in lines:
        # a run just outside the picture's sides is cut to nothing
        line_runs = [run for run in all_runs if len(run) > 1]
        paths += [tag("polyline", "ypath", points=pts(run)) for run in line_runs]
        if not line_runs:
            continue
        longest = max(line_runs, key=len)
        end = next((p for p in (longest[-1], longest[0]) if within(p)), None)
        if end is None:
            continue
        px, py, anchor, outside = place(end)
        box = _label_box(px, py, label, anchor)
        for _ in range(12):
            if not any(_overlaps(box, t) for t in taken):
                break
            py -= LABEL_HEIGHT if not outside else -LABEL_HEIGHT
            box = _label_box(px, py, label, anchor)
        taken.append(box)
        labels.append(text(px, py, label, "ylabel", text_anchor=anchor))
    over = [f'<g clip-path="url(#{YEAR_CLIP})">', *paths, "</g>"]
    return under, over, labels


def _trim_x(run: Sequence[XY], lo: float, hi: float) -> list[XY]:
    """A line cut where it crosses x = lo or x = hi, keeping what's between.

    For lines whose ends lie just outside, so they end exactly on the edge.
    """
    inside = [i for i, (px, _py) in enumerate(run) if lo <= px <= hi]
    if not inside:
        return []
    first, last = inside[0], inside[-1]
    out = list(run[first : last + 1])
    ends: list[list[XY]] = []
    for outer, inner in ((first - 1, first), (last + 1, last)):
        ends.append([])
        if 0 <= outer < len(run):
            (px, py), (qx, qy) = run[inner], run[outer]
            edge = hi if qx > hi else lo
            t = (edge - px) / (qx - px)
            ends[-1].append((edge, py + (qy - py) * t))
    return [*ends[0], *out, *ends[1]]


def _relative(azimuth: float, orientation: float) -> float:
    """Azimuth relative to the orientation, in (-180, 180]."""
    return -((orientation - azimuth + 180) % 360 - 180)


def _bounds(exposure: SunExposure) -> list[float]:
    return [opening.start for opening in exposure.openings]


def _spans(exposure: SunExposure) -> list[tuple[float, float, int]]:
    """(start, end, index) of each opening, without the end marker."""
    bounds = _bounds(exposure)
    return [(a, b, i) for i, (a, b) in enumerate(zip(bounds, bounds[1:], strict=False))]


def _pieces(exposure: SunExposure, span: float) -> list[tuple[float, float, int]]:
    """The openings' parts within `span` degrees of straight out.

    (start, end, index), with start < end as azimuths around the orientation:
    they may lie outside 0..360, which the limits and the projections accept.
    An opening on both sides of north can show up as two parts.
    """
    o = exposure.orientation
    out = []
    for a, b, i in _spans(exposure):
        for turn in (-360, 0, 360):
            start, end = max(a - o + turn, -span), min(b - o + turn, span)
            if end > start:
                out.append((o + start, o + end, i))
    return sorted(out)


def _gaps(
    pieces: list[tuple[float, float, int]], orientation: float, span: float
) -> list[tuple[float, float]]:
    """The parts within `span` of straight out that no opening covers: walls."""
    out = []
    at = orientation - span
    for start, end, _i in pieces:
        if start > at + 1e-9:
            out.append((at, start))
        at = max(at, end)
    if at < orientation + span - 1e-9:
        out.append((at, orientation + span))
    return out


def _boundaries(exposure: SunExposure, span: float) -> list[float]:
    """Opening boundaries within `span` of straight out, each direction once."""
    o = exposure.orientation
    seen: dict[float, float] = {}
    for b in _bounds(exposure):
        rel = round(_relative(b, o), 6)
        if abs(rel) <= span and rel not in seen:
            seen[rel] = b
    return [seen[rel] for rel in sorted(seen)]


# --------------------------------------------------------------------------
# The view out of the window


class WindowView:
    """Coordinates and drawing of the view out of a window.

    The plot spans `span` degrees to each side of straight out, from x0 to
    x0 + plot_width, and from elevation 0 at `base` up to `top`. Without a
    plot_width, the scale is chosen so that the plot fits `height` up to the
    elevation `el_top` straight out, and at most `max_width` across.
    """

    def __init__(
        self,
        exposure: SunExposure,
        *,
        span: float | None = None,
        x0: float = 60,
        top: float = 70,
        height: float = 360,
        plot_width: float | None = None,
        max_width: float = 900,
        el_top: float = 70,
    ) -> None:
        """Lay out the view of a window."""
        self.exposure = exposure
        self.orientation = exposure.orientation
        if span is None:
            span = min(self.reach(exposure) + MARGIN, MAX_VIEW)
        self.span = min(span, 85.0)
        umax = math.tan(math.radians(self.span))
        if plot_width is None:
            self.k = min(
                max_width / (2 * umax), height / math.tan(math.radians(el_top))
            )
        else:
            self.k = plot_width / (2 * umax)
        self.umax = umax
        self.x0 = x0
        self.x1 = x0 + 2 * umax * self.k
        self.top = top
        self.base = top + height

    @staticmethod
    def reach(exposure: SunExposure) -> float:
        """How far, in degrees from straight out, the openings reach.

        From the parts they cover, not only their boundaries: a view from
        270° round to 270° (630°) reaches behind the window, though both
        ends lie along the wall.
        """
        o = exposure.orientation
        return max(max(abs(a - o), abs(b - o)) for a, b, _i in _pieces(exposure, 180))

    def visible(self, azimuth: float) -> bool:
        """Is this azimuth within the plot, left to right?"""
        return abs(_relative(azimuth, self.orientation)) <= self.span

    def x(self, azimuth: float) -> float:
        """Horizontal position of an azimuth."""
        d = math.radians(_relative(azimuth, self.orientation))
        return self.x0 + (math.tan(d) + self.umax) * self.k

    def y(self, azimuth: float, elevation: float) -> float:
        """Vertical position (the profile angle), clipped to the plot."""
        d = math.radians(_relative(azimuth, self.orientation))
        py = self.base - math.tan(math.radians(elevation)) / math.cos(d) * self.k
        return min(max(py, self.top), self.base)

    def edge(self, limit: Limit, a: float, b: float) -> list[XY]:
        """Points along a limit from azimuth a to b, clipped to the plot.

        Straight edges are straight in this view, but clipping one at the top
        or the bottom bends it, so they're sampled like horizons.
        """
        step = 0.25 if isinstance(limit, Horizon) else 0.5
        return [
            (self.x(az), self.y(az, limit.elevation_at(az)))
            for az in frange(a, b, step)
        ]

    def scene(
        self,
        classes: Callable[[int, str], str] | None = None,
        under: Sequence[str] = (),
    ) -> list[str]:
        """Sky, obstacles, walls and frame; `under` goes between sky and obstacles.

        In each opening, what blocks the sun from above fills the view above
        its `below` limit, and what blocks it from below fills the view under
        its `above` limit. classes(index, "below" | "above") gives the CSS
        class of an opening's obstacle ("top" and "low" by default); each is
        filled without outline, then its edge is drawn on top, so obstacles
        spanning several openings show no seams.
        """
        cls = classes or (lambda _i, side: "top" if side == "below" else "low")
        x0, x1, top, base = self.x0, self.x1, self.top, self.base
        fills: list[str] = []
        edges: list[str] = []
        pieces = _pieces(self.exposure, self.span)
        for side in ("below", "above"):
            for a, b, i in pieces:
                limit = getattr(self.exposure.openings[i], side)
                if limit is None:
                    continue
                points = self.edge(limit, a, b)
                rim = top if side == "below" else base
                outline = [(points[0][0], rim), *points, (points[-1][0], rim)]
                c = cls(i, side)
                fills.append(
                    tag("polygon", c, style="stroke:none", points=pts(outline))
                )
                edges.append(tag("polyline", c, style="fill:none", points=pts(points)))
        walls = [
            tag(
                "rect",
                "wall",
                x=self.x(a),
                y=top,
                width=self.x(b) - self.x(a),
                height=base - top,
            )
            for a, b in _gaps(pieces, self.orientation, self.span)
        ]
        return [
            tag("rect", "sky", x=x0, y=top, width=x1 - x0, height=base - top),
            *under,
            *fills,
            *edges,
            *walls,
            tag("rect", "frame", x=x0, y=top, width=x1 - x0, height=base - top),
        ]

    def scales(self) -> list[str]:
        """Elevation straight out (left), azimuth ticks, opening boundaries.

        Both scales stretch outwards (towards the top and the sides), so
        they get labels between the 10° ones where there's room.
        """
        x0, top, base, k = self.x0, self.top, self.base, self.k
        mid = self.x(self.orientation)
        parts = [tag("line", "out", x1=mid, y1=top, x2=mid, y2=base)]

        def el_y(el: float) -> float:
            return base - math.tan(math.radians(el)) * k

        el_top = math.degrees(math.atan((base - top) / k))
        major, minor = scale_ticks(0, el_top, el_y, 24)
        for el in major + minor:
            ty = el_y(el)
            size = 6 if el in major else 4
            parts.append(tag("line", "tick", x1=x0 - size, y1=ty, x2=x0, y2=ty))
            parts.append(
                text(
                    x0 - 9,
                    ty + 4,
                    f"{el}°",
                    "muted",
                    text_anchor="end",
                    **({} if el in major else {"font_size": "11"}),
                )
            )
        parts.append(
            text(
                x0 - 44,
                (top + base) / 2,
                "profile angle (= elevation straight out)",
                "muted",
                text_anchor="middle",
                transform=f"rotate(-90 {x0 - 44:.1f} {(top + base) / 2:.1f})",
            )
        )
        bounds = _boundaries(self.exposure, self.span)
        # Azimuth every 10°, finer towards the sides. Labels go outwards from
        # straight out, the 10° ones first, each where it doesn't crowd a
        # boundary's label or one already placed.
        taken = [self.x(b) for b in bounds]
        major, minor = scale_ticks(
            self.orientation - self.span, self.orientation + self.span, self.x, 40
        )
        for az in major + minor:
            px = self.x(az)
            size = 5 if az in major else 3
            parts.append(tag("line", "tick", x1=px, y1=base, x2=px, y2=base + size))
        for az in [
            *sorted(major, key=lambda a: abs(a - self.orientation)),
            *sorted(minor, key=lambda a: abs(a - self.orientation)),
        ]:
            px = self.x(az)
            if all(abs(px - t) > 34 for t in taken):
                taken.append(px)
                parts.append(
                    text(
                        px,
                        base + 20,
                        f"{az % 360}°",
                        "muted",
                        text_anchor="middle",
                        font_size="11",
                    )
                )
        for az in bounds:
            px = self.x(az)
            parts.append(tag("line", "sect", x1=px, y1=top - 6, x2=px, y2=base + 8))
            parts.append(
                text(px, base + 22, f"{az % 360:g}°", "mono fg", text_anchor="middle")
            )
        few = len(self.exposure.openings) < 6
        for n, (a, b, i) in enumerate(_pieces(self.exposure, self.span)):
            parts.append(
                text(
                    (self.x(a) + self.x(b)) / 2,
                    top - 12 - 18 * (n % 2),
                    f"opening {i + 1}" if few else str(i + 1),
                    "fg",
                    text_anchor="middle",
                    font_weight="600",
                )
            )
        return parts

    def elevation_lines(self, levels: Iterable[int] = range(10, 61, 10)) -> list[str]:
        """Lines of constant elevation, to read a point's elevation anywhere.

        The scale on the left is true only straight out (it's the profile
        angle); towards the sides the same elevation appears higher, so these
        lines curve up, like a horizon. Each is labelled at its right end.
        """
        o = self.orientation
        parts: list[str] = []
        for el in levels:
            inside = [
                (self.x(az), self._height(az, el))
                for az in frange(o - self.span, o + self.span, 0.5)
                if self._height(az, el) >= self.top
            ]
            if len(inside) < 2:
                continue
            parts.append(tag("polyline", "elev", points=pts(inside)))
            px, py = inside[-1]
            ty = py + 14 if py < self.top + 14 else py - 4
            parts.append(text(px - 5, ty, f"{el}°", "elevt", text_anchor="end"))
        return parts

    def points(self, points: Iterable[Sun]) -> list[str]:
        """Dots at configured points (azimuth, elevation)."""
        return [
            tag("circle", "pt", cx=self.x(a), cy=self._height(a, e), r=4)
            for a, e in points
            if self.inside((a, e))
        ]

    def _height(self, azimuth: float, elevation: float) -> float:
        """Vertical position, not clipped (above the plot for a high sun)."""
        d = math.radians(_relative(azimuth, self.orientation))
        return self.base - math.tan(math.radians(elevation)) / math.cos(d) * self.k

    def inside(self, sun: Sun) -> bool:
        """Is this direction in the picture: above the horizon, within the plot?"""
        azimuth, elevation = sun
        return (
            elevation > 0
            and self.visible(azimuth)
            and self._height(azimuth, elevation) >= self.top
        )

    def sun_path(self, path: Sequence[Sun]) -> list[str]:
        """A sun path: dashed, thick while the sun shines in.

        Only the parts inside the picture are drawn; a sun higher than the
        top of the plot isn't pinned to its edge.
        """
        parts = []
        for cls, keep in (
            ("path", self.inside),
            ("pathlit", lambda p: self.inside(p) and self.exposure.is_sunlit(*p)),
        ):
            for run in runs(path, keep):
                xy = [(self.x(a), self._height(a, e)) for a, e in run]
                parts.append(tag("polyline", cls, points=pts(xy)))
        return parts

    def year(
        self,
        year: Sequence[YearPath],
        hours: Iterable[HourMark] = (),
        sun: Sun | None = None,
    ) -> tuple[list[str], list[str], list[str]]:
        """The year's sun paths: (the band, the lines), see year_layer.

        Labels of lines that leave on the right go outside the picture.
        """

        def project(azimuth: float, elevation: float) -> XY:
            return self.x(azimuth), self._height(azimuth, elevation)

        def within(p: XY) -> bool:
            return (
                self.x0 - 0.5 <= p[0] <= self.x1 + 0.5
                and self.top - 0.5 <= p[1] <= self.base + 0.5
            )

        def place(p: XY) -> tuple[float, float, str, bool]:
            px, py = p
            if px >= self.x1 - 0.5:
                return px + 5, max(py, self.top + 8) + 4, "start", True
            if px > (self.x0 + self.x1) / 2:
                return px - 4, min(py, self.base) - 4, "end", False
            return px + 4, min(py, self.base) - 4, "start", False

        def reach(azimuth: float) -> bool:
            """Just beyond the sides, so lines can be cut on them."""
            return abs(_relative(azimuth, self.orientation)) <= min(self.span + 4, 89)

        band = _clip_strip(_year_band(year), self.orientation, self.span)
        lines = [
            (
                label,
                [
                    _trim_x([project(*p) for p in run], self.x0, self.x1)
                    for run in runs(path, lambda p: p[1] > 0 and reach(p[0]))
                ],
            )
            for label, path in year
        ]
        clip = tag(
            "rect",
            "",
            x=self.x0,
            y=self.top,
            width=self.x1 - self.x0,
            height=self.base - self.top,
        )
        return year_layer(
            clip,
            [[project(*p) for p in part] for part in band],
            lines,
            within,
            place,
            _today_boxes(
                [project(*s) for _label, s in hours if self.inside(s)],
                project(*sun) if sun and self.inside(sun) else None,
            ),
        )

    def sun(self, sun: Sun) -> list[str]:
        """The sun now, if it's in the picture."""
        if not self.inside(sun):
            return []
        cx, cy = self.x(sun[0]), self._height(*sun)
        return [tag("circle", "sun", cx=cx, cy=cy, r=9)]

    def hours(self, marks: Iterable[HourMark]) -> list[str]:
        """The sun at each full hour."""
        return hour_marks(
            marks, self.inside, lambda a, e: (self.x(a), self._height(a, e))
        )


# --------------------------------------------------------------------------
# The view out of the window, as a wide-angle photo


class FisheyeView:
    """Coordinates and drawing of the view out of a window, up to 90° aside.

    Stereographic projection centred straight out: a direction d in window
    coordinates (x along the wall, y straight out, z up) appears at
    (dx, dz) / (1 + dy). The sky in front of the wall becomes a half disc of
    `radius`, centred at (cx, base): elevation e straight out is at height
    tan(e / 2), the horizon is the bottom edge, and the wall plane the arc.
    """

    def __init__(
        self,
        exposure: SunExposure,
        *,
        radius: float = 300,
        x0: float = 60,
        top: float = 70,
    ) -> None:
        """Lay out the view of a window."""
        self.exposure = exposure
        self.orientation = exposure.orientation
        self.radius = radius
        self.cx = x0 + radius
        self.x0, self.x1 = x0, x0 + 2 * radius
        self.top = top
        self.base = top + radius

    def project(self, azimuth: float, elevation: float) -> XY:
        """Position of a direction in the picture."""
        e = min(max(elevation, 0.0), 90.0)
        dx, dy, dz = direction(_relative(azimuth, self.orientation), e)
        return (
            self.cx + self.radius * dx / (1 + dy),
            self.base - self.radius * dz / (1 + dy),
        )

    def _poly(self, points: Iterable[Sun]) -> str:
        return pts(self.project(a, e) for a, e in points)

    def _meridian(self, azimuth: float, e0: float, e1: float) -> list[Sun]:
        """Points from elevation e0 to e1 at one azimuth (a circle arc here)."""
        return [(azimuth, e) for e in frange(e0, e1, 2)]

    def _circle(self, elevation: float, a: float, b: float) -> list[Sun]:
        """Points at one elevation from azimuth a to b."""
        return [(az, elevation) for az in frange(a, b, 1)]

    def inside(self, sun: Sun) -> bool:
        """Is this direction in the picture: above the horizon, in front of the wall?"""
        azimuth, elevation = sun
        return elevation > 0 and abs(_relative(azimuth, self.orientation)) <= 90

    def _dome(self) -> list[Sun]:
        """The outline of the picture: the horizon and the wall plane."""
        left, right = self.orientation - 90, self.orientation + 90
        return [
            *self._circle(0, left, right),
            *self._meridian(right, 0, 90),
            *self._meridian(left, 90, 0),
        ]

    def scene(self, under: Sequence[str] = ()) -> list[str]:
        """Sky, elevation circles, obstacles, walls and the rim.

        `under` goes between the sky and the obstacles.
        """
        o = self.orientation
        left, right = o - 90, o + 90
        dome = self._dome()
        parts = [tag("polygon", "sky", points=self._poly(dome)), *under]
        for el in (30, 60):
            parts.append(
                tag(
                    "polyline",
                    "circle",
                    points=self._poly(self._circle(el, left, right)),
                )
            )
        fills: list[str] = []
        edges: list[str] = []
        pieces = _pieces(self.exposure, MAX_FISHEYE)
        for side in ("below", "above"):
            for a, b, i in pieces:
                limit = getattr(self.exposure.openings[i], side)
                if limit is None:
                    continue
                step = 0.25 if isinstance(limit, Horizon) else 0.5
                rim = [(az, limit.elevation_at(az)) for az in frange(a, b, step)]
                end = 90.0 if side == "below" else 0.0
                outline = [
                    *rim,
                    *self._meridian(b, rim[-1][1], end),
                    *self._meridian(a, end, rim[0][1]),
                ]
                c = "top" if side == "below" else "low"
                fills.append(
                    tag("polygon", c, style="stroke:none", points=self._poly(outline))
                )
                edges.append(
                    tag("polyline", c, style="fill:none", points=self._poly(rim))
                )
        parts += fills + edges
        for a, b in _gaps(pieces, o, MAX_FISHEYE):
            if b - a > 0.01:
                wall = [
                    *self._circle(0, a, b),
                    *self._meridian(b, 0, 90),
                    *self._meridian(a, 90, 0),
                ]
                parts.append(tag("polygon", "wall", points=self._poly(wall)))
        parts.append(tag("polygon", "frame", points=self._poly(dome)))
        return parts

    def scales(self) -> list[str]:
        """Elevation straight out, opening boundaries with their azimuths."""
        o, base = self.orientation, self.base
        parts = [tag("polyline", "out", points=self._poly(self._meridian(o, 0, 90)))]
        for el in range(10, 90, 10):
            px, py = self.project(o, el)
            parts.append(tag("line", "tick", x1=px - 4, y1=py, x2=px + 4, y2=py))
            parts.append(text(px + 7, py + 4, f"{el}°", "muted", font_size="11"))
        last_x = -1e9
        for az in _boundaries(self.exposure, MAX_FISHEYE):
            parts.append(
                tag("polyline", "sect", points=self._poly(self._meridian(az, 0, 90)))
            )
            px, _ = self.project(az, 0)
            # stagger labels that would overlap
            row = 1 if px - last_x < 34 else 0
            last_x = px if row == 0 else last_x
            parts.append(
                text(
                    px,
                    base + 18 + 14 * row,
                    f"{az % 360:g}°",
                    "mono fg",
                    text_anchor="middle",
                )
            )
        for a, b, i in _pieces(self.exposure, MAX_FISHEYE):
            mx, my = self.project((a + b) / 2, 0)
            parts.append(
                text(
                    mx,
                    my - 6,
                    str(i + 1),
                    "fg",
                    text_anchor="middle",
                    font_weight="600",
                )
            )
        parts.append(
            text(
                self.cx,
                base + 50,
                "azimuth at the horizon · numbers: openings",
                "muted",
                text_anchor="middle",
                font_size="12",
            )
        )
        return parts

    def sun_path(self, path: Sequence[Sun]) -> list[str]:
        """A sun path: dashed, thick while the sun shines in."""
        parts = []
        for cls, keep in (
            ("path", self.inside),
            ("pathlit", lambda p: self.inside(p) and self.exposure.is_sunlit(*p)),
        ):
            for run in runs(path, keep):
                parts.append(tag("polyline", cls, points=self._poly(run)))
        return parts

    def year(
        self,
        year: Sequence[YearPath],
        hours: Iterable[HourMark] = (),
        sun: Sun | None = None,
    ) -> tuple[list[str], list[str], list[str]]:
        """The year's sun paths: (the band, the lines), see year_layer.

        Labels of lines that leave through the rim go outside it.
        """

        def within(_p: XY) -> bool:
            return True  # the runs are in the picture

        def place(p: XY) -> tuple[float, float, str, bool]:
            px, py = p
            right = px >= self.cx
            if math.hypot(px - self.cx, py - self.base) >= self.radius - 0.5:
                return (
                    (px + 5, py + 4, "start", True)
                    if right
                    else (
                        px - 5,
                        py + 4,
                        "end",
                        True,
                    )
                )
            return (
                (px - 4, py - 4, "end", False)
                if right
                else (
                    px + 4,
                    py - 4,
                    "start",
                    False,
                )
            )

        band = _clip_strip(_year_band(year), self.orientation, MAX_FISHEYE)
        lines = [
            (
                label,
                [[self.project(*p) for p in run] for run in runs(path, self.inside)],
            )
            for label, path in year
        ]
        return year_layer(
            tag("polygon", "", points=self._poly(self._dome())),
            [[self.project(*p) for p in part] for part in band],
            lines,
            within,
            place,
            _today_boxes(
                [self.project(*s) for _label, s in hours if self.inside(s)],
                self.project(*sun) if sun and self.inside(sun) else None,
            ),
        )

    def sun(self, sun: Sun) -> list[str]:
        """The sun now, if it's in the picture."""
        if not self.inside(sun):
            return []
        cx, cy = self.project(*sun)
        return [tag("circle", "sun", cx=cx, cy=cy, r=9)]

    def hours(self, marks: Iterable[HourMark]) -> list[str]:
        """The sun at each full hour."""
        return hour_marks(marks, self.inside, self.project)


# --------------------------------------------------------------------------
# Sky chart: azimuth x elevation


class SkyChart:
    """Coordinates and drawing of the limits on an azimuth/elevation chart."""

    def __init__(
        self,
        exposure: SunExposure,
        *,
        el_max: float = 70,
        x0: float = 60,
        top: float = 70,
        width: float = 640,
        height: float = 300,
    ) -> None:
        """Lay out the chart, from just before the first boundary to after the last.

        The boundaries may lie outside 0..360 (a view across north); the chart
        keeps them as they are, and turns the sun's azimuths to match. It's
        at most a full circle wide, without margins for a view all round.
        """
        self.exposure = exposure
        bounds = _bounds(exposure)
        if bounds[-1] - bounds[0] + 2 * MARGIN > 360:
            self.az_min = bounds[0] - (360 - (bounds[-1] - bounds[0])) / 2
            self.az_max = self.az_min + 360
        else:
            self.az_min, self.az_max = bounds[0] - MARGIN, bounds[-1] + MARGIN
        self.el_max = el_max
        self.x0, self.x1 = x0, x0 + width
        self.top, self.base = top, top + height

    def x(self, azimuth: float) -> float:
        """Horizontal position of an azimuth."""
        f = (azimuth - self.az_min) / (self.az_max - self.az_min)
        return self.x0 + f * (self.x1 - self.x0)

    def y(self, elevation: float) -> float:
        """Vertical position of an elevation, clipped to the chart."""
        e = min(max(elevation, 0.0), self.el_max)
        return self.base - e / self.el_max * (self.base - self.top)

    def _line(self, points: Iterable[Sun], cls: str) -> str:
        xy = ((self.x(a), self.y(e)) for a, e in points)
        return f'<polyline class="{cls}" points="{pts(xy)}"/>'

    def turn(self, sun: Sun) -> Sun:
        """The sun with its azimuth turned into the chart's 360° from az_min."""
        azimuth, elevation = sun
        return self.az_min + (azimuth - self.az_min) % 360, elevation

    def _sun_runs(self, path: Sequence[Sun], keep: Callable[[Sun], bool]):
        """Runs of the turned path where keep is true, cut where it jumps a turn."""
        out: list[list[Sun]] = []
        for run in runs(path, keep):
            turned = [self.turn(p) for p in run]
            start = 0
            for i in range(1, len(turned)):
                if abs(turned[i][0] - turned[i - 1][0]) > 180:
                    out.append(turned[start:i])
                    start = i
            out.append(turned[start:])
        return out

    def _open_sky(self) -> list[list[XY]]:
        """Each opening's open sky, between its limits, as a polygon."""
        out = []
        for a, b, i in _spans(self.exposure):
            opening = self.exposure.openings[i]
            azs = frange(a, b, 0.5)
            lo = [
                opening.above.elevation_at(az) if opening.above else 0.0 for az in azs
            ]
            # where the obstacle above reaches below the one beneath (e.g. a
            # sensor under the eaves), the sky is closed: no area there
            hi = [
                max(lo_az, opening.below.elevation_at(az) if opening.below else 90.0)
                for az, lo_az in zip(azs, lo, strict=True)
            ]
            poly = [
                *zip(azs, lo, strict=True),
                *reversed(list(zip(azs, hi, strict=True))),
            ]
            out.append([(self.x(az), self.y(e)) for az, e in poly])
        return out

    def scene(self, under: Sequence[str] = ()) -> list[str]:
        """Open sky, grid, walls, limits and opening boundaries.

        The open sky is coloured like the sky in the views; `under` goes
        right on it, under the grid.
        """
        x0, x1, top, base = self.x0, self.x1, self.top, self.base
        parts: list[str] = [
            tag("polygon", "lit", points=pts(sky)) for sky in self._open_sky()
        ]
        parts += under
        for el in range(0, int(self.el_max) + 1, 10):
            parts.append(
                f'<line class="grid" x1="{x0:.1f}" y1="{self.y(el):.1f}" '
                f'x2="{x1:.1f}" y2="{self.y(el):.1f}"/>'
            )
            parts.append(
                text(x0 - 8, self.y(el) + 4, f"{el}°", "muted", text_anchor="end")
            )
        step = 30 if self.az_max - self.az_min > 150 else 10
        for az in range(
            math.ceil(self.az_min / step) * step, int(self.az_max) + 1, step
        ):
            parts.append(
                f'<line class="grid" x1="{self.x(az):.1f}" y1="{base:.1f}" '
                f'x2="{self.x(az):.1f}" y2="{top:.1f}"/>'
            )
        parts.append(tag("line", "axis", x1=x0, y1=base, x2=x1, y2=base))
        parts.append(
            text(
                x0 - 44,
                (top + base) / 2,
                "elevation",
                "muted",
                text_anchor="middle",
                transform=f"rotate(-90 {x0 - 44:.1f} {(top + base) / 2:.1f})",
            )
        )
        bounds = _bounds(self.exposure)
        for a, b in ((self.az_min, bounds[0]), (bounds[-1], self.az_max)):
            if b > a:
                parts.append(
                    f'<rect class="never" x="{self.x(a):.1f}" y="{top:.1f}" '
                    f'width="{self.x(b) - self.x(a):.1f}" height="{base - top:.1f}"/>'
                )
        for a, b, i in _spans(self.exposure):
            opening = self.exposure.openings[i]
            azs = frange(a, b, 0.5)
            for limit in (opening.above, opening.below):
                if limit:
                    parts.append(
                        self._line(
                            [(az, limit.elevation_at(az)) for az in azs], "limit"
                        )
                    )
        for i, az in enumerate(bounds):
            parts.append(
                f'<line class="sect" x1="{self.x(az):.1f}" y1="{base:.1f}" '
                f'x2="{self.x(az):.1f}" y2="{top - 6:.1f}"/>'
            )
            parts.append(
                text(
                    self.x(az),
                    base + 18 + 14 * (i % 2),
                    f"{az % 360:g}°",
                    "mono fg",
                    text_anchor="middle",
                )
            )
        return parts

    def inside(self, sun: Sun) -> bool:
        """Is this direction on the chart?"""
        azimuth, elevation = self.turn(sun)
        return 0 < elevation <= self.el_max and azimuth <= self.az_max

    def sun_path(self, path: Sequence[Sun]) -> list[str]:
        """A sun path: dashed, thick while the sun shines in."""
        parts = [self._line(run, "path") for run in self._sun_runs(path, self.inside)]
        parts += [
            self._line(run, "pathlit")
            for run in self._sun_runs(
                path, lambda p: self.inside(p) and self.exposure.is_sunlit(*p)
            )
        ]
        return parts

    def hours(self, marks: Iterable[HourMark]) -> list[str]:
        """The sun at each full hour."""
        return hour_marks(
            marks, self.inside, lambda a, e: (self.x(self.turn((a, e))[0]), self.y(e))
        )

    def year(
        self,
        year: Sequence[YearPath],
        hours: Iterable[HourMark] = (),
        sun: Sun | None = None,
    ) -> tuple[list[str], list[str], list[str]]:
        """The year's sun paths: (the band, the lines), see year_layer.

        No band where it would have to be cut at the chart's ends (it jumps
        a turn).
        """

        def project(p: Sun) -> XY:
            return self.x(p[0]), self.y(p[1])

        band = [self.turn(p) for p in _year_band(year)]
        if any(abs(b[0] - a[0]) > 180 for a, b in pairwise(band)):
            band = []
        lines = [
            (
                label,
                [
                    [project(p) for p in run]
                    for run in self._sun_runs(path, lambda p: p[1] > 0)
                ],
            )
            for label, path in year
        ]
        clip = tag(
            "rect",
            "",
            x=self.x0,
            y=self.top,
            width=self.x1 - self.x0,
            height=self.base - self.top,
        )

        def within(_p: XY) -> bool:
            return True  # the runs are on the chart

        def place(p: XY) -> tuple[float, float, str, bool]:
            px, py = p
            if px > (self.x0 + self.x1) / 2:
                return px - 4, min(py, self.base) - 4, "end", False
            return px + 4, min(py, self.base) - 4, "start", False

        return year_layer(
            clip,
            [[project(p) for p in band]] if band else [],
            lines,
            within,
            place,
            _today_boxes(
                [project(self.turn(s)) for _label, s in hours if self.inside(s)],
                project(self.turn(sun)) if sun and self.inside(sun) else None,
            ),
            band_clip="".join(
                tag("polygon", "", points=pts(sky)) for sky in self._open_sky()
            ),
        )

    def sun(self, sun: Sun) -> list[str]:
        """The sun now, if it's above the horizon and on the chart."""
        if not self.inside(sun):
            return []
        azimuth, elevation = self.turn(sun)
        return [tag("circle", "sun", cx=self.x(azimuth), cy=self.y(elevation), r=9)]


# --------------------------------------------------------------------------
# The preview image


def render(
    exposure: SunExposure,
    name: str,
    *,
    wide: bool = False,
    path: Sequence[Sun] = (),
    hours: Sequence[HourMark] = (),
    sun: Sun | None = None,
    caption: str = "",
    compact: bool = False,
    year: Sequence[YearPath] = (),
) -> str:
    """A preview of a window as SVG: its view with today's sun.

    - wide: the fisheye view (up to the wall plane) instead of the flat one
      (up to MAX_VIEW to either side); a sky chart if the openings reach
      behind the wall plane
    - path: today's sun positions, in time order
    - hours: the sun at each full hour, with its label
    - sun: the sun's position now
    - caption: shown under the title, e.g. the time of the picture
    - compact: only the name as the title and the caption in small print, no
      legend (for the live images; the docs' pictures explain themselves)
    - year: the year's sun paths, lowest to highest (or the other way round),
      each with its label, e.g. one day in each month
    """
    parts: list[str] = []
    # The compact header has one line less
    shift = 18 if compact else 0
    picture: WindowView | FisheyeView | SkyChart
    if wide and WindowView.reach(exposure) > MAX_FISHEYE:
        everything = [*path, *(p for _label, day in year for p in day)]
        el_max = max([60.0, *(e + 5 for _a, e in everything)])
        picture = SkyChart(
            exposure, top=112 - shift, el_max=min(90.0, math.ceil(el_max / 10) * 10)
        )
        under, over, labels = picture.year(year, hours, sun) if year else ([], [], [])
        parts += picture.scene(under=under)
        parts += over
        kind = "Sky chart (azimuth × elevation)"
        bottom = picture.base + 40
    elif wide:
        picture = FisheyeView(exposure, top=96 - shift)
        under, over, labels = picture.year(year, hours, sun) if year else ([], [], [])
        parts += picture.scene(under=under)
        parts += over
        parts += picture.scales()
        kind = "View out of the window (wide angle)"
        bottom = picture.base + 56
    else:
        picture = WindowView(exposure, top=112 - shift)
        under, over, labels = picture.year(year, hours, sun) if year else ([], [], [])
        parts += picture.scene(under=under)
        parts += picture.elevation_lines()
        parts += over
        parts += picture.scales()
        kind = "View out of the window"
        bottom = picture.base + 34
    parts += picture.sun_path(path)
    parts += picture.hours(hours)
    if sun is not None:
        parts += picture.sun(sun)
    parts += labels
    # room for the year's labels outside on the right
    width = picture.x1 + (64 if year and not isinstance(picture, SkyChart) else 30)
    if compact:
        parts.append(text(16, 24, name, "fg", font_weight="600", font_size="15"))
        parts.append(text(16, 42, caption, "muted", font_size="12"))
        return svg(width, bottom + 10, f"{name}: {kind}", "", parts)
    parts.append(
        text(16, 24, f"{name}: {kind}", "fg", font_weight="600", font_size="15")
    )
    legend = (
        (
            "dashed: today's sun path · thick: shines in if clear · dot: now"
            " · thin: the path in each month · pale: where it passes in a year"
        )
        if year
        else (
            "dashed: today's sun path, with the full hours"
            " · thick: the sun shines in under a clear sky · big dot: the sun now"
        )
    )
    parts.append(text(16, 44, caption or legend, "muted"))
    if caption:
        parts.append(text(16, 62, legend, "muted", font_size="12"))
    if sun is not None and sun[1] <= 0:
        parts.append(
            text(width - 16, 24, "sun below the horizon", "muted", text_anchor="end")
        )
    return svg(width, bottom + 10, f"{name}: {kind}", "", parts)
