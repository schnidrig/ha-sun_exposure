"""The sun_exposure integration.

Each window (or plant) is one config entry, which sets up one binary sensor
(see binary_sensor.async_setup_entry) and one calendar of its sunlit periods
(calendar.py). Windows configured in YAML are imported into config entries at
startup (binary_sensor.async_setup_platform), so they get the same.

Editing a window in the options flow reloads its entry automatically
(config_flow.SunExposureOptionsFlow is an OptionsFlowWithReload).
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_OPENINGS

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.CALENDAR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the sensor of one window."""
    if CONF_OPENINGS not in {**entry.data, **entry.options}:
        # Entries added with the placeholder flow of early versions are empty.
        raise ConfigEntryError(
            "This entry has no window; it was added by an earlier version."
            " Delete it and add the window again."
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the sensor of one window."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
