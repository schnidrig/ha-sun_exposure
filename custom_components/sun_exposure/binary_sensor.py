"""Binary sensors that say whether the sun shines through a window.

Every window's entities are of one of two kinds, and their names start with
it:

- Clear-sky sun: computed from the window's geometry, as if the sky were
  clear. "Clear-sky sun" is on while the sun would shine in.
- Sunshine: what actually happens. "Sunshine" is on while the sun can shine
  in and the window's sunshine sensor (CONF_SUNSHINE) says it shines. A
  window without a sunshine sensor assumes a clear sky: its Sunshine is the
  same as its Clear-sky sun.

Every sensor belongs to a config entry (a window set up in the UI, see
config_flow.py). Windows still configured in YAML are imported into config
entries at startup (async_setup_platform below) and get their sensors from
there. The state comes from the window's forecast (coordinator.py). The
geometry is in exposure.py, the validation of the configuration in schema.py.

A sunshine detector (sunshine.py) has a binary sensor that says whether the
sun shines on the house, from its sources or its fallback sensors, and each
source one with its own verdict.

YAML example (imported):

    binary_sensor:
      - platform: sun_exposure
        name: Living Room
        orientation: 180
        openings:
          - azimuth: 120
            above: [{ elevation: 3 }]
            below: [{ azimuth: 180, elevation: 50 }]
          - azimuth: 240
"""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.binary_sensor import (
    PLATFORM_SCHEMA as BINARY_SENSOR_PLATFORM_SCHEMA,
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.const import (
    CONF_NAME,
    CONF_PLATFORM,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
    AddEntitiesCallback,
)
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
import homeassistant.util.dt as dt_util

from .awning_entities import AreaSunSensor, BeyondDepthWithAwningSensor, NeededSensor
from .awning_manager import window_place
from .const import (
    ATTR_ALONG,
    ATTR_FACADE,
    ATTR_FACADE_ORIENTATION,
    CONF_DESCRIPTION,
    CONF_ORIENTATION,
    CONF_SUNSHINE,
    DOMAIN,
    KIND_AREA,
    KIND_AWNING,
)
from .coordinator import SunExposureForecast
from .entity import source_device, sunshine_device, window_device
from .forecast import Period
from .schema import WINDOW_FIELDS, is_kind, is_sunshine, validate_geometry
from .sunshine import Source, SunshineMonitor

_LOGGER = logging.getLogger(__name__)

ATTR_PERIODS_TODAY = "periods_today"
ATTR_PERIODS_TOMORROW = "periods_tomorrow"


def _periods(periods: list[Period]) -> list[dict[str, str]]:
    """Periods as a list of {start, end}, in local time (ISO format)."""
    return [
        {
            "start": dt_util.as_local(start).isoformat(),
            "end": dt_util.as_local(end).isoformat(),
        }
        for start, end in periods
    ]


# YAML: the binary_sensor platform schema with the window's fields, validated
# the same way as a config entry (see schema.py).
PLATFORM_SCHEMA = vol.All(
    BINARY_SENSOR_PLATFORM_SCHEMA.extend(WINDOW_FIELDS), validate_geometry
)


# --------------------------------------------------------------------------
# Platform and entity


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Import a window configured in YAML into a config entry.

    Creates no entity itself: the config entry does. A window already
    imported (same name) is left as it is; changes in YAML have no effect
    any more, which the repair issue explains.
    """
    window = {key: value for key, value in config.items() if key != CONF_PLATFORM}
    hass.async_create_task(
        hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_IMPORT}, data=window
        )
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        "yaml_imported",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="yaml_imported",
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a window, or of a sunshine detector.

    The options flow stores edits in entry.options; they take precedence over
    what the config flow stored in entry.data.
    """
    config = {**entry.data, **entry.options}
    if is_sunshine(config):
        monitor: SunshineMonitor = entry.runtime_data
        async_add_entities([SunshineSensor(entry.entry_id, monitor)])
        for source in monitor.sources.values():
            async_add_entities(
                [SourceSunshineSensor(entry.entry_id, monitor, source)],
                config_subentry_id=source.id,
            )
        return
    if is_kind(config, KIND_AREA):
        async_add_entities([AreaSunSensor(entry)])
        return
    if is_kind(config, KIND_AWNING):
        async_add_entities([NeededSensor(entry)])
        return
    async_add_entities(
        [
            ClearSkySunSensor(config, entry.runtime_data),
            WindowSunshineSensor(
                config, entry.runtime_data, config.get(CONF_SUNSHINE) or None
            ),
            ClearSkySunBeyondDepthSensor(config, entry.runtime_data),
        ]
    )
    if entry.runtime_data.under_awning:
        async_add_entities([BeyondDepthWithAwningSensor(entry.runtime_data)])


class ClearSkySunBeyondDepthSensor(BinarySensorEntity):
    """On while direct sun would reach further into the room than the
    window's depth: while the clear-sky open limit is below 100 %.

    Pure geometry, for integrations that take a binary input. Follows the
    forecast's minute updates (coordinator.Now); disabled by default.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "clear_sky_sun_beyond_depth"
    _attr_entity_registry_enabled_default = False

    def __init__(
        self, config: Mapping[str, Any], forecast: SunExposureForecast
    ) -> None:
        """Initialize from a validated window config and its forecast."""
        self._attr_device_info = window_device(config[CONF_NAME])
        self._attr_unique_id = (
            f"sun_exposure_{config[CONF_NAME]}_clear_sky_sun_beyond_depth"
        )
        self.forecast = forecast
        self._written = self._value()

    def _value(self) -> bool:
        return self.forecast.now.open_limit < 100

    @property
    def is_on(self) -> bool:
        """Whether the sun would reach beyond the depth."""
        return self._written

    @callback
    def _now_changed(self) -> None:
        if (value := self._value()) != self._written:
            self._written = value
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Follow the forecast's minute updates."""
        self._written = self._value()
        self.async_on_remove(self.forecast.async_add_now_listener(self._now_changed))


class ClearSkySunSensor(BinarySensorEntity):
    """On while the sun would shine through the window under a clear sky.

    The state comes from the window's forecast (coordinator.py): on while a
    sunlit period is running. The forecast switches it exactly at the start
    and end of each period, the same moments the calendar and the timestamp
    sensors show. It never polls, and doesn't need sun.sun.

    Attributes, none of them recorded in the history (they don't change with
    the state, and would only fill the database):
    - description: the window's description, if any
    - orientation: the azimuth straight out of the window, e.g. for sorting
      the windows the way the sun goes round (the overview dashboard does)
    - facade, facade_orientation, along: with a position (awnings), the
      window's facade and how far along it, to the right looking out: the
      dashboard sorts the windows of a facade by it
    - periods_today, periods_tomorrow: the sunlit periods from the forecast,
      as a list of {start, end} (local times), e.g. for templates
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "clear_sky_sun"
    _unrecorded_attributes = frozenset(
        {
            CONF_DESCRIPTION,
            CONF_ORIENTATION,
            ATTR_PERIODS_TODAY,
            ATTR_PERIODS_TOMORROW,
            ATTR_FACADE,
            ATTR_FACADE_ORIENTATION,
            ATTR_ALONG,
        }
    )

    def __init__(
        self, config: Mapping[str, Any], forecast: SunExposureForecast
    ) -> None:
        """Initialize from a validated window config and its forecast.

        No device class: "light" would show "Light detected", as if it were
        measured.
        """
        self._attr_device_info = window_device(config[CONF_NAME])
        self._attr_unique_id = f"sun_exposure_{config[CONF_NAME]}_clear_sky_sun"
        self.forecast = forecast
        self._description = config.get(CONF_DESCRIPTION)
        self._orientation = config[CONF_ORIENTATION]
        self._config = config

    @property
    def is_on(self) -> bool:
        """Whether a sunlit period is running now."""
        return self.forecast.snapshot.current is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The orientation, description and today's and tomorrow's periods."""
        snapshot = self.forecast.snapshot
        attributes: dict[str, Any] = {
            CONF_ORIENTATION: self._orientation,
            ATTR_PERIODS_TODAY: _periods(snapshot.today),
            ATTR_PERIODS_TOMORROW: _periods(snapshot.tomorrow),
        }
        if self._description:
            attributes[CONF_DESCRIPTION] = self._description
        if self.hass is not None and (place := window_place(self.hass, self._config)):
            attributes.update(place)
        return attributes

    async def async_added_to_hass(self) -> None:
        """Follow the forecast (it stops calling when the entity is removed)."""
        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )


class WindowSunshineSensor(BinarySensorEntity):
    """On while the sun actually shines through the window.

    The window's geometry (its forecast) and its sunshine sensor, such as a
    sunshine detector: off while the sun can't shine in, whatever the sky;
    otherwise the sunshine sensor's state, and unknown while that's unknown.
    Without a sunshine sensor the sky counts as clear: the same as Clear-sky
    sun. The attribute `sunshine` is the sensor it follows, or None.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "sunshine"
    _attr_device_class = BinarySensorDeviceClass.LIGHT

    def __init__(
        self,
        config: Mapping[str, Any],
        forecast: SunExposureForecast,
        sunshine: str | None,
    ) -> None:
        """Initialize for a window's forecast and its sunshine sensor, if any."""
        self._attr_device_info = window_device(config[CONF_NAME])
        self._attr_unique_id = f"sun_exposure_{config[CONF_NAME]}_sunshine"
        self._attr_extra_state_attributes = {CONF_SUNSHINE: sunshine}
        self.forecast = forecast
        self.sunshine = sunshine

    @property
    def is_on(self) -> bool | None:
        """Whether the sun shines in; None if it could, but nobody knows."""
        if self.forecast.snapshot.current is None:
            return False
        if self.sunshine is None:
            return True
        state = self.hass.states.get(self.sunshine)
        if state is None or state.state not in (STATE_ON, STATE_OFF):
            return None
        return state.state == STATE_ON

    async def async_added_to_hass(self) -> None:
        """Follow the forecast and the sunshine sensor."""

        @callback
        def _sunshine_changed(event: Event[EventStateChangedData]) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )
        if self.sunshine is None:
            return
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self.sunshine], _sunshine_changed
            )
        )


def _on_off(value: bool | None) -> str | None:
    return None if value is None else STATE_ON if value else STATE_OFF


class SunshineSensor(BinarySensorEntity):
    """On while the sun shines on the house: a sunshine detector's verdict.

    On as soon as one source that can tell sees sunshine, off if all that can
    tell see clouds; else the first fallback sensor that is on or off decides;
    else unknown.

    Attributes:
    - decided_by: the sources that decided (their names), or the fallback
      sensor's entity ID
    - sources: each source's verdict (on, off, or None if it can't tell) and,
      if it can't tell, why (limitation)
    - fallback: the fallback sensors, in their order
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "sunshine"
    # The detector's main entity: named just like its device
    _attr_name = None
    _attr_device_class = BinarySensorDeviceClass.LIGHT

    def __init__(self, entry_id: str, monitor: SunshineMonitor) -> None:
        """Initialize for a detector's monitor."""
        self.monitor = monitor
        self._attr_device_info = sunshine_device(entry_id, monitor.name)
        self._attr_unique_id = f"sunshine_{entry_id}"

    @property
    def is_on(self) -> bool | None:
        """Whether the sun shines, or None if nobody can tell."""
        return self.monitor.reading.sunshine

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Who decided, and every source's verdict."""
        return {
            "decided_by": self.monitor.reading.decided_by,
            "fallback": self.monitor.fallback,
            "sources": {
                source.name: {
                    "sunshine": _on_off(source.reading.sunshine),
                    "limitation": source.reading.limitation,
                }
                for source in self.monitor.sources.values()
            },
        }

    async def async_added_to_hass(self) -> None:
        """Follow the monitor."""
        self.async_on_remove(self.monitor.async_add_listener(self.async_write_ha_state))


class SourceSunshineSensor(BinarySensorEntity):
    """One source's own verdict: on, off, or unknown if it can't tell.

    Attributes:
    - limitation: why it can't tell (night, sun_low, sun_not_on_plane,
      shaded, no_data, no_output), or None
    - saturated: a light sensor at its maximum (counts as sunshine)
    - kind: pv (a PV string) or lux (a light sensor)
    - sensor: the sensor it measures with (power or illuminance)
    - azimuth, tilt: where it faces and how steep it is (degrees)
    - on_index, off_index: the clear-sky index (%) at which it sees sunshine,
      and below which clouds; on_delay, off_delay: for how long (minutes)
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "source_sunshine"
    _attr_device_class = BinarySensorDeviceClass.LIGHT
    # Fixed per source: not worth recording with every state
    _unrecorded_attributes = frozenset(
        {
            "kind",
            "sensor",
            "azimuth",
            "tilt",
            "on_index",
            "off_index",
            "on_delay",
            "off_delay",
        }
    )

    def __init__(self, entry_id: str, monitor: SunshineMonitor, source: Source) -> None:
        """Initialize for one source of a detector."""
        self.monitor = monitor
        self.source = source
        self._attr_device_info = source_device(
            entry_id, source.id, source.name, source.kind, monitor.device_id
        )
        self._attr_unique_id = f"sunshine_{entry_id}_{source.id}_sunshine"

    @property
    def is_on(self) -> bool | None:
        """The source's verdict."""
        return self.source.reading.sunshine

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Why it can't tell, whether it's saturated, and what it is."""
        reading = self.source.reading
        plane = self.source.planes[0]
        thresholds = self.source.thresholds
        return {
            "limitation": reading.limitation,
            "saturated": reading.saturated,
            "kind": self.source.kind,
            "sensor": self.source.entity_id,
            "azimuth": plane.azimuth,
            "tilt": plane.tilt,
            "on_index": round(thresholds.on_index * 100, 1),
            "off_index": round(thresholds.off_index * 100, 1),
            "on_delay": thresholds.on_delay.total_seconds() / 60,
            "off_delay": thresholds.off_delay.total_seconds() / 60,
        }

    async def async_added_to_hass(self) -> None:
        """Follow the monitor."""
        self.async_on_remove(self.monitor.async_add_listener(self.async_write_ha_state))
