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

Opening azimuths increase and may run below 0 or past 360, for a view across
north (a window facing north: -90 to 90, or 270 to 450); the openings span at
most 360 degrees. Instead of `azimuth`, an opening or a point may give
`relative_azimuth`: degrees from the orientation, -180 to 180 (positive to
the right, looking out). It's stored as written and resolved by the geometry
(exposure.resolve_azimuth), so it follows the orientation when that changes.

A window may also have heights, for the clear-sky open limit: `glass_height`
and `sill_height` (metres), and the first point of a `below` limit a
`distance` (metres from the glass to the edge). None of them is needed for
the other sensors. How deep the sun may reach into the room isn't part of
the window: it's a setting of the window's device (number.py).

A window may have a `description`, and each opening and point a `note`: free
text (possibly multi-line) for the user's own remarks, such as where or when a
point was measured. The geometry ignores them; they're only carried along.

Validation happens in two stages. The voluptuous schemas check the shape: the
right keys, numbers where numbers belong, one or two points per limit.
validate_geometry then builds the geometry once, which rejects points that
can't describe an edge (such as two points at the same azimuth).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.const import CONF_ENTITY_ID, CONF_NAME
import homeassistant.helpers.config_validation as cv

from .awning import EdgePoint, check_edge, check_polygon
from .const import (
    CONF_ABOVE,
    CONF_ANGLE,
    CONF_AREAS,
    CONF_AZIMUTH,
    CONF_BELOW,
    CONF_CORNERS,
    CONF_COVER,
    CONF_DESCRIPTION,
    CONF_DISTANCE,
    CONF_EDGE,
    CONF_ELEVATION,
    CONF_FACADE,
    CONF_FALLBACK,
    CONF_GLASS_HEIGHT,
    CONF_GLASS_WIDTH,
    CONF_HEIGHT,
    CONF_KIND,
    CONF_LEVEL,
    CONF_LUX_FACTOR,
    CONF_MIN_DIRECT,
    CONF_MIN_DIRECT_SHARE,
    CONF_MIN_ELEVATION,
    CONF_MOUNT_HEIGHT,
    CONF_NOTE,
    CONF_OFF_DELAY,
    CONF_OFF_INDEX,
    CONF_OFFSET,
    CONF_ON_DELAY,
    CONF_ON_INDEX,
    CONF_OPENINGS,
    CONF_ORIENTATION,
    CONF_OUT,
    CONF_PEAK_POWER,
    CONF_PERFORMANCE_RATIO,
    CONF_PLACED,
    CONF_POSITION,
    CONF_RELATIVE_AZIMUTH,
    CONF_SATURATION,
    CONF_SETBACK,
    CONF_SILL_HEIGHT,
    CONF_SUNSHINE,
    CONF_TILT,
    CONF_VALANCE_COVER,
    CONF_VALANCE_DROP,
    CONF_VALANCE_HEIGHT,
    CONF_VIEW,
    CONF_WIDTH,
    CONF_WINDOWS,
    KIND_AREA,
    KIND_AWNING,
    KIND_FACADE,
    KIND_SUNSHINE,
)
from .exposure import SunExposure

# Free text (description, note), without leading/trailing whitespace such as
# the final line break of a YAML block (`|`)
TEXT = vol.All(cv.string, str.strip)

# An azimuth in a view (of an opening or a point): opening azimuths may run
# below 0 or past 360 so a view can cross north, e.g. -60 to 60 or 300 to 420.
VIEW_AZIMUTH = vol.All(vol.Coerce(float), vol.Range(-360, 720))

# Instead of an azimuth: degrees from the orientation, positive to the right
RELATIVE_AZIMUTH = vol.All(vol.Coerce(float), vol.Range(-180, 180))

# The two ways to give an azimuth, at most one of them
AZIMUTH_FIELDS: dict[vol.Marker, Any] = {
    vol.Exclusive(CONF_AZIMUTH, "azimuth"): VIEW_AZIMUTH,
    vol.Exclusive(CONF_RELATIVE_AZIMUTH, "azimuth"): RELATIVE_AZIMUTH,
}


def has_azimuth(item: Mapping[str, Any]) -> bool:
    """Whether an opening or a point gives an azimuth, in either way."""
    return CONF_AZIMUTH in item or CONF_RELATIVE_AZIMUTH in item


def _require_azimuth(opening: dict[str, Any]) -> dict[str, Any]:
    if not has_azimuth(opening):
        raise vol.Invalid(
            f"an opening needs an {CONF_AZIMUTH} or a {CONF_RELATIVE_AZIMUTH}"
        )
    return opening


# One point on an obstacle's edge. Without an azimuth, it's a horizon.
POINT_SCHEMA = vol.Schema(
    {
        **AZIMUTH_FIELDS,
        vol.Required(CONF_ELEVATION): vol.Coerce(float),
        vol.Optional(CONF_ANGLE): vol.Coerce(float),
        # Only on the first point of a `below` limit: metres from the glass
        vol.Optional(CONF_DISTANCE): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(CONF_NOTE): TEXT,
    }
)

# Metres; None when the user cleared the field in the options
METRES = vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=0, max=100)))
POSITIVE_METRES = vol.Any(
    None, vol.All(vol.Coerce(float), vol.Range(min=0.01, max=100))
)


def _validate_limit(points: list[dict[str, float]]) -> list[dict[str, float]]:
    """Check that an inclined edge has the azimuths it needs.

    An inclined edge is two points, or one point with an `angle`. Its first
    point needs an azimuth; the second one too, unless the first has an angle.
    """
    first = points[0]
    if len(points) == 2 or CONF_ANGLE in first:
        if not has_azimuth(first):
            raise vol.Invalid("the first point of an inclined line needs an azimuth")
        if CONF_ANGLE not in first and not has_azimuth(points[1]):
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

# An opening starts at its azimuth and lasts until the next one starts.
OPENING_SCHEMA = vol.All(
    vol.Schema(
        {
            **AZIMUTH_FIELDS,
            vol.Optional(CONF_ABOVE): LIMIT_SCHEMA,
            vol.Optional(CONF_BELOW): LIMIT_SCHEMA,
            vol.Optional(CONF_NOTE): TEXT,
        }
    ),
    _require_azimuth,
)

# A name another entry refers to (a facade, a window, an area)
NAME = vol.All(cv.string, str.strip, vol.Length(min=1))

# A height above the ground floor's floor (±0.00): negative below it
LEVEL = vol.All(vol.Coerce(float), vol.Range(-50, 200))

# Metres along or out from a facade
DISTANCE = vol.All(vol.Coerce(float), vol.Range(-500, 500))

# A window's position on a facade (awnings only): its glass's centre
# `offset` along the facade, `setback` behind its outer face, and `level`,
# the floor of its room above ±0.00 (its sill height is above that floor)
POSITION_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_FACADE): NAME,
        vol.Required(CONF_OFFSET): DISTANCE,
        vol.Optional(CONF_SETBACK, default=0.0): vol.All(
            vol.Coerce(float), vol.Range(0, 3)
        ),
        vol.Optional(CONF_LEVEL, default=0.0): LEVEL,
    }
)

# The fields of a window, to extend other schemas with (such as the
# binary_sensor platform schema for YAML).
WINDOW_FIELDS: dict[vol.Marker, Any] = {
    vol.Required(CONF_NAME): cv.string,
    vol.Required(CONF_ORIENTATION): vol.Coerce(float),
    vol.Optional(CONF_DESCRIPTION): TEXT,
    # The binary sensor that says whether the sun is actually shining (such
    # as a sunshine detector); empty when the user cleared it
    vol.Optional(CONF_SUNSHINE): vol.Any("", cv.entity_id),
    # At least one opening and the end marker after it.
    vol.Required(CONF_OPENINGS): vol.All(
        cv.ensure_list, [OPENING_SCHEMA], vol.Length(min=2)
    ),
    # Optional heights, for the clear-sky open limit
    vol.Optional(CONF_GLASS_HEIGHT): POSITIVE_METRES,
    vol.Optional(CONF_SILL_HEIGHT): METRES,
    # Optional, only for a window under an awning: where its glass is
    vol.Optional(CONF_GLASS_WIDTH): POSITIVE_METRES,
    vol.Optional(CONF_POSITION): vol.Any(None, POSITION_SCHEMA),
}

HEIGHT_KEYS = (CONF_GLASS_HEIGHT, CONF_SILL_HEIGHT)


def validate_geometry(config: dict[str, Any]) -> dict[str, Any]:
    """Build the geometry once, to reject edges that can't exist."""
    try:
        SunExposure(config)
    except ValueError as err:
        raise vol.Invalid(f"{config[CONF_NAME]}: {err}") from err
    return config


# A complete window, as stored in a config entry.
WINDOW_SCHEMA = vol.All(vol.Schema(WINDOW_FIELDS), validate_geometry)


# A sunshine detector (see sunshine.py), as stored in a config entry: its
# name; the rest is in the options and the sources (subentries).
SUNSHINE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_KIND): KIND_SUNSHINE,
        vol.Required(CONF_NAME): vol.All(cv.string, str.strip, vol.Length(min=1)),
    }
)


# A detector's options: the fallback sensors. (Thresholds of early versions,
# now per source, are dropped.)
SUNSHINE_OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_FALLBACK, default=list): vol.All(
            cv.ensure_list, [cv.entity_id]
        ),
    },
    extra=vol.REMOVE_EXTRA,
)

# A source's thresholds (see detection.Thresholds): when it switches. A
# source stores only those the user changed; the others follow the defaults.
THRESHOLD_DEFAULTS: dict[str, float] = {
    CONF_ON_INDEX: 65,  # %
    CONF_ON_DELAY: 3,  # minutes
    CONF_OFF_INDEX: 50,  # %
    CONF_OFF_DELAY: 5,  # minutes
    CONF_MIN_ELEVATION: 8,  # degrees
    CONF_MIN_DIRECT: 250,  # W/m²
    CONF_MIN_DIRECT_SHARE: 60,  # %
}
THRESHOLD_FIELDS: dict[vol.Marker, Any] = {
    vol.Optional(CONF_ON_INDEX): vol.All(vol.Coerce(float), vol.Range(1, 200)),
    vol.Optional(CONF_ON_DELAY): vol.All(vol.Coerce(float), vol.Range(0, 60)),
    vol.Optional(CONF_OFF_INDEX): vol.All(vol.Coerce(float), vol.Range(0, 200)),
    vol.Optional(CONF_OFF_DELAY): vol.All(vol.Coerce(float), vol.Range(0, 120)),
    vol.Optional(CONF_MIN_ELEVATION): vol.All(vol.Coerce(float), vol.Range(0, 60)),
    vol.Optional(CONF_MIN_DIRECT): vol.All(vol.Coerce(float), vol.Range(0, 1000)),
    vol.Optional(CONF_MIN_DIRECT_SHARE): vol.All(vol.Coerce(float), vol.Range(0, 100)),
}


def with_thresholds(data: Mapping[str, Any]) -> dict[str, float]:
    """A source's thresholds: its own where it has them, else the defaults."""
    return {key: data.get(key, default) for key, default in THRESHOLD_DEFAULTS.items()}


def _validate_view(view: dict[str, Any]) -> dict[str, Any]:
    """Build the view's geometry once, to reject edges that can't exist."""
    try:
        SunExposure(view)
    except ValueError as err:
        raise vol.Invalid(f"view: {err}") from err
    return view


# What a source sees, in the same format as a window: its orientation (which
# horizontal edges and slopes are measured from) and its openings.
VIEW_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(CONF_ORIENTATION): vol.All(
                vol.Coerce(float), vol.Range(0, 360)
            ),
            vol.Required(CONF_OPENINGS): vol.All(
                cv.ensure_list, [OPENING_SCHEMA], vol.Length(min=2)
            ),
        }
    ),
    _validate_view,
)


def _thresholds_in_order(data: dict[str, Any]) -> dict[str, Any]:
    thresholds = with_thresholds(data)
    if thresholds[CONF_OFF_INDEX] >= thresholds[CONF_ON_INDEX]:
        raise vol.Invalid("the off threshold must be below the on threshold")
    return data


AZIMUTH_RANGE = vol.All(vol.Coerce(float), vol.Range(0, 360))
TILT_RANGE = vol.All(vol.Coerce(float), vol.Range(0, 90))
POSITIVE = vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False))

# A PV string (subentry): its power sensor, where its panels face, how steep
# they are, and their peak power; optionally overrides and thresholds
PV_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(CONF_ENTITY_ID): cv.entity_id,
            vol.Required(CONF_AZIMUTH): AZIMUTH_RANGE,
            vol.Required(CONF_TILT): TILT_RANGE,
            vol.Required(CONF_PEAK_POWER): POSITIVE,
            vol.Optional(CONF_PERFORMANCE_RATIO): vol.All(
                vol.Coerce(float), vol.Range(1, 200)
            ),
            vol.Optional(CONF_VIEW): VIEW_SCHEMA,
            **THRESHOLD_FIELDS,
        }
    ),
    _thresholds_in_order,
)

# A light sensor (subentry): its illuminance sensor and its plane;
# optionally overrides and thresholds
LUX_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(CONF_ENTITY_ID): cv.entity_id,
            vol.Required(CONF_AZIMUTH): AZIMUTH_RANGE,
            vol.Required(CONF_TILT): TILT_RANGE,
            vol.Optional(CONF_LUX_FACTOR): POSITIVE,
            vol.Optional(CONF_SATURATION): POSITIVE,
            vol.Optional(CONF_VIEW): VIEW_SCHEMA,
            **THRESHOLD_FIELDS,
        }
    ),
    _thresholds_in_order,
)


def is_sunshine(config: dict[str, Any]) -> bool:
    """Whether an entry's config is a sunshine detector (else a window)."""
    return config.get(CONF_KIND) == KIND_SUNSHINE


# --- Awnings (optional add-on) ---------------------------------------------


def is_kind(config: Mapping[str, Any], kind: str) -> bool:
    """Whether an entry's config is of this kind."""
    return config.get(CONF_KIND) == kind


def is_window(config: Mapping[str, Any]) -> bool:
    """Whether an entry's config is a window (windows have no kind)."""
    return CONF_KIND not in config


def _not_on_itself(facade: dict[str, Any]) -> dict[str, Any]:
    """A facade can't be placed on itself."""
    placed = facade.get(CONF_PLACED)
    if placed and placed[CONF_FACADE] == facade[CONF_NAME]:
        raise vol.Invalid("a facade can't be placed on itself")
    return facade


# A facade: one outer wall, its orientation and (optional) where its
# reference point lies, placed on another facade: `offset` along it and
# `out` from it, measured from that one's reference point
FACADE_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(CONF_KIND): KIND_FACADE,
            vol.Required(CONF_NAME): NAME,
            vol.Required(CONF_ORIENTATION): vol.All(
                vol.Coerce(float), vol.Range(0, 360)
            ),
            vol.Optional(CONF_PLACED): vol.Any(
                None,
                vol.Schema(
                    {
                        vol.Required(CONF_FACADE): NAME,
                        vol.Optional(CONF_OFFSET, default=0.0): DISTANCE,
                        vol.Optional(CONF_OUT, default=0.0): DISTANCE,
                    }
                ),
            ),
            vol.Optional(CONF_DESCRIPTION): TEXT,
        }
    ),
    _not_on_itself,
)

CORNER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_OFFSET): DISTANCE,
        vol.Required(CONF_OUT): DISTANCE,
    }
)


def _validate_area(area: dict[str, Any]) -> dict[str, Any]:
    """Check the polygon and the view."""
    try:
        check_polygon([(c[CONF_OFFSET], c[CONF_OUT]) for c in area[CONF_CORNERS]])
        if area.get(CONF_OPENINGS):
            # Its own view, measured from the facade's orientation; any one
            # does to check the shape
            SunExposure({CONF_ORIENTATION: 180, CONF_OPENINGS: area[CONF_OPENINGS]})
    except ValueError as err:
        raise vol.Invalid(f"{area[CONF_NAME]}: {err}") from err
    return area


# An area: a polygon on a facade's ground plan, at a height above its level,
# with an optional view (openings, relative to the facade's orientation)
AREA_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(CONF_KIND): KIND_AREA,
            vol.Required(CONF_NAME): NAME,
            vol.Required(CONF_FACADE): NAME,
            vol.Optional(CONF_LEVEL, default=0.0): LEVEL,
            vol.Optional(CONF_HEIGHT, default=0.0): vol.All(
                vol.Coerce(float), vol.Range(0, 10)
            ),
            vol.Required(CONF_CORNERS): vol.All(
                cv.ensure_list, [CORNER_SCHEMA], vol.Length(min=3)
            ),
            vol.Optional(CONF_OPENINGS): vol.Any(
                None, vol.All(cv.ensure_list, [OPENING_SCHEMA], vol.Length(min=2))
            ),
            # Its Sunshine follows this binary sensor (as a window's)
            vol.Optional(CONF_SUNSHINE): vol.Any(None, "", cv.entity_id),
            vol.Optional(CONF_DESCRIPTION): TEXT,
        }
    ),
    _validate_area,
)

EDGE_POINT_SCHEMA = vol.Schema(
    {
        vol.Required("position"): vol.All(vol.Coerce(float), vol.Range(0, 100)),
        vol.Required(CONF_OUT): vol.All(vol.Coerce(float), vol.Range(0, 20)),
        vol.Required(CONF_HEIGHT): vol.All(vol.Coerce(float), vol.Range(-5, 20)),
        vol.Optional(CONF_NOTE): TEXT,
    }
)


def edge_points(awning: Mapping[str, Any]) -> list[EdgePoint]:
    """An awning's measured edge, for awning.Awning."""
    return [
        EdgePoint(float(p["position"]), float(p[CONF_OUT]), float(p[CONF_HEIGHT]))
        for p in awning[CONF_EDGE]
    ]


def _validate_awning(awning: dict[str, Any]) -> dict[str, Any]:
    """Check the edge, the valance, and that it has something to shade."""
    name = awning[CONF_NAME]
    try:
        check_edge(
            sorted(edge_points(awning), key=lambda p: p.position),
            awning[CONF_MOUNT_HEIGHT],
            awning[CONF_VALANCE_HEIGHT],
            awning.get(CONF_VALANCE_DROP) or 0.0,
        )
    except ValueError as err:
        raise vol.Invalid(f"{name}: {err}") from err
    if awning.get(CONF_VALANCE_COVER) and not awning.get(CONF_VALANCE_DROP):
        raise vol.Invalid(
            f"{name}: a motorised valance needs its {CONF_VALANCE_DROP}"
            " (how far it drops below the fixed edge)"
        )
    if not awning.get(CONF_WINDOWS) and not awning.get(CONF_AREAS):
        raise vol.Invalid(f"{name}: give at least one window or area to shade")
    return awning


# An awning: where it hangs, its size, the measured lower edge of its
# valance, its covers, and what it shades (windows and areas, by name)
AWNING_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(CONF_KIND): KIND_AWNING,
            vol.Required(CONF_NAME): NAME,
            vol.Required(CONF_FACADE): NAME,
            vol.Required(CONF_OFFSET): DISTANCE,
            vol.Optional(CONF_LEVEL, default=0.0): LEVEL,
            vol.Required(CONF_WIDTH): vol.All(vol.Coerce(float), vol.Range(0.1, 50)),
            vol.Required(CONF_MOUNT_HEIGHT): vol.All(
                vol.Coerce(float), vol.Range(0.1, 20)
            ),
            vol.Optional(CONF_VALANCE_HEIGHT, default=0.0): vol.All(
                vol.Coerce(float), vol.Range(0, 2)
            ),
            vol.Required(CONF_EDGE): vol.All(
                cv.ensure_list, [EDGE_POINT_SCHEMA], vol.Length(min=1)
            ),
            vol.Optional(CONF_COVER): vol.Any(None, "", cv.entity_id),
            # Its Sunshine follows this binary sensor (as a window's)
            vol.Optional(CONF_SUNSHINE): vol.Any(None, "", cv.entity_id),
            vol.Optional(CONF_VALANCE_COVER): vol.Any(None, "", cv.entity_id),
            vol.Optional(CONF_VALANCE_DROP): vol.Any(
                None, vol.All(vol.Coerce(float), vol.Range(0, 5))
            ),
            vol.Optional(CONF_WINDOWS, default=list): vol.All(cv.ensure_list, [NAME]),
            vol.Optional(CONF_AREAS, default=list): vol.All(cv.ensure_list, [NAME]),
            vol.Optional(CONF_DESCRIPTION): TEXT,
        }
    ),
    _validate_awning,
)
