"""The sun_exposure integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

PLATFORMS: list[Platform] = []


@dataclass
class SunExposureData:
    """Runtime data stored on the config entry."""


type SunExposureConfigEntry = ConfigEntry[SunExposureData]


async def async_setup_entry(hass: HomeAssistant, entry: SunExposureConfigEntry) -> bool:
    """Set up sun_exposure from a config entry."""
    entry.runtime_data = SunExposureData()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: SunExposureConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
