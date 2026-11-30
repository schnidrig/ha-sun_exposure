"""Sensors from a window's forecast: when the sun comes and goes, and how long.

Four sensors per window, all from the forecast (coordinator.py), updated
exactly when a sunlit period starts or ends, and at midnight:

- Next sunlit (timestamp): when the sun next starts shining in
- Sunlit until (timestamp): while it shines in, when it stops; unknown otherwise
- Sunlit today, Sunlit tomorrow (duration): the total sunlit time of the day

Timestamps work directly as time triggers (`trigger: time`, `at:` the sensor).
Sunlit today is enabled by default. The others are disabled by default, like the
calendar: users enable what they need.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Snapshot, SunExposureForecast
from .entity import window_device


@dataclass(frozen=True, kw_only=True)
class ForecastSensorDescription(SensorEntityDescription):
    """A sensor with the function that reads its value from the snapshot."""

    value: Callable[[Snapshot], datetime | float | None]


def _minutes(duration: timedelta) -> float:
    return round(duration.total_seconds() / 60, 1)


SENSORS = (
    ForecastSensorDescription(
        key="next_sunlit",
        entity_registry_enabled_default=False,
        name="Next sunlit",
        icon="mdi:weather-sunny-alert",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda s: s.next[0] if s.next else None,
    ),
    ForecastSensorDescription(
        key="sunlit_until",
        entity_registry_enabled_default=False,
        name="Sunlit until",
        icon="mdi:weather-sunset-down",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda s: s.current[1] if s.current else None,
    ),
    ForecastSensorDescription(
        key="sunlit_today",
        name="Sunlit today",
        icon="mdi:sun-clock-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        value=lambda s: _minutes(Snapshot.duration(s.today)),
    ),
    ForecastSensorDescription(
        key="sunlit_tomorrow",
        entity_registry_enabled_default=False,
        name="Sunlit tomorrow",
        icon="mdi:sun-clock-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        value=lambda s: _minutes(Snapshot.duration(s.tomorrow)),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the forecast sensors of a window."""
    async_add_entities(
        ForecastSensor(entry.runtime_data, description) for description in SENSORS
    )


class ForecastSensor(SensorEntity):
    """One value from a window's forecast."""

    entity_description: ForecastSensorDescription
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self, forecast: SunExposureForecast, description: ForecastSensorDescription
    ) -> None:
        """Initialize for a window's forecast."""
        self.forecast = forecast
        self.entity_description = description
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_{description.key}"

    @property
    def native_value(self) -> datetime | float | None:
        """The value, read from the forecast's current snapshot."""
        return self.entity_description.value(self.forecast.snapshot)

    async def async_added_to_hass(self) -> None:
        """Follow the forecast."""
        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )
