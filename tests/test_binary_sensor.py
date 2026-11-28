"""Tests for the sun exposure binary sensor."""

import copy

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from .const import LIVING_ROOM

ENTITY_ID = "binary_sensor.living_room"


def _set_sun(hass: HomeAssistant, azimuth: float, elevation: float) -> None:
    hass.states.async_set(
        "sun.sun", "above_horizon", {"azimuth": azimuth, "elevation": elevation}
    )


async def _setup(hass: HomeAssistant, *configs: dict) -> None:
    assert await async_setup_component(
        hass, "binary_sensor", {"binary_sensor": list(configs)}
    )
    await hass.async_block_till_done()


async def test_follows_the_sun(hass: HomeAssistant) -> None:
    """The sensor turns on and off as the sun moves."""
    _set_sun(hass, 110, 20)
    await _setup(hass, LIVING_ROOM)

    state = hass.states.get(ENTITY_ID)
    assert state.state == STATE_OFF
    assert state.attributes["device_class"] == "light"
    assert state.attributes["friendly_name"] == "Living Room"

    _set_sun(hass, 150, 20)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == STATE_ON

    _set_sun(hass, 250, 20)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == STATE_OFF


async def test_unknown_without_valid_sun(hass: HomeAssistant) -> None:
    """The state is unknown while the sun entity has no usable position."""
    _set_sun(hass, 150, 20)
    await _setup(hass, LIVING_ROOM)
    assert hass.states.get(ENTITY_ID).state == STATE_ON

    hass.states.async_set("sun.sun", STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == STATE_UNKNOWN

    hass.states.async_set("sun.sun", "above_horizon", {})
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == STATE_UNKNOWN


async def test_unique_id_is_stable(hass: HomeAssistant) -> None:
    """The unique ID keeps the format existing installations are registered with."""
    _set_sun(hass, 150, 20)
    await _setup(hass, LIVING_ROOM)
    entry = er.async_get(hass).async_get(ENTITY_ID)
    assert entry.unique_id == "sun_exposure_Living Room"


async def test_invalid_config_is_rejected(hass: HomeAssistant) -> None:
    """A two-point limit without azimuths fails validation; valid ones still load."""
    bad = copy.deepcopy(LIVING_ROOM)
    bad["name"] = "Broken"
    bad["openings"][0]["above"] = [{"elevation": 5}, {"elevation": 10}]
    _set_sun(hass, 150, 20)
    await _setup(hass, bad, LIVING_ROOM)
    assert hass.states.get("binary_sensor.broken") is None
    assert hass.states.get(ENTITY_ID).state == STATE_ON


async def test_angle_needs_azimuth(hass: HomeAssistant) -> None:
    """A point with an angle but no azimuth is rejected."""
    bad = copy.deepcopy(LIVING_ROOM)
    bad["name"] = "Broken"
    bad["openings"][1]["below"] = [{"elevation": 60, "angle": 10}]
    _set_sun(hass, 150, 20)
    await _setup(hass, bad)
    assert hass.states.get("binary_sensor.broken") is None


async def test_impossible_edge_is_rejected(hass: HomeAssistant) -> None:
    """Two points at the same azimuth fail validation instead of crashing."""
    bad = copy.deepcopy(LIVING_ROOM)
    bad["name"] = "Broken"
    bad["openings"][1]["below"] = [
        {"azimuth": 195, "elevation": 40},
        {"azimuth": 195, "elevation": 60},
    ]
    _set_sun(hass, 150, 20)
    await _setup(hass, bad)
    assert hass.states.get("binary_sensor.broken") is None
