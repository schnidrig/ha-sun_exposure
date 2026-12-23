"""Calendar of the periods in which the sun will shine through a window.

One calendar entity per window, "Clear-sky sun". Its events are the periods
from the window's forecast (coordinator.py), as if the sky were clear, so
automations can act before the sun arrives, with a calendar trigger and an
offset, and the calendar view shows the coming days. The entity is on while
an event is running; the forecast updates it exactly at the start and end
of each period.

Disabled by default: users enable the calendars they want. A disabled entity
isn't added to Home Assistant, so it asks the forecast for nothing.

Awnings add-on: an awning's calendar, "Clear-sky awning needed", and an
area's, "Clear-sky sun on area", work the same way, with a PeriodForecast
(awning_forecast.py) that the entity starts only once it's added.
"""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
import homeassistant.util.dt as dt_util

from .awning_forecast import AWNING_STEP, PeriodForecast, area_test, awning_test
from .awning_manager import AwningManager, entry_config
from .const import AREA_PREFIX, AWNING_PREFIX, KIND_AREA, KIND_AWNING
from .coordinator import SunExposureForecast
from .entity import area_device, awning_device, window_device
from .forecast import Period
from .schema import is_kind


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendar of a window, an awning or an area."""
    config = entry_config(entry)
    if is_kind(config, KIND_AWNING):
        async_add_entities([AwningCalendar(entry)])
    elif is_kind(config, KIND_AREA):
        async_add_entities([AreaCalendar(entry)])
    else:
        async_add_entities([SunExposureCalendar(entry.runtime_data)])


class SunExposureCalendar(CalendarEntity):
    """The clear-sky periods of one window, as calendar events."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "clear_sky_sun"
    _attr_entity_registry_enabled_default = False

    def __init__(self, forecast: SunExposureForecast) -> None:
        """Initialize for a window's forecast."""
        self.forecast = forecast
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_clear_sky_sun"

    @property
    def event(self) -> CalendarEvent | None:
        """The running sunlit period, or the next one."""
        snapshot = self.forecast.snapshot
        period = snapshot.current or snapshot.next
        return self._calendar_event(period) if period else None

    async def async_added_to_hass(self) -> None:
        """Follow the forecast."""
        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the clear-sky periods overlapping the given range."""
        periods = await self.forecast.periods(
            dt_util.as_local(start_date).date(), dt_util.as_local(end_date).date()
        )
        return [
            self._calendar_event(period)
            for period in periods
            if period[1] > start_date and period[0] < end_date
        ]

    def _calendar_event(self, period: Period) -> CalendarEvent:
        start, end = period
        return CalendarEvent(
            start=dt_util.as_local(start),
            end=dt_util.as_local(end),
            summary=f"{self.forecast.name}: clear-sky sun",
            description=(
                f"Direct sun through {self.forecast.name}, if the sky is clear"
            ),
        )


# --- awnings add-on ----------------------------------------------------------


class _PeriodCalendar(CalendarEntity):
    """The periods of a PeriodForecast, as calendar events."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False

    summary = "{name}"
    description = "{name}"

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        """Initialize for an awning's or area's entry."""
        manager: AwningManager = entry.runtime_data
        self.name_of = entry_config(entry)[CONF_NAME]
        self._attr_translation_key = key
        self.forecast = PeriodForecast(
            manager.hass, manager, self.name_of, *self._test(manager)
        )

    def _test(self, manager: AwningManager) -> tuple:
        """make_test and step for the forecast."""
        raise NotImplementedError

    @property
    def event(self) -> CalendarEvent | None:
        """The running period, or the next one."""
        snapshot = self.forecast.snapshot
        period = snapshot.current or snapshot.next
        return self._calendar_event(period) if period else None

    async def async_added_to_hass(self) -> None:
        """Start the forecast (only now: a disabled calendar computes nothing)."""
        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )
        self.async_on_remove(self.forecast.async_stop)
        await self.forecast.async_start()

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the periods overlapping the given range."""
        periods = await self.forecast.periods(
            dt_util.as_local(start_date).date(), dt_util.as_local(end_date).date()
        )
        return [
            self._calendar_event(period)
            for period in periods
            if period[1] > start_date and period[0] < end_date
        ]

    def _calendar_event(self, period: Period) -> CalendarEvent:
        start, end = period
        return CalendarEvent(
            start=dt_util.as_local(start),
            end=dt_util.as_local(end),
            summary=self.summary.format(name=self.name_of),
            description=self.description.format(name=self.name_of),
        )


class AwningCalendar(_PeriodCalendar):
    """Clear-sky awning needed: when the awning has something to shade."""

    summary = "{name}: awning needed"
    description = (
        "{name} has something to shade, if the sky is clear"
        " (every area counted as active)"
    )

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, "clear_sky_awning_needed")
        self._attr_device_info = awning_device(entry.entry_id, self.name_of)
        self._attr_unique_id = (
            f"{AWNING_PREFIX}{entry.entry_id}_clear_sky_awning_needed_calendar"
        )

    def _test(self, manager: AwningManager) -> tuple:
        return (lambda: awning_test(manager, self.name_of), AWNING_STEP)


class AreaCalendar(_PeriodCalendar):
    """Clear-sky sun on area: when the sun reaches the area (no awning)."""

    summary = "{name}: clear-sky sun"
    description = "Direct sun on {name}, if the sky is clear (without awnings)"

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(entry, "clear_sky_sun_on_area")
        self._attr_device_info = area_device(entry.entry_id, self.name_of)
        self._attr_unique_id = (
            f"{AREA_PREFIX}{entry.entry_id}_clear_sky_sun_on_area_calendar"
        )

    def _test(self, manager: AwningManager) -> tuple:
        return (lambda: area_test(manager, self.name_of),)
