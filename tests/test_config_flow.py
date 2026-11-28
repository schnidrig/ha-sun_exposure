"""Tests for adding and editing a window in the UI."""

import json
from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sun_exposure import config_flow
from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.schema import WINDOW_SCHEMA
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType

from .const import LIVING_ROOM

# Setting up the sensor loads the "sun" dependency, whose sensor platforms
# leave a polling timer behind.
pytestmark = pytest.mark.parametrize("expected_lingering_timers", [True])

ENTITY_ID = "binary_sensor.living_room"

# The README's example window, as the config flow should store it.
EXPECTED = WINDOW_SCHEMA(
    {
        "name": "Living Room",
        "orientation": 180,
        "openings": [
            {
                "azimuth": 120,
                "above": [{"elevation": 3}],
                "below": [{"azimuth": 180, "elevation": 50}],
            },
            {
                "azimuth": 190,
                "above": [{"elevation": 3}],
                "below": [
                    {"azimuth": 190, "elevation": 62},
                    {"azimuth": 235, "elevation": 40},
                ],
            },
            {
                "azimuth": 205,
                "above": [
                    {"azimuth": 205, "elevation": 12},
                    {"azimuth": 235, "elevation": 20},
                ],
                "below": [{"azimuth": 190, "elevation": 62, "angle": 19.6}],
            },
            {"azimuth": 240},
        ],
    }
)


async def _start(hass: HomeAssistant) -> FlowResult:
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def _send(hass: HomeAssistant, result: FlowResult, data: dict[str, Any]):
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def _menu(hass: HomeAssistant, result: FlowResult, option: str):
    assert result["type"] is FlowResultType.MENU
    return await _send(hass, result, {"next_step_id": option})


async def test_add_window_step_by_step(hass: HomeAssistant) -> None:
    """Walking through the flow creates the README's example window."""
    hass.states.async_set("sun.sun", "above_horizon", {"azimuth": 150, "elevation": 20})

    result = await _start(hass)
    assert result["step_id"] == "user"
    result = await _send(
        hass, result, {"name": "Living Room", "orientation": 180, "azimuth": 120}
    )

    # Opening 1: forest below, balcony above
    assert result["step_id"] == "opening"
    result = await _send(hass, result, {"above": "horizon", "below": "horizontal"})
    assert result["step_id"] == "above_horizon"
    result = await _send(hass, result, {"elevation": 3})
    assert result["step_id"] == "below_horizontal"
    result = await _send(hass, result, {"azimuth": 180, "elevation": 50})

    # Opening 2: forest below, own roof above (two points)
    result = await _menu(hass, result, "add_opening")
    result = await _send(hass, result, {"azimuth": 190})
    result = await _send(hass, result, {"above": "horizon", "below": "inclined_points"})
    result = await _send(hass, result, {"elevation": 3})
    result = await _send(
        hass,
        result,
        {"azimuth": 190, "elevation": 62, "azimuth_2": 235, "elevation_2": 40},
    )

    # Opening 3: neighbour's roof below, own roof above (point and angle)
    result = await _menu(hass, result, "add_opening")
    result = await _send(hass, result, {"azimuth": 205})
    result = await _send(
        hass, result, {"above": "inclined_points", "below": "inclined_angle"}
    )
    result = await _send(
        hass,
        result,
        {"azimuth": 205, "elevation": 12, "azimuth_2": 235, "elevation_2": 20},
    )
    result = await _send(hass, result, {"azimuth": 190, "elevation": 62, "angle": 19.6})

    # End of the view
    result = await _menu(hass, result, "finish")
    result = await _send(hass, result, {"azimuth": 240})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living Room"
    assert result["data"] == EXPECTED
    await hass.async_block_till_done()

    # The entry sets up a working sensor with the usual unique ID.
    assert hass.states.get(ENTITY_ID).state == "on"
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.unique_id == "sun_exposure_Living Room"


async def test_opening_without_limits(hass: HomeAssistant) -> None:
    """An opening can have no limits at all; the flow skips the limit steps."""
    result = await _start(hass)
    result = await _send(hass, result, {"name": "Rose", "orientation": 0, "azimuth": 0})
    result = await _send(hass, result, {"above": "none", "below": "none"})
    result = await _menu(hass, result, "finish")
    result = await _send(hass, result, {"azimuth": 360})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["openings"] == [{"azimuth": 0.0}, {"azimuth": 360.0}]


async def test_impossible_edge_is_rejected(hass: HomeAssistant) -> None:
    """Two points at the same azimuth show an error on the limit's step."""
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "Test", "orientation": 180, "azimuth": 120}
    )
    result = await _send(hass, result, {"above": "inclined_points", "below": "none"})
    result = await _send(
        hass,
        result,
        {"azimuth": 150, "elevation": 10, "azimuth_2": 150, "elevation_2": 20},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "above_inclined_points"
    assert result["errors"] == {"base": "invalid_edge"}


@pytest.mark.parametrize("step", ["add_opening", "finish"])
async def test_azimuths_must_increase(hass: HomeAssistant, step: str) -> None:
    """The next opening, and the end, must come after the previous start."""
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "Test", "orientation": 180, "azimuth": 120}
    )
    result = await _send(hass, result, {"above": "none", "below": "none"})
    result = await _menu(hass, result, step)
    result = await _send(hass, result, {"azimuth": 100})
    assert result["step_id"] == step
    assert result["errors"] == {"base": "azimuth_order"}


async def test_name_used_twice_aborts(hass: HomeAssistant) -> None:
    """A second window with the same name is refused."""
    MockConfigEntry(domain=DOMAIN, unique_id="sun_exposure_Living Room").add_to_hass(
        hass
    )
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "Living Room", "orientation": 180, "azimuth": 120}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def _add_living_room(hass: HomeAssistant) -> MockConfigEntry:
    data = WINDOW_SCHEMA({k: v for k, v in LIVING_ROOM.items() if k != "platform"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id="sun_exposure_Living Room",
        data=data,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_edit_window(hass: HomeAssistant) -> None:
    """The options flow changes the openings, and the sensor follows."""
    hass.states.async_set("sun.sun", "above_horizon", {"azimuth": 150, "elevation": 20})
    entry = await _add_living_room(hass)
    assert hass.states.get(ENTITY_ID).state == "on"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    # Narrow the view so that 150° is outside of it.
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"orientation": 180, "openings": [{"azimuth": 160}, {"azimuth": 200}]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.options["openings"] == [{"azimuth": 160.0}, {"azimuth": 200.0}]
    assert hass.states.get(ENTITY_ID).state == "off"


async def test_edit_window_rejects_invalid_openings(hass: HomeAssistant) -> None:
    """Invalid openings show an error and keep the form open."""
    entry = await _add_living_room(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "orientation": 180,
            "openings": [
                {
                    "azimuth": 120,
                    "above": [
                        {"azimuth": 150, "elevation": 10},
                        {"azimuth": 150, "elevation": 20},
                    ],
                },
                {"azimuth": 240},
            ],
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_window"}
    assert "same azimuth" in result["description_placeholders"]["details"]


async def test_empty_entry_from_early_version(hass: HomeAssistant) -> None:
    """An entry without a window fails to set up, with a clear reason."""
    entry = MockConfigEntry(domain=DOMAIN, title="SunExposure", data={})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert "Delete it" in entry.reason


def test_every_step_has_texts() -> None:
    """Every step, menu option and shape has a text in translations/en.json."""
    texts = json.loads(
        (Path(config_flow.__file__).parent / "translations" / "en.json").read_text()
    )
    steps = texts["config"]["step"]
    limit_steps = [
        f"{limit}_{shape}"
        for limit in ("above", "below")
        for shape in config_flow.SHAPES
        if shape != config_flow.SHAPE_NONE
    ]
    for step in ["user", "opening", "add_opening", "finish", *limit_steps]:
        assert hasattr(config_flow.SunExposureConfigFlow, f"async_step_{step}")
        assert steps[step]["title"] and steps[step]["description"], step
    assert set(steps["next"]["menu_options"]) == {"add_opening", "finish"}
    assert set(texts["selector"]["limit_shape"]["options"]) == set(config_flow.SHAPES)


@pytest.mark.parametrize("shape", ["horizontal", "inclined_angle"])
async def test_single_point_along_the_wall(hass: HomeAssistant, shape: str) -> None:
    """One point exactly 90° from the orientation gets its own error."""
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "Test", "orientation": 180, "azimuth": 90}
    )
    result = await _send(hass, result, {"above": shape, "below": "none"})
    fields = {"azimuth": 90, "elevation": 10}
    if shape == "inclined_angle":
        fields["angle"] = 20
    result = await _send(hass, result, fields)
    assert result["step_id"] == f"above_{shape}"
    assert result["errors"] == {"base": "point_along_wall"}


def test_menu_texts_have_no_placeholders() -> None:
    """The frontend doesn't fill in placeholders in a menu's texts."""
    texts = json.loads(
        (Path(config_flow.__file__).parent / "translations" / "en.json").read_text()
    )
    menu = texts["config"]["step"]["next"]
    assert "{" not in menu["title"] + menu["description"]
    assert all("{" not in text for text in menu["menu_options"].values())
