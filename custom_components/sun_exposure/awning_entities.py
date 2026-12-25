"""The entities of the awnings add-on, for all platforms.

All of them follow the AwningManager (awning_manager.py) and write a new
state only when their value changes.

An awning's device:
- Clear-sky extension (sensor, %): the cover position that gives every
  target its required shade under a clear sky; attributes: what each target
  needs, which one decides, which can't be shaded enough, and with a
  motorised valance what the other strategy would do
- Clear-sky extension for <target> (sensor, %, one per target, disabled by
  default)
- Clear-sky valance (sensor, %: how far down), with a motorised valance
- Clear-sky awning needed (binary sensor): the clear-sky extension is
  above 0, and fully out it shades at least Least shade worth extending
  (default 10 %) of a target's sunlit part
- Sunshine (binary sensor): needed, and its sunshine sensor (CONF_SUNSHINE,
  as a window's) says the sun shines; without one, the same as needed
- Least shade worth extending (number, %, configuration)
- Valance strategy (select), with a motorised valance

An area's device:
- Clear-sky sun on area (binary sensor): the sun reaches it, without any
  awning
- Sunshine (binary sensor): the sun reaches it and its sunshine sensor says
  the sun shines; without one, the same as Clear-sky sun on area
- Shade on area (sensor, %, live): how much of it is in shade now
- Required shade (number, %), Active (switch): its settings

A window under an awning (on the window's device):
- Open limit with awning (sensor, %, live): the open limit with its awnings
  where they are now
- Sun beyond depth with awning (binary sensor): that open limit is below 100
- Sun allowed on the glass (number, %): how much of the glass width may get
  sun beyond the depth, ignored by both the open limit with awning and the
  clear-sky extension (a strip through the gap between two awnings)
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_NAME,
    PERCENTAGE,
    STATE_OFF,
    STATE_ON,
    EntityCategory,
)
from homeassistant.core import Event, EventStateChangedData, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_state_change_event

from .awning import STRATEGIES, STRATEGY_ARMS_FIRST
from .awning_forecast import PeriodForecast, area_test
from .awning_manager import AwningManager, entry_config, get_manager, window_place
from .const import (
    AREA_PREFIX,
    ATTR_ALONG,
    ATTR_FACADE,
    ATTR_FACADE_ORIENTATION,
    ATTR_PERIODS_TODAY,
    ATTR_PERIODS_TOMORROW,
    AWNING_PREFIX,
    CONF_AREAS,
    CONF_CORNERS,
    CONF_FACADE,
    CONF_OFFSET,
    CONF_POSITION,
    CONF_SUNSHINE,
    CONF_VALANCE_COVER,
    CONF_VALANCE_DROP,
    CONF_WINDOWS,
    DEFAULT_MIN_GAIN,
    DOMAIN,
    SETTING_ACTIVE,
    SETTING_MIN_GAIN,
    SETTING_REQUIRED_SHADE,
    SETTING_SUN_ALLOWED,
    SETTING_VALANCE_STRATEGY,
)
from .coordinator import SunExposureForecast
from .entity import area_device, awning_device, periods_attribute, window_device


def motorised(config: dict[str, Any]) -> bool:
    """Whether an awning's valance can drop (has a cover and a drop)."""
    return bool(config.get(CONF_VALANCE_COVER) and config.get(CONF_VALANCE_DROP))


# Where an awning or area is along the house (as a window's Clear-sky sun
# says it): not recorded, they don't change with the state
PLACE_ATTRIBUTES = frozenset({ATTR_FACADE, ATTR_FACADE_ORIENTATION, ATTR_ALONG})


def place(hass, config: dict[str, Any]) -> dict[str, Any]:
    """An awning's or area's place along the house, as window_place gives a
    window's: its facade, the facade's orientation, and how far along (an
    awning's offset, an area's middle). Empty if the facade doesn't exist."""
    if hass is None or not config.get(CONF_FACADE):
        return {}
    offset = config.get(CONF_OFFSET)
    if offset is None and config.get(CONF_CORNERS):
        offsets = [float(c[CONF_OFFSET]) for c in config[CONF_CORNERS]]
        offset = (min(offsets) + max(offsets)) / 2
    if offset is None:
        return {}
    position = {CONF_FACADE: config[CONF_FACADE], CONF_OFFSET: offset}
    return window_place(hass, {CONF_POSITION: position}) or {}


class _Sunshine:
    """Sunshine of an awning or area: its clear-sky state (_clear_sky) and
    its sunshine sensor, as a window's Sunshine: off while the clear sky
    says off, else the sensor's state, unknown while that's unknown. Without
    a sunshine sensor the sky counts as clear. Attribute `sunshine`: the
    sensor it follows, or None."""

    _attr_device_class = BinarySensorDeviceClass.LIGHT

    sunshine: str | None
    hass: Any

    def _clear_sky(self) -> bool | None:
        raise NotImplementedError

    def _snapshot(self) -> Any:
        return (self.available, self.is_on)  # type: ignore[attr-defined]

    @property
    def is_on(self) -> bool | None:
        """Whether the sun actually shines on it; None if nobody knows."""
        clear = self._clear_sky()
        if not clear:
            return clear
        if self.sunshine is None:
            return True
        state = self.hass.states.get(self.sunshine)
        if state is None or state.state not in (STATE_ON, STATE_OFF):
            return None
        return state.state == STATE_ON

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The sunshine sensor it follows."""
        return {CONF_SUNSHINE: self.sunshine}

    async def async_added_to_hass(self) -> None:
        """Follow the manager and the sunshine sensor."""
        await super().async_added_to_hass()  # type: ignore[misc]
        if self.sunshine is None:
            return

        @callback
        def _sunshine_changed(event: Event[EventStateChangedData]) -> None:
            self._changed()  # type: ignore[attr-defined]

        self.async_on_remove(  # type: ignore[attr-defined]
            async_track_state_change_event(
                self.hass, [self.sunshine], _sunshine_changed
            )
        )


class _Follows(Entity):
    """An entity that follows the manager, writing only changes."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, manager: AwningManager) -> None:
        """Initialize for the manager."""
        self.manager = manager
        self._last: Any = object()

    def _snapshot(self) -> Any:
        """What the state is made of; a change writes the state."""
        raise NotImplementedError

    @callback
    def _changed(self) -> None:
        snapshot = self._snapshot()
        if snapshot != self._last:
            self._last = snapshot
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Follow the manager's updates."""
        self._last = self._snapshot()
        self.async_on_remove(self.manager.async_add_listener(self._changed))


# --- an awning ---------------------------------------------------------------


class _AwningEntity(_Follows):
    def __init__(self, entry: ConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data)
        self.awning = entry_config(entry)[CONF_NAME]
        self._attr_device_info = awning_device(entry.entry_id, self.awning)
        self._attr_unique_id = f"{AWNING_PREFIX}{entry.entry_id}_{key}"
        self._attr_translation_key = key

    @property
    def available(self) -> bool:
        """Unavailable while the awning can't be computed (see its repair)."""
        return self.awning in self.manager.awnings

    def _result(self):
        return self.manager.clear_sky.awnings.get(self.awning)


class ExtensionSensor(_AwningEntity, SensorEntity):
    """Clear-sky extension: the cover position that shades every target.

    Its attributes also say where the awning is along the house (facade,
    facade_orientation, along), as a window's Clear-sky sun does: the
    dashboard orders the awnings by it."""

    _unrecorded_attributes = PLACE_ATTRIBUTES
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, "clear_sky_extension")
        self.config = entry_config(entry)
        self.motorised = motorised(self.config)

    def _snapshot(self) -> Any:
        return (self.available, self.native_value, self._attrs())

    @property
    def native_value(self) -> float | None:
        """The extension, %."""
        result = self._result()
        return None if result is None else round(result.extension, 1)

    def _attrs(self) -> dict[str, Any]:
        result = self._result()
        if result is None:
            return {}
        shade = self.manager.shade
        # Every target of the awning, also those that need nothing now (0)
        listed = {
            name: 0.0
            for name, over in (shade.under.items() if shade else [])
            if self.awning in over
        }
        attributes: dict[str, Any] = {
            "targets": dict(sorted({**listed, **result.targets}.items())),
            "deciding": result.deciding,
            "insufficient": list(result.insufficient),
            # What it could shade fully out (%), for those that need shade
            "gains": {
                name: round(gain * 100, 1)
                for name, gain in sorted(result.gains.items())
            },
        }
        # For blind controllers: which cover this is for
        if cover := self.manager.covers.get(self.awning):
            attributes["cover"] = cover
        if valance := self.manager.valance_covers.get(self.awning):
            attributes["valance_cover"] = valance
        if self.motorised:
            strategy = self.manager.strategies.get(self.awning, STRATEGY_ARMS_FIRST)
            other = self.manager.other.awnings.get(self.awning)
            attributes["strategy"] = strategy
            if other is not None:
                attributes["other_strategy"] = next(
                    s for s in STRATEGIES if s != strategy
                )
                attributes["other_extension"] = round(other.extension, 1)
                attributes["other_valance"] = round(other.valance, 1)
        attributes.update(place(self.hass, self.config))
        return attributes

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """What each target needs, and why."""
        return self._attrs()


class TargetExtensionSensor(_AwningEntity, SensorEntity):
    """Clear-sky extension for one target."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry: ConfigEntry, target: str) -> None:
        """Initialize for one target of an awning."""
        super().__init__(entry, f"extension_for_{target}")
        self.target = target
        self._attr_translation_key = "clear_sky_extension_for"
        self._attr_translation_placeholders = {"target": target}

    def _snapshot(self) -> Any:
        return (self.available, self.native_value)

    @property
    def native_value(self) -> float | None:
        """What this target needs from the awning, %."""
        result = self._result()
        if result is None:
            return None
        return round(result.targets.get(self.target, 0.0), 1)


class ValanceSensor(_AwningEntity, SensorEntity):
    """Clear-sky valance: how far down the motorised valance should be, %."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, "clear_sky_valance")

    def _snapshot(self) -> Any:
        return (self.available, self.native_value)

    @property
    def native_value(self) -> float | None:
        """The drop, % (0: up)."""
        result = self._result()
        return None if result is None else round(result.valance, 1)


class NeededSensor(_AwningEntity, BinarySensorEntity):
    """Clear-sky awning needed: the clear-sky extension is above 0, and
    fully out the awning shades a meaningful part of one of its targets."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, "clear_sky_awning_needed")

    def _snapshot(self) -> Any:
        return (self.available, self.is_on)

    @property
    def is_on(self) -> bool | None:
        """On while the awning has something to shade."""
        result = self._result()
        return None if result is None else result.helps


class AwningSunshineSensor(_Sunshine, _AwningEntity, BinarySensorEntity):
    """Sunshine: the awning is needed (Clear-sky awning needed) and the sun
    actually shines, by its sunshine sensor. For a blind controller's sun
    sensor: on only while going out helps."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, "sunshine")
        self.sunshine = entry_config(entry).get(CONF_SUNSHINE) or None

    def _clear_sky(self) -> bool | None:
        result = self._result()
        return None if result is None else result.helps


class StrategySelect(_AwningEntity, SelectEntity):
    """Valance strategy: arms first or valance first. Kept in the entry's
    options, so it survives restarts and edits."""

    _attr_options = list(STRATEGIES)

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, SETTING_VALANCE_STRATEGY)
        self.entry = entry

    def _snapshot(self) -> Any:
        return self.current_option

    @property
    def available(self) -> bool:
        """Always: it's a setting."""
        return True

    @property
    def current_option(self) -> str:
        """The awning's strategy."""
        return self.manager.strategies.get(self.awning, STRATEGY_ARMS_FIRST)

    async def async_select_option(self, option: str) -> None:
        """Change it; the sensors follow at once."""
        self.manager.set_strategy(self.awning, option)
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, SETTING_VALANCE_STRATEGY: option}
        )
        self.async_write_ha_state()


class MinGainNumber(_AwningEntity, NumberEntity):
    """Least shade worth extending: Clear-sky awning needed stays off unless,
    fully out, the awning would shade at least this share (%) of the sunlit
    part of one of its targets. Kept in the entry's options."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry."""
        super().__init__(entry, SETTING_MIN_GAIN)
        self.entry = entry

    def _snapshot(self) -> Any:
        return self.native_value

    @property
    def available(self) -> bool:
        """Always: it's a setting."""
        return True

    @property
    def native_value(self) -> float:
        """The setting, from the entry's options."""
        return float(self.entry.options.get(SETTING_MIN_GAIN, DEFAULT_MIN_GAIN))

    async def async_set_native_value(self, value: float) -> None:
        """Change it; the needed sensor and the calendar follow at once."""
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, SETTING_MIN_GAIN: value}
        )
        self.manager.set_min_gain(self.awning, value)
        self.async_write_ha_state()


def awning_sensors(entry: ConfigEntry) -> list[SensorEntity]:
    """An awning's sensors."""
    config = entry_config(entry)
    sensors: list[SensorEntity] = [ExtensionSensor(entry)]
    if motorised(config):
        sensors.append(ValanceSensor(entry))
    sensors += [
        TargetExtensionSensor(entry, target)
        for target in [
            *(config.get(CONF_WINDOWS) or []),
            *(config.get(CONF_AREAS) or []),
        ]
    ]
    return sensors


# --- an area -----------------------------------------------------------------


class _AreaEntity(_Follows):
    def __init__(self, entry: ConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data)
        self.entry = entry
        self.area = entry_config(entry)[CONF_NAME]
        self._attr_device_info = area_device(entry.entry_id, self.area)
        self._attr_unique_id = f"{AREA_PREFIX}{entry.entry_id}_{key}"
        self._attr_translation_key = key

    def _target(self):
        shade = self.manager.shade
        return None if shade is None else shade.targets.get(self.area)

    @property
    def available(self) -> bool:
        """Unavailable while the area can't be placed (its facade missing).

        An area no awning lists is available: its sun and shade are its own.
        """
        return self._target() is not None

    def _sun_reaches(self) -> bool | None:
        """Whether the sun reaches the area now (no awning counted)."""
        target = self._target()
        if target is None:
            return None
        azimuth, elevation = self.manager.sun
        return elevation > 0 and target.lit(azimuth, elevation)


class AreaSunSensor(_AreaEntity, BinarySensorEntity):
    """Clear-sky sun on area: the sun reaches the area (no awning counted).

    Like a window's Clear-sky sun, its attributes periods_today and
    periods_tomorrow list the area's clear-sky periods (the dashboard's
    Views page shows until when, or when next). Not recorded.
    """

    _unrecorded_attributes = frozenset(
        {ATTR_PERIODS_TODAY, ATTR_PERIODS_TOMORROW, *PLACE_ATTRIBUTES}
    )

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(entry, "clear_sky_sun_on_area")
        manager: AwningManager = entry.runtime_data
        self.forecast = PeriodForecast(
            manager.hass, manager, self.area, lambda: area_test(manager, self.area)
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Today's and tomorrow's clear-sky periods, and where the area is
        along the house."""
        snapshot = self.forecast.snapshot
        return {
            ATTR_PERIODS_TODAY: periods_attribute(snapshot.today),
            ATTR_PERIODS_TOMORROW: periods_attribute(snapshot.tomorrow),
            **place(self.hass, entry_config(self.entry)),
        }

    async def async_added_to_hass(self) -> None:
        """Follow the manager, and start the forecast of the periods."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )
        self.async_on_remove(self.forecast.async_stop)
        await self.forecast.async_start()

    def _snapshot(self) -> Any:
        return (self.available, self.is_on)

    @property
    def is_on(self) -> bool | None:
        """Whether the sun reaches it."""
        return self._sun_reaches()


class AreaSunshineSensor(_Sunshine, _AreaEntity, BinarySensorEntity):
    """Sunshine: the sun reaches the area (Clear-sky sun on area) and
    actually shines, by its sunshine sensor."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(entry, "sunshine")
        self.sunshine = entry_config(entry).get(CONF_SUNSHINE) or None

    def _clear_sky(self) -> bool | None:
        return self._sun_reaches()


class AreaShadeSensor(_AreaEntity, SensorEntity):
    """Shade on area: the share of it in shade now, %."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(entry, "shade_on_area")

    def _snapshot(self) -> Any:
        return (self.available, self.native_value)

    @property
    def native_value(self) -> float | None:
        """The share in shade."""
        return self.manager.shade_now.get(self.area)


class RequiredShadeNumber(_AreaEntity, NumberEntity):
    """Required shade: how much of the area the awnings should shade, %."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 5
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(entry, SETTING_REQUIRED_SHADE)

    def _snapshot(self) -> Any:
        return self.native_value

    @property
    def available(self) -> bool:
        """Always: it's a setting."""
        return True

    @property
    def native_value(self) -> float:
        """The setting, from the entry's options."""
        return float(self.entry.options.get(SETTING_REQUIRED_SHADE, 100))

    async def async_set_native_value(self, value: float) -> None:
        """Change it; the awnings follow at once."""
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, SETTING_REQUIRED_SHADE: value}
        )
        self.manager.set_area(self.area, required=value)
        self.async_write_ha_state()


class ActiveSwitch(_AreaEntity, SwitchEntity):
    """Active: off, the area doesn't count for any awning (nobody there)."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(entry, SETTING_ACTIVE)

    def _snapshot(self) -> Any:
        return self.is_on

    @property
    def available(self) -> bool:
        """Always: it's a setting."""
        return True

    @property
    def is_on(self) -> bool:
        """The setting, from the entry's options."""
        return bool(self.entry.options.get(SETTING_ACTIVE, True))

    async def _set(self, value: bool) -> None:
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, SETTING_ACTIVE: value}
        )
        self.manager.set_area(self.area, active=value)
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """The area counts."""
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """The area doesn't count."""
        await self._set(False)


# --- a window under an awning ------------------------------------------------


class _WindowWithAwning(_Follows):
    """A window's entity of the add-on. Its entity ID follows the window's
    Clear-sky open limit (`sensor.<window>_clear_sky_open_limit` gives
    `…_<window>_open_limit_with_awning`), so a window in an area doesn't
    get the area's name in front, unlike its older entities."""

    domain: str

    def __init__(
        self, forecast: SunExposureForecast, key: str, suffix: str | None = None
    ) -> None:
        """suffix: the end of the entity ID, if not the key (as its name
        gives it)."""
        super().__init__(get_manager(forecast.hass))
        self.forecast = forecast
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_{key}"
        self._attr_translation_key = key
        registry = er.async_get(forecast.hass)
        open_limit = registry.async_get_entity_id(
            "sensor", DOMAIN, f"sun_exposure_{forecast.name}_clear_sky_open_limit"
        )
        if open_limit and open_limit.endswith("_clear_sky_open_limit"):
            base = open_limit.split(".", 1)[1].removesuffix("_clear_sky_open_limit")
            self.entity_id = f"{self.domain}.{base}_{suffix or key}"

    @property
    def available(self) -> bool:
        """Unavailable while the window isn't placed under its awnings (see
        the awning's repair)."""
        shade = self.manager.shade
        return shade is not None and self.forecast.name in shade.under

    def _open_limit(self) -> float | None:
        if not self.available:
            return None
        azimuth, elevation = self.manager.sun
        return round(
            self.forecast.exposure.open_limit(
                azimuth, elevation, self.manager.lit_tops.get(self.forecast.name)
            ),
            1,
        )


class OpenLimitWithAwningSensor(_WindowWithAwning, SensorEntity):
    """Open limit with awning: the open limit with the window's awnings where
    they are now (live; awnings without a known position count as in)."""

    domain = "sensor"

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, forecast: SunExposureForecast) -> None:
        """Initialize for a window's forecast."""
        super().__init__(forecast, "open_limit_with_awning")

    def _snapshot(self) -> Any:
        value = self._open_limit()
        # Like the clear-sky open limit: only changes of 1 % or more
        return (None if value is None else round(value), self._awnings())

    @property
    def native_value(self) -> float | None:
        """The open limit, %."""
        return self._open_limit()

    def _awnings(self) -> dict[str, Any]:
        shade = self.manager.shade
        names = list(shade.under.get(self.forecast.name, [])) if shade else []
        covers = [c for n in names if (c := self.manager.covers.get(n))]
        return {"awnings": names, "awning_covers": covers}

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The window's awnings and their covers (for blind controllers)."""
        return self._awnings()


class BeyondDepthWithAwningSensor(_WindowWithAwning, BinarySensorEntity):
    """Sun beyond depth with awning: the open limit with awning is below 100."""

    domain = "binary_sensor"

    _attr_entity_registry_enabled_default = False

    def __init__(self, forecast: SunExposureForecast) -> None:
        """Initialize for a window's forecast."""
        super().__init__(forecast, "sun_beyond_depth_with_awning")

    def _snapshot(self) -> Any:
        return (self.available, self.is_on)

    @property
    def is_on(self) -> bool | None:
        """On while the blind has to come down despite the awnings."""
        value = self._open_limit()
        return None if value is None else value < 100


class SunAllowedNumber(_WindowWithAwning, NumberEntity):
    """Sun allowed on the glass: the share of the glass width that may get
    sun beyond the depth without asking for shade, %. Kept in the window's
    options."""

    domain = "number"

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = 0
    _attr_native_max_value = 50
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize for a window's entry."""
        super().__init__(
            entry.runtime_data, SETTING_SUN_ALLOWED, "sun_allowed_on_the_glass"
        )
        self.entry = entry

    def _snapshot(self) -> Any:
        return self.native_value

    @property
    def available(self) -> bool:
        """Always: it's a setting."""
        return True

    @property
    def native_value(self) -> float:
        """The setting, from the entry's options."""
        return float(self.entry.options.get(SETTING_SUN_ALLOWED, 0))

    async def async_set_native_value(self, value: float) -> None:
        """Change it; the open limit with awning and the awnings follow at once."""
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, SETTING_SUN_ALLOWED: value}
        )
        self.manager.set_window(self.forecast.name, allowed=value)
        self.async_write_ha_state()
