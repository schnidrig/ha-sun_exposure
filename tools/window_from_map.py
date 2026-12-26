# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "rasterio", "pyyaml", "astral>=2.2", "cairosvg"]
# ///
"""Generate sun_exposure windows from map data and house plans.

    uv run tools/window_from_map.py house.yaml [--out DIR] [--only NAME ...]

A house file describes the building and its windows (see
tools/house_example.yaml); the tool writes, for each window, the YAML for
"Enter as YAML" and the two preview images (as SVG, and as PNG if cairosvg
works on this machine).

Where the numbers come from:

- What blocks the sun from below (other houses, trees, hills):
  - In Switzerland, open swisstopo data, downloaded: near the house (default
    400 m) the swissSURFACE3D raster, the 0.5 m lidar surface model with
    buildings and trees, over the swissALTI3D terrain; further out (default
    25 km) the terrain along one profile per degree from the geo.admin.ch
    profile service, with earth curvature and refraction.
  - Elsewhere, a lidar surface and terrain model you downloaded (GeoTIFF, any
    projected coordinate system), and the PVGIS terrain horizon for the hills.
  - Without lidar, only the PVGIS horizon.
  - On top of any of these: horizon points you measured.
  The rasters are resampled to a grid around the house with true north up.
- What blocks it from above (the own roof, a balcony): a simple model of the
  own building. Lidar sees the roof, but not what's under it, so the building
  is removed from the lidar and modelled instead: a gable or flat roof over a
  rectangle of walls, plus slabs (balconies, canopies). For a gable roof, the
  direction, pitch, ridge height and how far the roof reaches can come from
  the lidar ("auto"); wall sizes, slabs and windows come from the plans.

For windows in a wall it also writes the heights: glass and sill from the
house file, and for each edge from above that the own building makes, its
distance from the glass (from how differently the edge is seen from the
bottom and from the top of the glass).

A window isn't a point: each one is computed for a grid of points across its
glass, and is on while the sun reaches any part of it ("take the worst case" in
docs/measuring.md).

The limits are then fitted with the shapes the integration knows (horizons,
horizontal and inclined edges), one opening per piece, within `tolerance`
degrees. Below and above the sun's yearly range at an azimuth, the exact
value doesn't matter, which keeps the number of openings small. Azimuths the
sun never reaches (such as north) are fitted loosely, `SUNLESS_SLACK` times
the tolerance: they don't change when a window is sunlit, but the previews
draw them. Compare each preview with the real view.

The output only depends on the house file and the data: pin the swisstopo
data years in the file (`data:`) to get the same files on every run (the
downloads, including the PVGIS horizon, are cached).
"""

from __future__ import annotations

import argparse
import dataclasses
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
import glob
import importlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import types
from typing import Any
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

import astral
import astral.sun
import numpy as np
import yaml

STAC = "https://data.geo.admin.ch/api/stac/v1/collections"
PROFILE = "https://api3.geo.admin.ch/rest/services/profile.json"
PVGIS = "https://re.jrc.ec.europa.eu/api/v5_3/printhorizon"
SURFACE = "ch.swisstopo.swisssurface3d-raster"
TERRAIN = "ch.swisstopo.swissalti3d"
RES = 0.5
EARTH = 6371000.0
REFRACTION = 0.13
STEP = 0.25  # azimuth step, degrees
MAX_SUN_GAP = 15.0  # degrees of azimuth: wider gaps in the sun's path are real
SUNLESS_SLACK = 4.0  # where the sun never is: this many times the tolerance
# a horizon or an edge parallel to the wall is kept over a tilted line that
# reaches further, if it covers at least this share of the line's piece
SIMPLE_SHARE = 0.75
SIMPLE = ("horizon", "hline")
INTEGRATION = Path(__file__).parent.parent / "custom_components/sun_exposure"


# --- coordinates -------------------------------------------------------------


def wgs84_to_lv95(lat: float, lon: float) -> tuple[float, float]:
    """swisstopo's approximate formulas (about 1 m)."""
    p = (lat * 3600 - 169028.66) / 10000
    q = (lon * 3600 - 26782.5) / 10000
    e = 2600072.37 + 211455.93 * q - 10938.51 * q * p - 0.36 * q * p * p - 44.54 * q**3
    n = (
        1200147.07
        + 308807.95 * p
        + 3745.25 * q * q
        + 76.63 * p * p
        - 194.56 * q * q * p
        + 119.79 * p**3
    )
    return e, n


def lv95_to_wgs84(e: float, n: float) -> tuple[float, float]:
    y, x = (e - 2600000) / 1e6, (n - 1200000) / 1e6
    lon = (
        2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y**3
    )
    lat = (
        16.9023892
        + 3.238272 * x
        - 0.270978 * y * y
        - 0.002528 * x * x
        - 0.0447 * y * y * x
        - 0.0140 * x**3
    )
    return lat * 100 / 36, lon * 100 / 36


def unit(azimuth: float) -> np.ndarray:
    """Horizontal unit vector (east, north) towards an azimuth."""
    t = math.radians(azimuth)
    return np.array([math.sin(t), math.cos(t)])


# --- swisstopo data ----------------------------------------------------------


def fetch_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def tiles(
    collection: str, e: float, n: float, radius: float, cache: Path, year: int | None
) -> tuple[list[Path], list[str]]:
    """Download (once) the 0.5 m tiles covering the square around e/n.

    The newest of each tile, or the given year. Returns the files and the
    years used.
    """
    lat0, lon0 = lv95_to_wgs84(e - radius, n - radius)
    lat1, lon1 = lv95_to_wgs84(e + radius, n + radius)
    url = f"{STAC}/{collection}/items?bbox={lon0},{lat0},{lon1},{lat1}&limit=100"
    chosen: dict[str, tuple[str, str]] = {}
    while url:
        page = fetch_json(url)
        for item in page["features"]:
            # ids like swisssurface3d-raster_2020_2655-1250
            _, item_year, tile = item["id"].rsplit("_", 2)
            if year is not None and item_year != str(year):
                continue
            for asset in item["assets"].values():
                href = asset["href"]
                if href.endswith("_0.5_2056_5728.tif") and (
                    tile not in chosen or chosen[tile][0] < item_year
                ):
                    chosen[tile] = (item_year, href)
        url = next(
            (li["href"] for li in page.get("links", []) if li["rel"] == "next"), None
        )
    if not chosen:
        raise SystemExit(f"no {collection} data here (outside Switzerland? year?)")
    cache.mkdir(parents=True, exist_ok=True)
    paths = []
    for _year, href in chosen.values():
        path = cache / href.rsplit("/", 1)[1]
        if not path.exists():
            print(f"downloading {path.name}", file=sys.stderr)
            tmp = path.with_suffix(".part")
            urllib.request.urlretrieve(href, tmp)
            tmp.rename(path)
        paths.append(path)
    return paths, sorted({y for y, _ in chosen.values()})


@dataclass
class Grid:
    """A raster in its own (projected) coordinates, read in local ones.

    The raster: x0, y1 (its left and top edge) and the pixel size `res`, in
    the file's coordinate system. Local coordinates (e, n) are metres east and
    north from `centre` (a point in the file's system), with true north up:
    `north` is the grid azimuth of true north there (the grid's meridian
    convergence; up to 2° in LV95, more in UTM). Within a few hundred metres,
    the rotation is all that differs; the raster itself isn't resampled.
    """

    data: np.ndarray
    x0: float
    y1: float
    res: float = RES
    centre: tuple[float, float] = (0.0, 0.0)
    north: float = 0.0

    def native(self, e, n):
        """Local to the file's coordinates."""
        g = math.radians(self.north)
        cos, sin = math.cos(g), math.sin(g)
        return self.centre[0] + e * cos + n * sin, self.centre[1] - e * sin + n * cos

    def local(self, x, y):
        """The file's coordinates to local."""
        g = math.radians(self.north)
        cos, sin = math.cos(g), math.sin(g)
        dx, dy = x - self.centre[0], y - self.centre[1]
        return dx * cos - dy * sin, dx * sin + dy * cos

    def pixels(self, rows, cols):
        """Local coordinates of pixel centres."""
        return self.local(
            self.x0 + (cols + 0.5) * self.res, self.y1 - (rows + 0.5) * self.res
        )

    def rc(self, e, n):
        x, y = self.native(e, n)
        return (self.y1 - y) / self.res - 0.5, (x - self.x0) / self.res - 0.5

    def at(self, e, n):
        r, c = self.rc(np.asarray(e, float), np.asarray(n, float))
        return bilinear(self.data, r, c)


def far_profiles(
    e: float, n: float, azimuths: np.ndarray, d0: float, d1: float, cache: Path
) -> dict[float, np.ndarray]:
    """Terrain (distance, height) from d0 to d1 metres, one profile per azimuth."""
    path = cache / "profiles.json"
    store = json.loads(path.read_text()) if path.exists() else {}
    result = {}
    todo = [
        az
        for az in azimuths
        if f"{e:.0f},{n:.0f},{az:.1f},{d0:.0f},{d1:.0f}" not in store
    ]
    if todo:
        print(f"fetching {len(todo)} terrain profiles (once)", file=sys.stderr)
    for az in azimuths:
        key = f"{e:.0f},{n:.0f},{az:.1f},{d0:.0f},{d1:.0f}"
        if key not in store:
            line = [list(np.array([e, n]) + d * unit(az)) for d in (d0, d1)]
            query = urllib.parse.urlencode(
                {
                    "geom": json.dumps({"type": "LineString", "coordinates": line}),
                    "sr": 2056,
                    "nb_points": 1000,
                }
            )
            points = fetch_json(f"{PROFILE}?{query}")
            store[key] = [
                [p["dist"] + d0, p["alts"]["COMB"]]
                for p in points
                if p["alts"]["COMB"] is not None
            ]
            path.write_text(json.dumps(store))
        result[az] = np.array(store[key])
    return result


def read_grid(paths: list[Path], lat: float, lon: float, radius: float) -> Grid:
    """The square around (lat, lon) from raster files (one or more tiles in
    the same projected coordinate system), centred there, true north up.
    """
    import rasterio  # noqa: PLC0415  (heavy; not needed by the tests)
    from rasterio.warp import transform  # noqa: PLC0415
    from rasterio.windows import from_bounds  # noqa: PLC0415

    with rasterio.open(paths[0]) as src:
        crs, res = src.crs, abs(src.res[0])
    if crs is None or not crs.is_projected:
        raise SystemExit(f"{paths[0].name}: needs a projected coordinate system")
    xs, ys = transform("EPSG:4326", crs, [lon, lon], [lat, lat + 0.001])
    north = math.degrees(math.atan2(xs[1] - xs[0], ys[1] - ys[0]))
    cx, cy = xs[0], ys[0]
    reach = radius * 1.05  # the square turned by `north` still fits
    x0 = math.floor((cx - reach) / res) * res
    y1 = math.ceil((cy + reach) / res) * res
    size = int(round(2 * reach / res)) + 2
    out = np.full((size, size), np.nan, np.float32)
    for path in paths:
        with rasterio.open(path) as src:
            if src.crs != crs or abs(abs(src.res[0]) - res) > 1e-6:
                raise SystemExit(
                    f"{path.name}: not like {paths[0].name} (system, size)"
                )
            b = src.bounds
            lx0, ly0 = max(b.left, x0), max(b.bottom, y1 - size * res)
            lx1, ly1 = min(b.right, x0 + size * res), min(b.top, y1)
            if lx0 >= lx1 or ly0 >= ly1:
                continue
            data = src.read(1, window=from_bounds(lx0, ly0, lx1, ly1, src.transform))
            if src.nodata is not None:
                data = np.where(data == src.nodata, np.nan, data)
            r, c = int(round((y1 - ly1) / res)), int(round((lx0 - x0) / res))
            out[r : r + data.shape[0], c : c + data.shape[1]] = data
    grid = Grid(out, x0, y1, res, (cx, cy), north)
    r, c = (int(round(v)) for v in grid.rc(0.0, 0.0))
    if not (0 <= r < size and 0 <= c < size) or np.isnan(out[r, c]):
        raise SystemExit(f"{paths[0].name}...: the files don't cover the location")
    missing = float(np.isnan(out).mean())
    if missing > 0.15:  # the corners outside the circle don't matter
        print(
            f"warning: the files cover only {1 - missing:.0%} of the {radius:.0f} m"
            " around the house; nothing blocks the sun where they don't",
            file=sys.stderr,
        )
    return grid


def local_files(value: str | list[str], base: Path) -> list[Path]:
    """`data: surface/terrain` as file names (wildcards allowed), relative to
    the house file.
    """
    paths = []
    for pattern in [value] if isinstance(value, str) else value:
        found = sorted(
            Path(p) for p in glob.glob(str(base / Path(pattern).expanduser()))
        )
        if not found:
            raise SystemExit(f"data: no file {pattern}")
        paths += found
    return paths


def pvgis_horizon(lat: float, lon: float, cache: Path) -> tuple[np.ndarray, np.ndarray]:
    """The terrain horizon from PVGIS (EU JRC): (azimuths, elevations), 7.5° steps.

    From a 90 m terrain model: hills and mountains, not houses or trees.
    """
    path = cache / f"pvgis_{lat:.4f}_{lon:.4f}.json"
    if not path.exists():
        print("fetching the PVGIS horizon (once)", file=sys.stderr)
        query = urllib.parse.urlencode({"lat": lat, "lon": lon, "outputformat": "json"})
        cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(fetch_json(f"{PVGIS}?{query}")))
    profile = json.loads(path.read_text())["outputs"]["horizon_profile"]
    # PVGIS: 0 = south, -90 = east
    az = np.array([(p["A"] + 180) % 360 for p in profile])
    el = np.array([p["H_hor"] for p in profile], float)
    order = np.argsort(az)
    return az[order], el[order]


def measured(points: list[dict], az: np.ndarray) -> np.ndarray:
    """A horizon measured as points (azimuth, elevation), straight between
    them; nothing (-90°) outside their range. Points and azimuths may lie
    outside 0..360 (a view across north): whole turns are tried both ways.
    """
    pts = sorted((float(p["azimuth"]), float(p["elevation"])) for p in points)
    if len(pts) < 2:
        raise SystemExit("horizon: needs at least two points")
    a, e = np.array(pts).T
    out = np.full(len(az), -90.0)
    for turn in (-360.0, 0.0, 360.0):
        at = az + turn
        inside = (at >= a[0]) & (at <= a[-1])
        out = np.where(inside, np.maximum(out, np.interp(at, a, e)), out)
    return out


# --- horizon -------------------------------------------------------------------


def bilinear(a: np.ndarray, r: np.ndarray, c: np.ndarray) -> np.ndarray:
    r0 = np.clip(np.floor(r).astype(int), 0, a.shape[0] - 2)
    c0 = np.clip(np.floor(c).astype(int), 0, a.shape[1] - 2)
    fr, fc = r - r0, c - c0
    return (
        a[r0, c0] * (1 - fr) * (1 - fc)
        + a[r0 + 1, c0] * fr * (1 - fc)
        + a[r0, c0 + 1] * (1 - fr) * fc
        + a[r0 + 1, c0 + 1] * fr * fc
    )


def drop(d: np.ndarray) -> np.ndarray:
    """How far the earth (with refraction) falls away below the horizontal."""
    return d * d / (2 * EARTH) * (1 - REFRACTION)


def near_horizon(surface: Grid, e, n, z, azimuths, radius, start=0.3, step=0.25):
    """Highest elevation angle of the surface from (e, n, z), per azimuth."""
    d = np.arange(start, radius, step)
    out = np.empty(len(azimuths))
    for i, az in enumerate(azimuths):
        u = unit(az)
        h = surface.at(e + d * u[0], n + d * u[1]) - drop(d)
        out[i] = np.nanmax(np.degrees(np.arctan2(h - z, d)))
    return out


def far_horizon(profiles, z, azimuths):
    out = []
    for az in azimuths:
        d, h = profiles[az][:, 0], profiles[az][:, 1] - drop(profiles[az][:, 0])
        out.append(np.degrees(np.arctan2(h - z, d)).max())
    return np.array(out)


# --- the own building ------------------------------------------------------------


@dataclass
class Box:
    """Something overhead: a rectangle in building coordinates (u along the
    axis, v to its right), with the height of its underside (above the floor)
    as a function of v.
    """

    u0: float
    u1: float
    v0: float
    v1: float
    underside: Any  # v -> z
    only_above_eye: bool = False  # a slab blocks only from above


@dataclass
class Post:
    """Something upright: a rectangle in building coordinates from `bottom`
    to `top` (above the floor), e.g. a post holding up the roof.
    """

    u0: float
    u1: float
    v0: float
    v1: float
    bottom: float
    top: float


@dataclass
class Volume:
    """Something solid next to the house (a garage, a covered patio's roof, a
    wall): a rectangle in building coordinates, from `bottom` to `top`, both
    functions of `along(u, v)` (e.g. a gable roof), as in the house file.
    """

    name: str
    u0: float
    u1: float
    v0: float
    v1: float
    along: Any  # (u, v) -> position along the wall it's given from
    bottom: Any  # along -> z
    top: Any  # along -> z


VOLUME_STEP = 0.05  # metres between the points sampled along a ray in a volume


@dataclass
class Building:
    """The own building: a frame, walls, and what's overhead.

    Building coordinates: u along `axis` (the ridge), v to its right
    (axis + 90°), both from `origin` (LV95), z above the floor.
    """

    origin: np.ndarray
    axis: float
    floor: float  # metres above sea
    walls: tuple[float, float, float, float]  # u0, u1, v0, v1 (outer faces)
    boxes: list[Box] = field(default_factory=list)
    posts: list[Post] = field(default_factory=list)
    volumes: list[Volume] = field(default_factory=list)
    footprint: tuple[float, float, float, float] | None = None  # removed from lidar
    pitch: float | None = None  # gable roof
    ridge: float | None = None  # top of the ridge above the floor

    def world(self, u: float, v: float) -> np.ndarray:
        return self.origin + u * unit(self.axis) + v * unit(self.axis + 90)

    def local(self, vec: np.ndarray) -> tuple[float, float]:
        return float(vec @ unit(self.axis)), float(vec @ unit(self.axis + 90))

    def wall(self, facing: float) -> tuple[float, str]:
        """The wall facing (about) this azimuth: its exact facing and side."""
        sides = {"+u": self.axis, "-u": self.axis + 180, "+v": self.axis + 90}
        sides["-v"] = self.axis + 270
        side, exact = min(
            sides.items(), key=lambda s: abs((s[1] - facing + 180) % 360 - 180)
        )
        return exact % 360, side

    def on_wall(self, side: str, s: float, depth: float) -> tuple[float, float]:
        """The point `s` along a wall from its centre (to the right looking
        out) and `depth` behind its outer face (negative: in front of it)."""
        wu0, wu1, wv0, wv1 = self.walls
        if side == "+u":
            return wu1 - depth, s
        if side == "-u":
            return wu0 + depth, -s
        if side == "+v":
            return (wu0 + wu1) / 2 - s, wv1 - depth
        return (wu0 + wu1) / 2 + s, wv0 + depth

    def upright(self, pu, pv, z, azimuths, walls=False):
        """What the posts (and, with `walls`, the walls) block, per azimuth:
        (lower, upper) limits, for an eye outside them.

        From below a post, it blocks everything above its bottom; otherwise
        everything below its top (under the roof, the roof blocks above that).
        A post the eye is inside of blocks nothing.
        """
        lower = np.full(len(azimuths), -90.0)
        upper = np.full(len(azimuths), 90.0)
        posts = list(self.posts)
        if walls:  # under the roof, the walls block all the way up
            posts.append(Post(*self.walls, -math.inf, math.inf))
        for i, az in enumerate(azimuths):
            du, dv = self.local(unit(az))
            for post in posts:
                hit = ray_box(pu, pv, du, dv, post.u0, post.u1, post.v0, post.v1)
                if not hit or hit[0] == 0.0:
                    continue
                t_in, t_out = hit
                if z < post.bottom:
                    el = math.degrees(math.atan2(post.bottom - z, t_out))
                    upper[i] = min(upper[i], el)
                else:
                    el = math.degrees(math.atan2(post.top - z, t_in))
                    lower[i] = max(lower[i], el)
        return lower, upper

    def solid(self, pu, pv, z, azimuths) -> list[tuple[np.ndarray, np.ndarray]]:
        """What each volume blocks, per azimuth: the elevations from `a` to
        `b` (a > b where the ray misses it). Sampled along the ray every
        VOLUME_STEP; a volume the eye is in blocks nothing (an eye under
        or over it is not in it).
        """
        rad = np.radians(np.asarray(azimuths, dtype=float) - self.axis)
        du, dv = np.cos(rad), np.sin(rad)
        out = []
        for vol in self.volumes:
            t_in = np.zeros(len(rad))
            t_out = np.full(len(rad), np.inf)
            for p, d, lo, hi in ((pu, du, vol.u0, vol.u1), (pv, dv, vol.v0, vol.v1)):
                with np.errstate(divide="ignore", invalid="ignore"):
                    ta, tb = (lo - p) / d, (hi - p) / d
                # parallel to this side: no limit inside the strip, a miss
                # outside it (both ends at +inf, so t_in stays above t_out)
                parallel = np.abs(d) < 1e-12
                inside = lo <= p <= hi
                ta = np.where(parallel, -np.inf if inside else np.inf, ta)
                tb = np.where(parallel, np.inf, tb)
                t_in = np.maximum(t_in, np.minimum(ta, tb))
                t_out = np.minimum(t_out, np.maximum(ta, tb))
            # an eye above or below it, within its outline (a table under a
            # patio roof), sees it from where it stands
            outline = vol.u0 <= pu <= vol.u1 and vol.v0 <= pv <= vol.v1
            here = vol.along(np.array(pu), np.array(pv))
            apart = outline and not (vol.bottom(here) <= z <= vol.top(here))
            hit = (t_out > t_in) & ((t_in > 0) | apart)
            a = np.full(len(rad), np.inf)
            b = np.full(len(rad), -np.inf)
            if hit.any():
                t_max = float(t_out[hit].max())
                t = np.arange(VOLUME_STEP / 2, t_max + VOLUME_STEP, VOLUME_STEP)
                t = np.clip(t[None, :], t_in[:, None], t_out[:, None])  # ends too
                inside = hit[:, None] & np.isfinite(t)
                u = pu + t * du[:, None]
                v = pv + t * dv[:, None]
                s = vol.along(u, v)
                low = np.degrees(np.arctan2(vol.bottom(s) - z, t))
                high = np.degrees(np.arctan2(vol.top(s) - z, t))
                a = np.where(hit, np.where(inside, low, np.inf).min(axis=1), a)
                b = np.where(hit, np.where(inside, high, -np.inf).max(axis=1), b)
                if apart:  # straight up (or down) it's there too
                    if z < vol.bottom(here):
                        b = np.where(hit, 90.0, b)
                    else:
                        a = np.where(hit, -90.0, a)
            out.append((a, b))
        return out

    def overhead(self, pu, pv, z, azimuths) -> np.ndarray:
        """Elevation above which the own building blocks the sun, per azimuth.

        For each box the ray passes under, the edge where it leaves the box
        decides: a sun higher than that edge hits the box's underside.
        """
        out = np.full(len(azimuths), 90.0)
        for i, az in enumerate(azimuths):
            du, dv = self.local(unit(az))
            for box in self.boxes:
                if box.only_above_eye and box.underside(0.0) <= z:
                    continue
                hit = ray_box(pu, pv, du, dv, box.u0, box.u1, box.v0, box.v1)
                if hit:
                    t = hit[1]
                    edge = box.underside(pv + t * dv)
                    out[i] = min(out[i], math.degrees(math.atan2(edge - z, t)))
        return out


def ray_box(pu, pv, du, dv, u0, u1, v0, v1):
    """Where a ray from (pu, pv) along (du, dv) is inside the rectangle:
    (t_in, t_out), or None if it misses. t_in is 0 if it starts inside.
    """
    t0, t1 = 0.0, math.inf
    for p, d, lo, hi in ((pu, du, u0, u1), (pv, dv, v0, v1)):
        if abs(d) < 1e-12:
            if not lo <= p <= hi:
                return None
            continue
        a, b = (lo - p) / d, (hi - p) / d
        t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
    return (t0, t1) if t1 > t0 else None


def fit_gable(dsm: Grid, dtm: Grid, e: float, n: float, axis: float | None):
    """The gable roof around (e, n) from the lidar.

    Returns its axis (ridge direction), a point on the ridge in the middle of
    the roof, the pitch, the ridge height (above sea), and how far the roof
    reaches from that point: along the ridge (u0, u1) and across (v0, v1).
    """
    from scipy import ndimage  # noqa: PLC0415  (heavy; not needed by the tests)

    height = dsm.data - dtm.data
    r, c = (int(round(x)) for x in dsm.rc(e, n))
    if not height[r, c] > 3:
        raise SystemExit("location: not on a roof (give a point on the ridge)")
    labels, _ = ndimage.label(height > 0.7 * height[r, c])  # upper roof: no gutters
    rows, cols = np.nonzero(labels == labels[r, c])
    x, y = dsm.pixels(rows, cols)
    z = dsm.data[rows, cols]
    xm, ym = x.mean(), y.mean()

    def best(angles):
        result = None
        for a in angles:
            s = (x - xm) * unit(a + 90)[0] + (y - ym) * unit(a + 90)[1]
            for s0 in np.arange(-1.5, 1.5, 0.05):
                m = np.c_[np.ones_like(s), -np.abs(s - s0)]
                coef = np.linalg.lstsq(m, z, rcond=None)[0]
                rms = float(np.sqrt(np.mean((m @ coef - z) ** 2)))
                if result is None or rms < result[0]:
                    result = (rms, a, s0, coef)
        return result

    if axis is None:
        coarse = best(np.arange(0, 180, 2.0))
        _, a, _, _ = best(np.arange(coarse[1] - 2, coarse[1] + 2.01, 0.1))
    else:
        a = axis
    _, a, s0, (ridge, slope) = best(np.arange(a - 0.2, a + 0.21, 0.05))
    centre = np.array([xm, ym]) + s0 * unit(a + 90)

    def edge(start: np.ndarray, direction: float, top) -> float:
        """Distance to where the roof ends: half its height above the ground."""
        for d in np.arange(0.0, 30.0, 0.05):
            p = start + d * unit(direction)
            ground = dtm.at(*p)
            half = 0.5 * (top(d) - ground)
            if half < 0.3 or dsm.at(*p) - ground < half:
                return float(d)
        raise SystemExit("couldn't find the edge of the roof")

    u0 = -edge(centre, a + 180, lambda d: ridge)
    u1 = edge(centre, a, lambda d: ridge)
    mid = centre + (u0 + u1) / 2 * unit(a)
    half = (u1 - u0) / 2
    across = {+1: [], -1: []}
    for u in np.linspace(-0.6 * half, 0.6 * half, 7):
        for sign in across:
            start = mid + u * unit(a)
            across[sign].append(edge(start, a + 90 * sign, lambda d: ridge - slope * d))
    v0, v1 = float(np.median(across[-1])), float(np.median(across[1]))
    if abs(v0 - v1) > 0.5:
        # usually something attached under the eaves (a garage roof)
        print(
            f"warning: the roof reaches {v0:.2f} and {v1:.2f} m across;"
            f" using {min(v0, v1):.2f} on both sides (set roof.eaves to override)",
            file=sys.stderr,
        )
        v0 = v1 = min(v0, v1)
    return dict(
        axis=a % 180,
        centre=mid,
        pitch=math.degrees(math.atan(slope)),
        ridge=float(ridge),
        u=(-half, half),
        v=(-v0, v1),
    )


def plain_gable(spec: dict, e: float, n: float, floor: float) -> dict:
    """A gable roof from the house file alone (no lidar): what fit_gable
    returns, centred on the location.
    """
    roof, walls = spec["roof"], spec["walls"]
    need = [k for k in ("pitch", "ridge", "eaves") if roof.get(k, "auto") == "auto"]
    if spec.get("axis", "auto") == "auto":
        need.insert(0, "axis")
    if need:
        raise SystemExit(f"without map data, give the roof's {', '.join(need)}")
    axis = float(spec["axis"])
    b = Building(np.array([e, n]), axis, floor, (0, 0, 0, 0))
    over = {"+u": None, "-u": None}
    for facing, value in roof.get("verges", {}).items():
        over[b.wall(float(facing))[1]] = float(value)
    if None in over.values():
        raise SystemExit("without map data, give the roof's verges on both gables")
    half = walls["length"] / 2
    eaves = walls["width"] / 2 + float(roof["eaves"])
    return dict(
        axis=axis % 360,
        centre=np.array([e, n]) + (over["+u"] - over["-u"]) / 2 * unit(axis),
        pitch=float(roof["pitch"]),
        ridge=floor + float(roof["ridge"]),
        u=(-half - (over["+u"] + over["-u"]) / 2, half + (over["+u"] + over["-u"]) / 2),
        v=(-eaves, eaves),
    )


def build_building(
    spec: dict, dsm: Grid | None, dtm: Grid | None, e: float, n: float, floor_of
):
    """The Building from the house file's `building` (lidar for 'auto')."""
    roof = spec.get("roof", {"type": "gable"})
    walls = spec["walls"]
    kind = roof.get("type", "gable")

    def given(key):
        value = roof.get(key, "auto")
        return None if value == "auto" else value

    if kind == "gable":
        axis = spec.get("axis", "auto")
        if dsm is None:
            fitted = plain_gable(spec, e, n, floor_of(e, n))
        else:
            fitted = fit_gable(dsm, dtm, e, n, None if axis == "auto" else float(axis))
        floor = floor_of(*fitted["centre"])
        pitch = given("pitch") if given("pitch") is not None else fitted["pitch"]
        ridge = (
            given("ridge") if given("ridge") is not None else fitted["ridge"] - floor
        )
        b = Building(fitted["centre"], fitted["axis"], floor, (0, 0, 0, 0))
        u0, u1 = fitted["u"]
        v0, v1 = fitted["v"]
        eaves = given("eaves")
        if eaves is not None:  # beyond the long walls
            v0, v1 = -walls["width"] / 2 - eaves, walls["width"] / 2 + eaves
        # the walls, under the roof: centred across, and along the axis as the
        # gable overhangs say (sharing any difference to the lidar equally).
        # With both verges given, the roof ends there: the lidar's edges are
        # blurred by its 0.5 m grid, and tend to lie a little further out.
        verges = roof.get("verges", {})
        over = {"+u": None, "-u": None}
        for facing, value in verges.items():
            over[b.wall(float(facing))[1]] = float(value)
        both_given = None not in over.values()
        length = walls["length"]
        free = (u1 - u0) - length
        if over["+u"] is None and over["-u"] is None:
            over["+u"] = over["-u"] = free / 2
        elif over["+u"] is None:
            over["+u"] = free - over["-u"]
        elif over["-u"] is None:
            over["-u"] = free - over["+u"]
        rest = (free - over["+u"] - over["-u"]) / 2
        wu0, wu1 = u0 + over["-u"] + rest, u1 - over["+u"] - rest
        if both_given:
            u0, u1 = wu0 - over["-u"], wu1 + over["+u"]
        b.walls = (wu0, wu1, -walls["width"] / 2, walls["width"] / 2)
        thickness = roof.get("thickness", 0.3)
        slope = math.tan(math.radians(pitch))
        b.pitch, b.ridge = pitch, ridge
        b.boxes.append(
            Box(u0, u1, v0, v1, lambda v: ridge - thickness - slope * abs(v))
        )
        b.footprint = (u0, u1, v0, v1)
        roof_text = (
            f"gable roof: axis {b.axis:.1f}°, pitch {pitch:.1f}°, ridge {ridge:.2f} m,"
            f" reaching {-u0:.2f}/{u1:.2f} m along and {-v0:.2f}/{v1:.2f} m across"
        )
    elif kind == "flat":
        if spec.get("axis", "auto") == "auto":
            raise SystemExit("building.axis: needed for a flat roof")
        centre = np.array([e, n])
        floor = floor_of(e, n)
        b = Building(centre, float(spec["axis"]) % 360, floor, (0, 0, 0, 0))
        hl, hw = walls["length"] / 2, walls["width"] / 2
        b.walls = (-hl, hl, -hw, hw)
        over = {"+u": 0.0, "-u": 0.0, "+v": 0.0, "-v": 0.0}
        for facing, value in roof.get("overhang", {}).items():
            over[b.wall(float(facing))[1]] = float(value)
        height = float(roof["height"])
        box = (-hl - over["-u"], hl + over["+u"], -hw - over["-v"], hw + over["+v"])
        b.boxes.append(Box(*box, lambda v: height))
        b.footprint = box
        roof_text = f"flat roof at {height:.2f} m"
    else:
        raise SystemExit(f"roof.type: {kind}? (gable or flat)")

    for slab in spec.get("slabs", []):
        b.boxes.append(slab_box(b, slab))
    for post in spec.get("posts", []):
        b.posts.append(place_post(b, post))
    for volume in spec.get("volumes", []):
        b.volumes.append(place_volume(b, volume))
    return b, roof_text


def profile(value, s0: float, s1: float):
    """A height along s0..s1: a number, [start, end] (straight between) or
    [start, middle, end] (a gable)."""
    if isinstance(value, (int, float)):
        return lambda s: np.full_like(np.asarray(s, dtype=float), float(value))
    values = [float(x) for x in value]
    if len(values) == 2:
        return lambda s: np.interp(s, [s0, s1], values)
    if len(values) == 3:
        return lambda s: np.interp(s, [s0, (s0 + s1) / 2, s1], values)
    raise SystemExit(f"volumes: a height is a number or 2 or 3 numbers, not {value}")


def place_volume(b: Building, spec: dict) -> Volume:
    """A volume given from a wall: `along` it (from, to; as a window's offset,
    and beyond the wall's ends), `out` from its face (from, to; negative:
    behind it), `bottom` and `top` (see profile, along `along`)."""
    _, side = b.wall(float(spec["facing"]))
    s0, s1 = (float(x) for x in spec["along"])
    o0, o1 = (float(x) for x in spec["out"])
    corners = [b.on_wall(side, s, -o) for s in (s0, s1) for o in (o0, o1)]
    us, vs = [c[0] for c in corners], [c[1] for c in corners]
    mid = (b.walls[0] + b.walls[1]) / 2
    along = {
        "+u": lambda u, v: v,
        "-u": lambda u, v: -v,
        "+v": lambda u, v: mid - u,
        "-v": lambda u, v: u - mid,
    }[side]
    return Volume(
        spec.get("name", "volume"),
        min(us),
        max(us),
        min(vs),
        max(vs),
        along,
        profile(spec.get("bottom", 0.0), s0, s1),
        profile(spec["top"], s0, s1),
    )


def merge_solid(
    lower, upper, solid, sun=None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Add what the volumes block to the limits: a blocked range that reaches
    the lower limit raises it, one that reaches the upper limit lowers it
    (repeated, as one may connect to the other).

    A range that floats between them (open sky above and below it, e.g. a
    patio roof seen from below) leaves two gaps, and the format has one per
    azimuth: the gap where the sun passes more (`sun`: its lowest and
    highest elevation per azimuth) stays, the other is closed; where the sun
    never is, or without `sun`, the lower gap stays. Returns the new limits
    and where the closed gap had sun too (some sun is lost there).
    """
    lower, upper = lower.copy(), upper.copy()

    def connect():
        for _ in range(len(solid) + 1):
            for a, b in solid:
                low = (a <= lower) & (b > lower)
                lower[low] = b[low]
                high = (b >= upper) & (a < upper)
                upper[high] = a[high]

    connect()
    lost = np.zeros(len(lower), dtype=bool)
    if sun is None:
        sun_lo = sun_hi = np.full(len(lower), np.nan)
    else:
        sun_lo, sun_hi = sun
    for a, b in solid:
        floating = (a > lower) & (b < upper) & (a < b)
        if not floating.any():
            continue
        with np.errstate(invalid="ignore"):
            below = np.clip(np.minimum(a, sun_hi) - np.maximum(lower, sun_lo), 0, None)
            above = np.clip(np.minimum(upper, sun_hi) - np.maximum(b, sun_lo), 0, None)
        below, above = np.nan_to_num(below), np.nan_to_num(above)
        keep_above = floating & (above > below)
        keep_below = floating & ~keep_above
        lost |= (keep_above & (below > 0)) | (keep_below & (above > 0))
        upper[keep_below] = a[keep_below]
        lower[keep_above] = b[keep_above]
        connect()
    return lower, upper, lost


def place_post(b: Building, spec: dict) -> Post:
    """A post in front of a wall: `offset` along it (as a window's), `out`
    from its face to the post's centre, a square of `size`, from `bottom` up
    to `top` (default: the underside of the roof above it)."""
    _, side = b.wall(float(spec["facing"]))
    pu, pv = b.on_wall(side, float(spec.get("offset", 0.0)), -float(spec["out"]))
    half = float(spec.get("size", 0.12)) / 2
    top = spec.get("top")
    if top is None:
        roofs = [
            x.underside(pv)
            for x in b.boxes
            if not x.only_above_eye and x.u0 <= pu <= x.u1 and x.v0 <= pv <= x.v1
        ]
        if not roofs:
            raise SystemExit("posts: no roof above this post; give its top")
        top = min(roofs)
    return Post(pu - half, pu + half, pv - half, pv + half, float(spec["bottom"]), top)


def slab_box(b: Building, slab: dict) -> Box:
    """A balcony or canopy in front of a wall."""
    _, side = b.wall(float(slab["facing"]))
    wu0, wu1, wv0, wv1 = b.walls
    depth, z = float(slab["depth"]), float(slab["underside"])
    # along the wall, from its centre, to the right looking out
    lo, hi = slab.get("from"), slab.get("to")
    if side in ("+u", "-u"):
        centre, right = 0.0, (1 if side == "+u" else -1)
        half = (wv1 - wv0) / 2
    else:
        centre, right = (wu0 + wu1) / 2, (-1 if side == "+v" else 1)
        half = (wu1 - wu0) / 2
    lo = -half if lo is None else float(lo)
    hi = half if hi is None else float(hi)
    a, c = sorted((centre + right * lo, centre + right * hi))
    if side == "+u":
        return Box(wu1, wu1 + depth, a, c, lambda v: z, True)
    if side == "-u":
        return Box(wu0 - depth, wu0, a, c, lambda v: z, True)
    if side == "+v":
        return Box(a, c, wv1, wv1 + depth, lambda v: z, True)
    return Box(a, c, wv0 - depth, wv0, lambda v: z, True)


def remove_footprint(
    b: Building, dsm: Grid, dtm: Grid, margin=0.5, volume_margin=0.3
) -> Grid:
    """The surface with the own roof, and the volumes, replaced by the
    terrain under them (they're modelled instead)."""
    rows, cols = np.mgrid[0 : dsm.data.shape[0], 0 : dsm.data.shape[1]]
    pe, pn = dsm.pixels(rows, cols)
    e, n = pe - b.origin[0], pn - b.origin[1]
    au, av = unit(b.axis), unit(b.axis + 90)
    u, v = e * au[0] + n * au[1], e * av[0] + n * av[1]
    rects = [(*b.footprint, margin)]
    rects += [(x.u0, x.u1, x.v0, x.v1, volume_margin) for x in b.volumes]
    inside = np.zeros(u.shape, dtype=bool)
    for u0, u1, v0, v1, m in rects:
        inside |= (u > u0 - m) & (u < u1 + m) & (v > v0 - m) & (v < v1 + m)
    out = dsm.data.copy()
    out[inside] = dtm.at(pe[inside], pn[inside])
    return dataclasses.replace(dsm, data=out)


# --- windows -----------------------------------------------------------------------


@dataclass
class Window:
    name: str
    orientation: float
    points: list[tuple[float, float, float]]  # eye points: u, v, z (building coords)
    azimuths: np.ndarray
    note: str = ""
    plane: float | None = None  # a roof window: its pitch (sun must be above it)
    all_lit: bool = False  # on only while the sun reaches every point (PV)
    needed: int | None = None  # on while this many modules are fully lit (PV)
    modules: list[int] = field(default_factory=list)  # with it: each point's module
    outside: bool = False  # a point outside the walls (a sensor): they block it
    floating: Any = None  # azimuths where a volume floats between the limits
    horizon: list[dict] = field(default_factory=list)  # measured from the window
    glass: tuple[float, float] | None = None  # a wall window: bottom, top of glass


def split_modules(name: str, parts: list[dict], pitch: float) -> list[dict]:
    """Each PV module of the parts as a part of its own.

    A part's `modules` says how many it has across and down the slope.
    """
    result = []
    for part in parts:
        try:
            across, down = (int(n) for n in part["modules"])
        except (KeyError, TypeError, ValueError):
            across = down = 0
        if across < 1 or down < 1:
            raise SystemExit(
                f"{name}: a number for sunlit needs modules: [across, down]"
                " in every part"
            )
        width, length = float(part["width"]) / across, float(part["length"]) / down
        result += [
            {
                "along": float(part.get("along", 0.0)) + (i - (across - 1) / 2) * width,
                "height": float(part["height"])
                - (j - (down - 1) / 2) * length * math.sin(math.radians(pitch)),
                "width": width,
                "length": length,
            }
            for j in range(down)
            for i in range(across)
        ]
    return result


def place_window(b: Building, spec: dict) -> Window:
    """A window on a wall or in the roof, with eye points across its glass."""
    name = spec["name"]
    setback = float(spec.get("setback", 0.1))
    if "roof" in spec:
        if b.pitch is None:
            raise SystemExit(f"{name}: a roof window needs a gable roof")
        facing, side = b.wall(float(spec["roof"]))
        if side not in ("+v", "-v"):
            raise SystemExit(f"{name}: no roof slope faces {spec['roof']}°")
        sign = 1 if side == "+v" else -1
        slope = math.tan(math.radians(b.pitch))
        c, s = math.cos(math.radians(b.pitch)), math.sin(math.radians(b.pitch))
        sunlit = spec.get("sunlit", "any")
        # several rectangles (e.g. the panels of a PV string), or one
        parts = spec.get("parts", [spec])
        needed = None
        if sunlit not in ("any", "all"):
            if type(sunlit) is not int or sunlit < 1:
                raise SystemExit(f"{name}: sunlit: any, all or a number of modules?")
            needed = sunlit
            parts = split_modules(name, parts, b.pitch)
            if needed > len(parts):
                raise SystemExit(f"{name}: sunlit: {needed} of {len(parts)} modules?")
        # a module counts only when lit up to its edges
        inset = 0.1 if needed is None else 0.0
        points = []
        modules = []
        for index, part in enumerate(parts):
            height = float(part["height"])  # centre of the glass
            v = sign * (b.ridge - setback - height) / slope
            u = (b.walls[0] + b.walls[1]) / 2 + (1 if side == "-v" else -1) * float(
                part.get("along", 0.0)
            )
            width, length = float(part["width"]), float(part["length"])
            points += [
                (u + a, v + sign * k * c, height - k * s)
                for a in np.linspace(
                    -width / 2 + inset,
                    width / 2 - inset,
                    max(3, math.ceil(width / 0.7) + 1),
                )
                for k in np.linspace(
                    -length / 2 + inset,
                    length / 2 - inset,
                    max(3, math.ceil(length / 0.7) + 1),
                )
            ]
            modules += [index] * (len(points) - len(modules))
        az = np.arange(0.0, 360.0 + STEP / 2, STEP)  # all round, 0 to 360
        return Window(
            name,
            facing,
            points,
            az,
            spec.get("note", ""),
            b.pitch,
            sunlit == "all",
            needed,
            modules,
            horizon=spec.get("horizon", []),
        )

    facing, side = b.wall(float(spec["facing"]))
    offset = float(spec.get("offset", 0.0))
    if "out" in spec:
        # a light sensor: one point in front of the wall, looking all round
        pu, pv = b.on_wall(side, offset, -float(spec["out"]))
        return Window(
            name,
            facing,
            [(pu, pv, float(spec["height"]))],
            np.arange(0.0, 360.0 + STEP / 2, STEP),
            spec.get("note", ""),
            horizon=spec.get("horizon", []),
            outside=True,
        )
    width = float(spec["width"])
    bottom, top = float(spec["bottom"]), float(spec["top"])
    n_lat = max(2, math.ceil(width / 0.7) + 1)
    points = []
    for s in np.linspace(offset - width / 2, offset + width / 2, n_lat):
        for z in np.linspace(bottom, top, 4):
            points.append((*b.on_wall(side, s, setback), z))
    # Across north, the azimuths go on past 360 (e.g. 270.25 to 449.75 for
    # a window facing north), as the openings do.
    start = (facing - 89.75) % 360
    az = np.round(np.arange(start, start + 179.51, STEP), 2)
    return Window(
        name,
        facing,
        points,
        az,
        spec.get("note", ""),
        horizon=spec.get("horizon", []),
        glass=(bottom, top),
    )


def modules_limit(lowers, uppers, modules, needed: int):
    """Per azimuth, the limits between which at least `needed` modules are
    fully lit, from the limits of each point and the module it's on.

    (Lower and upper are counted separately: exact unless some modules are
    shaded from below and others from above at the same azimuth.)
    """
    lowers, uppers, modules = np.array(lowers), np.array(uppers), np.array(modules)
    each = range(modules.max() + 1)
    low = np.sort([lowers[modules == m].max(axis=0) for m in each], axis=0)
    high = np.sort([uppers[modules == m].min(axis=0) for m in each], axis=0)
    return low[needed - 1], high[-needed]


def limits(
    win: Window,
    b: Building,
    surface: Grid | None,
    far_of,
    radius: float,
    horizon: list[dict] | None = None,
    sun: tuple[np.ndarray, np.ndarray] | None = None,
):
    """Lower and upper limit of the sun, per azimuth, for any part of the glass
    (or, with all_lit, for all of it; with needed, for that many modules).

    Without a surface (no lidar) or far_of (no terrain), those parts block
    nothing. Measured horizons (the house file's, and the window's own) are
    added on top.
    """
    combine = (np.maximum, np.minimum) if win.all_lit else (np.minimum, np.maximum)
    # where a volume floats between the limits, seen from every point (from
    # any, if all of it or whole modules must be lit): then leaving it out
    # may matter
    whole = win.all_lit or win.needed is not None
    win.floating = np.full(len(win.azimuths), not whole)
    lowers, uppers = [], []
    lower = np.full(len(win.azimuths), -np.inf if win.all_lit else np.inf)
    upper = np.full(len(win.azimuths), np.inf if win.all_lit else -np.inf)
    plane = None
    if win.plane is not None:
        t = math.tan(math.radians(win.plane))
        plane = np.degrees(
            np.arctan(-t * np.cos(np.radians(win.azimuths - win.orientation)))
        )
    for pu, pv, z in win.points:
        e, n = b.world(pu, pv)
        level = b.floor + z
        below = np.full(len(win.azimuths), -90.0)
        if surface is not None:
            below = near_horizon(surface, e, n, level, win.azimuths, radius)
        if far_of is not None:
            below = np.maximum(below, far_of(level, win.azimuths))
        if plane is not None:
            below = np.maximum(below, plane)
            above = np.full(len(win.azimuths), 90.0)
        else:
            above = b.overhead(pu, pv, z, win.azimuths)
        side_lower, side_upper = b.upright(pu, pv, z, win.azimuths, win.outside)
        below = np.maximum(below, side_lower)
        above = np.minimum(above, side_upper)
        if not b.volumes:
            win.floating[:] = False
        else:
            solid = b.solid(pu, pv, z, win.azimuths)
            below, above, floating = merge_solid(below, above, solid, sun)
            win.floating = (np.logical_or if whole else np.logical_and)(
                win.floating, floating
            )
        lower = combine[0](lower, below)
        upper = combine[1](upper, above)
        lowers.append(below)
        uppers.append(above)
    if win.needed is not None:
        lower, upper = modules_limit(lowers, uppers, win.modules, win.needed)
    for points in (horizon, win.horizon):
        if points:
            lower = np.maximum(lower, measured(points, win.azimuths))
    return lower, upper


# --- fitting ---------------------------------------------------------------------


def sun_range(lat: float, lon: float, az: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per azimuth: the lowest and highest elevation of the sun over a year."""
    obs = astral.Observer(lat, lon, 0)
    lo = np.full(len(az), np.nan)
    hi = np.full(len(az), np.nan)
    t = datetime(2026, 1, 1, tzinfo=UTC)
    while t.year == 2026:
        a, el = astral.sun.azimuth(obs, t), astral.sun.elevation(obs, t)
        i = int(round(((a - az[0]) % 360) / STEP))
        if el > 0 and 0 <= i < len(az):
            lo[i], hi[i] = np.fmin(lo[i], el), np.fmax(hi[i], el)
        t += timedelta(minutes=4)
    # Fill the holes the sampling leaves (the sun moves fast around noon), but
    # not the gap where it never is, such as the north in a north wall's view.
    for arr in (lo, hi):
        ok = np.flatnonzero(~np.isnan(arr))
        for a, b in zip(ok, ok[1:], strict=False):
            if 1 < b - a <= MAX_SUN_GAP / STEP:
                arr[a + 1 : b] = np.interp(np.arange(a + 1, b), [a, b], arr[[a, b]])
    return lo, hi


def line_elevation(az: np.ndarray, ref: float, a: float, b: float) -> np.ndarray:
    """Elevation of a straight edge, given as the line y = a + b x in the plane
    perpendicular to the azimuth `ref` (x = tan(az - ref)), as in the view out
    of a window facing `ref`.
    """
    p = np.radians(az - ref)
    return np.degrees(np.arctan((a + b * np.tan(p)) * np.cos(p)))


def fit(az, e, floor, ceiling, above=True, orientation=None, weight=None, shapes=None):
    """Best horizon or straight edge for one piece: (kind, params, error).

    Below `floor` and above `ceiling` (the sun's range, with a margin) only
    the side counts, not the exact value. A straight edge is fitted in the
    view towards the middle of the piece and written as two points, so it
    doesn't depend on the window's orientation (e.g. for a roof window).
    `weight` scales the error per azimuth (less where the sun never is).
    `shapes` limits the kinds tried (default: all).
    """

    def error(model):
        d = model - e
        # beyond the sun's range, the exact value doesn't change when the
        # window is sunlit: followed loosely, for the previews
        beyond = ((e <= floor) & (model <= floor)) | (
            (e >= ceiling) & (model >= ceiling)
        )
        d = np.where(beyond, d / SUNLESS_SLACK, d)
        if weight is not None:
            d = d * weight
        worst = float(np.abs(d).max())
        # an edge from below that dips under the horizon is correct but confusing
        return max(worst, float(-model.min())) if above else worst

    candidates = []
    for c in {float(np.median(e)), float((e.max() + e.min()) / 2)}:
        candidates.append(("horizon", (c,), error(np.full_like(e, c))))
    if orientation is not None:
        # a horizontal edge parallel to the wall (a balcony): y = a in the view
        p = np.radians(az - orientation)
        front = np.abs(p) < np.radians(80)
        if np.all(np.abs(p) < np.radians(90)) and front.any():
            y = (np.tan(np.radians(np.clip(e, -60, 85))) / np.cos(p))[front]
            for a in {float(np.median(y)), float((y.max() + y.min()) / 2)}:
                model = line_elevation(az, orientation, a, 0.0)
                candidates.append(("hline", (orientation, a, 0.0), error(model)))
    if len(az) >= 2 and (shapes is None or "line" in shapes):
        ref = float(az[0] + az[-1]) / 2
        p = np.radians(az - ref)
        x = np.tan(p)
        y = np.tan(np.radians(np.clip(e, -60, 85))) / np.cos(p)
        weights = np.ones_like(x)
        for _ in range(25):  # iteratively reweighted towards the minimax fit
            a, b = np.linalg.lstsq(
                np.c_[weights, weights * x], weights * y, rcond=None
            )[0]
            model = line_elevation(az, ref, a, b)
            # an edge through the zenith (or nadir) would look vertical from the
            # window: the integration can't take it (e.g. next to a post that
            # blocks the whole sky, where the sun is never that high anyway)
            if max(abs(model[0]), abs(model[-1])) < 89.5:
                candidates.append(("line", (ref, float(a), float(b)), error(model)))
            weights = weights * np.sqrt(np.abs(model - e) + 0.01)
            weights /= weights.mean()
    kind, params, err = min(candidates, key=lambda c: c[2])
    # prefer the simpler shapes when they're nearly as good
    for simple in SIMPLE:
        options = [c for c in candidates if c[0] == simple]
        if options and (best := min(options, key=lambda c: c[2]))[2] <= err + 0.1:
            return best
    return kind, params, err


def segment(
    az, profile, lo, hi, tolerance, above=True, max_width=150.0, orientation=None
):
    """Split the profile from left to right into pieces within the tolerance.

    Each piece reaches as far as it can. A tilted line can often reach a bit
    further than a horizontal edge, by leaning into what follows (where the
    eaves end at the roof's corner, say): then the horizontal edge is kept if
    it covers most of the line's piece, and what follows is a piece of its own.
    """
    sun = ~np.isnan(lo)
    # outside the sun's range any value on the right side is fine; where the
    # sun never is, the whole profile counts, but loosely (for the previews)
    floor = np.where(sun, lo - 0.3, -90.0)
    ceiling = np.where(sun, hi + 0.3, 90.0)
    weight = np.where(sun, 1.0, 1.0 / SUNLESS_SLACK)
    pieces = []
    i, n = 0, len(az)

    def fit_to(k, shapes=None):
        s = slice(i, k + 1)
        return fit(
            az[s],
            profile[s],
            floor[s],
            ceiling[s],
            above,
            orientation,
            weight[s],
            shapes,
        )

    def grow(shapes=None):
        j, best, step = i + 1, fit_to(i + 1, shapes), 8
        while j < n - 1:
            k = min(n - 1, j + step)
            f = (
                fit_to(k, shapes)
                if az[k] - az[i] <= max_width
                else (None, None, np.inf)
            )
            if f[2] <= tolerance:
                j, best, step = k, f, step * 2
            elif step > 1:
                step //= 2
            else:
                break
        return j, best

    while i < n - 1:
        j, best = grow()
        if best[0] not in SIMPLE:
            k, simple = grow(SIMPLE)
            if simple[2] <= tolerance and az[k] - az[i] >= SIMPLE_SHARE * (
                az[j] - az[i]
            ):
                j, best = k, simple
        pieces.append((i, j, best))
        i = j
    return pieces


def points(kind, params, a0, a1):
    """The configuration points of a fitted piece (straight edges: at a0, a1)."""
    if kind == "horizon":
        return [{"elevation": round(float(params[0]), 1)}]
    if kind == "hline":
        ref, a, _ = params
        return [
            {
                "azimuth": round(float(ref), 1),
                "elevation": round(math.degrees(math.atan(a)), 1),
            }
        ]
    return [
        {
            "azimuth": round(float(a), 1),
            "elevation": round(float(line_elevation(np.array([a]), *params)[0]), 1),
        }
        for a in (a0, a1)
    ]


def openings(az, lower, upper, lo, hi, tolerance, orientation):
    """The fitted openings: both limits split into pieces, cut where either changes."""
    pa = segment(az, lower, lo, hi, tolerance, True, orientation=orientation)
    pb = segment(
        az, np.minimum(upper, 89.9), lo, hi, tolerance, False, orientation=orientation
    )
    cuts = sorted({i for i, _, _ in pa} | {i for i, _, _ in pb} | {len(az) - 1})

    def piece(pieces, i):
        return next(p for p in pieces if p[0] <= i < p[1])

    def limit(p, above):
        i, j, (kind, params, _) = p
        # nothing overhead at all (anything lower stays, even above the sun,
        # else the previews would show open sky)
        if not above and kind == "horizon" and params[0] >= 89:
            return None
        return points(kind, params, az[i], az[j])  # the piece's own ends

    result = []
    for i, j in zip(cuts[:-1], cuts[1:], strict=True):
        o: dict[str, Any] = {"azimuth": round(float(az[i]), 1)}
        if a := limit(piece(pa, i), True):
            o["above"] = a
        if b := limit(piece(pb, i), False):
            o["below"] = b
        last = result[-1][2] if result else {}
        if result and all(last.get(k) == o.get(k) for k in ("above", "below")):
            result[-1] = (result[-1][0], j, last)  # same limits: one opening
        else:
            result.append((i, j, o))

    # the whole view, also where the sun never gets in (the previews draw
    # it); nothing at all if the sun never gets in anywhere
    top = np.minimum(upper, hi)
    if not np.any(~np.isnan(lo) & (top > np.maximum(lower, lo))):
        return []
    return [o for _, _, o in result] + [{"azimuth": round(float(az[-1]), 1)}]


# --- heights: for the clear-sky open limit ----------------------------------------


def overhead_from(b: Building, win: Window, z: float) -> np.ndarray:
    """What the own building blocks from above, seen from the eye points at
    height z of the glass (the highest elevation of any of them)."""
    rows = [(pu, pv) for pu, pv, pz in win.points if abs(pz - z) < 1e-9]
    out = np.full(len(win.azimuths), -90.0)
    for pu, pv in rows:
        above = b.overhead(pu, pv, z, win.azimuths)
        above = np.minimum(above, b.upright(pu, pv, z, win.azimuths)[1])
        out = np.maximum(out, above)
    return out


def add_position(
    config: dict, win: Window, b: Building, spec: dict, facades: dict, names: dict
):
    """Where a wall window's glass is, for awnings (docs/awnings-measuring.md):
    its facade (one per wall; its reference point is the wall's centre, as
    house.yaml's offsets), the offset of the glass's centre, its setback, the
    level of its room's floor, and its glass width. Adds the wall's facade
    to `facades` (name: facade): the first one on its own, every later one
    placed on it (offset and out of its wall's centre from the first wall's
    centre), so all share awnings. `names`: house.yaml's optional
    `facades:`, a name per wall by its facing (the wall's exact facing,
    rounded to a degree); otherwise "Facade <facing>".
    """
    if win.glass is None or "facing" not in spec or "width" not in spec:
        return
    facing, side = b.wall(float(spec["facing"]))
    key = round(facing) % 360
    name = names.get(key) or names.get(str(key)) or f"Facade {key}"
    if name not in facades:
        facade = {
            "kind": "facade",
            "name": name,
            "orientation": round(float(facing), 1),
            "description": "Reference point: the middle of the wall's outer face"
            " (house.yaml's offsets).",
        }
        if facades:
            first = next(iter(facades.values()))
            base_facing, base_side = b.wall(float(first["orientation"]))
            here = b.world(*b.on_wall(side, 0.0, 0.0))
            there = b.world(*b.on_wall(base_side, 0.0, 0.0))
            de, dn = (float(v) for v in here - there)
            a = math.radians(float(base_facing))
            # right and out of the first wall, as (east, north)
            r, o = (math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))
            facade["placed"] = {
                "facade": first["name"],
                "offset": round(de * r[0] + dn * r[1], 3) + 0.0,
                "out": round(de * o[0] + dn * o[1], 3) + 0.0,
            }
        facades[name] = facade
    config["glass_width"] = round(float(spec["width"]), 3)
    config["position"] = {
        "facade": name,
        "offset": round(float(spec.get("offset", 0.0)), 3),
        "setback": round(float(spec.get("setback", 0.1)), 3),
        "level": round(float(spec.get("room_floor", 0.0)), 3),
    }


def add_heights(config: dict, win: Window, b: Building, spec: dict):
    """The window's heights, and each edge from above its distance from the
    glass (docs/describing-a-window.md, "Heights").

    The distance comes from the edge seen from the bottom and from the top of
    the glass: for an edge p metres out, tan ε′ differs by glass height / p.
    It's raised where needed so that the fitted edge lies above the glass (as
    rounded in the config), as the integration checks (a longer distance only
    lights more of the glass).
    An edge at or below the top of the glass gets none: then the whole glass
    counts as lit. Only for windows in a wall.
    """
    if win.glass is None:
        return
    bottom, top = win.glass
    glass = top - bottom
    config["glass_height"] = round(glass, 2)
    config["sill_height"] = round(bottom - float(spec.get("room_floor", 0.0)), 2)
    exposure, _ = integration()
    from_bottom = overhead_from(b, win, bottom)
    from_top = overhead_from(b, win, top)
    # straight out as written in the config (the integration checks against
    # that, not the unrounded one), among the window's azimuths, which may
    # run past 360 (330..510 for a window facing 60)
    o = config["orientation"]
    o += 360 * round(((win.azimuths[0] + win.azimuths[-1]) / 2 - o) / 360)
    ops = config["openings"]
    for opening, nxt in zip(ops, ops[1:], strict=False):
        below = opening.get("below")
        if not below:
            continue
        start, end = opening["azimuth"], nxt["azimuth"]
        # where the side view is clearest: as close to straight out as it gets
        a = min(max(o, start), end)
        a = min(max(a, o - 80), o + 80)
        k = int(np.argmin(np.abs(win.azimuths - a)))
        if from_bottom[k] >= 89.9:
            continue  # nothing of the own building overhead
        cos = math.cos(math.radians(win.azimuths[k] - o))
        tan_bottom = math.tan(math.radians(from_bottom[k])) / cos
        tan_top = math.tan(math.radians(from_top[k])) / cos
        if tan_top <= math.tan(math.radians(1.0)) or tan_bottom <= tan_top:
            continue  # at or below the top of the glass
        distance = glass / (tan_bottom - tan_top)
        limit = exposure.make_limit(below, o)
        for azimuth in (start, end):
            delta = min(max(azimuth - o, -89.9), 89.9)
            edge = exposure.profile_angle(0, delta, limit.elevation_at(o + delta))
            if edge is None or edge <= 0:
                distance = None
                break
            # against the glass height as written: the integration checks that
            distance = max(
                distance, config["glass_height"] / math.tan(math.radians(edge))
            )
        if distance is not None:
            below[0]["distance"] = math.ceil(distance * 100) / 100
    config["openings"] = config.pop("openings")  # after the heights
    try:
        exposure.SunExposure(config)
    except ValueError as err:  # pragma: no cover (the distances are raised)
        print(f"warning: {win.name}: {err}; distances left out", file=sys.stderr)
        for opening in ops:
            for point in opening.get("below") or []:
                point.pop("distance", None)


# --- the integration's own code (geometry, preview) --------------------------------


def integration():
    """exposure and preview from custom_components, without Home Assistant."""
    if "sun_exposure_geometry" not in sys.modules:
        package = types.ModuleType("sun_exposure_geometry")
        package.__path__ = [str(INTEGRATION)]
        sys.modules["sun_exposure_geometry"] = package
    exposure = importlib.import_module("sun_exposure_geometry.exposure")
    preview = importlib.import_module("sun_exposure_geometry.preview")
    return exposure, preview


def fit_error(window_config, az, lower, upper, lat, lon) -> tuple[float, float]:
    """Hours a year the window is sunlit, and in how many of them the fit differs."""
    exposure, _ = integration()
    ex = exposure.SunExposure(window_config)
    obs = astral.Observer(lat, lon, 0)
    raw = differ = 0
    t = datetime(2026, 1, 1, tzinfo=UTC)
    while t.year == 2026:
        a, e = astral.sun.azimuth(obs, t), astral.sun.elevation(obs, t)
        if e > 0:
            k = int(round(((a - az[0]) % 360) / STEP))
            truth = bool(0 <= k < len(az) and lower[k] < e < upper[k])
            raw += truth
            differ += truth != ex.is_sunlit(a, e)
        t += timedelta(minutes=10)
    return raw / 6, differ / 6


def sun_day(obs: astral.Observer, day: date, tz: ZoneInfo):
    """The sun's path on a local day (a little below the horizon too), and
    the sun at each full hour while it's up."""
    path, hours = [], []
    t = datetime(day.year, day.month, day.day, tzinfo=tz)
    while t.day == day.day:
        a, e = astral.sun.azimuth(obs, t), astral.sun.elevation(obs, t)
        if e > -1:
            path.append((a, e))
        if e > 0 and t.minute == 0:
            hours.append((f"{t:%H:%M}", (a, e)))
        t += timedelta(minutes=5)
    return path, hours


def render(window_config, out: Path, slug: str, lat, lon, day: date, tz: ZoneInfo):
    """The two preview images, as Home Assistant draws them, for `day`, with
    the year's sun paths."""
    exposure, preview = integration()
    ex = exposure.SunExposure(window_config)
    obs = astral.Observer(lat, lon, 0)
    path, hours = sun_day(obs, day, tz)
    year = [
        (label, sun_day(obs, date(day.year, month, d), tz)[0])
        for label, month, d in preview.YEAR_DAYS
    ]
    try:
        import cairosvg  # noqa: PLC0415  (optional: needs the cairo library)
    except (ImportError, OSError):
        cairosvg = None
    for wide, kind in ((False, "view"), (True, "wide_view")):
        svg = preview.render(
            ex,
            window_config["name"],
            wide=wide,
            path=path,
            hours=hours,
            caption=f"{day:%Y-%m-%d}",
            compact=True,
            year=year,
        )
        (out / f"{slug}_{kind}.svg").write_text(svg)
        if cairosvg is not None:
            cairosvg.svg2png(
                bytestring=svg.encode(),
                write_to=str(out / f"{slug}_{kind}.png"),
                scale=1.5,
            )


def reach_text(win: Window) -> str:
    if win.outside:
        return "the sensor"
    if win.needed is not None:
        return f"all of at least {win.needed} of the {max(win.modules) + 1} modules"
    return f"{'all' if win.all_lit else 'any part'} of the glass"


def slugify(name: str) -> str:
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), (" ", "_")):
        name = name.lower().replace(a, b)
    return "".join(ch for ch in name if ch.isalnum() or ch in "_-")


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):  # no &id001 anchors for repeated limits
        return True


# --- main ------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("house", type=Path, help="the house file (YAML)")
    ap.add_argument(
        "--out", type=Path, help="output folder (default: next to the file)"
    )
    ap.add_argument("--only", nargs="+", metavar="NAME", help="only these windows")
    ap.add_argument("--cache", type=Path, help="download cache (default: ~/.cache/...)")
    args = ap.parse_args()

    house = yaml.safe_load(args.house.read_text())
    out = args.out or args.house.parent
    out.mkdir(parents=True, exist_ok=True)
    cache = args.cache or Path.home() / ".cache/sun_exposure_map"
    loc = house["location"]
    lat, lon = loc["lat"], loc["lon"]
    radius = float(house.get("radius", 400))
    far = float(house.get("far", 25000))
    tolerance = float(house.get("tolerance", 0.75))
    tz = ZoneInfo(house.get("time_zone", "Europe/Zurich"))
    day = house.get("date") or date.today()
    data = house.get("data", {})
    # swisstopo (years or nothing), own files (file names), or none
    if data in (None, "none"):
        mode = "none"
    elif isinstance(data.get("surface"), (str, list)):
        mode = "files"
    else:
        mode = "swisstopo"
    far_source = house.get(
        "far_horizon", "swisstopo" if mode == "swisstopo" else "pvgis"
    )
    if far_source not in ("swisstopo", "pvgis", "none"):
        raise SystemExit("far_horizon: swisstopo, pvgis or none?")
    if far_source == "swisstopo" and mode != "swisstopo":
        raise SystemExit("far_horizon: swisstopo needs the swisstopo map data")

    reach = radius + 40
    dsm = dtm = None
    parts = []
    if mode == "swisstopo":
        se, sn = wgs84_to_lv95(lat, lon)
        files, surface_years = tiles(
            SURFACE, se, sn, reach * 1.05, cache, data.get("surface")
        )
        dsm = read_grid(files, lat, lon, reach)
        files, terrain_years = tiles(
            TERRAIN, se, sn, reach * 1.05, cache, data.get("terrain")
        )
        dtm = read_grid(files, lat, lon, reach)
        parts.append(
            f"swisstopo map data (swissSURFACE3D {'/'.join(surface_years)} within"
            f" {radius:.0f} m, swissALTI3D {'/'.join(terrain_years)}"
        )
    elif mode == "files":
        base = args.house.parent
        if "terrain" not in data:
            raise SystemExit(
                "data: give the terrain files too (ground without buildings)"
            )
        surface_files = local_files(data["surface"], base)
        terrain_files = local_files(data["terrain"], base)
        dsm = read_grid(surface_files, lat, lon, reach)
        dtm = read_grid(terrain_files, lat, lon, reach)
        names = ", ".join(f.name for f in surface_files[:2])
        more = f" and {len(surface_files) - 2} more" if len(surface_files) > 2 else ""
        parts.append(f"lidar data ({names}{more}) within {radius:.0f} m")
    e = n = 0.0  # local coordinates: the location is the origin

    def floor_of(fe, fn):
        if "floor" in house:
            return float(house["floor"])
        if dtm is None:
            return 0.0  # only heights relative to the floor matter then
        return float(dtm.at(fe, fn)) + float(house.get("floor_above_ground", 0.0))

    b, roof_text = build_building(house["building"], dsm, dtm, e, n, floor_of)
    surface = remove_footprint(b, dsm, dtm) if dsm is not None else None
    print(f"floor {b.floor:.2f} m; {roof_text}", file=sys.stderr)

    far_of = None
    if far_source == "swisstopo":
        az_far = np.arange(0.0, 360.0, 1.0)
        origin = dsm.native(*b.origin)  # in LV95
        grid_az = np.round((az_far + dsm.north) % 360, 1)  # the directions in LV95
        profiles = far_profiles(*origin, grid_az, min(300.0, radius), far, cache)

        def far_of(level, azimuths):
            return np.interp(
                azimuths, az_far, far_horizon(profiles, level, grid_az), period=360
            )

        parts[-1] += f", terrain to {far / 1000:.0f} km)"
    elif far_source == "pvgis":
        az_pv, el_pv = pvgis_horizon(lat, lon, cache)

        def far_of(level, azimuths):
            return np.interp(azimuths, az_pv, el_pv, period=360)

        if mode == "swisstopo":
            parts[-1] += ")"
        parts.append("the PVGIS terrain horizon")
    elif mode == "swisstopo":
        parts[-1] += ")"
    horizon = house.get("horizon", [])
    if horizon or any(w.get("horizon") for w in house["windows"]):
        parts.append("measured horizon points")
    parts.append("a model of the own building")
    joined = ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]
    source = (
        f"Generated by tools/window_from_map.py from {joined}; tolerance {tolerance}°"
    )
    facades: dict[str, dict] = {}
    facade_names = house.get("facades") or {}
    for spec in house["windows"]:
        if args.only and spec["name"] not in args.only:
            continue
        win = place_window(b, spec)
        lo, hi = sun_range(lat, lon, win.azimuths)
        lower, upper = limits(win, b, surface, far_of, radius, horizon, (lo, hi))
        sunny = win.floating & ~np.isnan(lo)
        if sunny.any():
            print(
                f"warning: {win.name}: a volume floats in the open sky at"
                f" {sunny.sum() * STEP:.1f}° of azimuth, with sun both under and"
                " above it; closed the gap with less sun (the format has one gap"
                " per azimuth)",
                file=sys.stderr,
            )
        ops = openings(win.azimuths, lower, upper, lo, hi, tolerance, win.orientation)
        if not ops:
            print(f"{win.name}: the sun never gets in", file=sys.stderr)
            continue
        config = {
            "name": win.name,
            "orientation": round(float(win.orientation), 1),
            "description": f"{win.note}\n{source}; on while the sun reaches"
            f" {reach_text(win)}.".strip(),
            "openings": ops,
        }
        add_heights(config, win, b, spec)
        add_position(config, win, b, spec, facades, facade_names)
        hours, differ = fit_error(config, win.azimuths, lower, upper, lat, lon)
        slug = slugify(win.name)
        (out / f"{slug}.yaml").write_text(
            yaml.dump(
                config, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=100
            )
        )
        render(config, out, slug, lat, lon, day, tz)
        print(
            f"{win.name}: facing {config['orientation']}°, {len(ops) - 1} openings,"
            f" sunlit {hours:.0f} h a year, the fit differs in {differ:.1f} h",
            file=sys.stderr,
        )
    if facades:
        # For awnings: the facades the windows' positions refer to
        (out / "facades.yaml").write_text(
            yaml.dump(
                list(facades.values()),
                Dumper=Dumper,
                sort_keys=False,
                allow_unicode=True,
                width=100,
            )
        )


if __name__ == "__main__":
    main()
