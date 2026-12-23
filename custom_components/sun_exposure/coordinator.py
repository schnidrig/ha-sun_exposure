"""The forecast of one window: its sunlit periods, ahead of time.

One SunExposureForecast per config entry (entry.runtime_data), shared by all
entities that look ahead: the calendar, the timestamp and duration sensors,
and the attributes of the binary sensor.

It computes the sunlit periods per local day from the same sun positions that
sun.sun reports (astral, at Home Assistant's home location), only between
sunrise and sunset (the window can't be sunlit at night), in an executor
thread, and caches them. The cache starts over when Home Assistant's home
location changes; editing the window reloads the entry, which creates a new
forecast.

It also keeps a Snapshot of the present: the running period, the next one,
and today's and tomorrow's periods. A timer refreshes it exactly when a
period starts or ends, and at midnight, and then notifies the entities.

And, once a minute, the geometry of the sun right now (Now): its profile
angle relative to the window and the clear-sky open limit, for the sensors
that follow the sun continuously. They write a new state only when the value
has moved enough, to keep the recorder small.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, tzinfo
import logging
import time

import astral
import astral.sun

from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_time_interval,
)
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .exposure import SunExposure
from .forecast import Period, merge, sunlit_periods

_LOGGER = logging.getLogger(__name__)

# How far ahead to look for the next period (a window facing north may see no
# sun for weeks; then there simply is no next period within this range)
LOOKAHEAD_DAYS = 7

# Forget cached days beyond this many, to keep memory bounded
MAX_CACHED_DAYS = 400

# How often the sun's current geometry (Now) is recomputed
NOW_INTERVAL = timedelta(minutes=1)

# Margin around sunrise and sunset. astral's sunrise is when the top of the
# sun reaches the horizon, a little before its centre is above it (which is
# when the sensor can turn on), so the margin is only for safety.
DAYLIGHT_MARGIN = timedelta(minutes=1)


@dataclass(frozen=True)
class Snapshot:
    """The forecast as seen at one moment."""

    current: Period | None = None  # the period running now
    next: Period | None = None  # the next period that hasn't started yet
    today: list[Period] = field(default_factory=list)  # all of today, also past
    tomorrow: list[Period] = field(default_factory=list)

    @staticmethod
    def duration(periods: list[Period]) -> timedelta:
        """Total length of some periods."""
        return sum((end - start for start, end in periods), timedelta())


@dataclass(frozen=True)
class Now:
    """The sun's geometry for the window at one moment.

    profile_angle: degrees, None while the sun is behind the wall;
    open_limit: % of the glass that may stay uncovered (100: no sun in).
    """

    profile_angle: float | None = None
    open_limit: float = 100.0


class SunExposureForecast:
    """The sunlit periods of one window, computed ahead and cached."""

    def __init__(self, hass: HomeAssistant, exposure: SunExposure, name: str) -> None:
        """Initialize; call async_start to compute the first snapshot."""
        self.hass = hass
        self.exposure = exposure
        self.name = name
        # Whether an awning lists the window (awning_manager.py): then it has
        # the "with awning" entities
        self.under_awning = False
        self.snapshot = Snapshot()
        self._days: dict[date, list[Period]] = {}  # periods per local day
        self._listeners: list[Callable[[], None]] = []
        self._cancel_timer: CALLBACK_TYPE | None = None
        self._cancel_location: CALLBACK_TYPE | None = None
        self.now = Now()
        self._now_listeners: list[Callable[[], None]] = []
        self._cancel_now: CALLBACK_TYPE | None = None

    async def async_start(self) -> None:
        """Compute the first snapshot, and recompute if the location changes."""

        @callback
        def _location_changed(event: Event) -> None:
            self._days.clear()
            self.hass.async_create_task(self.async_refresh())

        self._cancel_location = self.hass.bus.async_listen(
            EVENT_CORE_CONFIG_UPDATE, _location_changed
        )
        await self.async_refresh()
        self.update_now()
        self._cancel_now = async_track_time_interval(
            self.hass, self.update_now, NOW_INTERVAL
        )

    @callback
    def async_stop(self) -> None:
        """Stop the timer and the location listener (on unload)."""
        self._stop_timer()
        if self._cancel_location is not None:
            self._cancel_location()
            self._cancel_location = None
        if self._cancel_now is not None:
            self._cancel_now()
            self._cancel_now = None

    @callback
    def update_now(self, _now: datetime | None = None) -> None:
        """Recompute the sun's current geometry and tell its listeners."""
        azimuth, elevation = sun_position(get_astral_observer(self.hass))(
            dt_util.utcnow()
        )
        self.now = Now(
            profile_angle=self.exposure.profile_angle(azimuth, elevation),
            open_limit=self.exposure.open_limit(azimuth, elevation),
        )
        for update in list(self._now_listeners):
            update()

    @callback
    def set_room(self, depth: float, measuring: float) -> None:
        """Change how deep the sun may reach into the room (the device's
        settings), and recompute Now with it. The sunlit periods don't
        depend on it."""
        self.exposure.set_room(depth, measuring)
        if self._cancel_now is not None:  # started
            self.update_now()

    @callback
    def async_add_now_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` once a minute, after Now is recomputed."""
        self._now_listeners.append(update)

        @callback
        def remove() -> None:
            self._now_listeners.remove(update)

        return remove

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` whenever the snapshot changes; returns the remover."""
        self._listeners.append(update)

        @callback
        def remove() -> None:
            self._listeners.remove(update)

        return remove

    async def async_refresh(self, _now: datetime | None = None) -> None:
        """Take a new snapshot, and wake up at the next change."""
        self._stop_timer()
        now = dt_util.now()
        today = now.date()
        tomorrow = today + timedelta(days=1)
        periods = await self.periods(today, today + timedelta(days=LOOKAHEAD_DAYS))
        self.snapshot = Snapshot(
            current=next((p for p in periods if p[0] <= now < p[1]), None),
            next=next((p for p in periods if p[0] > now), None),
            today=self._days[today],
            tomorrow=self._days[tomorrow],
        )
        # Wake up when the running period ends, the next one starts, or at
        # midnight (for today/tomorrow), whatever comes first.
        changes = [dt_util.start_of_local_day(tomorrow)]
        if self.snapshot.current:
            changes.append(self.snapshot.current[1])
        if self.snapshot.next:
            changes.append(self.snapshot.next[0])
        self._cancel_timer = async_track_point_in_utc_time(
            self.hass, self.async_refresh, min(changes)
        )
        for update in list(self._listeners):
            update()

    async def periods(self, first: date, last: date) -> list[Period]:
        """The sunlit periods of the local days first to last (from the cache)."""
        days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        missing = [day for day in days if day not in self._days]
        if missing:
            if len(self._days) + len(missing) > MAX_CACHED_DAYS:
                self._days.clear()
            computed = await self.hass.async_add_executor_job(
                self._compute_days,
                missing,
                get_astral_observer(self.hass),
                dt_util.get_default_time_zone(),
            )
            self._days.update(computed)
        return merge([period for day in days for period in self._days[day]])

    @callback
    def _stop_timer(self) -> None:
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None

    def _compute_days(
        self, days: list[date], observer: astral.Observer, time_zone: tzinfo
    ) -> dict[date, list[Period]]:
        """Compute the sunlit periods of whole local days (in an executor)."""
        started = time.perf_counter()
        position = sun_position(observer)
        result: dict[date, list[Period]] = {}
        for day in days:
            result[day] = [
                period
                for start, end in daylight(observer, day, time_zone)
                for period in sunlit_periods(self.exposure, position, start, end)
            ]
        _LOGGER.debug(
            "%s: computed %d day(s) in %.0f ms",
            self.name,
            len(days),
            (time.perf_counter() - started) * 1000,
        )
        return result


def sun_position(
    observer: astral.Observer,
) -> Callable[[datetime], tuple[float, float]]:
    """The sun's position at a time, computed exactly as sun.sun does it."""

    def position(when: datetime) -> tuple[float, float]:
        return astral.sun.azimuth(observer, when), astral.sun.elevation(observer, when)

    return position


def daylight(observer: astral.Observer, day: date, time_zone: tzinfo) -> list[Period]:
    """The parts of a local day in which the sun can be above the horizon.

    From sunrise to sunset, with a margin. Usually one part, but where the time
    zone is far off the location's longitude, a local day can hold the end of
    one daylight and the start of the next, so the days before and after count
    too. In polar regions, where the sun may not rise or set at all on a day,
    that day counts as all daylight or none, by the sun's elevation at noon.
    """
    start = dt_util.start_of_local_day(day)
    end = dt_util.start_of_local_day(day + timedelta(days=1))
    parts: list[Period] = []
    for nearby in (day - timedelta(days=1), day, day + timedelta(days=1)):
        try:
            sunrise, sunset = astral.sun.daylight(observer, nearby, tzinfo=time_zone)
        except ValueError:
            nearby_start = dt_util.start_of_local_day(nearby)
            noon = nearby_start + timedelta(hours=12)
            if astral.sun.elevation(observer, noon) <= 0:
                continue
            sunrise, sunset = nearby_start, nearby_start + timedelta(days=1)
        part = (
            max(start, sunrise - DAYLIGHT_MARGIN),
            min(end, sunset + DAYLIGHT_MARGIN),
        )
        if part[0] < part[1]:
            parts.append(part)
    return merge(parts)
