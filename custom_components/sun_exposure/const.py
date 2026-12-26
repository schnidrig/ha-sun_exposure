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
# %, a window under an awning: how much of the glass width may get sun
# beyond the depth without asking for shade (awning_entities.py)
SETTING_SUN_ALLOWED = "sun_allowed"
# The window device's settings, kept when the window is edited
ROOM_SETTINGS = (SETTING_DEPTH, SETTING_MEASURING_HEIGHT, SETTING_SUN_ALLOWED)

# Window: the binary sensor that says whether the sun is actually shining
CONF_SUNSHINE = "sunshine"

# --- Awnings (optional add-on; awning.py, placement.py, awning_manager.py) ---
# Kinds of entry beside windows and detectors
KIND_FACADE = "facade"
KIND_AREA = "area"
KIND_AWNING = "awning"
# Where things are: on a facade, `offset` along it from its reference point
# (positive to the right looking out), `out` from its outer face, heights
# above the ground floor's floor (±0.00), `level` being the floor or ground
CONF_FACADE = "facade"
CONF_ORIGIN = "origin"  # before placements: east, north (migrated, see migrate_origins)
CONF_PLACED = "placed"  # a facade placed on another: facade, offset, out
CONF_EAST = "east"
CONF_NORTH = "north"
CONF_OFFSET = "offset"
CONF_OUT = "out"
CONF_LEVEL = "level"
CONF_SETBACK = "setback"  # the glass behind the outer face
# A window's optional position (needed only under an awning)
CONF_POSITION = "position"
CONF_GLASS_WIDTH = "glass_width"
# An area: corners {offset, out} on its facade, at `height` above its level
CONF_CORNERS = "corners"
CONF_HEIGHT = "height"
# An awning
CONF_WIDTH = "width"
CONF_MOUNT_HEIGHT = "mount_height"  # the cassette, above the awning's level
CONF_VALANCE_HEIGHT = "valance_height"  # the fixed valance
CONF_EDGE = "edge"  # the valance's lower edge: [{position, out, height}]
CONF_COVER = "cover"
CONF_VALANCE_COVER = "valance_cover"  # a motorised valance
CONF_VALANCE_DROP = "valance_drop"  # how far it drops below the fixed edge
CONF_WINDOWS = "windows"
CONF_AREAS = "areas"
# Settings of an area's device and an awning's device (in the entry's
# options, like a window's depth)
SETTING_REQUIRED_SHADE = "required_shade"  # %, area
SETTING_ACTIVE = "active"  # area
SETTING_VALANCE_STRATEGY = "valance_strategy"  # awning with a motorised valance
SETTING_MIN_GAIN = "min_gain"  # %, awning: least shade worth extending
DEFAULT_MIN_GAIN = 10
# Unique ID prefixes of their entities (the dashboard skips them)
AWNING_PREFIX = "awning_"
AREA_PREFIX = "area_"

# A window's place on its facade (attributes of Clear-sky sun, with a
# position): for sorting the windows along the house
ATTR_FACADE = "facade"
ATTR_FACADE_ORIENTATION = "facade_orientation"
ATTR_ALONG = "along"

# The clear-sky periods of today and tomorrow, as attributes (a window's
# Clear-sky sun, an area's Clear-sky sun on area)
ATTR_PERIODS_TODAY = "periods_today"
ATTR_PERIODS_TOMORROW = "periods_tomorrow"
