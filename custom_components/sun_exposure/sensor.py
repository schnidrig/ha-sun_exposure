"""Sensors from a window's forecast: when the sun comes and goes, and how long.

Four sensors per window, all from the forecast (coordinator.py), updated
exactly when a sunlit period starts or ends, and at midnight:

- Next sunlit (timestamp): when the sun next starts shining in
- Sunlit until (timestamp): while it shines in, when it stops; unknown otherwise
- Sunlit today, Sunlit tomorrow (duration): the total sunlit time of the day

Timestamps work directly as time triggers (`trigger: time`, `at:` the sensor).
Sunlit today is enabled by default. The others are disabled by default, like the
calendar: users enable what they need.

A window with a sunshine sensor (CONF_SUNSHINE) also gets Sunshine today
(duration): how long the sun has actually shone in so far today, the time
its "Sun shining in" sensor was on. At startup it's worked out from the
sunshine sensor's recorded history since midnight, then followed live.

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
import logging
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
    STATE_ON,
    EntityCategory,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
import homeassistant.util.dt as dt_util

from .const import CONF_SUNSHINE, SOURCE_LUX, SOURCE_PV
from .coordinator import Snapshot, SunExposureForecast
from .entity import source_device, window_device
from .forecast import Change, sunshine_within
from .schema import is_sunshine
from .sunshine import Source, SunshineMonitor

_LOGGER = logging.getLogger(__name__)

# How often Sunshine today counts up while the sun shines in
SUNSHINE_TICK = timedelta(minutes=1)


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
    entities: list[SensorEntity] = [
        ForecastSensor(entry.runtime_data, description) for description in SENSORS
    ]
    sunshine = {**entry.data, **entry.options}.get(CONF_SUNSHINE)
    if sunshine:
        entities.append(SunshineTodaySensor(entry.runtime_data, sunshine))
    async_add_entities(entities)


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


def _is_on(state: State | None) -> bool:
    """Whether a sunshine sensor's state says the sun shines (unknown: no)."""
    return state is not None and state.state == STATE_ON


class SunshineTodaySensor(SensorEntity):
    """How long the sun has shone in today, so far.

    The window's sunlit periods today (from the forecast) within the times
    its sunshine sensor was on: the time "Sun shining in" was on. Unknown or
    unavailable counts as no sunshine. The sunshine sensor's changes since
    midnight come from the recorder at startup (without the recorder, it
    counts from its current state), later ones as they happen. It counts up
    every SUNSHINE_TICK and starts at 0 again at midnight.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "sunshine_today"
    _attr_icon = "mdi:weather-sunny"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 1

    def __init__(self, forecast: SunExposureForecast, sunshine: str) -> None:
        """Initialize for a window's forecast and its sunshine sensor."""
        self.forecast = forecast
        self.sunshine = sunshine
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_sunshine_today"
        self._attr_extra_state_attributes = {CONF_SUNSHINE: sunshine}
        # The sunshine sensor's changes since midnight, in time order
        self._changes: list[Change] = []

    @property
    def native_value(self) -> float:
        """Minutes of sunshine through the window since midnight."""
        now = dt_util.now()
        return _minutes(
            sunshine_within(
                self.forecast.snapshot.today,
                self._changes,
                dt_util.start_of_local_day(now),
                now,
            )
        )

    async def async_added_to_hass(self) -> None:
        """Follow the sunshine sensor, after reading today's history."""

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            new = event.data["new_state"]
            when = new.last_changed if new is not None else dt_util.utcnow()
            self._changes.append((when, _is_on(new)))
            self.async_write_ha_state()

        @callback
        def _tick(*_args: Any) -> None:
            self._forget_yesterday()
            self.async_write_ha_state()

        # Follow the changes from now on, so none is missed while reading
        # the history; those go after it.
        self.async_on_remove(
            async_track_state_change_event(self.hass, [self.sunshine], _changed)
        )
        self.async_on_remove(self.forecast.async_add_listener(_tick))
        self.async_on_remove(async_track_time_interval(self.hass, _tick, SUNSHINE_TICK))
        history = await self._async_history(dt_util.start_of_local_day())
        if history is None:
            state = self.hass.states.get(self.sunshine)
            history = [(state.last_changed, _is_on(state))] if state else []
        self._changes = sorted([*history, *self._changes], key=lambda c: c[0])
        self._forget_yesterday()

    @callback
    def _forget_yesterday(self) -> None:
        """Drop the changes before midnight, keeping the state at midnight."""
        midnight = dt_util.start_of_local_day()
        before = [on for when, on in self._changes if when <= midnight]
        self._changes = [
            *([(midnight, before[-1])] if before else []),
            *((when, on) for when, on in self._changes if when > midnight),
        ]

    async def _async_history(self, start: datetime) -> list[Change] | None:
        """The sunshine sensor's changes since start, with its state then.

        None without the recorder, or if the history can't be read.
        """
        if "recorder" not in self.hass.config.components:
            return None
        # Imported here: the recorder is optional (after_dependencies).
        from homeassistant.components.recorder import get_instance  # noqa: PLC0415
        from homeassistant.components.recorder.history import (  # noqa: PLC0415
            state_changes_during_period,
        )

        try:
            states = await get_instance(self.hass).async_add_executor_job(
                state_changes_during_period,
                self.hass,
                start,
                None,
                self.sunshine,
                True,  # no attributes
                False,
                None,
                True,  # with the state at start
            )
        except Exception:
            _LOGGER.exception(
                "%s: can't read the history of %s", self.forecast.name, self.sunshine
            )
            return None
        return [(s.last_changed, _is_on(s)) for s in states.get(self.sunshine, [])]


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
