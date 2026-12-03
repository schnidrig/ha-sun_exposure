"""Tests for the sunshine detector and the windows' Sunshine entities.

The clock starts at 10:00 on 21 December in San Diego (see conftest): the sun
is about 150° and 28° high, well on planes facing south.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sun_exposure import detection
from custom_components.sun_exposure.config_flow import SunExposureConfigFlow
from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.forecast import sunshine_within
from custom_components.sun_exposure.sunshine import (
    DEFAULT_PERFORMANCE_RATIO,
    Source,
    SunshineMonitor,
)
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import homeassistant.util.dt as dt_util

from .const import LIVING_ROOM

POWER = "sensor.pv_power"
POWER_2 = "sensor.pv_power_2"
POWER_3 = "sensor.pv_power_3"
LUX = "sensor.outdoor_lux"
LUX_2 = "sensor.outdoor_lux_2"
FALLBACK = "binary_sensor.weather_sunny"
SUNSHINE = "binary_sensor.sunshine"
ROOF = "binary_sensor.roof_sunshine"
ROOF_INDEX = "sensor.roof_clear_sky_index"
ROOF_EXPECTED = "sensor.roof_expected_power"
ROOF_RATIO = "sensor.roof_performance_ratio"
ROOF_RECALIBRATE = "button.roof_recalibrate"
MAST = "binary_sensor.mast_sunshine"
WINDOW_SUNSHINE = "binary_sensor.living_room_sunshine"
# The first version's binary sensor, kept during the migration: a copy of
# the window's Sunshine
WINDOW_LEGACY = "binary_sensor.living_room"

HISTORY = "custom_components.sun_exposure.sunshine.SunshineMonitor._async_history"
CALIBRATE = "custom_components.sun_exposure.sunshine.detection.calibrate"

SOUTH = {"azimuth": 180.0, "tilt": 30.0, "peak_power": 10.0}
NORTH = {"azimuth": 0.0, "tilt": 30.0, "peak_power": 10.0}


def pv(title: str = "Roof", **data: Any) -> dict[str, Any]:
    """A PV string subentry (facing south, 10 kWp, no on delay, unless changed).

    Without the on delay, so the tests can switch it on right away.
    """
    data = {"entity_id": POWER, **SOUTH, "on_delay": 0.0, **data}
    return {
        "data": data,
        "subentry_type": "pv",
        "title": title,
        "unique_id": data["entity_id"],
    }


def lux(title: str = "Mast", **data: Any) -> dict[str, Any]:
    """A light sensor subentry (flat, no on delay, unless changed)."""
    data = {"entity_id": LUX, "azimuth": 180.0, "tilt": 0.0, "on_delay": 0.0, **data}
    return {
        "data": data,
        "subentry_type": "lux",
        "title": title,
        "unique_id": data["entity_id"],
    }


async def _setup(
    hass: HomeAssistant, *sources: dict, **options: Any
) -> MockConfigEntry:
    """Set up a detector (one PV string by default), its sensors at 1."""
    sources = sources or (pv(),)
    for source in sources:
        unit = "W" if source["subentry_type"] == "pv" else "lx"
        hass.states.async_set(
            source["data"]["entity_id"], "1", {"unit_of_measurement": unit}
        )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sunshine",
        data={"kind": "sunshine", "name": "Sunshine"},
        options={"fallback": [FALLBACK], **options},
        subentries_data=list(sources),
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _monitor(entry: MockConfigEntry) -> SunshineMonitor:
    return entry.runtime_data


def _source(entry: MockConfigEntry, name: str) -> Source:
    return next(s for s in _monitor(entry).sources.values() if s.name == name)


async def _set_index(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    index: float,
    name: str = "Roof",
    unit: str | None = None,
) -> None:
    """Make a source's sensor show this clear-sky index."""
    source = _source(entry, name)
    value = index * source.reading.expected
    unit = unit or ("W" if source.kind == "pv" else "lx")
    if unit == "kW":
        value /= 1000
    hass.states.async_set(
        source.entity_id, f"{value:.3f}", {"unit_of_measurement": unit}
    )
    await hass.async_block_till_done()


async def _tick(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta
) -> None:
    freezer.tick(delta)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_entities(hass: HomeAssistant) -> None:
    """The detector has a binary sensor; each source its own entities."""
    entry = await _setup(hass, pv(), lux())
    registry = er.async_get(hass)
    detector = registry.async_get(SUNSHINE)
    assert detector.unique_id == f"sunshine_{entry.entry_id}"
    assert detector.config_subentry_id is None
    roof_id = _source(entry, "Roof").id
    for entity_id in (ROOF, ROOF_INDEX, ROOF_EXPECTED, ROOF_RATIO, ROOF_RECALIBRATE):
        assert registry.async_get(entity_id).config_subentry_id == roof_id
    for entity_id in (
        MAST,
        "sensor.mast_clear_sky_index",
        "sensor.mast_expected_illuminance",
        "sensor.mast_lux_factor",
        "sensor.mast_saturation",
        "button.mast_recalibrate",
    ):
        assert registry.async_get(entity_id) is not None, entity_id
    assert hass.states.get("sensor.roof_expected_illuminance") is None
    # Each source's device is linked to the detector's
    devices = dr.async_get(hass)
    detector_device = devices.async_get(detector.device_id)
    roof_device = devices.async_get(registry.async_get(ROOF).device_id)
    assert detector_device.name == "Sunshine"
    assert roof_device.name == "Roof"
    assert roof_device.via_device_id == detector_device.id
    assert hass.states.get(SUNSHINE).attributes["friendly_name"] == "Sunshine"
    assert hass.states.get(ROOF).attributes["friendly_name"] == "Roof Sunshine"
    # 10 kWp, 90% (not calibrated), a winter morning's clear-sky light
    assert 4000 < float(hass.states.get(ROOF_EXPECTED).state) < 9000


async def test_sunny_and_cloudy(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Sunny at a high index; off only after a while at a low one."""
    entry = await _setup(hass)
    await _set_index(hass, entry, 0.9)
    state = hass.states.get(SUNSHINE)
    assert state.state == STATE_ON
    assert state.attributes["decided_by"] == ["Roof"]
    assert state.attributes["sources"] == {
        "Roof": {"sunshine": STATE_ON, "limitation": None}
    }
    assert hass.states.get(ROOF).state == STATE_ON
    assert float(hass.states.get(ROOF_INDEX).state) == pytest.approx(90, abs=0.2)

    await _set_index(hass, entry, 0.3)
    assert hass.states.get(SUNSHINE).state == STATE_ON  # a passing cloud?
    for _ in range(4):
        await _tick(hass, freezer, timedelta(minutes=1))
        await _set_index(hass, entry, 0.3)
        assert hass.states.get(SUNSHINE).state == STATE_ON
    await _tick(hass, freezer, timedelta(minutes=1))
    assert hass.states.get(SUNSHINE).state == STATE_OFF
    assert hass.states.get(ROOF).state == STATE_OFF


async def test_on_delay(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Sunshine only once the index has stayed high for the on delay."""
    entry = await _setup(hass, pv(on_delay=3))
    await _set_index(hass, entry, 0.3)
    assert hass.states.get(SUNSHINE).state == STATE_OFF
    await _set_index(hass, entry, 0.9)
    for _ in range(2):
        await _tick(hass, freezer, timedelta(minutes=1))
        await _set_index(hass, entry, 0.9)
        assert hass.states.get(SUNSHINE).state == STATE_OFF
    await _tick(hass, freezer, timedelta(minutes=1))
    assert hass.states.get(SUNSHINE).state == STATE_ON


async def test_thresholds_of_the_source(hass: HomeAssistant) -> None:
    """A source's own thresholds change when it switches."""
    entry = await _setup(hass, pv(on_index=80, off_index=70))
    await _set_index(hass, entry, 0.75)
    assert hass.states.get(SUNSHINE).state == STATE_OFF
    await _set_index(hass, entry, 0.82)
    assert hass.states.get(SUNSHINE).state == STATE_ON


async def test_power_in_kilowatts(hass: HomeAssistant) -> None:
    """The power sensor's unit is taken into account."""
    entry = await _setup(hass)
    await _set_index(hass, entry, 0.9, unit="kW")
    assert float(hass.states.get(ROOF_INDEX).state) == pytest.approx(90, abs=0.2)


async def test_night_asks_the_fallback(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """At night no source can tell; the fallback sensor decides."""
    entry = await _setup(hass)
    await _set_index(hass, entry, 0.9)
    await _tick(hass, freezer, timedelta(hours=10))  # 20:00
    state = hass.states.get(SUNSHINE)
    assert state.state == STATE_UNKNOWN
    assert state.attributes["sources"]["Roof"]["limitation"] == detection.NIGHT
    assert hass.states.get(ROOF_INDEX).state == STATE_UNKNOWN

    hass.states.async_set(FALLBACK, STATE_ON)
    await hass.async_block_till_done()
    state = hass.states.get(SUNSHINE)
    assert state.state == STATE_ON
    assert state.attributes["decided_by"] == [FALLBACK]
    assert hass.states.get(ROOF).state == STATE_UNKNOWN
    hass.states.async_set(FALLBACK, STATE_OFF)
    await hass.async_block_till_done()
    assert hass.states.get(SUNSHINE).state == STATE_OFF


async def test_fallbacks_in_order(hass: HomeAssistant) -> None:
    """The first fallback that knows decides; unknown ones are skipped."""
    second = "binary_sensor.light_meter"
    hass.states.async_set(FALLBACK, STATE_UNKNOWN)
    hass.states.async_set(second, STATE_OFF)
    await _setup(hass, fallback=[FALLBACK, second])
    hass.states.async_set(POWER, "0", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    state = hass.states.get(SUNSHINE)
    assert state.state == STATE_OFF
    assert state.attributes["decided_by"] == [second]


async def test_no_output(hass: HomeAssistant) -> None:
    """No power at all in full daylight: off or snowed in, not cloudy."""
    await _setup(hass)
    hass.states.async_set(POWER, "0", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    assert hass.states.get(ROOF).attributes["limitation"] == detection.NO_OUTPUT
    assert hass.states.get(SUNSHINE).state == STATE_UNKNOWN


async def test_unavailable_power(hass: HomeAssistant) -> None:
    """Without a power value, the source can't tell."""
    await _setup(hass)
    hass.states.async_set(POWER, "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get(ROOF).attributes["limitation"] == detection.NO_DATA


async def test_stuck_power(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A power value that doesn't change for half an hour is stuck."""
    entry = await _setup(hass)
    await _set_index(hass, entry, 0.9)
    await _tick(hass, freezer, timedelta(minutes=29))
    assert hass.states.get(SUNSHINE).state == STATE_ON
    await _tick(hass, freezer, timedelta(minutes=1))
    assert hass.states.get(ROOF).attributes["limitation"] == detection.NO_DATA
    assert hass.states.get(SUNSHINE).state == STATE_UNKNOWN


async def test_sun_behind_the_plane(hass: HomeAssistant) -> None:
    """A string facing north doesn't see the winter sun: it can't tell."""
    entry = await _setup(hass, pv(**NORTH))
    await _set_index(hass, entry, 0.9)
    assert hass.states.get(ROOF).attributes["limitation"] == (
        detection.SUN_NOT_ON_PLANE
    )


async def test_strings_facing_different_ways(hass: HomeAssistant) -> None:
    """Each string expects the light on its own panels."""
    east = {"azimuth": 90.0, "tilt": 30.0, "peak_power": 10.0}
    entry = await _setup(hass, pv(), pv("East", entity_id=POWER_2, **east))
    # The east string gets less of the late-morning sun than the south one.
    assert _source(entry, "East").reading.expected < (
        _source(entry, "Roof").reading.expected
    )


async def test_one_sunny_source_is_enough(hass: HomeAssistant) -> None:
    """Sunshine if one source sees it (the other may be shaded)."""
    entry = await _setup(hass, pv(), pv("Shed", entity_id=POWER_2))
    await _set_index(hass, entry, 0.9, "Roof")
    await _set_index(hass, entry, 0.2, "Shed")  # a chimney's shadow
    state = hass.states.get(SUNSHINE)
    assert state.state == STATE_ON
    assert state.attributes["decided_by"] == ["Roof"]
    assert hass.states.get("binary_sensor.shed_sunshine").state == STATE_OFF


async def test_clouds_if_all_that_can_tell_see_clouds(hass: HomeAssistant) -> None:
    """Clouds if all sources that can tell see clouds; the others don't count."""
    entry = await _setup(
        hass,
        pv(),
        pv("Shed", entity_id=POWER_2),
        pv("North", entity_id=POWER_3, **NORTH),
    )
    await _set_index(hass, entry, 0.2, "Roof")
    await _set_index(hass, entry, 0.1, "Shed")
    await _set_index(hass, entry, 0.9, "North")  # can't tell, doesn't count
    state = hass.states.get(SUNSHINE)
    assert state.state == STATE_OFF
    assert state.attributes["decided_by"] == ["Roof", "Shed"]
    assert state.attributes["sources"]["North"] == {
        "sunshine": None,
        "limitation": detection.SUN_NOT_ON_PLANE,
    }


async def test_light_sensor(hass: HomeAssistant) -> None:
    """A light sensor works like a PV string, in lux."""
    entry = await _setup(hass, lux())
    source = _source(entry, "Mast")
    assert source.scale == 110  # lx per W/m² (not calibrated)
    await _set_index(hass, entry, 0.9, "Mast")
    assert hass.states.get(MAST).state == STATE_ON
    assert hass.states.get(SUNSHINE).state == STATE_ON
    expected = hass.states.get("sensor.mast_expected_illuminance")
    assert expected.attributes["unit_of_measurement"] == "lx"


async def test_saturated_light_sensor(hass: HomeAssistant) -> None:
    """A light sensor at its saturation counts as sunshine."""
    entry = await _setup(hass, lux(saturation=20000))
    assert _source(entry, "Mast").reading.expected > 20000  # it would show more
    hass.states.async_set(LUX, "20000", {"unit_of_measurement": "lx"})
    await hass.async_block_till_done()
    state = hass.states.get(MAST)
    assert state.state == STATE_ON
    assert state.attributes["saturated"] is True


async def test_light_sensor_stuck(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A light sensor is stuck when it stops reporting, unless saturated."""
    entry = await _setup(hass, lux(), lux("Capped", entity_id=LUX_2, saturation=1000))
    await _set_index(hass, entry, 0.9, "Mast")
    hass.states.async_set(LUX_2, "1000", {"unit_of_measurement": "lx"})
    await hass.async_block_till_done()
    for _ in range(3):  # reporting the same value again is fine
        await _tick(hass, freezer, timedelta(minutes=15))
        hass.states.async_set(
            LUX, hass.states.get(LUX).state, {"unit_of_measurement": "lx"}
        )
        await hass.async_block_till_done()
    assert hass.states.get(MAST).state == STATE_ON
    await _tick(hass, freezer, timedelta(minutes=30))
    assert hass.states.get(MAST).attributes["limitation"] == detection.NO_DATA
    # Saturated: it stays at its maximum without reporting, and that's fine
    assert hass.states.get("binary_sensor.capped_sunshine").state == STATE_ON


async def test_override_and_calibration(hass: HomeAssistant) -> None:
    """An override is used; the calibration still runs and is shown."""
    calibration = detection.Calibration(scale=0.92, hours=100)
    with patch(HISTORY, return_value=[]), patch(CALIBRATE, return_value=calibration):
        entry = await _setup(hass, pv(performance_ratio=80))
        await hass.async_block_till_done(wait_background_tasks=True)
    source = _source(entry, "Roof")
    assert source.calibration == calibration
    assert source.scale == 0.8
    state = hass.states.get(ROOF_RATIO)
    assert float(state.state) == 92  # what the calibration found
    assert state.attributes["in_use"] == 80
    assert state.attributes["override"] == 80
    assert state.attributes["calibration_hours"] == 100


async def test_calibration_without_override(hass: HomeAssistant) -> None:
    """Without an override the calibration is used; until then the default."""
    entry = await _setup(hass)
    state = hass.states.get(ROOF_RATIO)
    assert state.state == STATE_UNKNOWN  # not calibrated (no recorder)
    assert state.attributes["in_use"] == DEFAULT_PERFORMANCE_RATIO * 100
    assert state.attributes["override"] is None

    calibration = detection.Calibration(scale=0.85, hours=60)
    with patch(HISTORY, return_value=[]), patch(CALIBRATE, return_value=calibration):
        await _monitor(entry).async_calibrate()
    await hass.async_block_till_done()
    state = hass.states.get(ROOF_RATIO)
    assert float(state.state) == 85
    assert state.attributes["in_use"] == 85

    # A later calibration from too few hours keeps the good one.
    with (
        patch(HISTORY, return_value=[]),
        patch(CALIBRATE, return_value=detection.Calibration(hours=3)),
    ):
        await _monitor(entry).async_calibrate()
    assert _source(entry, "Roof").calibration == calibration


async def test_light_sensor_calibration_shown(hass: HomeAssistant) -> None:
    """A light sensor shows its lux factor and saturation, and overrides."""
    calibration = detection.Calibration(scale=104.5, hours=50, saturation=65535)
    with patch(HISTORY, return_value=[]), patch(CALIBRATE, return_value=calibration):
        await _setup(hass, lux(lux_factor=120))
        await hass.async_block_till_done(wait_background_tasks=True)
    factor = hass.states.get("sensor.mast_lux_factor")
    assert float(factor.state) == 104.5
    assert factor.attributes["in_use"] == 120
    saturation = hass.states.get("sensor.mast_saturation")
    assert float(saturation.state) == 65535
    assert saturation.attributes["in_use"] == 65535
    assert saturation.attributes["override"] is None


async def test_recalibrate_button(hass: HomeAssistant) -> None:
    """The button calibrates its source now."""
    entry = await _setup(hass, pv(), lux())
    calibration = detection.Calibration(scale=0.88, hours=70)
    with (
        patch(HISTORY, return_value=[]) as history,
        patch(CALIBRATE, return_value=calibration),
    ):
        await hass.services.async_call(
            "button", "press", {"entity_id": ROOF_RECALIBRATE}, blocking=True
        )
    [(source,), _] = history.call_args
    assert source.name == "Roof"
    assert _source(entry, "Roof").calibration == calibration
    assert not _source(entry, "Mast").calibration.calibrated


async def test_unload(hass: HomeAssistant) -> None:
    """A detector unloads cleanly."""
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(SUNSHINE).state == "unavailable"


# --------------------------------------------------------------------------
# The window's Sunshine sensor


async def _setup_window(hass: HomeAssistant, **changes) -> MockConfigEntry:
    window = {k: v for k, v in LIVING_ROOM.items() if k != "platform"}
    entry = MockConfigEntry(
        domain=DOMAIN, title=window["name"], data={**window, **changes}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_window_without_sunshine(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Without a sunshine sensor, Sunshine is the same as Clear-sky sun."""
    entry = await _setup_window(hass)
    clear_sky = "binary_sensor.living_room_clear_sky_sun"
    assert hass.states.get(clear_sky).state == STATE_ON
    state = hass.states.get(WINDOW_SUNSHINE)
    assert state.state == STATE_ON
    assert state.attributes["sunshine"] is None

    _, end = entry.runtime_data.snapshot.current
    freezer.move_to(end)
    async_fire_time_changed(hass, end)
    await hass.async_block_till_done()
    assert hass.states.get(clear_sky).state == STATE_OFF
    assert hass.states.get(WINDOW_SUNSHINE).state == STATE_OFF


async def test_window_sunshine(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Geometry and sunshine: on only if the sun can shine in and does."""
    sunny = "binary_sensor.sunny"
    hass.states.async_set(sunny, STATE_ON)
    entry = await _setup_window(hass, sunshine=sunny)
    state = hass.states.get(WINDOW_SUNSHINE)
    assert state.state == STATE_ON  # the window is sunlit now (conftest)
    assert state.attributes["device_class"] == "light"
    assert state.attributes["sunshine"] == sunny

    hass.states.async_set(sunny, STATE_OFF)
    await hass.async_block_till_done()
    assert hass.states.get(WINDOW_SUNSHINE).state == STATE_OFF
    hass.states.async_set(sunny, "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get(WINDOW_SUNSHINE).state == STATE_UNKNOWN

    # Once the sun can't shine in any more, it's off, whatever the sky.
    _, end = entry.runtime_data.snapshot.current
    freezer.move_to(end)
    async_fire_time_changed(hass, end)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.living_room_clear_sky_sun").state == STATE_OFF
    assert hass.states.get(WINDOW_SUNSHINE).state == STATE_OFF


async def test_window_with_detector(hass: HomeAssistant) -> None:
    """A window follows a detector."""
    detector = await _setup(hass)
    await _setup_window(hass, sunshine=SUNSHINE)
    await _set_index(hass, detector, 0.9)
    assert hass.states.get(WINDOW_SUNSHINE).state == STATE_ON
    hass.states.async_set(POWER, "0", {"unit_of_measurement": "W"})
    hass.states.async_set(FALLBACK, STATE_OFF)
    await hass.async_block_till_done()
    assert hass.states.get(WINDOW_SUNSHINE).state == STATE_OFF  # the fallback says so


def _assert_legacy_is_sunshine(hass: HomeAssistant) -> None:
    """The first version's sensor has the same state and attributes as
    Sunshine; only its name (the window's) differs."""
    sunshine = hass.states.get(WINDOW_SUNSHINE)
    legacy = hass.states.get(WINDOW_LEGACY)
    assert legacy.state == sunshine.state
    assert legacy.attributes["friendly_name"] == "Living Room"

    def without_name(state) -> dict:
        return {k: v for k, v in state.attributes.items() if k != "friendly_name"}

    assert without_name(legacy) == without_name(sunshine)


async def test_window_legacy_sensor(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The first version's sensor follows Sunshine in every state."""
    sunny = "binary_sensor.sunny"
    hass.states.async_set(sunny, STATE_ON)
    entry = await _setup_window(hass, sunshine=sunny)
    assert hass.states.get(WINDOW_LEGACY).state == STATE_ON
    assert hass.states.get(WINDOW_LEGACY).attributes["device_class"] == "light"
    _assert_legacy_is_sunshine(hass)
    registry_entry = er.async_get(hass).async_get(WINDOW_LEGACY)
    assert registry_entry.unique_id == "sun_exposure_Living Room"

    for sky in (STATE_OFF, "unavailable", STATE_ON):
        hass.states.async_set(sunny, sky)
        await hass.async_block_till_done()
        _assert_legacy_is_sunshine(hass)
    assert hass.states.get(WINDOW_LEGACY).state == STATE_ON

    _, end = entry.runtime_data.snapshot.current
    freezer.move_to(end)
    async_fire_time_changed(hass, end)
    await hass.async_block_till_done()
    assert hass.states.get(WINDOW_LEGACY).state == STATE_OFF
    _assert_legacy_is_sunshine(hass)


async def test_window_legacy_sensor_without_sunshine(hass: HomeAssistant) -> None:
    """Without a sunshine sensor it's the same as Sunshine too (clear sky)."""
    await _setup_window(hass)
    assert hass.states.get(WINDOW_LEGACY).state == STATE_ON
    _assert_legacy_is_sunshine(hass)


# --------------------------------------------------------------------------
# The window's "Sunshine today" sensor

SUNSHINE_TODAY = "sensor.living_room_sunshine_today"


def _minutes_today(hass: HomeAssistant) -> float:
    """Sunshine today in minutes (it shows hours, its suggested unit)."""
    return round(float(hass.states.get(SUNSHINE_TODAY).state) * 60, 1)


TODAY_HISTORY = (
    "custom_components.sun_exposure.sensor.SunshineTodaySensor._async_history"
)


def test_sunshine_within() -> None:
    """Sunshine counts only within the periods, between start and end."""
    t0 = datetime(2026, 12, 21, 0, 0, tzinfo=UTC)

    def at(hours: float) -> datetime:
        return t0 + timedelta(hours=hours)

    periods = [(at(8), at(10)), (at(12), at(14))]
    changes = [(at(-2), True), (at(9), False), (at(9.5), True), (at(13), False)]
    # 8-9, 9.5-10 and 12-13
    assert sunshine_within(periods, changes, at(0), at(24)) == timedelta(hours=2.5)
    # only up to the end: 8-9 and 9.5-9.75
    assert sunshine_within(periods, changes, at(0), at(9.75)) == timedelta(hours=1.25)
    # from the start on
    assert sunshine_within(periods, changes, at(9.75), at(24)) == timedelta(hours=1.25)
    assert sunshine_within(periods, [], at(0), at(24)) == timedelta()


async def test_sunshine_today_without_sunshine_sensor(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Without a sunshine sensor, the sky is clear: the clear-sky periods so
    far today."""
    entry = await _setup_window(hass)
    start, end = entry.runtime_data.snapshot.current
    so_far = (dt_util.utcnow() - start).total_seconds() / 60
    assert _minutes_today(hass) == pytest.approx(so_far, abs=0.1)
    assert hass.states.get(SUNSHINE_TODAY).attributes["sunshine"] is None

    later = end + timedelta(hours=1)
    freezer.move_to(later)
    async_fire_time_changed(hass, later)
    await hass.async_block_till_done()
    whole = sum(
        (b - a).total_seconds() / 60 for a, b in entry.runtime_data.snapshot.today
    )
    assert _minutes_today(hass) == pytest.approx(whole, abs=0.1)


async def test_sunshine_today(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """It counts while the sun can shine in and shines, and starts over at
    midnight."""
    sunny = "binary_sensor.sunny"
    hass.states.async_set(sunny, STATE_ON)
    entry = await _setup_window(hass, sunshine=sunny)
    state = hass.states.get(SUNSHINE_TODAY)
    assert _minutes_today(hass) == 0
    assert state.attributes["device_class"] == "duration"
    assert state.attributes["state_class"] == "total_increasing"
    assert state.attributes["unit_of_measurement"] == "h"
    assert state.attributes["sunshine"] == sunny

    async def move(minutes: float) -> None:
        now = dt_util.utcnow() + timedelta(minutes=minutes)
        freezer.move_to(now)
        async_fire_time_changed(hass, now)
        await hass.async_block_till_done()

    await move(30)
    assert _minutes_today(hass) == 30
    hass.states.async_set(sunny, STATE_OFF)
    await move(20)
    assert _minutes_today(hass) == 30
    hass.states.async_set(sunny, "unavailable")
    await move(5)
    assert _minutes_today(hass) == 30
    hass.states.async_set(sunny, STATE_ON)
    await move(10)
    assert _minutes_today(hass) == 40

    # Once the sun can't shine in any more, it stops counting.
    _, end = entry.runtime_data.snapshot.current
    left = (end - dt_util.utcnow()).total_seconds() / 60
    await move(left + 30)
    assert _minutes_today(hass) == pytest.approx(40 + left, abs=0.2)

    # At midnight it starts over.
    midnight = dt_util.start_of_local_day() + timedelta(days=1)
    await move((midnight - dt_util.utcnow()).total_seconds() / 60 + 1)
    assert _minutes_today(hass) == 0


async def test_sunshine_today_from_history(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """At startup, what happened since midnight comes from the history."""
    sunny = "binary_sensor.sunny"
    hass.states.async_set(sunny, STATE_ON)
    midnight = dt_util.start_of_local_day()
    now = dt_util.utcnow()
    history = [
        (midnight, False),
        (now - timedelta(minutes=45), True),
        (now - timedelta(minutes=30), False),
        (now - timedelta(minutes=10), True),
    ]
    with patch(TODAY_HISTORY, return_value=history):
        entry = await _setup_window(hass, sunshine=sunny)
    # the window has been sunlit since before 09:15 (conftest: 10:00 now)
    start, _ = entry.runtime_data.snapshot.current
    assert start < now - timedelta(minutes=45)
    assert _minutes_today(hass) == 25


async def test_sunshine_today_without_recorder(hass: HomeAssistant) -> None:
    """Without the recorder, it counts from the sunshine sensor's last change."""
    sunny = "binary_sensor.sunny"
    hass.states.async_set(sunny, STATE_ON)
    with patch(TODAY_HISTORY, return_value=None):
        await _setup_window(hass, sunshine=sunny)
    assert _minutes_today(hass) == 0


# The detector's "Sunshine today" sensor

DETECTOR_TODAY = "sensor.sunshine_sunshine_today"
DETECTOR_HISTORY = (
    "custom_components.sun_exposure.sensor.DetectorSunshineTodaySensor._async_history"
)


def _detector_minutes(hass: HomeAssistant) -> float:
    return round(float(hass.states.get(DETECTOR_TODAY).state) * 60, 1)


async def test_detector_sunshine_today(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """It counts while the detector sees sunshine, and starts over at
    midnight."""
    entry = await _setup(hass)
    registry = er.async_get(hass)
    sensor = registry.async_get(DETECTOR_TODAY)
    assert sensor.unique_id == f"sunshine_{entry.entry_id}_sunshine_today"
    assert sensor.device_id == registry.async_get(SUNSHINE).device_id
    state = hass.states.get(DETECTOR_TODAY)
    assert state.attributes["friendly_name"] == "Sunshine Sunshine today"
    assert state.attributes["state_class"] == "total_increasing"
    assert _detector_minutes(hass) == 0

    await _set_index(hass, entry, 0.9)
    assert hass.states.get(SUNSHINE).state == STATE_ON
    for _ in range(30):
        await _tick(hass, freezer, timedelta(minutes=1))
        await _set_index(hass, entry, 0.9)
    assert _detector_minutes(hass) == 30
    await _set_index(hass, entry, 0.3)
    for _ in range(20):
        await _tick(hass, freezer, timedelta(minutes=1))
        await _set_index(hass, entry, 0.3)
    assert hass.states.get(SUNSHINE).state == STATE_OFF
    # on until the off delay (5 minutes) ran out
    assert _detector_minutes(hass) == 35

    midnight = dt_util.start_of_local_day() + timedelta(days=1)
    await _tick(hass, freezer, midnight - dt_util.utcnow() + timedelta(minutes=1))
    assert _detector_minutes(hass) == 0


async def test_detector_sunshine_today_from_history(hass: HomeAssistant) -> None:
    """At startup, what happened since midnight comes from the history of the
    detector's Sunshine."""
    now = dt_util.utcnow()
    history = [
        (dt_util.start_of_local_day(), False),
        (now - timedelta(minutes=45), True),
        (now - timedelta(minutes=30), False),
    ]
    with patch(DETECTOR_HISTORY, return_value=history):
        await _setup(hass)
    assert _detector_minutes(hass) == 15


# --------------------------------------------------------------------------
# Config, subentry and options flows

PV_FORM = {
    "name": "Roof SE",
    "entity_id": POWER,
    "azimuth": 150,
    "tilt": 35,
    "peak_power": 8.2,
}
LUX_FORM = {"name": "Mast", "entity_id": LUX, "azimuth": 180, "tilt": 0}


async def _add_detector(hass: HomeAssistant, name: str = "Sunshine"):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "sunshine"}
    )
    assert result["step_id"] == "sunshine"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": name, "fallback": [FALLBACK]}
    )


async def test_add_detector_with_a_pv_string(hass: HomeAssistant) -> None:
    """The detector is created with its first source; names are unique."""
    hass.states.async_set(POWER, "100", {"unit_of_measurement": "W"})
    result = await _add_detector(hass)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["sunshine_pv", "sunshine_lux"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "sunshine_pv"}
    )
    placeholders = result["description_placeholders"]
    assert "Edit a source" in placeholders["calibration"]
    assert "performance_ratio" not in [str(f) for f in result["data_schema"].schema]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PV_FORM)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.data == {"kind": "sunshine", "name": "Sunshine"}
    assert entry.options["fallback"] == [FALLBACK]
    [subentry] = entry.subentries.values()
    assert subentry.subentry_type == "pv"
    assert subentry.title == "Roof SE"
    assert subentry.unique_id == POWER
    assert subentry.data == {
        "entity_id": POWER,
        "azimuth": 150.0,
        "tilt": 35.0,
        "peak_power": 8.2,
    }
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.roof_se_sunshine") is not None

    result = await _add_detector(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "sunshine_configured"


async def test_add_detector_with_a_light_sensor(hass: HomeAssistant) -> None:
    """The first source can be a light sensor, with overrides."""
    result = await _add_detector(hass, "Light")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "sunshine_lux"}
    )
    # No overrides when adding: there's no calibration yet
    fields = [str(field) for field in result["data_schema"].schema]
    assert "lux_factor" not in fields
    assert "saturation" not in fields
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LUX_FORM)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    [subentry] = result["result"].subentries.values()
    assert subentry.subentry_type == "lux"
    assert subentry.data == {"entity_id": LUX, "azimuth": 180.0, "tilt": 0.0}


async def test_source_needs_a_name(hass: HomeAssistant) -> None:
    """A source without a name is refused."""
    result = await _add_detector(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "sunshine_pv"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PV_FORM, "name": "  "}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_source"}
    assert result["description_placeholders"]["details"]


async def test_add_and_edit_sources(hass: HomeAssistant) -> None:
    """Sources are added and edited as subentries; the detector reloads."""
    entry = await _setup(hass)
    roof_id = _source(entry, "Roof").id

    # Add a light sensor: no overrides yet
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "lux"), context={"source": SOURCE_USER}
    )
    assert result["step_id"] == "user"
    assert "saturation" not in [str(f) for f in result["data_schema"].schema]
    hass.states.async_set(LUX, "1000", {"unit_of_measurement": "lx"})
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], LUX_FORM
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert {s.name for s in _monitor(entry).sources.values()} == {"Roof", "Mast"}
    assert hass.states.get(MAST) is not None

    # The same sensor can't be added twice
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "pv"), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], PV_FORM
    )
    assert result["errors"] == {"entity_id": "source_configured"}

    # Edit the PV string: the form shows the calibration; set an override
    _source(entry, "Roof").calibration = detection.Calibration(scale=0.912, hours=254)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "pv"),
        context={"source": "reconfigure", "subentry_id": roof_id},
    )
    assert result["step_id"] == "reconfigure"
    assert "performance_ratio" in [str(f) for f in result["data_schema"].schema]
    text = result["description_placeholders"]["calibration"]
    assert "91.2%" in text
    assert "254 hours" in text
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**PV_FORM, "name": "Roof", "performance_ratio": 85}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.subentries[roof_id].data["performance_ratio"] == 85
    assert _source(entry, "Roof").scale == 0.85

    # Clearing the override goes back to automatic
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "pv"),
        context={"source": "reconfigure", "subentry_id": roof_id},
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**PV_FORM, "name": "Roof"}
    )
    await hass.async_block_till_done()
    assert "performance_ratio" not in entry.subentries[roof_id].data
    assert _source(entry, "Roof").scale_override is None


async def test_remove_source(hass: HomeAssistant) -> None:
    """Removing a source reloads the detector without it."""
    entry = await _setup(hass, pv(), lux())
    mast = _source(entry, "Mast")
    assert hass.config_entries.async_remove_subentry(entry, mast.id)
    await hass.async_block_till_done()
    assert [s.name for s in _monitor(entry).sources.values()] == ["Roof"]
    assert er.async_get(hass).async_get(MAST) is None


async def test_windows_have_no_sources(hass: HomeAssistant) -> None:
    """Only detectors offer to add sources."""
    window = await _setup_window(hass)
    detector = await _setup(hass)
    assert SunExposureConfigFlow.async_get_supported_subentry_types(window) == {}
    types = SunExposureConfigFlow.async_get_supported_subentry_types(detector)
    assert set(types) == {"pv", "lux"}


async def test_edit_detector(hass: HomeAssistant) -> None:
    """The detector's own settings are its fallback sensors."""
    entry = await _setup(hass)
    result = await _options(hass, entry, "sunshine")
    assert result["step_id"] == "sunshine"
    assert [str(f) for f in result["data_schema"].schema] == ["fallback"]
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"fallback": []}
    await hass.async_block_till_done()
    assert _monitor(entry).fallback == []


async def test_edit_source_thresholds(hass: HomeAssistant) -> None:
    """A source's thresholds are in its settings; only changes are stored."""
    entry = await _setup(hass, pv(), pv("Shed", entity_id=POWER_2))
    roof_id = _source(entry, "Roof").id
    result = await _options(hass, entry, "edit_source")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": roof_id}
    )
    assert "advanced" in [str(f) for f in result["data_schema"].schema]
    thresholds = {
        "on_index": 70,
        "on_delay": 3,  # the default: not stored
        "off_index": 55,
        "off_delay": 5,  # the default
        "min_elevation": 8,  # the default
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {**PV_FORM, "name": "Roof", "entity_id": POWER, "advanced": thresholds},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    data = entry.subentries[roof_id].data
    assert data["on_index"] == 70
    assert data["off_index"] == 55
    assert "on_delay" not in data
    assert "min_elevation" not in data
    assert _source(entry, "Roof").thresholds == detection.Thresholds(
        on_index=0.7, off_index=0.55
    )
    # The other source keeps its own
    assert _source(entry, "Shed").thresholds.on_index == 0.65


async def test_edit_without_thresholds_keeps_them(hass: HomeAssistant) -> None:
    """Editing a source without the thresholds section keeps its thresholds."""
    entry = await _setup(hass, pv(on_index=75))
    roof_id = _source(entry, "Roof").id
    result = await _options(hass, entry, "edit_source")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": roof_id}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**PV_FORM, "name": "Roof", "entity_id": POWER}
    )
    await hass.async_block_till_done()
    assert entry.subentries[roof_id].data["on_index"] == 75
    assert entry.subentries[roof_id].data["on_delay"] == 0


async def test_source_thresholds_must_be_in_order(hass: HomeAssistant) -> None:
    """The off threshold must be below the on threshold."""
    entry = await _setup(hass)
    result = await _options(hass, entry, "edit_source")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": _source(entry, "Roof").id}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **PV_FORM,
            "name": "Roof",
            "entity_id": POWER,
            "advanced": {
                "on_index": 50,
                "on_delay": 3,
                "off_index": 60,
                "off_delay": 5,
                "min_elevation": 8,
            },
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_source"}
    assert "off threshold" in result["description_placeholders"]["details"]


async def test_window_options_set_and_clear_sunshine(hass: HomeAssistant) -> None:
    """The window's options flow sets the sunshine sensor, and clears it."""
    entry = await _setup_window(hass)
    window = {k: v for k, v in LIVING_ROOM.items() if k not in ("platform", "name")}

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**window, "sunshine": "binary_sensor.sunny"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["sunshine"] == "binary_sensor.sunny"
    assert hass.states.get(WINDOW_SUNSHINE) is not None

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], window
    )
    await hass.async_block_till_done()
    assert entry.options["sunshine"] == ""
    # Without a sunshine sensor, Sunshine is the same as Clear-sky sun
    state = hass.states.get(WINDOW_SUNSHINE)
    assert state.state == STATE_ON
    assert state.attributes["sunshine"] is None


# --------------------------------------------------------------------------
# Managing the sources in the detector's settings (options flow)


async def _options(hass: HomeAssistant, entry: MockConfigEntry, choice: str):
    """Open the detector's settings and choose from the menu."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "sunshine_menu"
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": choice}
    )


async def test_settings_menu(hass: HomeAssistant) -> None:
    """Editing and removing are offered only when there are sources."""
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["menu_options"] == [
        "sunshine",
        "add_pv",
        "add_lux",
        "edit_source",
        "remove_source",
    ]
    hass.config_entries.async_remove_subentry(entry, _source(entry, "Roof").id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["menu_options"] == ["sunshine", "add_pv", "add_lux"]


async def test_add_sources_in_settings(hass: HomeAssistant) -> None:
    """Strings and light sensors are added in the detector's settings."""
    entry = await _setup(hass)
    options = dict(entry.options)
    hass.states.async_set(POWER_2, "100", {"unit_of_measurement": "W"})
    result = await _options(hass, entry, "add_pv")
    assert "performance_ratio" not in [str(f) for f in result["data_schema"].schema]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**PV_FORM, "name": "West", "entity_id": POWER_2}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    result = await _options(hass, entry, "add_lux")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], LUX_FORM
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    names = [s.name for s in _monitor(entry).sources.values()]
    assert names == ["Roof", "West", "Mast"]
    assert hass.states.get("binary_sensor.west_sunshine") is not None
    assert hass.states.get(MAST) is not None
    assert dict(entry.options) == options  # the detector's settings unchanged

    # The same sensor can't be added twice
    result = await _options(hass, entry, "add_pv")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], PV_FORM
    )
    assert result["errors"] == {"entity_id": "source_configured"}


async def test_edit_source_in_settings(hass: HomeAssistant) -> None:
    """Editing a source shows its calibration and sets an override."""
    entry = await _setup(hass, pv(), lux())
    roof_id = _source(entry, "Roof").id
    _source(entry, "Roof").calibration = detection.Calibration(scale=0.912, hours=254)

    result = await _options(hass, entry, "edit_source")
    assert result["step_id"] == "edit_source"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": roof_id}
    )
    assert result["step_id"] == "source"
    assert result["description_placeholders"]["name"] == "Roof"
    text = result["description_placeholders"]["calibration"]
    assert "91.2%" in text
    assert "254 hours" in text
    assert "performance_ratio" in [str(f) for f in result["data_schema"].schema]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {**PV_FORM, "name": "Roof", "performance_ratio": 85},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.subentries[roof_id].data["performance_ratio"] == 85
    assert _source(entry, "Roof").scale == 0.85
    assert hass.states.get(ROOF_RATIO).attributes["override"] == 85

    # A light sensor's form has its own overrides
    mast_id = _source(entry, "Mast").id
    result = await _options(hass, entry, "edit_source")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": mast_id}
    )
    fields = [str(f) for f in result["data_schema"].schema]
    assert "lux_factor" in fields
    assert "saturation" in fields
    assert "performance_ratio" not in fields


async def test_remove_source_in_settings(hass: HomeAssistant) -> None:
    """A source is removed in the detector's settings."""
    entry = await _setup(hass, pv(), lux())
    result = await _options(hass, entry, "remove_source")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": _source(entry, "Mast").id}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert [s.name for s in _monitor(entry).sources.values()] == ["Roof"]
    assert er.async_get(hass).async_get(MAST) is None


# --------------------------------------------------------------------------
# A source's view: obstacles that hide the sun from it

# The sun is at about 150° and 28° high (see the module docstring).
HIGH_HORIZON = {  # e.g. a building in front of a light sensor
    "orientation": 180.0,
    "openings": [{"azimuth": 90.0, "above": [{"elevation": 40.0}]}, {"azimuth": 270.0}],
}
LOW_HORIZON = {
    "orientation": 180.0,
    "openings": [{"azimuth": 90.0, "above": [{"elevation": 10.0}]}, {"azimuth": 270.0}],
}


async def test_shaded_source_asks_the_fallback(hass: HomeAssistant) -> None:
    """Behind an obstacle in its view, a source can't tell: the fallback decides."""
    hass.states.async_set(FALLBACK, STATE_ON)
    entry = await _setup(hass, lux(view=HIGH_HORIZON))
    await _set_index(hass, entry, 0.2, "Mast")  # in the building's shadow
    state = hass.states.get(MAST)
    assert state.state == STATE_UNKNOWN
    assert state.attributes["limitation"] == detection.SHADED
    detector = hass.states.get(SUNSHINE)
    assert detector.state == STATE_ON
    assert detector.attributes["decided_by"] == [FALLBACK]


async def test_source_with_an_open_view(hass: HomeAssistant) -> None:
    """With the sun above the obstacles, the source tells as usual."""
    entry = await _setup(hass, lux(view=LOW_HORIZON))
    await _set_index(hass, entry, 0.2, "Mast")
    assert hass.states.get(MAST).state == STATE_OFF
    assert _source(entry, "Mast").sees_sun(150, 28)
    assert not _source(entry, "Mast").sees_sun(150, 5)


async def test_add_source_with_a_view(hass: HomeAssistant) -> None:
    """A view typed in the add form is stored with the source."""
    entry = await _setup(hass)
    result = await _options(hass, entry, "add_lux")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**LUX_FORM, "view": HIGH_HORIZON}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert _source(entry, "Mast").view is not None
    [mast] = [s for s in entry.subentries.values() if s.title == "Mast"]
    assert mast.data["view"]["orientation"] == 180


async def test_invalid_view_is_refused(hass: HomeAssistant) -> None:
    """A view with an impossible edge is refused, with the reason."""
    entry = await _setup(hass)
    bad = {
        "orientation": 180,
        "openings": [
            {
                "azimuth": 90,
                "above": [
                    {"azimuth": 120, "elevation": 10},
                    {"azimuth": 120, "elevation": 20},
                ],
            },
            {"azimuth": 270},
        ],
    }
    result = await _options(hass, entry, "add_lux")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**LUX_FORM, "view": bad}
    )
    assert result["errors"] == {"base": "invalid_source"}
    assert "view" in result["description_placeholders"]["details"]


async def test_copy_the_view_of_a_window(hass: HomeAssistant) -> None:
    """A window's view (orientation and openings) can be copied to a source."""
    window = await _setup_window(hass)
    entry = await _setup(hass)
    result = await _options(hass, entry, "add_lux")
    fields = [str(f) for f in result["data_schema"].schema]
    assert "copy_view" in fields
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**LUX_FORM, "copy_view": window.entry_id}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    [mast] = [s for s in entry.subentries.values() if s.title == "Mast"]
    assert mast.data["view"]["orientation"] == LIVING_ROOM["orientation"]
    assert len(mast.data["view"]["openings"]) == len(LIVING_ROOM["openings"])
    # It sees what the window sees
    source = _source(entry, "Mast")
    exposure = window.runtime_data.exposure
    for azimuth, elevation in ((150, 28), (200, 15), (230, 30), (100, 10)):
        assert source.sees_sun(azimuth, elevation) == exposure.is_sunlit(
            azimuth, elevation
        )

    # Editing the source shows the copied view
    result = await _options(hass, entry, "edit_source")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": source.id}
    )
    view_field = next(f for f in result["data_schema"].schema if str(f) == "view")
    assert view_field.description["suggested_value"]["orientation"] == 180


async def test_no_copy_without_windows(hass: HomeAssistant) -> None:
    """Without windows, there's nothing to copy a view from."""
    entry = await _setup(hass)
    result = await _options(hass, entry, "add_lux")
    assert "copy_view" not in [str(f) for f in result["data_schema"].schema]


# --------------------------------------------------------------------------
# What the dashboard page per detector reads


async def test_view_image_only_with_a_view(hass: HomeAssistant, hass_client) -> None:
    """A source with a view gets an image of it; one without, none."""
    entry = await _setup(hass, pv(), lux(view=LOW_HORIZON))
    registry = er.async_get(hass)
    image = registry.async_get("image.mast_view")
    assert image.config_subentry_id == _source(entry, "Mast").id
    assert (
        image.unique_id == f"sunshine_{entry.entry_id}_{_source(entry, 'Mast').id}_view"
    )
    assert registry.async_get("image.roof_view") is None
    client = await hass_client()
    response = await client.get("/api/image_proxy/image.mast_view")
    assert response.status == 200
    assert response.content_type == "image/svg+xml"
    assert "Mast" in await response.text()


async def test_attributes_for_the_dashboard(hass: HomeAssistant) -> None:
    """The page finds a source's sensor and the detector's fallbacks."""
    await _setup(hass, pv(), lux())
    assert hass.states.get(SUNSHINE).attributes["fallback"] == [FALLBACK]
    roof = hass.states.get(ROOF).attributes
    assert (roof["kind"], roof["sensor"]) == ("pv", POWER)
    mast = hass.states.get(MAST).attributes
    assert (mast["kind"], mast["sensor"]) == ("lux", LUX)
