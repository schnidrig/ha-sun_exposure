"""Sunshine from a light-measuring source: the physics, without Home Assistant.

A source is anything that measures how much light it gets: a string of PV
panels (power, in W) or a light sensor (illuminance, in lx). For every
moment, a clear-sky model tells how much light the source would get if the
sky were clear; times the source's scale (see below), that's what it would
measure. The measured value divided by that expected value is the clear-sky
index: around 0.8 to 1.1 in sunshine (above 1 when clouds nearby reflect
extra light onto it), 0.1 to 0.3 under an overcast sky, where only diffuse
light reaches it.

That only works while direct sunlight makes most of the expected light: when
the sun is low, or behind the plane of the panels or sensor, sunshine and a
bright overcast sky give about the same value. Then the source can't tell,
and says why (limitation) instead of guessing.

A source has a plane: where it faces, how steep it is, and how much it
counts (its weight): for a PV string its peak power in kWp, for a light
sensor 1. (The model takes several planes, weighted, for sources that see
light from several directions.)

The scale turns light (W/m²) into what the source measures. For PV it's the
performance ratio: the share of its peak power the string really delivers,
including heat, wiring and inverter losses and the bias of the simple
clear-sky model, around 0.9. For a light sensor it's the lux per W/m², around
110 for daylight. It's calibrated from the source's own history: the high end
of the ratio between the measured value and the clear-sky light, over the past
weeks, in hours when the sun was well on the source. Clear hours make that
high end, cloudy ones stay below it.

A source can have a view, described like a window's: buildings, roofs or
hills that hide the sun from it at some positions. While the sun is behind
one of them, the source can't tell (shaded): it would see clouds where
there's sunshine.

Many light sensors saturate: they can't measure more than, say, 65535 lx,
and show that value in full sun. A saturated reading counts as sunshine, and
the saturation is found in the history: a maximum hit exactly, in several
hours.

The default thresholds were validated for PV against the sunshine duration
measured by MeteoSwiss, minute by minute over two and a half years of two
strings of a real array: about 98% of steadily sunny periods are recognised,
and 6% of steadily cloudy ones taken for sunshine (see docs/sunshine-detector.md).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
import math

# Clear-sky model
SOLAR_CONSTANT = 1361.0  # W/m², outside the atmosphere
ALBEDO = 0.2  # ground reflection onto tilted planes
IAM_B0 = 0.05  # reflection losses at the glass at flat angles (ASHRAE)

# When a source can tell sunshine from clouds (besides the sun's elevation
# and the direct light, which are thresholds)
MIN_DIRECT_SHARE = 0.6  # of the clear-sky light on the planes

# Calibration
CALIBRATION_DAYS = 30
CALIBRATION_MIN_IRRADIANCE = 300.0  # W/m² clear-sky on the planes, hourly mean
CALIBRATION_MIN_HOURS = 40
CALIBRATION_PERCENTILE = 98
CALIBRATION_SAMPLES = 12  # sun positions per hour to average the model over
SATURATION_MIN_HOURS = 3  # hours whose maximum is exactly the saturation
SATURATION_MARGIN = 0.995  # a reading this close to the saturation is saturated

# Why a source can't tell (its verdict is unknown then)
NIGHT = "night"
SUN_LOW = "sun_low"
SUN_NOT_ON_PLANE = "sun_not_on_plane"
NO_DATA = "no_data"  # the sensor is unavailable, or stuck
NO_OUTPUT = "no_output"  # nothing measured in full daylight: off, or covered
SHADED = "shaded"  # the sun is behind an obstacle in the source's view


@dataclass(frozen=True)
class Thresholds:
    """When sunshine switches on and off. Users can change them."""

    on_index: float = 0.65  # on at this clear-sky index, held for on_delay
    # Under thin, bright cloud, panels tilted towards the sun reach 0.5 to 0.7
    # now and then for a minute: waiting a little avoids most false alarms.
    on_delay: timedelta = timedelta(minutes=3)
    # Off once below this for off_delay. Thin fog in winter reaches about 0.45
    # on PV panels, so it must stay above that.
    off_index: float = 0.5
    off_delay: timedelta = timedelta(minutes=5)
    min_elevation: float = 8.0  # degrees; below, sources can't tell
    # W/m² of direct clear-sky light on the planes; below, sources can't tell
    min_direct: float = 250.0


@dataclass(frozen=True)
class Plane:
    """Panels or a sensor: where they face, how steep, how much they count."""

    azimuth: float  # degrees, compass direction the plane faces
    tilt: float  # degrees from horizontal
    weight: float = 1.0  # e.g. the peak power in kWp


@dataclass(frozen=True)
class Irradiance:
    """Clear-sky light on the planes, in W/m² (weighted mean)."""

    total: float
    direct: float  # the part straight from the sun


def clear_sky(plane: Plane, azimuth: float, elevation: float) -> Irradiance:
    """The light on a plane under a clear sky, for a sun position.

    Direct light from Meinel's formula with the Kasten-Young air mass, a rough
    diffuse part from an isotropic sky, and ground reflection. Simple, but the
    calibration absorbs a constant bias, and what matters for detection is
    how much of the light comes straight from the sun.
    """
    if elevation <= 0:
        return Irradiance(0.0, 0.0)
    el = math.radians(elevation)
    sin_el = math.sin(el)
    air_mass = 1 / (sin_el + 0.50572 * (elevation + 6.07995) ** -1.6364)
    normal = SOLAR_CONSTANT * 0.7 ** (air_mass**0.678)
    diffuse_horizontal = 0.1 * normal * sin_el + 25 * math.sqrt(sin_el)
    global_horizontal = normal * sin_el + diffuse_horizontal

    tilt = math.radians(plane.tilt)
    cos_incidence = sin_el * math.cos(tilt) + math.cos(el) * math.sin(tilt) * math.cos(
        math.radians(azimuth - plane.azimuth)
    )
    direct = 0.0
    if cos_incidence > 0:
        reflection = max(0.0, 1 - IAM_B0 * (1 / cos_incidence - 1))
        direct = normal * cos_incidence * reflection
    diffuse = (
        diffuse_horizontal * (1 + math.cos(tilt)) / 2
        + global_horizontal * ALBEDO * (1 - math.cos(tilt)) / 2
    )
    return Irradiance(direct + diffuse, direct)


def clear_sky_planes(
    planes: Sequence[Plane], azimuth: float, elevation: float
) -> Irradiance:
    """The clear-sky light on several planes, weighted by their weights."""
    weight = sum(plane.weight for plane in planes)
    total = direct = 0.0
    for plane in planes:
        light = clear_sky(plane, azimuth, elevation)
        total += plane.weight * light.total
        direct += plane.weight * light.direct
    return Irradiance(total / weight, direct / weight)


def limitation(
    elevation: float, light: Irradiance, thresholds: Thresholds
) -> str | None:
    """Why a source can't tell sunshine from clouds now, or None if it can."""
    if elevation <= 0:
        return NIGHT
    if elevation < thresholds.min_elevation:
        return SUN_LOW
    if (
        light.direct < thresholds.min_direct
        or light.direct < MIN_DIRECT_SHARE * light.total
    ):
        return SUN_NOT_ON_PLANE
    return None


class Hysteresis:
    """Sunshine on or off from the clear-sky index, without flickering.

    On once the index has stayed at or above on_index for on_delay; off once
    it has stayed below off_index for off_delay, so neither a bright gap in
    thin cloud nor a passing cloud switches it. In between, it stays as it
    is. Unknown (None) while there's no index; when one comes back, it starts
    from the index alone, without waiting.
    """

    def __init__(self, thresholds: Thresholds) -> None:
        """Start unknown."""
        self.thresholds = thresholds
        self.state: bool | None = None
        self._low_since: datetime | None = None
        self._high_since: datetime | None = None

    def update(self, now: datetime, index: float | None) -> bool | None:
        """The state after a new index (None: the source can't tell)."""
        t = self.thresholds
        if index is None:
            self.state = None
            self._low_since = None
            self._high_since = None
            return None
        if index >= t.on_index:
            if self._high_since is None:
                self._high_since = now
            if self.state is None or now - self._high_since >= t.on_delay:
                self.state = True
            self._low_since = None
            return self.state
        self._high_since = None
        if self.state is None:
            self.state = False
        elif self.state and index < t.off_index:
            if self._low_since is None:
                self._low_since = now
            if now - self._low_since >= t.off_delay:
                self.state = False
                self._low_since = None
        else:
            self._low_since = None
        return self.state


def percentile(values: list[float], percent: float) -> float:
    """The percentile of some values, interpolated linearly between them."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


@dataclass(frozen=True)
class HourStatistics:
    """One hour of a sensor's history."""

    start: datetime
    mean: float | None
    min: float | None
    max: float | None


def hourly(
    points: Sequence[tuple[datetime, float | None]], start: datetime, end: datetime
) -> list[HourStatistics]:
    """Hourly statistics from a sensor's recorded values (time-weighted).

    For sensors without long-term statistics. `points` are (time, value),
    sorted, with None while the sensor had no value; each value holds until
    the next point. The first point may be before `start`.
    """
    result: list[HourStatistics] = []
    hour = start
    i = 0
    while hour < end:
        next_hour = hour + timedelta(hours=1)
        # The value at the start of the hour: the last point before it
        while i + 1 < len(points) and points[i + 1][0] <= hour:
            i += 1
        j = i
        total = covered = 0.0
        values: list[float] = []
        while j < len(points) and points[j][0] < next_hour:
            since = max(points[j][0], hour)
            until = points[j + 1][0] if j + 1 < len(points) else next_hour
            until = min(until, next_hour)
            value = points[j][1]
            if value is not None and until > since:
                seconds = (until - since).total_seconds()
                total += value * seconds
                covered += seconds
                values.append(value)
            j += 1
        if covered:
            result.append(
                HourStatistics(hour, total / covered, min(values), max(values))
            )
        hour = next_hour
    return result


@dataclass(frozen=True)
class Calibration:
    """What a source's history says about it."""

    scale: float | None = None  # None: too few hours to tell
    hours: int = 0  # hours the scale is based on
    saturation: float | None = None  # where a light sensor saturates, if found
    at: datetime | None = None  # when it was calibrated

    @property
    def calibrated(self) -> bool:
        """Whether there was enough history for the scale."""
        return self.scale is not None


def find_saturation(history: Iterable[HourStatistics]) -> float | None:
    """The value a sensor saturates at: a maximum hit exactly in several hours.

    A sensor that measures freely hardly ever shows exactly the same maximum
    in different hours; one that saturates shows it in every sunny hour.
    """
    maxima = [hour.max for hour in history if hour.max is not None and hour.max > 0]
    if not maxima:
        return None
    top = max(maxima)
    return top if maxima.count(top) >= SATURATION_MIN_HOURS else None


def calibrate(
    planes: Sequence[Plane],
    history: Iterable[HourStatistics],
    position: Callable[[datetime], tuple[float, float]],
    *,
    saturates: bool = False,
    at: datetime | None = None,
    visible: Callable[[float, float], bool] | None = None,
) -> Calibration:
    """Calibrate a source from hourly statistics of its sensor.

    For each hour in which the clear-sky light on the planes was strong, the
    ratio between the mean value and that light (the model averaged over the
    hour), per unit of weight. Left out: hours in which the value didn't
    change at all (the sensor was stuck, or the inverter off), and hours in
    which a light sensor saturated (their mean is too low). The high end of
    the ratios (clear hours) is the scale; with too few hours, none.
    `saturates`: look for the saturation of a light sensor. `visible`: whether
    the source sees the sun at a position (its view); hours in which it was
    hidden at some point are left out, as shade would lower their ratio.
    """
    history = list(history)
    saturation = find_saturation(history) if saturates else None
    weight = sum(plane.weight for plane in planes)
    step = timedelta(hours=1) / CALIBRATION_SAMPLES
    ratios: list[float] = []
    for hour in history:
        if hour.mean is None or hour.mean <= 0 or hour.min == hour.max:
            continue
        if (
            saturation is not None
            and hour.max is not None
            and hour.max >= saturation * SATURATION_MARGIN
        ):
            continue
        light = 0.0
        hidden = False
        for i in range(CALIBRATION_SAMPLES):
            azimuth, elevation = position(hour.start + step * (i + 0.5))
            if (
                visible is not None
                and elevation > 0
                and not visible(azimuth, elevation)
            ):
                hidden = True
                break
            light += clear_sky_planes(planes, azimuth, elevation).total
        if hidden:
            continue
        light /= CALIBRATION_SAMPLES
        if light >= CALIBRATION_MIN_IRRADIANCE:
            ratios.append(hour.mean / (weight * light))
    scale = (
        percentile(ratios, CALIBRATION_PERCENTILE)
        if len(ratios) >= CALIBRATION_MIN_HOURS
        else None
    )
    return Calibration(scale=scale, hours=len(ratios), saturation=saturation, at=at)
