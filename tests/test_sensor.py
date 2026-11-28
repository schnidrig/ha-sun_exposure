"""Tests for the forecast sensors and the period attributes."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.schema import WINDOW_SCHEMA
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import homeassistant.util.dt as dt_util

from .const import LIVING_ROOM

# Setting up the entry loads the "sun" dependency, whose sensor platforms
# leave a polling timer behind.
pytestmark = pytest.mark.parametrize("expected_lingering_timers", [True])

WINDOW = WINDOW_SCHEMA({k: v for k, v in LIVING_ROOM.items() if k != "platform"})
NEXT, UNTIL = "sensor.living_room_next_sunlit", "sensor.living_room_sunlit_until"
TODAY, TOMORROW = (
    "sensor.living_room_sunlit_today",
    "sensor.living_room_sunlit_tomorrow",
)


async def _setup(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> MockConfigEntry:
    # San Diego (the test instance), where in December the sun comes in
    # under the example window's balcony.
    freezer.move_to("2026-12-21 00:00:00-08:00")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id="sun_exposure_Living Room",
        data=WINDOW,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _move_to(hass: HomeAssistant, freezer: FrozenDateTimeFactory, when) -> None:
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()


def _time(entity_id: str, hass: HomeAssistant):
    state = hass.states.get(entity_id).state
    return None if state == "unknown" else dt_util.parse_datetime(state)


def _hours(periods) -> float:
    """Total length in hours, the unit the duration sensors are shown in."""
    return sum((e - s for s, e in periods), timedelta()).total_seconds() / 3600


@pytest.mark.usefixtures("forecast_sensors_enabled")
async def test_sensors_through_a_day(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Before, during and after a sunlit period, and after midnight."""
    entry = await _setup(hass, freezer)
    snapshot = entry.runtime_data.snapshot
    today, tomorrow = snapshot.today, snapshot.tomorrow
    assert today and tomorrow
    first_start, first_end = today[0]

    # Midnight: the first period is next, nothing runs.
    assert _time(NEXT, hass) == first_start
    assert _time(UNTIL, hass) is None
    assert float(hass.states.get(TODAY).state) == pytest.approx(_hours(today), abs=0.01)
    assert float(hass.states.get(TOMORROW).state) == pytest.approx(
        _hours(tomorrow), abs=0.01
    )
    assert hass.states.get(TODAY).attributes["unit_of_measurement"] == "h"

    # During the first period: sunlit until its end, next is the following one.
    await _move_to(hass, freezer, first_start + timedelta(seconds=1))
    assert _time(UNTIL, hass) == first_end
    following = today[1][0] if len(today) > 1 else tomorrow[0][0]
    assert _time(NEXT, hass) == following

    # After it: nothing runs any more.
    await _move_to(hass, freezer, first_end + timedelta(seconds=1))
    assert _time(UNTIL, hass) is None

    # After midnight, tomorrow became today.
    await _move_to(
        hass, freezer, dt_util.start_of_local_day() + timedelta(days=1, seconds=1)
    )
    assert float(hass.states.get(TODAY).state) == pytest.approx(
        _hours(tomorrow), abs=0.01
    )


async def test_sensors_are_disabled_by_default(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """New forecast sensors start disabled and aren't added."""
    await _setup(hass, freezer)
    registry = er.async_get(hass)
    for entity_id in (NEXT, UNTIL, TODAY, TOMORROW):
        assert (
            registry.async_get(entity_id).disabled_by
            is er.RegistryEntryDisabler.INTEGRATION
        )
        assert hass.states.get(entity_id) is None


async def test_period_attributes(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The binary sensor lists today's and tomorrow's periods."""
    hass.states.async_set("sun.sun", "above_horizon", {"azimuth": 150, "elevation": 20})
    entry = await _setup(hass, freezer)
    snapshot = entry.runtime_data.snapshot
    attributes = hass.states.get("binary_sensor.living_room").attributes
    for name, periods in (
        ("periods_today", snapshot.today),
        ("periods_tomorrow", snapshot.tomorrow),
    ):
        assert [
            (dt_util.parse_datetime(p["start"]), dt_util.parse_datetime(p["end"]))
            for p in attributes[name]
        ] == periods
