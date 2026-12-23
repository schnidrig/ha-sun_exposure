"""The switch of an area (awnings add-on): Active (awning_entities.py)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .awning_entities import ActiveSwitch


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add an area's Active switch (only areas have this platform)."""
    async_add_entities([ActiveSwitch(entry)])
