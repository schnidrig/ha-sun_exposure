"""Calendar of the periods in which the sun will shine through a window.

One calendar entity per window, "Clear-sky sun". Its events are the periods
from the window's forecast (coordinator.py), as if the sky were clear, so
automations can act before the sun arrives, with a calendar trigger and an
offset, and the calendar view shows the coming days. The entity is on while
an event is running; the forecast updates it exactly at the start and end
of each period.

Disabled by default: users enable the calendars they want. A disabled entity
isn't added to Home Assistant, so it asks the forecast for nothing.
"""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
import homeassistant.util.dt as dt_util

from .coordinator import SunExposureForecast
from .entity import window_device
from .forecast import Period


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendar of a window."""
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
