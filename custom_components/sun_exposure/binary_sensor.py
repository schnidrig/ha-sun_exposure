"""Binary sensor telling whether a window is exposed to the sun.

Configured in YAML for now (see README); a config flow will follow.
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
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from .const import (
    CONF_ABOVE,
    CONF_ANGLE,
    CONF_AZIMUTH,
    CONF_BELOW,
    CONF_ELEVATION,
    CONF_OPENINGS,
    CONF_ORIENTATION,
    SUN_ENTITY_ID,
)
from .exposure import SunExposure

_LOGGER = logging.getLogger(__name__)

POINT_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_AZIMUTH): vol.Coerce(float),
        vol.Required(CONF_ELEVATION): vol.Coerce(float),
        vol.Optional(CONF_ANGLE): vol.Coerce(float),
    }
)


def _validate_limit(points: list[dict[str, float]]) -> list[dict[str, float]]:
    """A two-point line needs azimuths (the second one unless `angle` is given)."""
    if len(points) == 2:
        if CONF_AZIMUTH not in points[0]:
            raise vol.Invalid("the first point of a two-point limit needs an azimuth")
        if CONF_ANGLE not in points[0] and CONF_AZIMUTH not in points[1]:
            raise vol.Invalid(
                "the second point of a two-point limit needs an azimuth"
                " (or give an angle on the first point)"
            )
    return points


LIMIT_SCHEMA = vol.Any(
    None,
    vol.All(cv.ensure_list, [POINT_SCHEMA], vol.Length(min=1, max=2), _validate_limit),
)

OPENING_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_AZIMUTH): vol.Coerce(float),
        vol.Optional(CONF_ABOVE): LIMIT_SCHEMA,
        vol.Optional(CONF_BELOW): LIMIT_SCHEMA,
    }
)

PLATFORM_SCHEMA = BINARY_SENSOR_PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_ORIENTATION): vol.Coerce(float),
        # The last opening only marks where the previous one ends.
        vol.Required(CONF_OPENINGS): vol.All(
            cv.ensure_list, [OPENING_SCHEMA], vol.Length(min=2)
        ),
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up a sun exposure sensor from YAML."""
    async_add_entities([SunExposureSensor(config)])


class SunExposureSensor(BinarySensorEntity):
    """On while the sun shines through the window."""

    _attr_should_poll = False

    def __init__(self, config: Mapping[str, Any]) -> None:
        """Initialize from a validated platform config."""
        self.entity_description = BinarySensorEntityDescription(
            key="sun_exposure_sensor",
            translation_key="sun_exposure_sensor",
            device_class=BinarySensorDeviceClass.LIGHT,
            name=config[CONF_NAME],
        )
        # Keep this format: existing entities are registered under it.
        self._attr_unique_id = "sun_exposure_" + config[CONF_NAME]
        self._azimuth: float | None = None
        self._elevation: float | None = None
        self.exposure = SunExposure(config)

    async def async_added_to_hass(self) -> None:
        """Start tracking the sun."""

        @callback
        def _sun_changed(event: Event[EventStateChangedData]) -> None:
            self._update_from_sun()
            self.async_write_ha_state()

        self.async_on_remove(
            async_track_state_change_event(self.hass, [SUN_ENTITY_ID], _sun_changed)
        )
        self._update_from_sun()

    @callback
    def _update_from_sun(self) -> None:
        """Read azimuth/elevation from the sun entity and recompute the state."""
        if (sun := self.hass.states.get(SUN_ENTITY_ID)) is None:
            return

        self._azimuth = self._elevation = None
        if sun.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            try:
                self._azimuth = float(sun.attributes["azimuth"])
                self._elevation = float(sun.attributes["elevation"])
            except (KeyError, ValueError, TypeError):
                self._azimuth = self._elevation = None
                _LOGGER.warning("%s has no valid azimuth/elevation", SUN_ENTITY_ID)

        _LOGGER.debug(
            "%s: azimuth %s, elevation %s", self.name, self._azimuth, self._elevation
        )
        if self._azimuth is None or self._elevation is None:
            self._attr_is_on = None
        else:
            self._attr_is_on = self.exposure.isSunlit(self._azimuth, self._elevation)
