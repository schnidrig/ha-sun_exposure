"""The sun_exposure integration.

Today the sensors are set up from YAML, by the binary_sensor platform in
binary_sensor.py; Home Assistant loads that platform on its own and doesn't
need anything from this module for it.

The config entry functions below are the scaffolding for the planned config
flow. A config entry currently creates no entities (PLATFORMS is empty).
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

# Platforms set up for a config entry; add Platform.BINARY_SENSOR once the
# config flow creates sensors.
PLATFORMS: list[Platform] = []


@dataclass
class SunExposureData:
    """Runtime data stored on the config entry (empty until the config flow)."""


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
