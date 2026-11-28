"""Validation of a window's configuration, shared by YAML and the config flow.

A window (or plant) is a dict with `name`, `orientation` and `openings`, in
the same shape whether it comes from YAML or from a config entry:

    {
        "name": "Living Room",
        "orientation": 180,
        "openings": [
            {"azimuth": 120, "above": [{"elevation": 3}],
             "below": [{"azimuth": 180, "elevation": 50}]},
            {"azimuth": 240},
        ],
    }

A window may have a `description`, and each opening and point a `note`: free
text (possibly multi-line) for the user's own remarks, such as where or when a
point was measured. The geometry ignores them; they're only carried along.

Validation happens in two stages. The voluptuous schemas check the shape: the
right keys, numbers where numbers belong, one or two points per limit.
validate_geometry then builds the geometry once, which rejects points that
can't describe an edge (such as two points at the same azimuth).
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.const import CONF_NAME
import homeassistant.helpers.config_validation as cv

from .const import (
    CONF_ABOVE,
    CONF_ANGLE,
    CONF_AZIMUTH,
    CONF_BELOW,
    CONF_DESCRIPTION,
    CONF_ELEVATION,
    CONF_NOTE,
    CONF_OPENINGS,
    CONF_ORIENTATION,
)
from .exposure import SunExposure

# Free text (description, note), without leading/trailing whitespace such as
# the final line break of a YAML block (`|`)
TEXT = vol.All(cv.string, str.strip)

# One point on an obstacle's edge. Without an azimuth, it's a horizon.
POINT_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_AZIMUTH): vol.Coerce(float),
        vol.Required(CONF_ELEVATION): vol.Coerce(float),
        vol.Optional(CONF_ANGLE): vol.Coerce(float),
        vol.Optional(CONF_NOTE): TEXT,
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
        vol.Optional(CONF_NOTE): TEXT,
    }
)

# The fields of a window, to extend other schemas with (such as the
# binary_sensor platform schema for YAML).
WINDOW_FIELDS: dict[vol.Marker, Any] = {
    vol.Required(CONF_NAME): cv.string,
    vol.Required(CONF_ORIENTATION): vol.Coerce(float),
    vol.Optional(CONF_DESCRIPTION): TEXT,
    # At least one opening and the end marker after it.
    vol.Required(CONF_OPENINGS): vol.All(
        cv.ensure_list, [OPENING_SCHEMA], vol.Length(min=2)
    ),
}


def validate_geometry(config: dict[str, Any]) -> dict[str, Any]:
    """Build the geometry once, to reject edges that can't exist."""
    try:
        SunExposure(config)
    except ValueError as err:
        raise vol.Invalid(f"{config[CONF_NAME]}: {err}") from err
    return config


# A complete window, as stored in a config entry.
WINDOW_SCHEMA = vol.All(vol.Schema(WINDOW_FIELDS), validate_geometry)
