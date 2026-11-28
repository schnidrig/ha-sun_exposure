"""Constants for the sun_exposure integration."""

DOMAIN = "sun_exposure"

# The entity whose `azimuth` and `elevation` attributes give the sun's position
SUN_ENTITY_ID = "sun.sun"

# Configuration keys (see binary_sensor.py for the schema)
CONF_ORIENTATION = "orientation"  # azimuth straight out of the window
CONF_OPENINGS = "openings"  # list of openings, by start azimuth
CONF_ABOVE = "above"  # limit the sun must be above (blocks from below)
CONF_BELOW = "below"  # limit the sun must be below (blocks from above)
CONF_AZIMUTH = "azimuth"
CONF_ELEVATION = "elevation"
CONF_ANGLE = "angle"  # slope of an inclined edge, instead of a second point
CONF_DESCRIPTION = "description"  # free text about the window, may be multi-line
CONF_NOTE = "note"  # free text on an opening or a point, may be multi-line
