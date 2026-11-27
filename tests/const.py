"""Shared test data (a made-up window, not a real house)."""

# Window facing south (180°): a horizon limit, a balcony (horizontal line),
# a roof edge (two-point line), and an end marker at 270°.
LIVING_ROOM = {
    "platform": "sun_exposure",
    "name": "Living Room",
    "orientation": 180,
    "openings": [
        {
            "azimuth": 100,
            "above": [{"elevation": 4}],
            "below": [{"azimuth": 180, "elevation": 55}],
        },
        {
            "azimuth": 170,
            "above": [
                {"azimuth": 170, "elevation": 6},
                {"azimuth": 210, "elevation": 14},
            ],
            "below": [{"azimuth": 180, "elevation": 55}],
        },
        {
            "azimuth": 230,
            "above": [{"azimuth": 180, "elevation": 2}],
        },
        {"azimuth": 270},
    ],
}
