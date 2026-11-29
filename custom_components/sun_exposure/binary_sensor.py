"""Binary sensor that is on while the sun shines through a window.

Every sensor belongs to a config entry (a window set up in the UI, see
config_flow.py). Windows still configured in YAML are imported into config
entries at startup (async_setup_platform below) and get their sensor from
there. Its state comes from the window's forecast (coordinator.py). The
geometry is in exposure.py, the validation of the configuration in schema.py.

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
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.const import (
    CONF_NAME,
    CONF_PLATFORM,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
    AddEntitiesCallback,
)
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
import homeassistant.util.dt as dt_util

from .const import CONF_DESCRIPTION, CONF_ORIENTATION, DOMAIN
from .coordinator import SunExposureForecast
from .entity import window_device
from .forecast import Period
from .schema import WINDOW_FIELDS, validate_geometry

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

    Creates no entity itself: the config entry does, with the same unique ID,
    so Home Assistant links the existing sensor (entity ID and history) to the
    entry. A window already imported (same name) is left as it is; changes in
    YAML have no effect any more, which the repair issue explains.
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
    """Set up the sensor of a window.

    The options flow stores edits in entry.options; they take precedence over
    what the config flow stored in entry.data.
    """
    async_add_entities(
        [SunExposureSensor({**entry.data, **entry.options}, entry.runtime_data)]
    )


class SunExposureSensor(BinarySensorEntity):
    """On while the sun shines through the window.

    The state comes from the window's forecast (coordinator.py): on while a
    sunlit period is running. The forecast switches it exactly at the start
    and end of each period, the same moments the calendar and the timestamp
    sensors show. It never polls, and doesn't need sun.sun.

    Attributes, none of them recorded in the history (they don't change with
    the state, and would only fill the database):
    - description: the window's description, if any
    - orientation: the azimuth straight out of the window, e.g. for sorting
      the windows the way the sun goes round (the overview dashboard does)
    - periods_today, periods_tomorrow: the sunlit periods from the forecast,
      as a list of {start, end} (local times), e.g. for templates
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    # The window's main entity: named just like its device
    _attr_name = None
    _unrecorded_attributes = frozenset(
        {
            CONF_DESCRIPTION,
            CONF_ORIENTATION,
            ATTR_PERIODS_TODAY,
            ATTR_PERIODS_TOMORROW,
        }
    )

    def __init__(
        self, config: Mapping[str, Any], forecast: SunExposureForecast
    ) -> None:
        """Initialize from a validated window config and its forecast."""
        self.entity_description = BinarySensorEntityDescription(
            key="sun_exposure_sensor",
            translation_key="sun_exposure_sensor",
            device_class=BinarySensorDeviceClass.LIGHT,
        )
        self._attr_device_info = window_device(config[CONF_NAME])
        # Keep this format: existing entities are registered under it, and
        # changing it would create new entities and lose their history.
        self._attr_unique_id = "sun_exposure_" + config[CONF_NAME]
        self.forecast = forecast
        self._description = config.get(CONF_DESCRIPTION)
        self._orientation = config[CONF_ORIENTATION]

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
        return attributes

    async def async_added_to_hass(self) -> None:
        """Follow the forecast (it stops calling when the entity is removed)."""
        self.async_on_remove(
            self.forecast.async_add_listener(self.async_write_ha_state)
        )
