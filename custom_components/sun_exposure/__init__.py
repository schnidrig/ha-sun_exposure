"""The sun_exposure integration.

Each window (or plant) is one config entry. Its forecast of sunlit periods
(coordinator.py) is created here and kept in entry.runtime_data; the entry
then sets up a binary sensor (binary_sensor.py), a calendar (calendar.py),
the forecast sensors (sensor.py) and a preview image (image.py). Windows
configured in YAML are imported into config entries at startup
(binary_sensor.async_setup_platform), so they get the same.

Editing a window in the options flow reloads its entry automatically
(config_flow.SunExposureOptionsFlow is an OptionsFlowWithReload).
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_OPENINGS
from .coordinator import SunExposureForecast
from .exposure import SunExposure

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.IMAGE,
    Platform.SENSOR,
]


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[SunExposureForecast]
) -> bool:
    """Set up the forecast and the entities of one window."""
    if CONF_OPENINGS not in {**entry.data, **entry.options}:
        # Entries added with the placeholder flow of early versions are empty.
        raise ConfigEntryError(
            "This entry has no window; it was added by an earlier version."
            " Delete it and add the window again."
        )
    config = {**entry.data, **entry.options}
    forecast = SunExposureForecast(hass, SunExposure(config), config[CONF_NAME])
    await forecast.async_start()
    entry.runtime_data = forecast
    entry.async_on_unload(forecast.async_stop)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: ConfigEntry[SunExposureForecast]
) -> bool:
    """Remove the entities of one window (the forecast stops via async_on_unload)."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
