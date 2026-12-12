"""Constants for the sun_exposure integration."""

DOMAIN = "sun_exposure"

# Linked from the forms that take a window's openings or a source's view
FORMAT_URL = (
    "https://github.com/schnidrig/ha-sun_exposure/blob/main/"
    "docs/describing-a-window.md#the-format-of-a-window"
)

# Configuration keys (see binary_sensor.py for the schema)
CONF_ORIENTATION = "orientation"  # azimuth straight out of the window
CONF_OPENINGS = "openings"  # list of openings, by start azimuth
CONF_ABOVE = "above"  # limit the sun must be above (blocks from below)
CONF_BELOW = "below"  # limit the sun must be below (blocks from above)
CONF_AZIMUTH = "azimuth"
# Instead of an azimuth: degrees from the orientation (exposure.resolve_azimuth)
CONF_RELATIVE_AZIMUTH = "relative_azimuth"
CONF_ELEVATION = "elevation"
CONF_ANGLE = "angle"  # slope of an inclined edge, instead of a second point
CONF_DESCRIPTION = "description"  # free text about the window, may be multi-line
CONF_NOTE = "note"  # free text on an opening or a point, may be multi-line

# Optional window heights, for the clear-sky open limit (metres)
CONF_GLASS_HEIGHT = "glass_height"  # height of the glass
CONF_SILL_HEIGHT = "sill_height"  # bottom of the glass above the floor
# On the first point of a `below` limit: horizontal distance from the glass
# to the edge (e.g. how far the balcony sticks out), metres
CONF_DISTANCE = "distance"

# Kind of entry: a window (no kind, for compatibility) or a sunshine detector
CONF_KIND = "kind"
KIND_SUNSHINE = "sunshine"

# Sunshine detector (see sunshine.py). The detector itself has fallbacks and
# thresholds; its sources are subentries, of these types:
SOURCE_PV = "pv"  # a PV string: power sensor, planes
SOURCE_LUX = "lux"  # a light sensor: illuminance sensor, one plane
CONF_FALLBACK = "fallback"  # binary sensors to ask, in order, when no source can tell
CONF_ON_INDEX = "on_index"  # %
CONF_ON_DELAY = "on_delay"  # minutes
CONF_OFF_INDEX = "off_index"  # %
CONF_OFF_DELAY = "off_delay"  # minutes
CONF_MIN_ELEVATION = "min_elevation"  # degrees
CONF_MIN_DIRECT = "min_direct"  # W/m² of direct clear-sky light on the planes
CONF_MIN_DIRECT_SHARE = "min_direct_share"  # % of the clear-sky light on the planes
# A source's sensor is CONF_ENTITY_ID; a plane faces CONF_AZIMUTH
CONF_TILT = "tilt"
CONF_PEAK_POWER = "peak_power"  # kWp
# What a source sees: {orientation, openings} in the window format; while the
# sun is behind an obstacle, the source can't tell
CONF_VIEW = "view"
# Overrides of the calibration (absent: automatic)
CONF_PERFORMANCE_RATIO = "performance_ratio"  # PV, %
CONF_LUX_FACTOR = "lux_factor"  # light sensor, lx per W/m²
CONF_SATURATION = "saturation"  # light sensor, lx

# Settings of a window's device (number entities, not in the window's
# definition): how far direct sun may reach into the room, and at what height
# that's measured (0: the floor), in metres
SETTING_DEPTH = "depth"
SETTING_MEASURING_HEIGHT = "measuring_height"
ROOM_SETTINGS = (SETTING_DEPTH, SETTING_MEASURING_HEIGHT)

# Window: the binary sensor that says whether the sun is actually shining
CONF_SUNSHINE = "sunshine"
