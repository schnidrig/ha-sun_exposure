"""Calendar of the periods in which the sun will shine through a window.

One calendar entity per window configured in the UI. Its events are the
sunlit periods, computed ahead of time from the same sun positions that
sun.sun reports (astral, at Home Assistant's home location). That lets
automations act before the sun arrives, with a calendar trigger and an
offset, and shows the coming days in the calendar view.

Computing is done per local day, only between sunrise and sunset (the window
can't be sunlit at night), in an executor thread, and cached. The cache starts
over when the window is edited (the entry reloads, creating a new calendar)
and when Home Assistant's home location changes (see async_added_to_hass). The entity's
own state (on while an event is running) is updated exactly at the start and
end of each period by a timer, not by following sun.sun.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta, tzinfo
import logging
import time
from typing import Any

import astral
import astral.sun

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .exposure import SunExposure
from .forecast import Period, merge, sunlit_periods

_LOGGER = logging.getLogger(__name__)

# How far ahead the entity looks for its current or next event
LOOKAHEAD_DAYS = 3

# Forget cached days beyond this many, to keep memory bounded
MAX_CACHED_DAYS = 400

# Margin around sunrise and sunset. astral's sunrise is when the top of the
# sun reaches the horizon, a little before its centre is above it (which is
# when the sensor can turn on), so the margin is only for safety.
DAYLIGHT_MARGIN = timedelta(minutes=1)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendar of a window configured in the UI."""
    async_add_entities([SunExposureCalendar({**entry.data, **entry.options})])


class SunExposureCalendar(CalendarEntity):
    """The sunlit periods of one window, as calendar events.

    Disabled by default: users enable the calendars they want. A disabled
    entity isn't added to Home Assistant, so it computes nothing.
    """

    _attr_should_poll = False
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:sun-clock"

    def __init__(self, config: Mapping[str, Any]) -> None:
        """Initialize from a validated window config."""
        self._window = config[CONF_NAME]
        self._attr_name = f"{self._window} sun"
        self._attr_unique_id = f"sun_exposure_{self._window}_calendar"
        self.exposure = SunExposure(config)
        self._days: dict[date, list[Period]] = {}  # cached periods per local day
        self._event: CalendarEvent | None = None
        self._cancel_timer: CALLBACK_TYPE | None = None

    @property
    def event(self) -> CalendarEvent | None:
        """The running sunlit period, or the next one."""
        return self._event

    async def async_added_to_hass(self) -> None:
        """Compute the first event, and recompute when the location changes."""

        @callback
        def _location_changed(event: Event) -> None:
            self._days.clear()
            self.hass.async_create_task(self._async_refresh())

        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, _location_changed)
        )
        self.async_on_remove(self._stop_timer)
        await self._async_refresh()

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the sunlit periods overlapping the given range."""
        first = dt_util.as_local(start_date).date()
        last = dt_util.as_local(end_date).date()
        periods = await self._periods(first, last)
        return [
            self._calendar_event(period)
            for period in periods
            if period[1] > start_date and period[0] < end_date
        ]

    async def _async_refresh(self, _now: datetime | None = None) -> None:
        """Find the current or next event, and wake up when it starts or ends."""
        self._stop_timer()
        now = dt_util.now()
        today = now.date()
        periods = await self._periods(today, today + timedelta(days=LOOKAHEAD_DAYS))
        upcoming = [period for period in periods if period[1] > now]
        if upcoming:
            start, end = upcoming[0]
            self._event = self._calendar_event(upcoming[0])
            wake_up = start if start > now else end
        else:
            # No sun in the next days (e.g. a window facing north in winter):
            # look again tomorrow.
            self._event = None
            wake_up = dt_util.start_of_local_day(today + timedelta(days=1))
        self._cancel_timer = async_track_point_in_utc_time(
            self.hass, self._async_refresh, wake_up
        )
        self.async_write_ha_state()

    @callback
    def _stop_timer(self) -> None:
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None

    async def _periods(self, first: date, last: date) -> list[Period]:
        """The sunlit periods of the local days first to last, from the cache."""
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

    def _compute_days(
        self, days: list[date], observer: astral.Observer, time_zone: tzinfo
    ) -> dict[date, list[Period]]:
        """Compute the sunlit periods of whole local days (in an executor)."""
        started = time.perf_counter()
        position = _sun_position(observer)
        result: dict[date, list[Period]] = {}
        for day in days:
            result[day] = [
                period
                for start, end in _daylight(observer, day, time_zone)
                for period in sunlit_periods(self.exposure, position, start, end)
            ]
        _LOGGER.debug(
            "%s: computed %d day(s) in %.0f ms",
            self._window,
            len(days),
            (time.perf_counter() - started) * 1000,
        )
        return result

    def _calendar_event(self, period: Period) -> CalendarEvent:
        start, end = period
        return CalendarEvent(
            start=dt_util.as_local(start),
            end=dt_util.as_local(end),
            summary=f"{self._window} sunlit",
            description=f"Direct sun through {self._window}",
        )


def _sun_position(
    observer: astral.Observer,
) -> Callable[[datetime], tuple[float, float]]:
    """The sun's position at a time, computed exactly as sun.sun does it."""

    def position(when: datetime) -> tuple[float, float]:
        return astral.sun.azimuth(observer, when), astral.sun.elevation(observer, when)

    return position


def _daylight(observer: astral.Observer, day: date, time_zone: tzinfo) -> list[Period]:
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
