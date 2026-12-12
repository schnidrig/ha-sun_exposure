"""A sunshine detector: is the sun shining on the house right now?

One SunshineMonitor per sunshine entry (entry.runtime_data), shared by all its
entities. The detector's sources are the entry's subentries: PV strings and
light sensors (Source). Every minute, and whenever a sensor changes, each
source compares what it measures with what it would measure under a clear
sky (detection.py), and says sunshine, clouds, or that it can't tell now:
also while the sun is behind an obstacle in the source's view, if it has
one (described like a window's).

The detector combines them: sunshine as soon as one source that can tell
sees it (a source's own errors, such as a chimney's shadow on a string, snow
or a shaded light sensor, make it see clouds, rarely sunshine), clouds if all
that can tell see clouds. If none can tell (at night, with the sun low or
behind all of them), it asks the fallback binary sensors in their order, and
the first one that is on or off decides: a template on the weather, for
example. Otherwise the sunshine is unknown.

Each source is calibrated from the recorder's history of its sensor: its
long-term statistics if it has them, else its recorded states. That happens
when the entry is set up, every night, and when the user presses Recalibrate.
The user can override the calibrated values; the calibration still runs and
shows its results, but the override is what's used.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import (
    CONF_ENTITY_ID,
    CONF_NAME,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfPower,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util
from homeassistant.util.unit_conversion import PowerConverter

from . import detection
from .const import (
    CONF_AZIMUTH,
    CONF_FALLBACK,
    CONF_LUX_FACTOR,
    CONF_MIN_DIRECT,
    CONF_MIN_DIRECT_SHARE,
    CONF_MIN_ELEVATION,
    CONF_OFF_DELAY,
    CONF_OFF_INDEX,
    CONF_ON_DELAY,
    CONF_ON_INDEX,
    CONF_PEAK_POWER,
    CONF_PERFORMANCE_RATIO,
    CONF_SATURATION,
    CONF_TILT,
    CONF_VIEW,
    SOURCE_LUX,
    SOURCE_PV,
)
from .coordinator import sun_position
from .exposure import SunExposure
from .schema import SUNSHINE_OPTIONS_SCHEMA, with_thresholds

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(minutes=1)

# A sensor that hasn't changed (PV) or reported (light sensor) for this long,
# while the sun is well on it, is stuck. In daylight, PV power always varies
# a little; a light sensor may report only bigger changes, but its integration
# still reports now and then, and a saturated one may stay at its maximum.
STUCK_AFTER = timedelta(minutes=30)

# The scale of a source until it's calibrated
DEFAULT_PERFORMANCE_RATIO = 0.9  # PV
DEFAULT_LUX_FACTOR = 110.0  # light sensor, lx per W/m² of daylight


def thresholds(data: Mapping[str, Any]) -> detection.Thresholds:
    """A source's thresholds, from its data (defaults where not set)."""
    values = with_thresholds(data)
    return detection.Thresholds(
        on_index=values[CONF_ON_INDEX] / 100,
        on_delay=timedelta(minutes=values[CONF_ON_DELAY]),
        off_index=values[CONF_OFF_INDEX] / 100,
        off_delay=timedelta(minutes=values[CONF_OFF_DELAY]),
        min_elevation=values[CONF_MIN_ELEVATION],
        min_direct=values[CONF_MIN_DIRECT],
        min_direct_share=values[CONF_MIN_DIRECT_SHARE] / 100,
    )


def _number(state: State | None) -> float | None:
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        return float(state.state)
    except ValueError:
        return None


def power_in_watts(state: State | None) -> float | None:
    """The power a sensor shows, in W; None if it shows none."""
    value = _number(state)
    if value is None or state is None:
        return None
    unit = state.attributes.get("unit_of_measurement") or UnitOfPower.WATT
    try:
        return PowerConverter.convert(value, unit, UnitOfPower.WATT)
    except Exception:  # noqa: BLE001 - an unknown unit
        return None


@dataclass(frozen=True)
class SourceReading:
    """A source's view of one moment."""

    sunshine: bool | None = None  # its verdict, None if it can't tell
    limitation: str | None = None  # why it can't tell (detection.NIGHT, ...)
    index: float | None = None  # clear-sky index, None at night or without data
    expected: float | None = None  # what it would measure under a clear sky
    saturated: bool = False  # a light sensor at its maximum


class Source:
    """One source of a detector: a PV string or a light sensor (a subentry)."""

    def __init__(self, subentry: ConfigSubentry) -> None:
        """Initialize from the subentry's validated data."""
        data = subentry.data
        self.id = subentry.subentry_id
        self.name = subentry.title
        self.kind = subentry.subentry_type
        self.entity_id: str = data[CONF_ENTITY_ID]
        self.scale_override: float | None = None
        self.saturation_override: float | None = None
        if self.kind == SOURCE_PV:
            self.planes = [
                detection.Plane(
                    data[CONF_AZIMUTH], data[CONF_TILT], data[CONF_PEAK_POWER]
                )
            ]
            self.default_scale = DEFAULT_PERFORMANCE_RATIO
            if (ratio := data.get(CONF_PERFORMANCE_RATIO)) is not None:
                self.scale_override = ratio / 100
        else:
            self.planes = [detection.Plane(data[CONF_AZIMUTH], data[CONF_TILT])]
            self.default_scale = DEFAULT_LUX_FACTOR
            self.scale_override = data.get(CONF_LUX_FACTOR)
            self.saturation_override = data.get(CONF_SATURATION)
        self.weight = sum(plane.weight for plane in self.planes)
        # What it sees: while the sun is behind an obstacle, it can't tell
        self.view = SunExposure(data[CONF_VIEW]) if data.get(CONF_VIEW) else None
        self.calibration = detection.Calibration()
        self.reading = SourceReading()
        self.thresholds = thresholds(data)
        self._hysteresis = detection.Hysteresis(self.thresholds)

    @property
    def scale(self) -> float:
        """The scale in use: the override, else the calibration, else default."""
        if self.scale_override is not None:
            return self.scale_override
        if self.calibration.scale is not None:
            return self.calibration.scale
        return self.default_scale

    @property
    def saturation(self) -> float | None:
        """Where the light sensor saturates, as used: override, else found."""
        if self.saturation_override is not None:
            return self.saturation_override
        return self.calibration.saturation

    def sees_sun(self, azimuth: float, elevation: float) -> bool:
        """Whether no obstacle in its view hides the sun (always, without one)."""
        return self.view is None or self.view.is_sunlit(azimuth, elevation)

    def measure(self, state: State | None) -> float | None:
        """What the sensor shows: power in W, or illuminance in lx."""
        return power_in_watts(state) if self.kind == SOURCE_PV else _number(state)

    def _stuck(self, state: State, now: datetime) -> bool:
        since = state.last_changed if self.kind == SOURCE_PV else state.last_reported
        return now - since >= STUCK_AFTER

    def read(
        self, now: datetime, state: State | None, azimuth: float, elevation: float
    ) -> SourceReading:
        """Take a new reading, for the sensor's state and the sun's position."""
        light = detection.clear_sky_planes(self.planes, azimuth, elevation)
        expected = self.scale * self.weight * light.total
        value = self.measure(state)
        saturation = self.saturation
        saturated = (
            value is not None
            and saturation is not None
            and value >= saturation * detection.SATURATION_MARGIN
        )
        limitation = detection.limitation(elevation, light, self.thresholds)
        if limitation is None and not self.sees_sun(azimuth, elevation):
            limitation = detection.SHADED
        index = value / expected if value is not None and expected > 0 else None
        if limitation is None:
            if (
                value is None
                or state is None
                or (not saturated and self._stuck(state, now))
            ):
                limitation = detection.NO_DATA
            elif value <= 0:
                limitation = detection.NO_OUTPUT
        if limitation is not None or index is None:
            verdict = self._hysteresis.update(now, None)
        else:
            # A saturated sensor would show more if it could: sunshine.
            if saturated:
                index = max(index, self.thresholds.on_index)
            verdict = self._hysteresis.update(now, index)
        self.reading = SourceReading(
            sunshine=verdict,
            limitation=limitation,
            index=index,
            expected=expected if elevation > 0 else None,
            saturated=saturated,
        )
        return self.reading


@dataclass(frozen=True)
class Reading:
    """The detector's verdict at one moment."""

    sunshine: bool | None = None
    # The sources that decided (their names), or the fallback's entity ID
    decided_by: list[str] = field(default_factory=list)


def combine(sources: list[Source]) -> tuple[bool | None, list[str]]:
    """Sunshine if one source sees it, clouds if all that can tell see clouds."""
    sunny = [s.name for s in sources if s.reading.sunshine]
    if sunny:
        return True, sunny
    cloudy = [s.name for s in sources if s.reading.sunshine is False]
    if cloudy:
        return False, cloudy
    return None, []


class SunshineMonitor:
    """Sunshine now, from the detector's sources and fallback sensors."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize from the entry and its subentries; call async_start."""
        self.hass = hass
        self.entry_id = entry.entry_id
        self.name: str = entry.data[CONF_NAME]
        options = SUNSHINE_OPTIONS_SCHEMA(dict(entry.options))
        self.fallback: list[str] = list(options[CONF_FALLBACK])
        self.sources: dict[str, Source] = {
            subentry_id: Source(subentry)
            for subentry_id, subentry in entry.subentries.items()
            if subentry.subentry_type in (SOURCE_PV, SOURCE_LUX)
        }
        self.reading = Reading()
        self.device_id = ""  # the detector's device (set by async_setup_entry)
        self._listeners: list[Callable[[], None]] = []
        self._unsubscribe: list[CALLBACK_TYPE] = []

    async def async_start(self) -> None:
        """Take the first reading, follow the sensors, and calibrate."""

        @callback
        def _state_changed(event: Event[EventStateChangedData]) -> None:
            self.async_update()

        @callback
        def _tick(now: datetime) -> None:
            self.async_update()

        async def _nightly(now: datetime) -> None:
            await self.async_calibrate()

        entities = [s.entity_id for s in self.sources.values()] + self.fallback
        self._unsubscribe = [
            async_track_state_change_event(self.hass, entities, _state_changed),
            async_track_time_interval(self.hass, _tick, UPDATE_INTERVAL),
            async_track_time_change(self.hass, _nightly, hour=3, minute=21, second=0),
        ]
        self.async_update()
        # The recorder may take a while: don't hold up the setup for it.
        self.hass.async_create_background_task(
            self.async_calibrate(), f"sun_exposure calibrate {self.name}"
        )

    @callback
    def async_stop(self) -> None:
        """Stop following the sensors and the clock (on unload)."""
        for unsubscribe in self._unsubscribe:
            unsubscribe()
        self._unsubscribe = []

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` after every reading; returns the remover."""
        self._listeners.append(update)

        @callback
        def remove() -> None:
            self._listeners.remove(update)

        return remove

    @callback
    def async_update(self) -> None:
        """Take a new reading of all sources, combine them, tell the entities."""
        now = dt_util.utcnow()
        azimuth, elevation = sun_position(get_astral_observer(self.hass))(now)
        for source in self.sources.values():
            source.read(now, self.hass.states.get(source.entity_id), azimuth, elevation)
        sunshine, decided_by = combine(list(self.sources.values()))
        if sunshine is None:
            for entity_id in self.fallback:
                fallback = self.hass.states.get(entity_id)
                if fallback is not None and fallback.state in (STATE_ON, STATE_OFF):
                    sunshine, decided_by = fallback.state == STATE_ON, [entity_id]
                    break
        self.reading = Reading(sunshine, decided_by)
        for update in list(self._listeners):
            update()

    async def async_calibrate(self, source_id: str | None = None) -> None:
        """Calibrate one source, or all, from their sensors' history."""
        sources = (
            [self.sources[source_id]] if source_id else list(self.sources.values())
        )
        position = sun_position(get_astral_observer(self.hass))
        for source in sources:
            history = await self._async_history(source)
            if history is None:
                continue
            calibration = await self.hass.async_add_executor_job(
                lambda s=source, h=history: detection.calibrate(
                    s.planes,
                    h,
                    position,
                    saturates=s.kind == SOURCE_LUX,
                    at=dt_util.utcnow(),
                    visible=s.sees_sun if s.view is not None else None,
                )
            )
            _LOGGER.debug(
                "%s, %s: scale %s from %d hours, saturation %s",
                self.name,
                source.name,
                calibration.scale,
                calibration.hours,
                calibration.saturation,
            )
            # A calibration from too few hours doesn't replace a good one.
            if calibration.calibrated or not source.calibration.calibrated:
                source.calibration = calibration
        self.async_update()

    async def _async_history(
        self, source: Source
    ) -> list[detection.HourStatistics] | None:
        """Hourly statistics of a source's sensor over the last weeks.

        From the long-term statistics if the sensor has them (30 days, the
        usual case for sensors with a state_class), else computed from its
        recorded states (as many days as the recorder keeps). None without
        the recorder.
        """
        if "recorder" not in self.hass.config.components:
            return None
        # Imported here: the recorder is optional (after_dependencies).
        from homeassistant.components.recorder import get_instance  # noqa: PLC0415
        from homeassistant.components.recorder.history import (  # noqa: PLC0415
            state_changes_during_period,
        )
        from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
            statistics_during_period,
        )

        end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
        start = end - timedelta(days=detection.CALIBRATION_DAYS)
        units = {"power": UnitOfPower.WATT} if source.kind == SOURCE_PV else None
        recorder = get_instance(self.hass)
        try:
            statistics = await recorder.async_add_executor_job(
                statistics_during_period,
                self.hass,
                start,
                end,
                {source.entity_id},
                "hour",
                units,
                {"mean", "min", "max"},
            )
            rows = statistics.get(source.entity_id, [])
            if rows:
                return [
                    detection.HourStatistics(
                        start=dt_util.utc_from_timestamp(row["start"]),
                        mean=row.get("mean"),
                        min=row.get("min"),
                        max=row.get("max"),
                    )
                    for row in rows
                ]
            states = await recorder.async_add_executor_job(
                state_changes_during_period,
                self.hass,
                start,
                end,
                source.entity_id,
                True,  # no attributes; the unit is taken from the current state
                False,
                None,
                True,
            )
        except Exception:
            _LOGGER.exception(
                "%s: can't read the history of %s", self.name, source.entity_id
            )
            return None
        current = self.hass.states.get(source.entity_id)
        unit = current.attributes.get("unit_of_measurement") if current else None
        points = []
        for state in states.get(source.entity_id, []):
            value = _number(state)
            if value is not None and source.kind == SOURCE_PV and unit:
                try:
                    value = PowerConverter.convert(value, unit, UnitOfPower.WATT)
                except Exception:  # noqa: BLE001 - an unknown unit
                    value = None
            points.append((state.last_changed, value))
        return detection.hourly(points, start, end)
