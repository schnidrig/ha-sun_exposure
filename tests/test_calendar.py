"""Tests for the calendar of sunlit periods."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.coordinator import sun_position as _sun_position
from custom_components.sun_exposure.exposure import SunExposure
from custom_components.sun_exposure.schema import WINDOW_SCHEMA
from homeassistant.core import HomeAssistant
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .const import LIVING_ROOM

# Setting up the entry loads the "sun" dependency, whose sensor platforms
# leave a polling timer behind.
pytestmark = [
    pytest.mark.parametrize("expected_lingering_timers", [True]),
    pytest.mark.usefixtures("calendar_enabled"),
]

CALENDAR = "calendar.living_room_sun"
WINDOW = WINDOW_SCHEMA({k: v for k, v in LIVING_ROOM.items() if k != "platform"})


async def _setup(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    # The test instance is in San Diego; in December the sun comes in under
    # the example window's balcony.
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


async def _events(hass: HomeAssistant, days: int = 1) -> list[dict]:
    start = dt_util.start_of_local_day()
    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": CALENDAR,
            "start_date_time": start,
            "end_date_time": start + timedelta(days=days),
        },
        blocking=True,
        return_response=True,
    )
    return response[CALENDAR]["events"]


async def test_events_match_the_sensor(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Inside each event the window is sunlit, just outside it isn't."""
    await _setup(hass, freezer)
    events = await _events(hass, days=2)
    assert events
    exposure = SunExposure(WINDOW)
    position = _sun_position(get_astral_observer(hass))
    second = timedelta(seconds=2)
    for event in events:
        start = dt_util.parse_datetime(event["start"])
        end = dt_util.parse_datetime(event["end"])
        assert event["summary"] == "Living Room sunlit"
        assert exposure.is_sunlit(*position(start + (end - start) / 2))
        assert not exposure.is_sunlit(*position(start - second))
        assert not exposure.is_sunlit(*position(end + second))


async def test_state_follows_the_events(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The calendar is on during an event, and off before and after it."""
    await _setup(hass, freezer)
    [first, *_] = await _events(hass)
    start = dt_util.parse_datetime(first["start"])
    end = dt_util.parse_datetime(first["end"])

    state = hass.states.get(CALENDAR)
    assert state.state == "off"
    assert state.attributes["message"] == "Living Room sunlit"
    assert state.attributes["start_time"] == dt_util.as_local(start).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    for when, expected in (
        (start + timedelta(seconds=5), "on"),
        (end + timedelta(seconds=5), "off"),
    ):
        freezer.move_to(when)
        async_fire_time_changed(hass, when)
        await hass.async_block_till_done()
        assert hass.states.get(CALENDAR).state == expected


@pytest.mark.parametrize("latitude", [47.0, 32.9, 69.6, -33.9])
def test_skipping_the_night_changes_nothing(latitude: float) -> None:
    """Computing only from sunrise to sunset finds the same periods.

    Over a year at several latitudes, including Tromsø (69.6°: polar night
    and midnight sun) and the southern hemisphere. The test instance's time
    zone (US/Pacific) is far off the longitude used (8° east), so daylight
    also crosses local midnight.
    """
    import astral

    from custom_components.sun_exposure.coordinator import daylight as _daylight
    from custom_components.sun_exposure.forecast import merge, sunlit_periods
    from tests.const import ROSE

    observer = astral.Observer(latitude, 8.0, 0)
    position = _sun_position(observer)
    time_zone = dt_util.get_default_time_zone()
    plant = SunExposure(ROSE)  # sees the sun in every direction
    first = dt_util.now().date()
    for offset in range(0, 365, 30):
        day = first + timedelta(days=offset)
        start = dt_util.start_of_local_day(day)
        end = dt_util.start_of_local_day(day + timedelta(days=1))
        whole_day = sunlit_periods(plant, position, start, end)
        only_daylight = [
            period
            for part_start, part_end in _daylight(observer, day, time_zone)
            for period in sunlit_periods(plant, position, part_start, part_end)
        ]
        # Same periods, to within the search's precision of a second
        expected, actual = merge(whole_day), merge(only_daylight)
        assert len(actual) == len(expected), day
        for (start_a, end_a), (start_e, end_e) in zip(actual, expected, strict=True):
            assert abs(start_a - start_e) <= timedelta(seconds=1), day
            assert abs(end_a - end_e) <= timedelta(seconds=1), day


async def test_editing_the_window_updates_the_calendar(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """After editing a window, the calendar shows the new window's periods."""
    await _setup(hass, freezer)
    before = await _events(hass)
    [entry] = hass.config_entries.async_entries(DOMAIN)

    # Narrow the view to 170°-190°, without obstacles.
    narrow = [{"azimuth": 170}, {"azimuth": 190}]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"orientation": 180, "openings": narrow}
    )
    await hass.async_block_till_done()

    after = await _events(hass)
    assert after and after != before
    exposure = SunExposure({"orientation": 180, "openings": narrow})
    position = _sun_position(get_astral_observer(hass))
    second = timedelta(seconds=2)
    for event in after:
        start = dt_util.parse_datetime(event["start"])
        end = dt_util.parse_datetime(event["end"])
        assert exposure.is_sunlit(*position(start + (end - start) / 2))
        assert not exposure.is_sunlit(*position(start - second))
        assert not exposure.is_sunlit(*position(end + second))
