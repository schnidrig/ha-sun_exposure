"""Tests for the sun exposure binary sensor."""

import copy
from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from .const import LIVING_ROOM

ENTITY_ID = "binary_sensor.living_room_clear_sky_sun"


async def _setup(hass: HomeAssistant, *configs: dict) -> None:
    assert await async_setup_component(
        hass, "binary_sensor", {"binary_sensor": list(configs)}
    )
    await hass.async_block_till_done()


async def _move_to(hass: HomeAssistant, freezer: FrozenDateTimeFactory, when) -> None:
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()


async def test_follows_the_forecast(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The sensor switches exactly at the start and end of each period."""
    await _setup(hass, LIVING_ROOM)
    state = hass.states.get(ENTITY_ID)
    assert state.state == STATE_ON  # a sunny winter morning (see conftest)
    # computed, not measured: no "light" device class ("Light detected")
    assert "device_class" not in state.attributes
    assert state.attributes["friendly_name"] == "Living Room Clear-sky sun"
    assert state.attributes["orientation"] == 180

    [entry] = hass.config_entries.async_entries("sun_exposure")
    start, end = entry.runtime_data.snapshot.current
    second = timedelta(seconds=1)
    await _move_to(hass, freezer, end - second)
    assert hass.states.get(ENTITY_ID).state == STATE_ON
    await _move_to(hass, freezer, end)
    assert hass.states.get(ENTITY_ID).state == STATE_OFF

    # The next morning, it switches on at the start of the next period.
    next_start, _ = entry.runtime_data.snapshot.next
    await _move_to(hass, freezer, next_start - second)
    assert hass.states.get(ENTITY_ID).state == STATE_OFF
    await _move_to(hass, freezer, next_start)
    assert hass.states.get(ENTITY_ID).state == STATE_ON


async def test_works_without_the_sun_entity(hass: HomeAssistant) -> None:
    """The sensor computes the sun's position itself; sun.sun isn't needed."""
    await _setup(hass, LIVING_ROOM)
    assert hass.states.get("sun.sun") is None
    assert hass.states.get(ENTITY_ID).state == STATE_ON


async def test_unique_id(hass: HomeAssistant) -> None:
    """The unique ID is the window's name and the entity's key."""
    await _setup(hass, LIVING_ROOM)
    entry = er.async_get(hass).async_get(ENTITY_ID)
    assert entry.unique_id == "sun_exposure_Living Room_clear_sky_sun"


async def test_invalid_config_is_rejected(hass: HomeAssistant) -> None:
    """A two-point limit without azimuths fails validation; valid ones still load."""
    bad = copy.deepcopy(LIVING_ROOM)
    bad["name"] = "Broken"
    bad["openings"][0]["above"] = [{"elevation": 5}, {"elevation": 10}]
    await _setup(hass, bad, LIVING_ROOM)
    assert hass.states.get("binary_sensor.broken_clear_sky_sun") is None
    assert hass.states.get(ENTITY_ID).state == STATE_ON


async def test_angle_needs_azimuth(hass: HomeAssistant) -> None:
    """A point with an angle but no azimuth is rejected."""
    bad = copy.deepcopy(LIVING_ROOM)
    bad["name"] = "Broken"
    bad["openings"][1]["below"] = [{"elevation": 60, "angle": 10}]
    await _setup(hass, bad)
    assert hass.states.get("binary_sensor.broken_clear_sky_sun") is None


async def test_impossible_edge_is_rejected(hass: HomeAssistant) -> None:
    """Two points at the same azimuth fail validation instead of crashing."""
    bad = copy.deepcopy(LIVING_ROOM)
    bad["name"] = "Broken"
    bad["openings"][1]["below"] = [
        {"azimuth": 195, "elevation": 40},
        {"azimuth": 195, "elevation": 60},
    ]
    await _setup(hass, bad)
    assert hass.states.get("binary_sensor.broken_clear_sky_sun") is None
