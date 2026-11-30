"""Sensors from a window's forecast: when the sun comes and goes, and how long.

Four sensors per window, all from the forecast (coordinator.py), updated
exactly when a sunlit period starts or ends, and at midnight:

- Next sunlit (timestamp): when the sun next starts shining in
- Sunlit until (timestamp): while it shines in, when it stops; unknown otherwise
- Sunlit today, Sunlit tomorrow (duration): the total sunlit time of the day

Timestamps work directly as time triggers (`trigger: time`, `at:` the sensor).
Sunlit today is enabled by default. The others are disabled by default, like the
calendar: users enable what they need.

Each source of a sunshine detector (sunshine.py) has sensors instead,
updated every minute:

- Clear-sky index (%): what it measures relative to what it would measure
  under a clear sky now; unknown at night or without data
- Expected power (W) or Expected illuminance (lx): under a clear sky now
- Calibration (diagnostic): Performance ratio (%) for a PV string, Lux factor
  (lx per W/m²) and Saturation (lx) for a light sensor. Their state is always
  what the calibration found (unknown until it has enough history); the
  attributes show the value in use, and the user's override if any.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    EntityCategory,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SOURCE_LUX, SOURCE_PV
from .coordinator import Snapshot, SunExposureForecast
from .entity import source_device, window_device
from .schema import is_sunshine
from .sunshine import Source, SunshineMonitor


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


@dataclass(frozen=True, kw_only=True)
class SourceSensorDescription(SensorEntityDescription):
    """A source's sensor, with the functions that read it.

    value: the state. For calibration sensors, also in_use and override (the
    value used, and the user's override), shown as attributes.
    """

    kinds: tuple[str, ...]  # the kinds of source that have it
    value: Callable[[Source], float | None]
    in_use: Callable[[Source], float | None] | None = None
    override: Callable[[Source], float | None] | None = None


def _round(value: float | None, digits: int = 0, factor: float = 1) -> float | None:
    return None if value is None else round(value * factor, digits)


def _percent(value: float | None) -> float | None:
    return _round(value, 1, 100)


SOURCE_SENSORS = (
    SourceSensorDescription(
        key="clear_sky_index",
        translation_key="clear_sky_index",
        kinds=(SOURCE_PV, SOURCE_LUX),
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value=lambda s: _percent(s.reading.index),
    ),
    SourceSensorDescription(
        key="expected_power",
        translation_key="expected_power",
        kinds=(SOURCE_PV,),
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value=lambda s: _round(s.reading.expected),
    ),
    SourceSensorDescription(
        key="expected_illuminance",
        translation_key="expected_illuminance",
        kinds=(SOURCE_LUX,),
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value=lambda s: _round(s.reading.expected),
    ),
    SourceSensorDescription(
        key="performance_ratio",
        translation_key="performance_ratio",
        kinds=(SOURCE_PV,),
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=1,
        value=lambda s: _percent(s.calibration.scale),
        in_use=lambda s: _percent(s.scale),
        override=lambda s: _percent(s.scale_override),
    ),
    SourceSensorDescription(
        key="lux_factor",
        translation_key="lux_factor",
        kinds=(SOURCE_LUX,),
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=f"{LIGHT_LUX}/(W/m²)",
        suggested_display_precision=1,
        value=lambda s: _round(s.calibration.scale, 2),
        in_use=lambda s: _round(s.scale, 2),
        override=lambda s: s.scale_override,
    ),
    SourceSensorDescription(
        key="saturation",
        translation_key="saturation",
        kinds=(SOURCE_LUX,),
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        suggested_display_precision=0,
        value=lambda s: s.calibration.saturation,
        in_use=lambda s: s.saturation,
        override=lambda s: s.saturation_override,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast | SunshineMonitor],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the forecast sensors of a window, or a detector's sensors."""
    if is_sunshine({**entry.data, **entry.options}):
        monitor: SunshineMonitor = entry.runtime_data
        for source in monitor.sources.values():
            async_add_entities(
                (
                    SourceSensor(entry.entry_id, monitor, source, description)
                    for description in SOURCE_SENSORS
                    if source.kind in description.kinds
                ),
                config_subentry_id=source.id,
            )
        return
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


class SourceSensor(SensorEntity):
    """One value of a source of a sunshine detector."""

    entity_description: SourceSensorDescription
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        entry_id: str,
        monitor: SunshineMonitor,
        source: Source,
        description: SourceSensorDescription,
    ) -> None:
        """Initialize for one source of a detector."""
        self.monitor = monitor
        self.source = source
        self.entity_description = description
        self._attr_device_info = source_device(
            entry_id, source.id, source.name, source.kind, monitor.device_id
        )
        self._attr_unique_id = f"sunshine_{entry_id}_{source.id}_{description.key}"

    @property
    def native_value(self) -> float | None:
        """The value, read from the source."""
        return self.entity_description.value(self.source)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """For calibration sensors: the value in use, the override, the basis."""
        description = self.entity_description
        if description.in_use is None or description.override is None:
            return None
        calibration = self.source.calibration
        return {
            "in_use": description.in_use(self.source),
            "override": description.override(self.source),
            "calibration_hours": calibration.hours,
            "calibrated_at": calibration.at.isoformat() if calibration.at else None,
        }

    async def async_added_to_hass(self) -> None:
        """Follow the monitor."""
        self.async_on_remove(self.monitor.async_add_listener(self.async_write_ha_state))
