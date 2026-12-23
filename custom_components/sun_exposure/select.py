"""The select of an awning with a motorised valance (awnings add-on):
Valance strategy (awning_entities.py)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .awning_entities import StrategySelect, motorised
from .awning_manager import entry_config


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add an awning's valance strategy, if its valance can drop (only
    awnings have this platform)."""
    if motorised(entry_config(entry)):
        async_add_entities([StrategySelect(entry)])
