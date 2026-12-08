"""Shared test data (a made-up window, not a real house)."""

FOREST = [{"elevation": 3}]  # far away: the horizon at 3°
BALCONY = [{"azimuth": 180, "elevation": 50}]  # horizontal edge above the window
ROOF = [  # the house's own roof edge, inclined as seen from the window
    {"azimuth": 190, "elevation": 62},
    {"azimuth": 235, "elevation": 40},
]
NEIGHBOUR = [  # the neighbour's roof edge, inclined the other way
    {"azimuth": 205, "elevation": 12},
    {"azimuth": 235, "elevation": 20},
]

# Window facing south (180°). A wall blocks everything before 120°, the
# balcony ends at 190°, the neighbour's house starts at 205°, and another wall
# blocks everything from 240°.
LIVING_ROOM = {
    "platform": "sun_exposure",
    "name": "Living Room",
    "orientation": 180,
    "openings": [
        {"azimuth": 120, "above": FOREST, "below": BALCONY},
        {"azimuth": 190, "above": FOREST, "below": ROOF},
        {"azimuth": 205, "above": NEIGHBOUR, "below": ROOF},
        {"azimuth": 240},
    ],
}

# A plant in the garden: no window, so the openings go full circle. Only
# horizon limits and two-point edges, which don't depend on the orientation.
ROSE = {
    "platform": "sun_exposure",
    "name": "Rose",
    "orientation": 0,
    "openings": [
        {"azimuth": 0, "above": [{"elevation": 10}]},  # houses to the north
        {  # hedge running north-south, east of the plant
            "azimuth": 45,
            "above": [
                {"azimuth": 45, "elevation": 20},
                {"azimuth": 135, "elevation": 20},
            ],
        },
        {"azimuth": 135, "above": [{"elevation": 5}]},  # open fields to the south
        {  # garden shed roof
            "azimuth": 225,
            "above": [
                {"azimuth": 225, "elevation": 30},
                {"azimuth": 260, "elevation": 18},
            ],
        },
        {"azimuth": 260, "above": [{"elevation": 12}]},  # trees to the west
        {"azimuth": 360},
    ],
}

# The same window, every azimuth given relative to its orientation (180°)
LIVING_ROOM_RELATIVE = {
    **LIVING_ROOM,
    "openings": [
        {
            "relative_azimuth": -60,
            "above": FOREST,
            "below": [{"relative_azimuth": 0, "elevation": 50}],
        },
        {
            "relative_azimuth": 10,
            "above": FOREST,
            "below": [
                {"relative_azimuth": 10, "elevation": 62},
                {"relative_azimuth": 55, "elevation": 40},
            ],
        },
        {
            "relative_azimuth": 25,
            "above": [
                {"relative_azimuth": 25, "elevation": 12},
                {"relative_azimuth": 55, "elevation": 20},
            ],
            "below": [
                {"relative_azimuth": 10, "elevation": 62},
                {"relative_azimuth": 55, "elevation": 40},
            ],
        },
        {"relative_azimuth": 60},
    ],
}
