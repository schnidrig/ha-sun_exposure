"""The settings of a window's device: how deep the sun may reach in.

Two number entities per window, in the device's configuration: *Depth*,
how far direct sun may reach into the room from the glass, and *Measuring
height*, the height at which that depth is measured (0: the floor, about
0.75 for a desk). They aren't part of the window's definition, because
they're a choice, not geometry, and may change often (e.g. from an
automation, for summer and winter). Only the clear-sky open limit and the
"beyond depth" binary sensor use them.

Their values are stored in the window's config entry, in its options, but
not in its definition: the window's YAML and options form don't show them,
and editing the window keeps them. async_setup_entry reads them
(room_settings) before the forecast starts, so the entities that follow the
sun never show a state computed without them. Changing one doesn't reload
the window: the open limit is recomputed at once.

A window under an awning has a third, *Sun allowed on the glass*; an area
has *Required shade*, an awning *Least shade worth extending*
(awning_entities.py).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .awning_entities import MinGainNumber, RequiredShadeNumber, SunAllowedNumber
from .awning_manager import existing_manager
from .const import KIND_AREA, KIND_AWNING, SETTING_DEPTH, SETTING_MEASURING_HEIGHT
from .coordinator import SunExposureForecast
from .entity import window_device
from .schema import is_kind

DESCRIPTIONS = (
    NumberEntityDescription(
        key=SETTING_DEPTH,
        translation_key=SETTING_DEPTH,
        native_min_value=0,
        native_max_value=10,
        native_step=0.05,
    ),
    NumberEntityDescription(
        key=SETTING_MEASURING_HEIGHT,
        translation_key=SETTING_MEASURING_HEIGHT,
        native_min_value=0,
        native_max_value=3,
        native_step=0.05,
    ),
)


def room_settings(config: Mapping[str, Any]) -> tuple[float, float]:
    """The window's depth and measuring height (metres, 0 if never set),
    from its config entry's data and options."""
    return (
        float(config.get(SETTING_DEPTH) or 0.0),
        float(config.get(SETTING_MEASURING_HEIGHT) or 0.0),
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a window's settings, an area's or an awning's."""
    config = {**entry.data, **entry.options}
    if is_kind(config, KIND_AREA):
        async_add_entities([RequiredShadeNumber(entry)])
        return
    if is_kind(config, KIND_AWNING):
        async_add_entities([MinGainNumber(entry)])
        return
    async_add_entities(RoomNumber(entry, description) for description in DESCRIPTIONS)
    if entry.runtime_data.under_awning:
        async_add_entities([SunAllowedNumber(entry)])


class RoomNumber(NumberEntity):
    """One setting of the window's device.

    The value in use lives in the window's geometry (exposure.heights); the
    config entry's options keep it for the next start.
    """

    entity_description: NumberEntityDescription
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        entry: ConfigEntry[SunExposureForecast],
        description: NumberEntityDescription,
    ) -> None:
        """Initialize for a window's config entry."""
        self.entry = entry
        self.forecast = entry.runtime_data
        self.entity_description = description
        self._attr_device_info = window_device(self.forecast.name)
        self._attr_unique_id = f"sun_exposure_{self.forecast.name}_{description.key}"

    @property
    def native_value(self) -> float:
        """The current value, from the window's geometry."""
        heights = self.forecast.exposure.heights
        if self.entity_description.key == SETTING_DEPTH:
            return heights.depth
        return heights.measuring

    async def async_set_native_value(self, value: float) -> None:
        """Change the setting; the open limit follows at once."""
        heights = self.forecast.exposure.heights
        if self.entity_description.key == SETTING_DEPTH:
            self.forecast.set_room(value, heights.measuring)
        else:
            self.forecast.set_room(heights.depth, value)
        # The awnings over the window follow at once (if there are any)
        if manager := existing_manager(self.hass):
            manager.changed()
        # Stored for the next start; windows have no update listener, so
        # this doesn't reload the entry.
        self.hass.config_entries.async_update_entry(
            self.entry,
            options={**self.entry.options, self.entity_description.key: value},
        )
        self.async_write_ha_state()
