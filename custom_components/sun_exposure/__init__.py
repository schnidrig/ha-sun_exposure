"""The sun_exposure integration.

Each window (or plant) is one config entry. Its forecast of sunlit periods
(coordinator.py) is created here and kept in entry.runtime_data; the entry
then sets up a binary sensor (binary_sensor.py), a calendar (calendar.py),
the forecast sensors (sensor.py), a preview image (image.py) and the
device's settings (number.py), read before the forecast starts. Windows
configured in YAML are imported into config entries at startup
(binary_sensor.async_setup_platform), so they get the same.

A sunshine detector is a config entry too (kind "sunshine"), with its
sources (PV strings, light sensors) as subentries. Its monitor (sunshine.py)
is kept in entry.runtime_data; it sets up binary sensors, sensors and
buttons. Adding, editing or removing a source, or changing its options,
reloads it (an update listener; detectors' options flow doesn't reload).

The integration also provides an overview dashboard of all windows' preview
images (dashboard.py), set up once, not per window.

Editing a window in the options flow reloads its entry automatically
(config_flow.SunExposureOptionsFlow is an OptionsFlowWithReload).

Awnings are an optional add-on, with three more kinds of entry: facades
(no entities), areas and awnings. They share one AwningManager
(awning_manager.py), created only when an area, an awning or a window under
an awning is set up. A window under an awning gets two more entities. Any
of these entries set up or unloaded makes the manager rebuild its model;
adding, editing or removing an awning reloads the windows that come under
it or leave it.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .awning_manager import (
    async_sync_windows,
    existing_manager,
    get_manager,
    migrate_origins,
    windows_under_awnings,
)
from .const import (
    CONF_OPENINGS,
    DOMAIN,
    KIND_AREA,
    KIND_AWNING,
    KIND_FACADE,
    SETTING_VALANCE_STRATEGY,
)
from .coordinator import SunExposureForecast
from .dashboard import async_register_strategy
from .entity import sunshine_device_args
from .exposure import SunExposure
from .number import room_settings
from .schema import is_kind, is_sunshine
from .sunshine import SunshineMonitor

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SENSOR,
]

SUNSHINE_PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,  # only for sources with a view
    Platform.SENSOR,
]

AREA_PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

AWNING_PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.IMAGE,
    Platform.NUMBER,  # Least shade worth extending
    Platform.SELECT,  # only with a motorised valance
    Platform.SENSOR,
]


def platforms_of(config: dict) -> list[Platform]:
    """The platforms of an entry, by its kind."""
    if is_sunshine(config):
        return SUNSHINE_PLATFORMS
    if is_kind(config, KIND_FACADE):
        return []
    if is_kind(config, KIND_AREA):
        return AREA_PLATFORMS
    if is_kind(config, KIND_AWNING):
        return AWNING_PLATFORMS
    return PLATFORMS


# No "sun_exposure:" key in configuration.yaml (YAML windows are under
# binary_sensor)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up what all windows share: the overview dashboard. Facades with
    an origin (from before placements) are placed on each other first."""
    migrate_origins(hass)
    await async_register_strategy(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the forecast and the entities of one window, or a detector."""
    config = {**entry.data, **entry.options}
    if is_sunshine(config):
        monitor = SunshineMonitor(hass, entry)
        # The detector's device first: its sources' devices link to it.
        monitor.device_id = (
            dr.async_get(hass)
            .async_get_or_create(
                config_entry_id=entry.entry_id,
                **sunshine_device_args(entry.entry_id, monitor.name),
            )
            .id
        )
        await monitor.async_start()
        entry.runtime_data = monitor
        entry.async_on_unload(monitor.async_stop)
        entry.async_on_unload(entry.add_update_listener(_async_reload))
        await hass.config_entries.async_forward_entry_setups(entry, SUNSHINE_PLATFORMS)
        return True
    if is_kind(config, KIND_FACADE):
        # Nothing of its own to run: the awnings use it
        if manager := existing_manager(hass):
            manager.invalidate()
        return True
    if is_kind(config, KIND_AREA) or is_kind(config, KIND_AWNING):
        manager = get_manager(hass)
        if is_kind(config, KIND_AWNING) and (
            strategy := config.get(SETTING_VALANCE_STRATEGY)
        ):
            manager.strategies.setdefault(config[CONF_NAME], strategy)
        manager.attach(entry.entry_id)
        # Build now, so the entities start with a result
        manager.update()
        entry.runtime_data = manager
        entry.async_on_unload(lambda: manager.detach(entry.entry_id))
        await hass.config_entries.async_forward_entry_setups(
            entry, platforms_of(config)
        )
        if is_kind(config, KIND_AWNING) and hass.is_running:
            async_sync_windows(hass)
        return True
    if CONF_OPENINGS not in config:
        # Entries added with the placeholder flow of early versions are empty.
        raise ConfigEntryError(
            "This entry has no window; it was added by an earlier version."
            " Delete it and add the window again."
        )
    exposure = SunExposure(config)
    # Before the forecast starts, so that the entities that follow the sun
    # never show a state computed without the device's settings.
    exposure.set_room(*room_settings(config))
    forecast = SunExposureForecast(hass, exposure, config[CONF_NAME])
    # Under an awning: the window gets the "with awning" entities
    forecast.under_awning = config[CONF_NAME] in windows_under_awnings(hass)
    await forecast.async_start()
    entry.runtime_data = forecast
    entry.async_on_unload(forecast.async_stop)
    if forecast.under_awning:
        manager = get_manager(hass)
        manager.attach(entry.entry_id)
        entry.async_on_unload(lambda: manager.detach(entry.entry_id))
    elif manager := existing_manager(hass):
        # An area or awning may refer to it
        manager.invalidate()
        entry.async_on_unload(manager.invalidate)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload a detector after its options or sources changed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the entities of one window or detector.

    The forecast or monitor stops via async_on_unload.
    """
    config = {**entry.data, **entry.options}
    unloaded = await hass.config_entries.async_unload_platforms(
        entry, platforms_of(config)
    )
    if is_kind(config, KIND_FACADE) and (manager := existing_manager(hass)):
        manager.invalidate()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """After an awning is removed, the windows under it lose their "with
    awning" entities."""
    if is_kind({**entry.data, **entry.options}, KIND_AWNING):
        async_sync_windows(hass, exclude=entry.entry_id)
