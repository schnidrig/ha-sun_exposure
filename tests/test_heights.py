"""Tests for the window heights: profile angle, clear-sky open limit, the
sensors that follow them once a minute, and the device's settings (depth,
measuring height)."""

from datetime import timedelta
import math

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
import voluptuous as vol

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.coordinator import Now
from custom_components.sun_exposure.exposure import SunExposure, profile_angle
from custom_components.sun_exposure.schema import WINDOW_SCHEMA
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import homeassistant.util.dt as dt_util

from .const import BALCONY, LIVING_ROOM

OPEN_LIMIT = "sensor.living_room_clear_sky_open_limit"
PROFILE = "sensor.living_room_profile_angle"
BEYOND = "binary_sensor.living_room_clear_sky_sun_beyond_depth"
DEPTH = "number.living_room_depth"
MEASURING = "number.living_room_measuring_height"

# A south window under a balcony 2 m deep (its edge 50° high, seen from the
# bottom of the glass): 2 m of glass, 0.5 m above the floor, and the sun may
# reach 1 m into the room.
BALCONY_WINDOW = {
    "name": "Balcony",
    "orientation": 180,
    "glass_height": 2.0,
    "sill_height": 0.5,
    "openings": [
        {"azimuth": 100, "below": [{"azimuth": 180, "elevation": 50, "distance": 2}]},
        {"azimuth": 260},
    ],
}


def _window(depth: float = 1.0, measuring: float = 0.0, **changes) -> SunExposure:
    window = SunExposure(WINDOW_SCHEMA({**BALCONY_WINDOW, **changes}))
    window.set_room(depth, measuring)
    return window


@pytest.mark.parametrize(
    ("azimuth", "elevation", "expected"),
    [
        (180, 30, 30),  # straight out: the elevation itself
        (180, 0, 0),
        (240, 30, math.degrees(math.atan(math.tan(math.radians(30)) / 0.5))),
        (120, 30, math.degrees(math.atan(math.tan(math.radians(30)) / 0.5))),
        (270, 30, None),  # along the wall
        (0, 30, None),  # behind the window
    ],
)
def test_profile_angle(azimuth, elevation, expected) -> None:
    """tan ε′ = tan ε / cos α; undefined while the sun is behind the wall."""
    angle = profile_angle(180, azimuth, elevation)
    if expected is None:
        assert angle is None
    else:
        assert angle == pytest.approx(expected)


@pytest.mark.parametrize(
    ("elevation", "expected"),
    [
        (10, 0),  # low sun: far into the room through the whole glass
        (20, 0),
        (30, 3.9),
        (40, 17.0),
        (45, 100),  # the balcony shades the glass above 0.38 m: within 1 m
        (49, 100),
        (55, 100),  # above the balcony edge: no sun in
    ],
)
def test_open_limit_straight_out(elevation: float, expected: float) -> None:
    """The example worked out by hand in docs/math.md."""
    assert _window().open_limit(180, elevation) == pytest.approx(expected, abs=0.05)


def test_open_limit_without_sun_or_heights() -> None:
    """100 % without sun; 0 % in the sun when the heights aren't given."""
    window = _window()
    assert window.open_limit(90, 20) == 100  # outside the view
    assert window.open_limit(180, -5) == 100  # night
    bare = _window(glass_height=None, sill_height=None)
    assert bare.open_limit(180, 30) == 0
    assert bare.open_limit(180, 55) == 100


def test_open_limit_measuring_height_and_depth() -> None:
    """A desk 0.75 m high and no depth: the glass below it may stay open."""
    window = _window(depth=0, measuring=0.75, sill_height=0.25)
    # Low sun, whole glass lit: open up to the desk, 0.5 m of 2 m
    assert window.open_limit(180, 10) == pytest.approx(25)


def test_edge_without_distance_lights_the_whole_glass() -> None:
    """Without the edge's distance the whole glass counts as lit."""
    window = _window(
        openings=[
            {"azimuth": 100, "below": [{"azimuth": 180, "elevation": 50}]},
            {"azimuth": 260},
        ]
    )
    # With the distance this is 100 % (see above); now the top of the glass
    # is lit too, and 1 m deep allows only up to 1 m above the floor.
    assert window.open_limit(180, 45) == pytest.approx(25)


def test_edge_from_above_must_lie_above_the_glass() -> None:
    """An edge 2 m away at 50° is 2.38 m above the bottom of the glass."""
    with pytest.raises(vol.Invalid, match=r"only 2\.38 m above.*2\.5 m high"):
        _window(glass_height=2.5)
    _window(glass_height=2.38)  # just fits


def test_open_limit_across_north() -> None:
    """A window facing north, its openings past 360, under an inclined edge:
    the same open limit as its twin facing south, at the same angle from
    straight out."""

    def window(orientation: float, glass: float = 2.0) -> SunExposure:
        # facing 0: openings from 320 to 400, as the config flow takes them
        start = (orientation - 40) % 360
        edge = [
            {"azimuth": start + 10, "elevation": 50, "distance": 2},
            {"azimuth": start + 70, "elevation": 60},
        ]
        return _window(
            orientation=orientation,
            glass_height=glass,
            openings=[{"azimuth": start, "below": edge}, {"azimuth": start + 80}],
        )

    north, south = window(0), window(180)
    for offset in (-35, -20, 20, 35):
        for elevation in (30, 40, 45):
            assert north.open_limit(offset % 360, elevation) == pytest.approx(
                south.open_limit(180 + offset, elevation)
            )
    # and the check that the edge lies above the glass works there too
    with pytest.raises(vol.Invalid, match="only"):
        window(0, glass=2.5)
    with pytest.raises(vol.Invalid, match="only"):
        window(180, glass=2.5)


async def _setup(hass: HomeAssistant, **heights) -> MockConfigEntry:
    window = {k: v for k, v in LIVING_ROOM.items() if k != "platform"}
    openings = [dict(o) for o in window["openings"]]
    openings[0]["below"] = [{**BALCONY[0], "distance": 2}]
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id="sun_exposure_Living Room",
        data=WINDOW_SCHEMA({**window, "openings": openings, **heights}),
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _set(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": entity_id, "value": value},
        blocking=True,
    )


def _notify(entry: MockConfigEntry, now: Now) -> None:
    forecast = entry.runtime_data
    forecast.now = now
    for update in list(forecast._now_listeners):
        update()


async def test_open_limit_sensor_without_heights(hass: HomeAssistant) -> None:
    """Always there: 0 % while the sun shines in and nothing else is known."""
    await _setup(hass)
    # 10:00 on 21 December: the sun comes in under the balcony
    assert hass.states.get(OPEN_LIMIT).state == "0.0"
    assert hass.states.get(OPEN_LIMIT).attributes["unit_of_measurement"] == "%"
    assert hass.states.get(PROFILE).attributes["unit_of_measurement"] == "°"
    assert hass.states.get(BEYOND) is None  # disabled by default


@pytest.mark.usefixtures("now_sensors_enabled")
async def test_sensors_follow_the_sun(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The sensors match the geometry and update once a minute."""
    entry = await _setup(hass, glass_height=2.2, sill_height=0.1)
    await _set(hass, DEPTH, 1.5)
    forecast = entry.runtime_data
    first = forecast.now
    assert first.profile_angle is not None
    assert float(hass.states.get(PROFILE).state) == round(first.profile_angle, 1)
    assert float(hass.states.get(OPEN_LIMIT).state) == round(first.open_limit, 1)
    assert hass.states.get(BEYOND).state == ("on" if first.open_limit < 100 else "off")

    # An hour later the sun is higher: a new value
    when = dt_util.utcnow() + timedelta(hours=1)
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()
    assert forecast.now != first
    assert float(hass.states.get(PROFILE).state) == round(forecast.now.profile_angle, 1)

    # At night: no profile angle when the sun is behind the wall, 100 %
    when = dt_util.utcnow() + timedelta(hours=12)
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()
    assert hass.states.get(OPEN_LIMIT).state == "100.0"
    assert hass.states.get(BEYOND).state == "off"


@pytest.mark.usefixtures("now_sensors_enabled")
async def test_sensors_write_only_real_changes(hass: HomeAssistant) -> None:
    """Profile angle: a new state from 0.5°; open limit: from 1 %."""
    entry = await _setup(hass, glass_height=2.2, sill_height=0.1)
    _notify(entry, Now(profile_angle=30.0, open_limit=40.0))
    await hass.async_block_till_done()
    written = {e: hass.states.get(e).last_reported for e in (PROFILE, OPEN_LIMIT)}

    _notify(entry, Now(profile_angle=30.4, open_limit=40.9))
    await hass.async_block_till_done()
    assert hass.states.get(PROFILE).state == "30.0"
    assert hass.states.get(OPEN_LIMIT).state == "40.0"
    for entity_id, at in written.items():
        assert hass.states.get(entity_id).last_reported == at

    _notify(entry, Now(profile_angle=30.5, open_limit=41.0))
    await hass.async_block_till_done()
    assert hass.states.get(PROFILE).state == "30.5"
    assert hass.states.get(OPEN_LIMIT).state == "41.0"
    assert hass.states.get(BEYOND).state == "on"

    _notify(entry, Now(profile_angle=None, open_limit=100.0))
    await hass.async_block_till_done()
    assert hass.states.get(PROFILE).state == "unavailable"
    assert hass.states.get(OPEN_LIMIT).state == "100.0"
    assert hass.states.get(BEYOND).state == "off"


async def test_options_set_and_clear_heights(hass: HomeAssistant) -> None:
    """The heights section of the options is stored, validated and clearable."""
    entry = await _setup(hass)
    openings = entry.data["openings"]

    async def submit(heights):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        return await hass.config_entries.options.async_configure(
            result["flow_id"],
            {"orientation": 180, "openings": openings, "heights": heights},
        )

    # The balcony 2 m away is 2.38 m above the bottom of the glass
    result = await submit({"glass_height": 2.5, "sill_height": 0.5})
    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_window"}
    assert "2.38 m" in result["description_placeholders"]["details"]

    result = await submit({"glass_height": 2.2, "sill_height": 0.5})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["glass_height"] == 2.2
    assert "depth" not in entry.options
    assert entry.runtime_data.exposure.heights.glass == 2.2

    result = await submit({})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["glass_height"] is None
    assert entry.runtime_data.exposure.heights.glass is None


async def test_settings_change_the_open_limit_at_once(hass: HomeAssistant) -> None:
    """Depth and measuring height are settings of the device, 0 at first;
    changing them recomputes the open limit right away."""
    entry = await _setup(hass, glass_height=2.2, sill_height=0.1)
    assert hass.states.get(DEPTH).state == "0.0"
    assert hass.states.get(DEPTH).attributes["unit_of_measurement"] == "m"
    assert hass.states.get(MEASURING).state == "0.0"
    registry = er.async_get(hass)
    assert registry.async_get(DEPTH).entity_category == EntityCategory.CONFIG
    exposure = entry.runtime_data.exposure
    before = float(hass.states.get(OPEN_LIMIT).state)

    await _set(hass, DEPTH, 3)
    await _set(hass, MEASURING, 0.75)
    assert entry.options == {"depth": 3.0, "measuring_height": 0.75}
    assert entry.runtime_data.exposure is exposure  # not reloaded
    assert exposure.heights.depth == 3
    assert exposure.heights.measuring == 0.75
    assert hass.states.get(DEPTH).state == "3.0"
    now = entry.runtime_data.now
    assert float(hass.states.get(OPEN_LIMIT).state) == round(now.open_limit, 1)
    assert now.open_limit > before


async def test_settings_are_back_before_the_sensors_start(
    hass: HomeAssistant,
) -> None:
    """The settings are kept in the entry's options; after a restart the
    open limit is never computed without them."""
    window = {k: v for k, v in LIVING_ROOM.items() if k != "platform"}
    openings = [dict(o) for o in window["openings"]]
    openings[0]["below"] = [{**BALCONY[0], "distance": 2}]
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id="sun_exposure_Living Room",
        data=WINDOW_SCHEMA(
            {**window, "openings": openings, "glass_height": 2.2, "sill_height": 0.1}
        ),
        options={"depth": 3.0, "measuring_height": 0.75},
    )
    entry.add_to_hass(hass)
    written: list[str] = []
    hass.bus.async_listen(
        "state_changed",
        lambda event: (
            written.append(event.data["new_state"].state)
            if event.data["entity_id"] == OPEN_LIMIT
            else None
        ),
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    heights = entry.runtime_data.exposure.heights
    assert (heights.depth, heights.measuring) == (3.0, 0.75)
    assert hass.states.get(DEPTH).state == "3.0"
    assert hass.states.get(MEASURING).state == "0.75"
    assert written == [str(round(entry.runtime_data.now.open_limit, 1))]


async def test_settings_survive_editing_the_window(hass: HomeAssistant) -> None:
    """Editing the window reloads it; the settings stay."""
    entry = await _setup(hass, glass_height=2.2, sill_height=0.1)
    await _set(hass, DEPTH, 2.5)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "orientation": 180,
            "openings": entry.data["openings"],
            "heights": {"glass_height": 2.0, "sill_height": 0.1},
        },
    )
    await hass.async_block_till_done()
    assert entry.runtime_data.exposure.heights.glass == 2.0
    assert entry.runtime_data.exposure.heights.depth == 2.5
    assert entry.options["depth"] == 2.5
    assert hass.states.get(DEPTH).state == "2.5"
