"""Tests for the awnings add-on in Home Assistant: entries, entities, live
updates, settings, repairs and the forms.

At the test time (conftest.winter_morning) the sun is at about 152°, 28°
high: low winter sun from the south-east.
"""

from __future__ import annotations

import math
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sun_exposure.awning_manager import MANAGER
from custom_components.sun_exposure.const import DOMAIN
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component

FACADE = {"kind": "facade", "name": "South", "orientation": 180}

# A terrace door: its glass 0.5 m above the floor, 1.8 m high, 1 m wide, in
# the middle of the south facade
DOOR = {
    "name": "Terrace Door",
    "orientation": 180,
    "glass_height": 1.8,
    "sill_height": 0.5,
    "glass_width": 1.0,
    "openings": [{"azimuth": 90}, {"azimuth": 270}],
    "position": {"facade": "South", "offset": 0.0, "setback": 0.0, "level": 0.0},
}

TABLE = {
    "kind": "area",
    "name": "Table",
    "facade": "South",
    "level": 0.0,
    "height": 0.75,
    "corners": [
        {"offset": -1.0, "out": 1.0},
        {"offset": 1.0, "out": 1.0},
        {"offset": 1.0, "out": 2.0},
        {"offset": -1.0, "out": 2.0},
    ],
}

AWNING = {
    "kind": "awning",
    "name": "Terrace",
    "facade": "South",
    "offset": 0.0,
    "level": 0.0,
    "width": 5.0,
    "mount_height": 2.8,
    "valance_height": 0.2,
    "edge": [{"position": 100, "out": 3.5, "height": 2.2}],
    "cover": "cover.terrace",
    "windows": ["Terrace Door"],
    "areas": ["Table"],
}

EXTENSION = "sensor.terrace_clear_sky_extension"
NEEDED = "binary_sensor.terrace_clear_sky_awning_needed"
WITH_AWNING = "sensor.terrace_door_open_limit_with_awning"
OPEN_LIMIT = "sensor.terrace_door_clear_sky_open_limit"
AREA_SUN = "binary_sensor.table_clear_sky_sun_on_area"
AREA_SHADE = "sensor.table_shade_on_area"
REQUIRED = "number.table_required_shade"


MIN_GAIN = "number.terrace_least_shade_worth_extending"
ACTIVE = "switch.table_active"


def _entry(data: dict[str, Any], **kwargs) -> MockConfigEntry:
    kind = data.get("kind")
    unique = f"{DOMAIN}_{kind}_{data['name']}" if kind else f"{DOMAIN}_{data['name']}"
    return MockConfigEntry(
        domain=DOMAIN, title=data["name"], data=data, unique_id=unique, **kwargs
    )


async def _setup(hass: HomeAssistant, *items: dict[str, Any]) -> list[MockConfigEntry]:
    entries = [_entry(item) for item in items]
    for entry in entries:
        entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    return entries


def _cover(hass: HomeAssistant, position: int | None) -> None:
    if position is None:
        hass.states.async_set("cover.terrace", "unknown")
    else:
        hass.states.async_set(
            "cover.terrace",
            "open" if position else "closed",
            {"current_position": position},
        )


async def test_without_awnings_nothing_changes(hass: HomeAssistant) -> None:
    """A window alone (even with a position) gets no awning entities, and
    nothing creates the manager."""
    await _setup(hass, DOOR)
    assert hass.states.get(OPEN_LIMIT) is not None
    assert hass.states.get(WITH_AWNING) is None
    assert MANAGER not in hass.data.get(DOMAIN, {})
    registry = er.async_get(hass)
    assert not [
        e
        for e in registry.entities.values()
        if e.platform == DOMAIN
        and (e.unique_id.startswith("awning_") or e.unique_id.startswith("area_"))
    ]


async def test_entities_of_an_awning(hass: HomeAssistant) -> None:
    """Clear-sky extension, needed, the area's and the window's entities."""
    _cover(hass, 0)
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    extension = hass.states.get(EXTENSION)
    assert 0 < float(extension.state) <= 100
    assert extension.attributes["deciding"] in ("Terrace Door", "Table")
    assert set(extension.attributes["targets"]) == {"Terrace Door", "Table"}
    gains = extension.attributes["gains"]  # what it could shade fully out, %
    assert gains and all(0 <= gain <= 100 for gain in gains.values())
    assert max(gains.values()) >= 10  # so it's needed (below)
    # For blind controllers: the awning's cover, and the window's awnings
    assert extension.attributes["cover"] == "cover.terrace"
    window = hass.states.get(WITH_AWNING).attributes
    assert window["awnings"] == ["Terrace"]
    assert window["awning_covers"] == ["cover.terrace"]
    assert hass.states.get(NEEDED).state == "on"
    assert hass.states.get(AREA_SUN).state == "on"
    assert hass.states.get(AREA_SHADE).state == "0.0"
    # Awning in: the same as the clear-sky open limit
    assert float(hass.states.get(WITH_AWNING).state) == pytest.approx(
        float(hass.states.get(OPEN_LIMIT).state), abs=1
    )
    # The per-target sensors exist, disabled
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"awning_{_awning_entry(hass)}_extension_for_Table"
    )
    assert entity_id is not None
    assert registry.async_get(entity_id).disabled


def _awning_entry(hass: HomeAssistant) -> str:
    return next(
        e.entry_id
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.data.get("kind") == "awning"
    )


async def test_live_shade_follows_the_cover(hass: HomeAssistant) -> None:
    """Moving the awning's cover updates the area's shade and the window's
    open limit with awning at once."""
    _cover(hass, 0)
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    # The sun may reach 1.5 m in: the blind may stay partly open
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.terrace_door_depth", "value": 1.5},
        blocking=True,
    )
    await hass.async_block_till_done()
    before = float(hass.states.get(WITH_AWNING).state)
    assert 0 < before < 100
    _cover(hass, 100)
    await hass.async_block_till_done()
    assert float(hass.states.get(AREA_SHADE).state) > 0
    # Fully out, the awning keeps the low winter sun within the depth
    assert float(hass.states.get(WITH_AWNING).state) == 100
    _cover(hass, None)  # unknown: counts as in
    await hass.async_block_till_done()
    assert float(hass.states.get(WITH_AWNING).state) == before


async def test_area_settings(hass: HomeAssistant) -> None:
    """Required shade and Active change what the awning needs, and are kept."""
    _cover(hass, 0)
    # A bench along the wall: the awning can shade all of it, even from the
    # low winter sun
    bench = {
        **TABLE,
        "corners": [
            {"offset": -1.0, "out": 0.2},
            {"offset": 1.0, "out": 0.2},
            {"offset": 1.0, "out": 1.0},
            {"offset": -1.0, "out": 1.0},
        ],
    }
    entries = await _setup(hass, FACADE, bench, {**AWNING, "windows": []})
    full = float(hass.states.get(EXTENSION).state)
    assert 0 < full < 100
    await hass.services.async_call(
        "number", "set_value", {"entity_id": REQUIRED, "value": 50}, blocking=True
    )
    await hass.async_block_till_done()
    assert float(hass.states.get(EXTENSION).state) < full
    assert entries[1].options["required_shade"] == 50
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": ACTIVE}, blocking=True
    )
    await hass.async_block_till_done()
    assert float(hass.states.get(EXTENSION).state) == 0
    assert hass.states.get(NEEDED).state == "off"
    assert entries[1].options["active"] is False


async def test_valance_strategy(hass: HomeAssistant) -> None:
    """A motorised valance gets the strategy select and the valance sensor;
    switching changes them at once and is kept."""
    motorised = {
        **AWNING,
        "valance_cover": "cover.terrace_valance",
        "valance_drop": 0.8,
    }
    entries = await _setup(hass, FACADE, DOOR, TABLE, motorised)
    select = "select.terrace_valance_strategy"
    assert hass.states.get(select).state == "arms_first"
    assert hass.states.get("sensor.terrace_clear_sky_valance") is not None
    other = hass.states.get(EXTENSION).attributes["other_extension"]
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": select, "option": "valance_first"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(select).state == "valance_first"
    assert float(hass.states.get(EXTENSION).state) == pytest.approx(other)
    assert float(hass.states.get("sensor.terrace_clear_sky_valance").state) == 100
    assert entries[3].options["valance_strategy"] == "valance_first"


async def test_no_select_without_a_motorised_valance(hass: HomeAssistant) -> None:
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    assert hass.states.get("select.terrace_valance_strategy") is None
    assert hass.states.get("sensor.terrace_clear_sky_valance") is None


async def test_a_valance_cover_counts_like_an_awning(hass: HomeAssistant) -> None:
    """A valance's cover counts like an awning's: 0 % up (in), 100 % fully
    down."""
    motorised = {
        **AWNING,
        "valance_cover": "cover.terrace_valance",
        "valance_drop": 0.8,
    }
    hass.states.async_set("cover.terrace", "closed", {"current_position": 0})
    hass.states.async_set("cover.terrace_valance", "closed", {"current_position": 0})
    await _setup(hass, FACADE, DOOR, TABLE, motorised)
    manager = hass.data[DOMAIN][MANAGER]
    name = motorised["name"]
    assert manager._positions()[name] == (0, 0)
    hass.states.async_set("cover.terrace_valance", "open", {"current_position": 100})
    assert manager._positions()[name] == (0, 100)


async def test_an_area_lists_its_periods(hass: HomeAssistant) -> None:
    """Clear-sky sun on area lists today's and tomorrow's clear-sky periods,
    as a window's Clear-sky sun does: the winter morning sun is on the
    table, in one of today's periods."""
    from homeassistant.util import dt as dt_util

    await _setup(hass, FACADE, TABLE)
    state = hass.states.get(AREA_SUN)
    assert state.state == "on"
    today = state.attributes["periods_today"]
    assert today and state.attributes["periods_tomorrow"]
    now = dt_util.now()
    assert any(
        dt_util.parse_datetime(p["start"]) <= now < dt_util.parse_datetime(p["end"])
        for p in today
    )


async def test_a_window_on_a_facade_says_where_it_is(hass: HomeAssistant) -> None:
    """Clear-sky sun of a window with a position names its facade, the
    facade's orientation and how far along it the window is (to the right
    looking out; from the reference point of the facade its facade is
    placed on), for the dashboard's order. A window without a position has
    none of these."""
    part = {
        "kind": "facade",
        "name": "South, east part",
        "orientation": 180,
        "placed": {"facade": "South", "offset": -10.0, "out": 0.0},
    }
    left = {
        **DOOR,
        "name": "Left Window",
        "position": {**DOOR["position"], "facade": "South, east part", "offset": -2.0},
    }
    plain = {
        "name": "Plain",
        "orientation": 90,
        "glass_height": 1.5,
        "sill_height": 0.8,
        "openings": [{"azimuth": 0}, {"azimuth": 180}],
    }
    await _setup(hass, FACADE, part, DOOR, left, plain)
    door = hass.states.get("binary_sensor.terrace_door_clear_sky_sun").attributes
    other = hass.states.get("binary_sensor.left_window_clear_sky_sun").attributes
    assert door["facade"] == "South"
    assert door["facade_orientation"] == 180
    assert door["along"] == 0.0
    assert other["along"] == -12.0  # 2 m to the left: further east, less along
    attributes = hass.states.get("binary_sensor.plain_clear_sky_sun").attributes
    assert not {"facade", "facade_orientation", "along"} & set(attributes)


AWNING_SUNSHINE = "binary_sensor.terrace_sunshine"
AREA_SUNSHINE = "binary_sensor.table_sunshine"
DETECTOR = "binary_sensor.roof_sunshine"


async def test_sunshine_of_an_awning_and_an_area(hass: HomeAssistant) -> None:
    """An awning's Sunshine: needed and the sunshine sensor on; an area's:
    the sun on it and the sensor on. Unknown while the sensor is; off
    whatever the sensor while the clear sky says off."""
    hass.states.async_set(DETECTOR, "on")
    _cover(hass, 0)
    await _setup(
        hass,
        FACADE,
        DOOR,
        {**TABLE, "sunshine": DETECTOR},
        {**AWNING, "sunshine": DETECTOR},
    )
    assert hass.states.get(NEEDED).state == "on"
    assert hass.states.get(AREA_SUN).state == "on"
    for entity_id in (AWNING_SUNSHINE, AREA_SUNSHINE):
        state = hass.states.get(entity_id)
        assert state.state == "on"
        assert state.attributes["sunshine"] == DETECTOR
        assert state.attributes["device_class"] == "light"
    hass.states.async_set(DETECTOR, "off")
    await hass.async_block_till_done()
    assert hass.states.get(AWNING_SUNSHINE).state == "off"
    assert hass.states.get(AREA_SUNSHINE).state == "off"
    hass.states.async_set(DETECTOR, "unknown")
    await hass.async_block_till_done()
    assert hass.states.get(AWNING_SUNSHINE).state == "unknown"
    assert hass.states.get(AREA_SUNSHINE).state == "unknown"


async def test_sunshine_is_off_without_clear_sky_sun(hass: HomeAssistant) -> None:
    """The sun can't reach the area (it sees only the west), so the awning
    isn't needed: both Sunshine are off, though the sunshine sensor is on."""
    hass.states.async_set(DETECTOR, "on")
    table = {
        **TABLE,
        "openings": [{"azimuth": 200}, {"azimuth": 300}],
        "sunshine": DETECTOR,
    }
    awning = {**AWNING, "windows": [], "sunshine": DETECTOR}
    await _setup(hass, FACADE, table, awning)
    assert hass.states.get(AREA_SUN).state == "off"
    assert hass.states.get(NEEDED).state == "off"
    assert hass.states.get(AREA_SUNSHINE).state == "off"
    assert hass.states.get(AWNING_SUNSHINE).state == "off"


async def test_sunshine_without_a_sensor_assumes_a_clear_sky(
    hass: HomeAssistant,
) -> None:
    """Without a sunshine sensor, Sunshine is the clear-sky state."""
    _cover(hass, 0)
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    assert hass.states.get(AWNING_SUNSHINE).state == hass.states.get(NEEDED).state
    assert hass.states.get(AREA_SUNSHINE).state == hass.states.get(AREA_SUN).state
    assert hass.states.get(AWNING_SUNSHINE).attributes["sunshine"] is None


async def test_awnings_and_areas_say_where_they_are(hass: HomeAssistant) -> None:
    """Like a window's Clear-sky sun, an awning's Clear-sky extension and an
    area's Clear-sky sun on area name the facade, its orientation and how far
    along it (an awning's offset, an area's middle), for the dashboard's
    order."""
    table = {
        **TABLE,
        "corners": [{**c, "offset": c["offset"] + 3.0} for c in TABLE["corners"]],
    }
    await _setup(hass, FACADE, DOOR, table, {**AWNING, "offset": 1.0})
    awning = hass.states.get(EXTENSION).attributes
    area = hass.states.get(AREA_SUN).attributes
    assert (awning["facade"], awning["facade_orientation"]) == ("South", 180)
    assert awning["along"] == 1.0
    assert (area["facade"], area["along"]) == ("South", 3.0)


async def test_problems_become_a_repair(hass: HomeAssistant) -> None:
    """A window without a position and a missing area: a repair issue, and
    the awning goes on with what it has."""
    no_position = {k: v for k, v in DOOR.items() if k != "position"}
    await _setup(hass, FACADE, no_position, {**AWNING, "areas": ["Table", "Pool"]})
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "awning_Terrace")
    assert issue is not None
    problems = issue.translation_placeholders["problems"]
    assert "no position" in problems and "Pool doesn't exist" in problems
    assert hass.states.get(EXTENSION).state == "0.0"


async def test_an_awning_on_a_facade_placed_on_another(hass: HomeAssistant) -> None:
    """An awning hanging from a patio roof, a facade placed on the wall: it
    shades the door on the wall, without origins and without a repair. Not
    placed, the two can't be related: a repair."""
    roof = {
        "kind": "facade",
        "name": "Patio roof",
        "orientation": 180,
        "placed": {"facade": "South", "offset": 0.0, "out": 1.0},
    }
    edge = [{"position": 100, "out": 2.5, "height": 2.2}]
    awning = {**AWNING, "facade": "Patio roof", "edge": edge, "areas": []}
    await _setup(hass, FACADE, roof, DOOR, awning)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "awning_Terrace") is None
    assert set(hass.states.get(EXTENSION).attributes["targets"]) == {"Terrace Door"}


async def test_an_unplaced_facade_cant_relate(hass: HomeAssistant) -> None:
    roof = {"kind": "facade", "name": "Patio roof", "orientation": 180}
    awning = {**AWNING, "facade": "Patio roof", "areas": []}
    await _setup(hass, FACADE, roof, DOOR, awning)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "awning_Terrace")
    assert issue is not None
    assert "place one facade on the other" in issue.translation_placeholders["problems"]


async def test_place_a_facade_on_another_in_the_form(hass: HomeAssistant) -> None:
    """The facade form offers placing it on another facade once there is
    one, and refuses placing two facades on each other."""
    (south,) = await _setup(hass, FACADE)
    result = await _menu(hass, "add_facade")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Patio roof",
            "orientation": 180,
            "placed_section": {"facade": "South", "offset": -1, "out": 2.5},
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["placed"] == {"facade": "South", "offset": -1, "out": 2.5}
    await hass.async_block_till_done()

    # South placed on the patio roof: a loop
    result = await hass.config_entries.options.async_init(south.entry_id)
    assert result["step_id"] == "facade_options"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "orientation": 180,
            "placed_section": {"facade": "Patio roof", "offset": 0, "out": 0},
        },
    )
    assert result["errors"] == {"base": "invalid_awning_part"}
    assert "loop" in result["description_placeholders"]["details"]


async def test_origins_become_placements(hass: HomeAssistant) -> None:
    """Facades from before placements, with an origin (east, north of one
    point of the house): at setup the first (by name) stays on its own, the
    others are placed on it at the same spot, and no origin is left. Things
    on them stay where they were."""
    east = {
        "kind": "facade",
        "name": "East",
        "orientation": 90,
        "origin": {"east": 10.0, "north": 4.0},
    }
    south = {**FACADE, "origin": {"east": 5.0, "north": 0.0}}
    alone = {"kind": "facade", "name": "West", "orientation": 270}
    entries = [_entry(item) for item in (south, east, alone)]
    # an origin changed in the options flow counts too
    entries[0].add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entries[0], options={"origin": {"east": 6.0, "north": 0.0}}
    )
    for entry in entries[1:]:
        entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    first, second, third = entries
    # "East" comes first by name: it stays, the others are placed on it
    assert "origin" not in {**first.data, **first.options}
    assert "origin" not in second.data and "placed" not in second.data
    # South's reference point is 4 m west and 4 m south of East's: looking
    # out of East (right is south), 4 m to the right and 4 m behind it
    assert first.data["placed"] == {"facade": "East", "offset": 4.0, "out": -4.0}
    assert third.data == alone


async def test_adding_an_awning_reloads_its_windows(hass: HomeAssistant) -> None:
    """A window gets the "with awning" entities once an awning lists it, and
    loses them when the awning is removed."""
    _, door = await _setup(hass, FACADE, DOOR)
    assert hass.states.get(WITH_AWNING) is None
    # In an area: the new entities still follow the window's, without the
    # area's name in front
    area = ar.async_get(hass).async_create("Lounge")
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, "Terrace Door"), door.entry_id
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    awning = _entry(AWNING)
    awning.add_to_hass(hass)
    assert await hass.config_entries.async_setup(awning.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(WITH_AWNING) is not None
    await hass.config_entries.async_remove(awning.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    assert (
        registry.async_get(WITH_AWNING) is None
        or hass.states.get(WITH_AWNING).state == "unavailable"
    )


# --- the forms ---------------------------------------------------------------


async def _menu(hass: HomeAssistant, choice: str) -> dict:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert "awnings" in result["menu_options"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "awnings"}
    )
    assert result["type"] is FlowResultType.MENU
    if choice not in result["menu_options"]:
        return result
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": choice}
    )


async def test_areas_and_awnings_need_a_facade_first(hass: HomeAssistant) -> None:
    result = await _menu(hass, "add_area")
    assert result["menu_options"] == ["add_facade"]


async def test_add_facade_area_and_awning(hass: HomeAssistant) -> None:
    result = await _menu(hass, "add_facade")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "South", "orientation": 180},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["kind"] == "facade" and result["data"]["placed"] is None
    await hass.async_block_till_done()

    result = await _menu(hass, "add_area")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Table",
            "facade": "South",
            "level": 0,
            "height": 0.75,
            "rectangle": {"offset": 0, "out": 1, "rect_width": 2, "rect_depth": 1},
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["corners"][2] == {"offset": 1.0, "out": 2.0}
    await hass.async_block_till_done()

    result = await _menu(hass, "add_awning")
    bad = {
        "name": "Terrace",
        "facade": "South",
        "offset": 0,
        "level": 0,
        "width": 5,
        "mount_height": 2.8,
        "valance_height": 0.2,
        "edge": [{"position": 100, "out": 3.5, "height": 3.2}],
        "areas": ["Table"],
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], bad)
    assert result["errors"] == {"base": "invalid_awning_part"}
    assert "must not rise" in result["description_placeholders"]["details"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {**bad, "edge": [{"position": 100, "out": 3.5, "height": 2.2}]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get(EXTENSION) is not None
    assert hass.states.get(AREA_SHADE) is not None


async def test_window_position_only_with_facades(hass: HomeAssistant) -> None:
    """The window's options show the Position section only once a facade
    exists, and store what's given."""
    no_position = {
        k: v for k, v in DOOR.items() if k not in ("position", "glass_width")
    }
    (window,) = await _setup(hass, no_position)
    result = await hass.config_entries.options.async_init(window.entry_id)
    assert "position_section" not in result["data_schema"].schema
    hass.config_entries.options.async_abort(result["flow_id"])

    facade = _entry(FACADE)
    facade.add_to_hass(hass)
    await hass.config_entries.async_setup(facade.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(window.entry_id)
    assert "position_section" in result["data_schema"].schema
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "orientation": 180,
            "openings": DOOR["openings"],
            "heights": {"glass_height": 1.8, "sill_height": 0.5},
            "position_section": {
                "facade": "South",
                "offset": 1.5,
                "setback": 0.2,
                "glass_width": 1.0,
            },
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert window.options["position"] == {
        "facade": "South",
        "offset": 1.5,
        "setback": 0.2,
        "level": 0.0,
    }
    assert window.options["glass_width"] == 1.0


async def test_least_shade_worth_extending(hass: HomeAssistant) -> None:
    """The awning's setting: needed only if, fully out, it shades at least
    that much of a target's sunlit part; the extension stays. Kept."""
    _cover(hass, 0)
    # A table mostly beside the awning: fully out, it reaches only a strip
    beside = {
        **TABLE,
        "corners": [{**c, "offset": c["offset"] + 3.3} for c in TABLE["corners"]],
    }
    entries = await _setup(hass, FACADE, beside, {**AWNING, "windows": []})
    assert hass.states.get(MIN_GAIN).state == "10.0"
    extension = hass.states.get(EXTENSION)
    assert extension.state == "100.0"
    gain = extension.attributes["gains"]["Table"]
    assert 0 < gain < 10
    assert hass.states.get(NEEDED).state == "off"  # a strip isn't worth it
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": MIN_GAIN, "value": math.floor(gain)},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(NEEDED).state == "on"
    assert hass.states.get(EXTENSION).state == extension.state
    assert entries[2].options["min_gain"] == math.floor(gain)


async def test_edit_an_awning(hass: HomeAssistant) -> None:
    """The options flow edits an awning and keeps its settings."""
    entries = await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    awning = entries[3]
    hass.config_entries.async_update_entry(
        awning, options={"valance_strategy": "valance_first", "min_gain": 25}
    )
    result = await hass.config_entries.options.async_init(awning.entry_id)
    assert result["step_id"] == "awning_options"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "facade": "South",
            "offset": 0.5,
            "level": 0,
            "width": 5,
            "mount_height": 2.8,
            "valance_height": 0.2,
            "edge": AWNING["edge"],
            "windows": ["Terrace Door"],
            "areas": [],
            "cover": "cover.terrace",
            "sunshine": DETECTOR,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert awning.options["sunshine"] == DETECTOR
    assert hass.states.get(AWNING_SUNSHINE).attributes["sunshine"] == DETECTOR
    assert awning.options["offset"] == 0.5
    assert awning.options["areas"] == []
    assert awning.options["valance_strategy"] == "valance_first"
    assert awning.options["min_gain"] == 25
    assert set(hass.states.get(EXTENSION).attributes["targets"]) <= {"Terrace Door"}


# --- calendars and pictures --------------------------------------------------

AWNING_CALENDAR = "calendar.terrace_clear_sky_awning_needed"
AREA_CALENDAR = "calendar.table_clear_sky_sun_on_area"


@pytest.fixture
def awning_calendars_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Create the awnings' and areas' calendars enabled."""
    from custom_components.sun_exposure.calendar import _PeriodCalendar

    monkeypatch.setattr(_PeriodCalendar, "_attr_entity_registry_enabled_default", True)


async def _events(hass: HomeAssistant, calendar: str) -> list[dict]:
    from datetime import timedelta

    import homeassistant.util.dt as dt_util

    start = dt_util.start_of_local_day()
    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": calendar,
            "start_date_time": start,
            "end_date_time": start + timedelta(days=1),
        },
        blocking=True,
        return_response=True,
    )
    return response[calendar]["events"]


async def test_calendars_are_disabled_by_default(hass: HomeAssistant) -> None:
    _cover(hass, 0)
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    registry = er.async_get(hass)
    for unique_id in (
        "clear_sky_awning_needed_calendar",
        "clear_sky_sun_on_area_calendar",
    ):
        entity_id = next(
            e.entity_id
            for e in registry.entities.values()
            if e.unique_id.endswith(unique_id)
        )
        assert registry.async_get(entity_id).disabled
        assert hass.states.get(entity_id) is None


@pytest.mark.usefixtures("awning_calendars_enabled")
async def test_calendars_of_an_awning_and_an_area(hass: HomeAssistant) -> None:
    """At 10:00 (winter sun on the table and the door) both calendars have
    an event running; each event matches the sensors' geometry."""
    import homeassistant.util.dt as dt_util

    _cover(hass, 0)
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    assert hass.states.get(AWNING_CALENDAR).state == "on"
    assert hass.states.get(AREA_CALENDAR).state == "on"
    manager = hass.data[DOMAIN][MANAGER]
    now = dt_util.now()
    [running] = [
        e
        for e in await _events(hass, AWNING_CALENDAR)
        if dt_util.parse_datetime(e["start"]) <= now < dt_util.parse_datetime(e["end"])
    ]
    assert running["summary"] == "Terrace: awning needed"
    [area_event] = await _events(hass, AREA_CALENDAR)
    assert area_event["summary"] == "Table: clear-sky sun"
    # Switching the table off doesn't change the calendar: who sits there
    # isn't known ahead
    version = manager.version
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": ACTIVE}, blocking=True
    )
    await hass.async_block_till_done()
    assert manager.version == version
    assert hass.states.get(AWNING_CALENDAR).state == "on"
    # A setting that changes the geometry starts the forecast over
    await hass.services.async_call(
        "number", "set_value", {"entity_id": REQUIRED, "value": 50}, blocking=True
    )
    await hass.async_block_till_done()
    assert manager.version > version
    assert hass.states.get(AWNING_CALENDAR).state == "on"


async def test_pictures_of_an_awning_and_an_area(
    hass: HomeAssistant, hass_client
) -> None:
    """The awning's preview and the area's view are served as SVG."""
    _cover(hass, 50)
    await _setup(hass, FACADE, DOOR, TABLE, AWNING)
    client = await hass_client()
    response = await client.get("/api/image_proxy/image.terrace_preview")
    assert response.content_type == "image/svg+xml"
    body = await response.text()
    assert body.startswith("<svg")
    assert ">Terrace</text>" in body
    assert "out 50 %" in body
    assert 'class="glass"' in body
    assert 'class="area"' in body
    response = await client.get("/api/image_proxy/image.table_view")
    assert response.content_type == "image/svg+xml"
    assert ">Table</text>" in await response.text()
    # Moving the awning draws it again
    _cover(hass, 100)
    await hass.async_block_till_done()
    body = await (await client.get("/api/image_proxy/image.terrace_preview")).text()
    assert "out 100 %" in body


async def test_sun_allowed_on_the_glass(hass: HomeAssistant) -> None:
    """Only a window under an awning has the setting; it's kept, and the
    awnings follow at once."""
    _cover(hass, 0)
    entries = await _setup(hass, FACADE, DOOR, {**TABLE, "name": "Bench"}, AWNING)
    number = "number.terrace_door_sun_allowed_on_the_glass"
    assert hass.states.get(number).state == "0.0"
    manager = hass.data[DOMAIN][MANAGER]
    version = manager.version
    await hass.services.async_call(
        "number", "set_value", {"entity_id": number, "value": 15}, blocking=True
    )
    await hass.async_block_till_done()
    assert entries[1].options["sun_allowed"] == 15
    assert manager.shade.targets["Terrace Door"].required == pytest.approx(0.85)
    assert manager.version > version


async def test_no_sun_allowed_without_an_awning(hass: HomeAssistant) -> None:
    await _setup(hass, DOOR)
    assert hass.states.get("number.terrace_door_sun_allowed_on_the_glass") is None
