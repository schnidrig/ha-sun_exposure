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

# --- The awnings example (docs/awnings.md, "In YAML"; the figures) ----------
# Apart from the window example above, so that its figures don't change: a
# terrace in front of a south wall, a step below the floor, with an awning
# 5 m wide over the living room window and the kitchen door, and a table.

TERRACE_FACADE = {
    "kind": "facade",
    "name": "South",
    "orientation": 180,
    "description": "Offsets from the middle of the wall.",
}

# The living room window under the awning: plain walls to both sides (its
# view of the example above would hide the summer sun behind the balcony)
TERRACE_LIVING_ROOM = {
    "name": "Living Room",
    "orientation": 180,
    "glass_height": 1.7,
    "sill_height": 0.5,
    "openings": [{"azimuth": 90}, {"azimuth": 270}],
    "position": {"facade": "South", "offset": -1.2, "setback": 0.15, "level": 0},
    "glass_width": 1.6,
}

TERRACE_KITCHEN = {
    "name": "Kitchen",
    "orientation": 180,
    "glass_height": 2.1,
    "sill_height": 0.0,
    "openings": [{"azimuth": 90}, {"azimuth": 270}],
    "position": {"facade": "South", "offset": 1.4, "setback": 0.15, "level": 0},
    "glass_width": 1.0,
}

TERRACE_TABLE = {
    "kind": "area",
    "name": "Table",
    "facade": "South",
    "level": -0.15,
    "height": 0.75,
    "corners": [
        {"offset": -1.0, "out": 1.2},
        {"offset": 1.0, "out": 1.2},
        {"offset": 1.0, "out": 2.2},
        {"offset": -1.0, "out": 2.2},
    ],
}

TERRACE_AWNING = {
    "kind": "awning",
    "name": "Terrace",
    "facade": "South",
    "offset": 0,
    "level": -0.15,
    "width": 5.0,
    "mount_height": 2.7,
    "valance_height": 0.25,
    "edge": [
        {"position": 50, "out": 1.6, "height": 2.3},
        {"position": 100, "out": 3.2, "height": 2.05},
    ],
    "cover": "cover.terrace_awning",
    "windows": ["Living Room", "Kitchen"],
    "areas": ["Table"],
}

# Two facades at 90° (docs/awnings-measuring.md, "A terrace in a corner"): an
# L-shaped house with the terrace in its inner corner, a wall facing south
# on the terrace's north side and one facing east on its west side. Both
# measured from the inner corner, so East is placed on South at 0, 0. An
# awning on each wall, a window under each, and the table in the corner
# under both.
CORNER_SOUTH = {
    "kind": "facade",
    "name": "South",
    "orientation": 180,
    "description": "Offsets from the inner corner, where it meets East.",
}

CORNER_EAST = {
    "kind": "facade",
    "name": "East",
    "orientation": 90,
    "description": "Offsets from the inner corner, where it meets South.",
    "placed": {"facade": "South", "offset": 0, "out": 0},
}

# 4.5 m east of the corner: looking out of South, right is west, so the
# wall runs to negative offsets
CORNER_LIVING_ROOM = {
    "name": "Living Room",
    "orientation": 180,
    "glass_height": 1.7,
    "sill_height": 0.5,
    "openings": [{"azimuth": 90}, {"azimuth": 270}],
    "position": {"facade": "South", "offset": -4.5, "setback": 0.15, "level": 0},
    "glass_width": 1.6,
}

# 2 m south of the corner: looking out of East, right is south
CORNER_KITCHEN = {
    "name": "Kitchen",
    "orientation": 90,
    "glass_height": 1.7,
    "sill_height": 0.5,
    "openings": [{"azimuth": 0}, {"azimuth": 180}],
    "position": {"facade": "East", "offset": 2, "setback": 0.15, "level": 0},
    "glass_width": 1.0,
}

CORNER_SOUTH_AWNING = {
    "kind": "awning",
    "name": "South Awning",
    "facade": "South",
    "offset": -5,  # 2.5 to 7.5 m east of the corner
    "level": -0.15,
    "width": 5.0,
    "mount_height": 2.7,
    "valance_height": 0.25,
    "edge": [{"position": 100, "out": 3.0, "height": 2.05}],
    "windows": ["Living Room"],
    "areas": ["Table"],
}

CORNER_EAST_AWNING = {
    "kind": "awning",
    "name": "East Awning",
    "facade": "East",
    "offset": 2.25,  # 0.5 to 4 m south of the corner
    "level": -0.15,
    "width": 3.5,
    "mount_height": 2.7,
    "valance_height": 0.25,
    "edge": [{"position": 100, "out": 2.5, "height": 2.1}],
    "windows": ["Kitchen"],
    "areas": ["Table"],
}

# 1 to 3 m east of the corner, 1 to 2.5 m out from South
CORNER_TABLE = {
    "kind": "area",
    "name": "Table",
    "facade": "South",
    "level": -0.15,
    "height": 0.75,
    "corners": [
        {"offset": -1, "out": 1},
        {"offset": -3, "out": 1},
        {"offset": -3, "out": 2.5},
        {"offset": -1, "out": 2.5},
    ],
}
