"""Sensors of a window: when the sun comes and goes, and how long.

As the binary sensors (binary_sensor.py), they're of two kinds, and their
names start with it. Four clear-sky sensors, computed from the forecast
(coordinator.py) as if the sky were clear, updated exactly when a period
starts or ends, and at midnight:

- Clear-sky sun next (timestamp): when the sun next starts shining in
- Clear-sky sun until (timestamp): while it shines in, when it stops;
  unknown otherwise
- Clear-sky sun today, Clear-sky sun tomorrow (duration): the total time of
  the whole day

And two that follow the sun continuously, recomputed once a minute
(coordinator.Now), written only when they have moved enough:

- Profile angle (°): the sun's elevation seen from the side of the window;
  unavailable while the sun is behind the wall.
- Clear-sky open limit (%): how much of the glass, from the bottom, may stay
  uncovered so that direct sun reaches at most the window's depth into the
  room (100: no sun in, or it stays within the depth).

Timestamps work directly as time triggers (`trigger: time`, `at:` the sensor).
Clear-sky sun today is enabled by default. The others are disabled by
default, like the calendar: users enable what they need.

And one sunshine sensor, Sunshine today (duration): how long the sun has
actually shone in so far today, the time the window's Sunshine was on. With
a sunshine sensor (CONF_SUNSHINE), at startup it's worked out from that
sensor's recorded history since midnight, then followed live; without one,
the sky counts as clear: the clear-sky periods so far today.

A sunshine detector (sunshine.py) has its own Sunshine today: how long its
Sunshine was on so far today, at any time of the day. Each of its sources
has sensors instead,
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
    DEGREE,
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
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
import homeassistant.util.dt as dt_util

from .awning_entities import AreaShadeSensor, OpenLimitWithAwningSensor, awning_sensors
from .const import (
    CONF_SUNSHINE,
    DOMAIN,
    KIND_AREA,
    KIND_AWNING,
    SOURCE_LUX,
    SOURCE_PV,
)
from .coordinator import Snapshot, SunExposureForecast
from .entity import source_device, sunshine_device, window_device
from .forecast import Change, Period, sunshine_within
from .schema import is_kind, is_sunshine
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
        key="clear_sky_sun_next",
        translation_key="clear_sky_sun_next",
        entity_registry_enabled_default=False,
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda s: s.next[0] if s.next else None,
    ),
    ForecastSensorDescription(
        key="clear_sky_sun_until",
        translation_key="clear_sky_sun_until",
        entity_registry_enabled_default=False,
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda s: s.current[1] if s.current else None,
    ),
    ForecastSensorDescription(
        key="clear_sky_sun_today",
        translation_key="clear_sky_sun_today",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        value=lambda s: _minutes(Snapshot.duration(s.today)),
    ),
    ForecastSensorDescription(
        key="clear_sky_sun_tomorrow",
        translation_key="clear_sky_sun_tomorrow",
        entity_registry_enabled_default=False,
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
        async_add_entities([DetectorSunshineTodaySensor(entry.entry_id, monitor)])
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
    config = {**entry.data, **entry.options}
    if is_kind(config, KIND_AREA):
        async_add_entities([AreaShadeSensor(entry)])
        return
    if is_kind(config, KIND_AWNING):
        async_add_entities(awning_sensors(entry))
        return
    sunshine = config.get(CONF_SUNSHINE) or None
    async_add_entities(
        [
            *(
                ForecastSensor(entry.runtime_data, description)
                for description in SENSORS
            ),
            SunshineTodaySensor(entry.runtime_data, sunshine),
            ProfileAngleSensor(entry.runtime_data),
            OpenLimitSensor(entry.runtime_data),
        ]
    )
    if entry.runtime_data.under_awning:
        async_add_entities([OpenLimitWithAwningSensor(entry.runtime_data)])


class _FollowsNow(SensorEntity):
    """A value of the sun's current geometry (coordinator.Now).

    Recomputed once a minute; a new state is written only when the value has
    changed by at least `step`, or appears or disappears.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    step: float
    key: str

    def __init__(self, forecast: SunExposureForecast) -> None:
        """Initialize for a window's forecast."""
        self.forecast = forecast
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_{self.key}"
        self._attr_translation_key = self.key
        self._written: float | None = self._value()

    def _value(self) -> float | None:
        raise NotImplementedError

    @property
    def native_value(self) -> float | None:
        """The value last written."""
        return self._written

    @property
    def available(self) -> bool:
        """Unavailable while the value isn't defined."""
        return self._written is not None

    @callback
    def _now_changed(self) -> None:
        value = self._value()
        old = self._written
        if (value is None) != (old is None) or (
            value is not None and old is not None and abs(value - old) >= self.step
        ):
            self._written = value
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Follow the forecast's minute updates."""
        self._written = self._value()
        self.async_on_remove(self.forecast.async_add_now_listener(self._now_changed))


class ProfileAngleSensor(_FollowsNow):
    """The sun's profile angle relative to the window, in degrees.

    Pure geometry: its elevation seen from the side, tan ε′ = tan ε / cos α.
    Unavailable while the sun is 90° or more to the side (behind the wall).
    """

    key = "profile_angle"
    step = 0.5
    _attr_native_unit_of_measurement = DEGREE
    _attr_suggested_display_precision = 1

    def _value(self) -> float | None:
        angle = self.forecast.now.profile_angle
        return None if angle is None else round(angle, 1)


class OpenLimitSensor(_FollowsNow):
    """How much of the glass, from the bottom, may stay uncovered (%), so
    that direct sun reaches at most the window's depth into the room."""

    key = "clear_sky_open_limit"
    step = 1.0
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 0

    def _value(self) -> float | None:
        return round(self.forecast.now.open_limit, 1)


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


class _SunshineToday(SensorEntity):
    """How long the sun has shone so far today: the time a sunshine sensor
    was on, within some periods of the day.

    Unknown or unavailable counts as no sunshine. The sunshine sensor's
    changes since midnight come from the recorder at startup (without the
    recorder, from its current state), later ones as they happen. It counts
    up every SUNSHINE_TICK and starts at 0 again at midnight.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "sunshine_today"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 1

    def __init__(self) -> None:
        """Initialize with no changes yet."""
        # The sunshine sensor's changes since midnight, in time order
        self._changes: list[Change] = []

    def _periods(self, midnight: datetime, now: datetime) -> list[Period]:
        """The periods of today in which sunshine counts."""
        raise NotImplementedError

    def _today(self, midnight: datetime) -> list[Change]:
        """The changes that count today."""
        return self._changes

    @property
    def native_value(self) -> float:
        """Minutes of sunshine since midnight."""
        now = dt_util.now()
        midnight = dt_util.start_of_local_day(now)
        return _minutes(
            sunshine_within(
                self._periods(midnight, now), self._today(midnight), midnight, now
            )
        )

    @callback
    def _tick(self, *_args: Any) -> None:
        self._forget_yesterday()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Count up every SUNSHINE_TICK."""
        self.async_on_remove(
            async_track_time_interval(self.hass, self._tick, SUNSHINE_TICK)
        )

    async def _async_read_history(self, entity_id: str | None) -> None:
        """Put the sensor's changes since midnight before those seen so far.

        Called once following the changes has begun, so none is missed while
        reading; those go after the history.
        """
        history = (
            await self._async_history(entity_id, dt_util.start_of_local_day())
            if entity_id
            else None
        )
        if history is None:
            state = self.hass.states.get(entity_id) if entity_id else None
            history = [(state.last_changed, _is_on(state))] if state else []
        self._changes = sorted([*history, *self._changes], key=lambda c: c[0])
        self._forget_yesterday()
        self.async_write_ha_state()

    @callback
    def _forget_yesterday(self) -> None:
        """Drop the changes before midnight, keeping the state at midnight."""
        midnight = dt_util.start_of_local_day()
        before = [on for when, on in self._changes if when <= midnight]
        self._changes = [
            *([(midnight, before[-1])] if before else []),
            *((when, on) for when, on in self._changes if when > midnight),
        ]

    async def _async_history(
        self, entity_id: str, start: datetime
    ) -> list[Change] | None:
        """A sensor's changes since start, with its state then.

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
                entity_id,
                True,  # no attributes
                False,
                None,
                True,  # with the state at start
            )
        except Exception:
            _LOGGER.exception("%s: can't read the history of %s", self.name, entity_id)
            return None
        return [(s.last_changed, _is_on(s)) for s in states.get(entity_id, [])]


class SunshineTodaySensor(_SunshineToday):
    """How long the sun has shone in through a window today, so far.

    The window's clear-sky periods today (from the forecast) within the
    times its sunshine sensor was on: the time its Sunshine was on. Without
    a sunshine sensor the sky counts as clear all day.
    """

    def __init__(self, forecast: SunExposureForecast, sunshine: str | None) -> None:
        """Initialize for a window's forecast and its sunshine sensor, if any."""
        super().__init__()
        self.forecast = forecast
        self.sunshine = sunshine
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_sunshine_today"
        self._attr_extra_state_attributes = {CONF_SUNSHINE: sunshine}

    def _periods(self, midnight: datetime, now: datetime) -> list[Period]:
        return self.forecast.snapshot.today

    def _today(self, midnight: datetime) -> list[Change]:
        # Without a sunshine sensor, the sky is clear all day
        return self._changes if self.sunshine else [(midnight, True)]

    async def async_added_to_hass(self) -> None:
        """Follow the forecast and the sunshine sensor, after today's history."""
        await super().async_added_to_hass()
        self.async_on_remove(self.forecast.async_add_listener(self._tick))
        if self.sunshine is None:
            return

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            new = event.data["new_state"]
            when = new.last_changed if new is not None else dt_util.utcnow()
            self._changes.append((when, _is_on(new)))
            self.async_write_ha_state()

        self.async_on_remove(
            async_track_state_change_event(self.hass, [self.sunshine], _changed)
        )
        await self._async_read_history(self.sunshine)


class DetectorSunshineTodaySensor(_SunshineToday):
    """How long a sunshine detector has seen sunshine today, so far: the time
    its Sunshine was on, at any time of the day.

    Changes come from the detector's monitor as they happen; at startup,
    today's earlier ones from the recorded history of its Sunshine.
    """

    def __init__(self, entry_id: str, monitor: SunshineMonitor) -> None:
        """Initialize for a detector's monitor."""
        super().__init__()
        self.entry_id = entry_id
        self.monitor = monitor
        self._attr_device_info = sunshine_device(entry_id, monitor.name)
        self._attr_unique_id = f"sunshine_{entry_id}_sunshine_today"

    def _periods(self, midnight: datetime, now: datetime) -> list[Period]:
        return [(midnight, now)]

    async def async_added_to_hass(self) -> None:
        """Follow the monitor, after today's history of the detector's Sunshine."""
        await super().async_added_to_hass()

        @callback
        def _update() -> None:
            on = self.monitor.reading.sunshine is True
            if not self._changes or self._changes[-1][1] != on:
                self._changes.append((dt_util.utcnow(), on))
            self.async_write_ha_state()

        self.async_on_remove(self.monitor.async_add_listener(_update))
        _update()
        # The detector's Sunshine (binary_sensor.py), if it's registered yet
        entity_id = er.async_get(self.hass).async_get_entity_id(
            "binary_sensor", DOMAIN, f"sunshine_{self.entry_id}"
        )
        await self._async_read_history(entity_id)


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
