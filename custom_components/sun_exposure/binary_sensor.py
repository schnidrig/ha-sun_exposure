"""Binary sensor that is on while the sun shines through a window.

Configured in YAML for now (see the README); a config flow will follow. This
module only deals with Home Assistant: validating the configuration, following
the sun entity and updating the state. The geometry is in exposure.py.

Example:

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

# --------------------------------------------------------------------------
# Configuration schema
#
# Validation happens in two stages. The voluptuous schemas check the shape:
# the right keys, numbers where numbers belong, one or two points per limit.
# _validate_geometry then builds the geometry once, which rejects points that
# can't describe an edge (such as two points at the same azimuth). Both run
# during Home Assistant's config check, so mistakes show up there instead of
# as an error at startup.

# One point on an obstacle's edge. Without an azimuth, it's a horizon.
POINT_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_AZIMUTH): vol.Coerce(float),
        vol.Required(CONF_ELEVATION): vol.Coerce(float),
        vol.Optional(CONF_ANGLE): vol.Coerce(float),
    }
)


def _validate_limit(points: list[dict[str, float]]) -> list[dict[str, float]]:
    """Check that an inclined edge has the azimuths it needs.

    An inclined edge is two points, or one point with an `angle`. Its first
    point needs an azimuth; the second one too, unless the first has an angle.
    """
    first = points[0]
    if len(points) == 2 or CONF_ANGLE in first:
        if CONF_AZIMUTH not in first:
            raise vol.Invalid("the first point of an inclined line needs an azimuth")
        if CONF_ANGLE not in first and CONF_AZIMUTH not in points[1]:
            raise vol.Invalid(
                "the second point of an inclined line needs an azimuth"
                " (or give an angle on the first point)"
            )
    return points


# A limit (`above` or `below`): one or two points, or nothing.
LIMIT_SCHEMA = vol.Any(
    None,
    vol.All(cv.ensure_list, [POINT_SCHEMA], vol.Length(min=1, max=2), _validate_limit),
)

# An opening starts at `azimuth` and lasts until the next one starts.
OPENING_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_AZIMUTH): vol.Coerce(float),
        vol.Optional(CONF_ABOVE): LIMIT_SCHEMA,
        vol.Optional(CONF_BELOW): LIMIT_SCHEMA,
    }
)


def _validate_geometry(config: dict[str, Any]) -> dict[str, Any]:
    """Build the geometry once, to reject edges that can't exist."""
    try:
        SunExposure(config)
    except ValueError as err:
        raise vol.Invalid(f"{config[CONF_NAME]}: {err}") from err
    return config


PLATFORM_SCHEMA = vol.All(
    BINARY_SENSOR_PLATFORM_SCHEMA.extend(
        {
            vol.Required(CONF_NAME): cv.string,
            vol.Required(CONF_ORIENTATION): vol.Coerce(float),
            # At least one opening and the end marker after it.
            vol.Required(CONF_OPENINGS): vol.All(
                cv.ensure_list, [OPENING_SCHEMA], vol.Length(min=2)
            ),
        }
    ),
    _validate_geometry,
)


# --------------------------------------------------------------------------
# Platform and entity


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up one sensor per `sun_exposure` entry under `binary_sensor:`."""
    async_add_entities([SunExposureSensor(config)])


class SunExposureSensor(BinarySensorEntity):
    """On while the sun shines through the window.

    The state follows the sun entity: whenever sun.sun changes (it updates its
    azimuth and elevation attributes regularly), the sensor recomputes. It
    never polls.

    States:
    - on: the sun is in one of the window's openings, between its limits
    - off: it isn't (or it's below the horizon)
    - unknown: sun.sun has no usable position
    """

    _attr_should_poll = False

    def __init__(self, config: Mapping[str, Any]) -> None:
        """Initialize from a validated platform config."""
        self.entity_description = BinarySensorEntityDescription(
            key="sun_exposure_sensor",
            translation_key="sun_exposure_sensor",
            device_class=BinarySensorDeviceClass.LIGHT,
            name=config[CONF_NAME],
        )
        # Keep this format: existing entities are registered under it, and
        # changing it would create new entities and lose their history.
        self._attr_unique_id = "sun_exposure_" + config[CONF_NAME]
        self.exposure = SunExposure(config)

    async def async_added_to_hass(self) -> None:
        """Start following the sun, and compute the first state right away."""

        @callback
        def _sun_changed(event: Event[EventStateChangedData]) -> None:
            self._update_from_sun()
            self.async_write_ha_state()

        # async_on_remove stops the listener when the entity is removed.
        self.async_on_remove(
            async_track_state_change_event(self.hass, [SUN_ENTITY_ID], _sun_changed)
        )
        self._update_from_sun()

    @callback
    def _update_from_sun(self) -> None:
        """Read the sun's position from sun.sun and recompute the state."""
        if (sun := self.hass.states.get(SUN_ENTITY_ID)) is None:
            # sun.sun doesn't exist (yet); keep the current state.
            return

        position = self._sun_position(sun.state, sun.attributes)
        if position is None:
            self._attr_is_on = None
            return
        azimuth, elevation = position
        self._attr_is_on = self.exposure.is_sunlit(azimuth, elevation)
        _LOGGER.debug(
            "%s: sun at azimuth %s, elevation %s -> %s",
            self.name,
            azimuth,
            elevation,
            "on" if self._attr_is_on else "off",
        )

    @staticmethod
    def _sun_position(
        state: str, attributes: Mapping[str, Any]
    ) -> tuple[float, float] | None:
        """Return (azimuth, elevation) from sun.sun, or None if not usable."""
        if state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        try:
            return float(attributes["azimuth"]), float(attributes["elevation"])
        except (KeyError, ValueError, TypeError):
            _LOGGER.warning("%s has no valid azimuth/elevation", SUN_ENTITY_ID)
            return None
