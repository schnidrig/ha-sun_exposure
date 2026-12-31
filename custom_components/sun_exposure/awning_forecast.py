"""Ahead of time for the awnings add-on: when an awning is needed, when the
sun reaches an area.

One PeriodForecast per calendar (calendar.py), like a window's forecast
(coordinator.py), but for any test of the sun's position:

- an awning: Clear-sky awning needed (AwningShade.needed), every area
  counted as active (who sits on the terrace isn't known ahead);
- an area: Clear-sky sun on area (the sun reaches it, no awning counted).

It computes the periods per local day between sunrise and sunset
(forecast.periods_where), in an executor thread, and caches them. The test
comes from the AwningManager's current model; when the model or a setting
changes (AwningManager.version), the cache starts over. A snapshot of the
present (the running period, the next one) is refreshed exactly when a
period starts or ends, and at midnight.

An awning's test computes clear-sky extensions, which takes milliseconds,
so it's sampled every AWNING_STEP (an area's, cheap, every STEP) and only
LOOKAHEAD_DAYS ahead for the snapshot; the calendar view asks for more.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta, tzinfo
import logging
import time

import astral

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .awning import AreaTarget, AwningShade
from .awning_manager import AwningManager
from .coordinator import MAX_CACHED_DAYS, Snapshot, daylight, sun_position
from .forecast import STEP, Period, merge, periods_where

_LOGGER = logging.getLogger(__name__)

# How often an awning's test is sampled (changes in between are found to the
# second by bisection; a need shorter than this can be missed)
AWNING_STEP = timedelta(minutes=10)

# How far ahead the snapshot looks for the next period
LOOKAHEAD_DAYS = 2

# A test of the sun's position: (azimuth, elevation) -> bool
type SunTest = Callable[[float, float], bool]


def awning_test(manager: AwningManager, awning: str) -> SunTest | None:
    """An awning's test: needed under a clear sky. None while it can't be
    computed (see its repair)."""
    shade = manager.shade
    if shade is None or awning not in shade.awnings:
        return None
    strategies = dict(manager.strategies)
    return _needed(shade, awning, strategies)


def _needed(shade: AwningShade, awning: str, strategies: dict[str, str]) -> SunTest:
    def test(azimuth: float, elevation: float) -> bool:
        return shade.needed(awning, azimuth, elevation, strategies)

    return test


def area_test(manager: AwningManager, area: str) -> SunTest | None:
    """An area's test: the sun reaches it. None while it can't be placed."""
    target = manager.shade.targets.get(area) if manager.shade else None
    if not isinstance(target, AreaTarget):
        return None

    def test(azimuth: float, elevation: float) -> bool:
        return elevation > 0 and target.lit(azimuth, elevation)

    return test


class PeriodForecast:
    """The periods in which a test of the sun holds, computed ahead and cached."""

    def __init__(
        self,
        hass: HomeAssistant,
        manager: AwningManager,
        name: str,
        make_test: Callable[[], SunTest | None],
        step: timedelta = STEP,
    ) -> None:
        """make_test: the test for the manager's current model (or None)."""
        self.hass = hass
        self.manager = manager
        self.name = name
        self.make_test = make_test
        self.step = step
        self.snapshot = Snapshot()
        self._days: dict[date, list[Period]] = {}
        self._version = manager.version
        self._listeners: list[Callable[[], None]] = []
        self._cancel_timer: CALLBACK_TYPE | None = None
        self._cancel_manager: CALLBACK_TYPE | None = None
        self._refresh = 0  # the latest refresh; async_stop outdates it too

    async def async_start(self) -> None:
        """Take the first snapshot, and start over when the model changes."""
        self._cancel_manager = self.manager.async_add_listener(self._model_changed)
        await self.async_refresh()

    @callback
    def async_stop(self) -> None:
        """Stop the timer and stop following the manager."""
        self._refresh += 1
        self._stop_timer()
        if self._cancel_manager is not None:
            self._cancel_manager()
            self._cancel_manager = None

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` whenever the snapshot changes; returns the remover."""
        self._listeners.append(update)

        @callback
        def remove() -> None:
            self._listeners.remove(update)

        return remove

    @callback
    def _model_changed(self) -> None:
        if self.manager.version == self._version:
            return
        self._version = self.manager.version
        self._days.clear()
        self.hass.async_create_task(self.async_refresh())

    async def async_refresh(self, _now: datetime | None = None) -> None:
        """Take a new snapshot, and wake up at the next change."""
        self._stop_timer()
        self._refresh += 1
        refresh = self._refresh
        now = dt_util.now()
        today = now.date()
        tomorrow = today + timedelta(days=1)
        periods = await self.periods(today, today + timedelta(days=LOOKAHEAD_DAYS))
        if refresh != self._refresh:
            return  # stopped, or a newer refresh took over, meanwhile
        self.snapshot = Snapshot(
            current=next((p for p in periods if p[0] <= now < p[1]), None),
            next=next((p for p in periods if p[0] > now), None),
            today=self._days.get(today, []),
            tomorrow=self._days.get(tomorrow, []),
        )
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
        """The periods of the local days first to last (from the cache)."""
        days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        missing = [day for day in days if day not in self._days]
        if missing:
            test = self.make_test()
            if test is None:
                return []
            if len(self._days) + len(missing) > MAX_CACHED_DAYS:
                self._days.clear()
            version = self._version
            computed = await self.hass.async_add_executor_job(
                self._compute_days,
                test,
                missing,
                get_astral_observer(self.hass),
                dt_util.get_default_time_zone(),
            )
            if version != self._version:
                return []  # the model changed meanwhile: a refresh follows
            self._days.update(computed)
        return merge([period for day in days for period in self._days[day]])

    @callback
    def _stop_timer(self) -> None:
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None

    def _compute_days(
        self,
        test: SunTest,
        days: list[date],
        observer: astral.Observer,
        time_zone: tzinfo,
    ) -> dict[date, list[Period]]:
        """Compute the periods of whole local days (in an executor)."""
        started = time.perf_counter()
        position = sun_position(observer)
        result = {
            day: [
                period
                for start, end in daylight(observer, day, time_zone)
                for period in periods_where(test, position, start, end, self.step)
            ]
            for day in days
        }
        _LOGGER.debug(
            "%s: computed %d day(s) in %.0f ms",
            self.name,
            len(days),
            (time.perf_counter() - started) * 1000,
        )
        return result
