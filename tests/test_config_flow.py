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

from .const import LIVING_ROOM, LIVING_ROOM_RELATIVE

ENTITY_ID = "binary_sensor.living_room_clear_sky_sun"

# The docs' example window, as the config flow should store it.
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


async def _start(hass: HomeAssistant, how: str = "guided") -> FlowResult:
    """Start adding a window, step by step (default) or as YAML."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": how}
    )


async def _send(hass: HomeAssistant, result: FlowResult, data: dict[str, Any]):
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def _menu(hass: HomeAssistant, result: FlowResult, option: str):
    assert result["type"] is FlowResultType.MENU
    return await _send(hass, result, {"next_step_id": option})


async def test_add_window_step_by_step(hass: HomeAssistant) -> None:
    """Walking through the flow creates the docs' example window."""

    result = await _start(hass)
    assert result["step_id"] == "guided"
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


@pytest.mark.parametrize(
    ("step", "azimuth"), [("add_opening", 120), ("add_opening", 130), ("finish", 130)]
)
async def test_view_wider_than_a_circle(
    hass: HomeAssistant, step: str, azimuth: float
) -> None:
    """Going on clockwise past where the view started is refused.

    Only the end may come back exactly to the start (a full circle).
    """
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "Test", "orientation": 180, "azimuth": 120}
    )
    result = await _send(hass, result, {"above": "none", "below": "none"})
    result = await _menu(hass, result, "add_opening")
    result = await _send(hass, result, {"azimuth": 300})
    result = await _send(hass, result, {"above": "none", "below": "none"})
    result = await _menu(hass, result, step)
    result = await _send(hass, result, {"azimuth": azimuth})
    assert result["step_id"] == step
    assert result["errors"] == {"base": "view_too_wide"}


async def test_window_facing_north_step_by_step(hass: HomeAssistant) -> None:
    """Azimuths entered clockwise past north are stored past 360."""
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "North", "orientation": 0, "azimuth": 270}
    )
    result = await _send(hass, result, {"above": "none", "below": "none"})
    result = await _menu(hass, result, "add_opening")
    assert result["description_placeholders"]["previous"] == "270"
    result = await _send(hass, result, {"azimuth": 20})
    assert result["description_placeholders"]["start"] == "20"
    result = await _send(hass, result, {"above": "horizontal", "below": "none"})
    # the point's default is a compass direction, a little after the start
    [azimuth, *_] = result["data_schema"].schema
    assert azimuth.default() == 30
    result = await _send(hass, result, {"azimuth": 30, "elevation": 10})
    result = await _menu(hass, result, "finish")
    result = await _send(hass, result, {"azimuth": 90})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [o["azimuth"] for o in result["data"]["openings"]] == [270, 380, 450]


async def test_full_circle_ends_where_it_started(hass: HomeAssistant) -> None:
    """A plant's view all round may end at its start, or one turn later."""
    result = await _start(hass)
    result = await _send(
        hass, result, {"name": "Rose", "orientation": 0, "azimuth": 90}
    )
    result = await _send(hass, result, {"above": "none", "below": "none"})
    result = await _menu(hass, result, "finish")
    result = await _send(hass, result, {"azimuth": 90})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["openings"] == [{"azimuth": 90.0}, {"azimuth": 450.0}]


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
    for step in [
        "user",
        "yaml",
        "guided",
        "opening",
        "add_opening",
        "finish",
        "sunshine",
        "sunshine_pv",
        "sunshine_lux",
        "add_facade",
        "add_area",
        "add_awning",
        *limit_steps,
    ]:
        assert hasattr(config_flow.SunExposureConfigFlow, f"async_step_{step}")
        assert steps[step]["title"] and steps[step]["description"], step
    assert set(steps["next"]["menu_options"]) == {"add_opening", "finish"}
    assert set(steps["user"]["menu_options"]) == {
        "quick_start",
        "guided",
        "yaml",
        "sunshine",
        "awnings",
    }
    assert set(steps["awnings"]["menu_options"]) == {
        "add_facade",
        "add_area",
        "add_awning",
    }
    for step in ("facade_options", "area_options", "awning_options"):
        assert texts["options"]["step"][step]["title"], step
    assert set(steps["sunshine_source"]["menu_options"]) == {
        "sunshine_pv",
        "sunshine_lux",
    }
    # The detector's settings: the menu and its steps
    options = texts["options"]["step"]
    assert set(options["sunshine_menu"]["menu_options"]) == {
        "sunshine",
        "add_pv",
        "add_lux",
        "edit_source",
        "remove_source",
    }
    for step in (
        "sunshine",
        "add_pv",
        "add_lux",
        "edit_source",
        "source",
        "remove_source",
    ):
        assert hasattr(config_flow.SunExposureOptionsFlow, f"async_step_{step}")
        assert options[step]["title"] and options[step]["description"], step
    assert "sections" not in options["sunshine"]
    assert set(options["source"]["sections"]["advanced"]["data"]) == {
        "on_index",
        "on_delay",
        "off_index",
        "off_delay",
        "min_elevation",
        "min_direct",
        "min_direct_share",
    }
    assert set(options["add_pv"]["data"]) == set(steps["sunshine_pv"]["data"])
    assert set(options["add_lux"]["data"]) == set(steps["sunshine_lux"]["data"])
    for kind in ("pv", "lux"):
        subentry = texts["config_subentries"][kind]
        assert set(subentry["initiate_flow"]) == {"user", "reconfigure"}
        for step in ("user", "reconfigure"):
            assert subentry["step"][step]["title"], (kind, step)
        # Adding a source has the same fields as the detector's first source;
        # editing one also has the overrides.
        add = set(subentry["step"]["user"]["data"])
        assert add == set(steps[f"sunshine_{kind}"]["data"]), kind
        overrides = set(subentry["step"]["reconfigure"]["data"]) - add
        assert overrides == (
            {"performance_ratio"} if kind == "pv" else {"lux_factor", "saturation"}
        )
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
    for step in ("user", "next"):
        menu = texts["config"]["step"][step]
        assert "{" not in menu["title"] + menu["description"]
        assert all("{" not in text for text in menu["menu_options"].values())


async def test_description_and_notes(hass: HomeAssistant) -> None:
    """A multi-line description and notes on openings and points are stored."""
    description = "Front window.\nMeasured in 2024 from the sofa."
    result = await _start(hass)
    result = await _send(
        hass,
        result,
        {
            "name": "Living Room",
            "orientation": 180,
            "azimuth": 120,
            "description": description,
        },
    )
    result = await _send(
        hass,
        result,
        {"above": "inclined_points", "below": "none", "note": "Neighbours' roofs"},
    )
    result = await _send(
        hass,
        result,
        {
            "azimuth": 130,
            "elevation": 5,
            "note": "estimated",
            "azimuth_2": 200,
            "elevation_2": 11,
            "note_2": "measured for the TV\n(3 Sept.)",
        },
    )
    result = await _menu(hass, result, "finish")
    result = await _send(hass, result, {"azimuth": 240})
    assert result["type"] is FlowResultType.CREATE_ENTRY

    data = result["data"]
    assert data["description"] == description
    opening = data["openings"][0]
    assert opening["note"] == "Neighbours' roofs"
    assert [point.get("note") for point in opening["above"]] == [
        "estimated",
        "measured for the TV\n(3 Sept.)",
    ]
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY_ID)
    assert state.attributes["description"] == description


async def test_empty_notes_are_left_out(hass: HomeAssistant) -> None:
    """Blank notes and description aren't stored."""
    result = await _start(hass)
    result = await _send(
        hass,
        result,
        {"name": "Test", "orientation": 180, "azimuth": 120, "description": "  "},
    )
    result = await _send(
        hass, result, {"above": "horizon", "below": "none", "note": ""}
    )
    result = await _send(hass, result, {"elevation": 3, "note": " \n "})
    result = await _menu(hass, result, "finish")
    result = await _send(hass, result, {"azimuth": 240})
    data = result["data"]
    assert "description" not in data
    assert data["openings"][0] == {"azimuth": 120.0, "above": [{"elevation": 3.0}]}


async def test_edit_and_clear_description(hass: HomeAssistant) -> None:
    """The description can be changed and cleared when editing."""
    entry = await _add_living_room(hass)
    for text, expected in (
        ("New text\nsecond line", "New text\nsecond line"),
        ("", None),
    ):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                "description": text,
                "orientation": 180,
                "openings": entry.data["openings"],
            },
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert hass.states.get(ENTITY_ID).attributes.get("description") == expected


async def test_add_window_as_yaml(hass: HomeAssistant) -> None:
    """The whole window can be entered at once, as in YAML configuration."""
    result = await _start(hass, "yaml")
    assert result["step_id"] == "yaml"
    # The form is prefilled with an example of the format.
    [field] = result["data_schema"].schema
    assert field.default()["name"] == "Living Room"

    # A block copied from YAML configuration, platform line included
    result = await _send(
        hass, result, {"window": {**LIVING_ROOM, "description": "copied"}}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living Room"
    assert "platform" not in result["data"]
    assert result["data"]["description"] == "copied"
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == "on"


@pytest.mark.parametrize(
    ("window", "message"),
    [
        ({"name": "Test", "orientation": 180}, "openings"),
        (
            {
                "name": "Test",
                "orientation": 180,
                "openings": [
                    {
                        "azimuth": 120,
                        "above": [
                            {"azimuth": 150, "elevation": 5},
                            {"azimuth": 150, "elevation": 9},
                        ],
                    },
                    {"azimuth": 240},
                ],
            },
            "same azimuth",
        ),
        (
            {
                "name": "Test",
                "orientation": 0,
                "openings": [{"azimuth": -90}, {"azimuth": 300}],
            },
            "more than 360",
        ),
        (
            {
                "name": "Test",
                "orientation": 0,
                "openings": [{"azimuth": 700}, {"azimuth": 750}],
            },
            "720",
        ),
        (
            {
                "name": "Test",
                "orientation": 180,
                "openings": [
                    {"azimuth": 120, "relative_azimuth": -60},
                    {"azimuth": 240},
                ],
            },
            "exclusion",
        ),
        (
            {
                "name": "Test",
                "orientation": 180,
                "openings": [{"relative_azimuth": -200}, {"azimuth": 240}],
            },
            "-180",
        ),
        (
            {
                "name": "Test",
                "orientation": 180,
                "openings": [{"note": "no azimuth"}, {"azimuth": 240}],
            },
            "relative_azimuth",
        ),
        (
            {
                "name": "Test",
                "orientation": 180,
                "openings": [
                    {
                        "azimuth": 120,
                        "below": [
                            {"relative_azimuth": 0, "elevation": 50},
                            {"elevation": 40},
                        ],
                    },
                    {"azimuth": 240},
                ],
            },
            "openings[0].below",
        ),
        (["not", "a", "window"], "expected"),
    ],
)
async def test_invalid_yaml_window(hass: HomeAssistant, window, message: str) -> None:
    """An invalid window keeps the form open, with the reason, and the input."""
    result = await _start(hass, "yaml")
    result = await _send(hass, result, {"window": window})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_window"}
    assert message in result["description_placeholders"]["details"]
    [field] = result["data_schema"].schema
    assert field.default() == window


async def test_yaml_name_used_twice_aborts(hass: HomeAssistant) -> None:
    """A window entered as YAML can't reuse an existing name either."""
    MockConfigEntry(domain=DOMAIN, unique_id="sun_exposure_Living Room").add_to_hass(
        hass
    )
    result = await _start(hass, "yaml")
    result = await _send(hass, result, {"window": LIVING_ROOM})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("starts", [(-90, 90), (270, 450)])
async def test_yaml_window_facing_north(hass: HomeAssistant, starts) -> None:
    """A window facing north, its view across 0°, is accepted as written."""
    window = {
        "name": "North",
        "orientation": 0,
        "openings": [{"azimuth": starts[0]}, {"azimuth": starts[1]}],
    }
    result = await _start(hass, "yaml")
    result = await _send(hass, result, {"window": window})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [o["azimuth"] for o in result["data"]["openings"]] == list(starts)


async def test_relative_azimuths_are_stored_as_written(hass: HomeAssistant) -> None:
    """Relative azimuths stay relative, in the entry and in the options form."""
    entry = await _add_living_room(hass)
    window = {k: v for k, v in LIVING_ROOM_RELATIVE.items() if k != "platform"}

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"orientation": 180, "openings": window["openings"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["openings"] == window["openings"]
    assert "azimuth" not in entry.options["openings"][0]
    assert hass.states.get(ENTITY_ID).state == "on"

    # The form shows them as stored, for the next edit.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    [openings] = [k for k in result["data_schema"].schema if k == "openings"]
    assert openings.default() == window["openings"]


async def test_quick_start(hass: HomeAssistant) -> None:
    """The quick start creates the crude window from a name and orientation."""
    result = await _start(hass, "quick_start")
    assert result["step_id"] == "quick_start"
    result = await _send(
        hass,
        result,
        {"name": " Living Room ", "orientation": 180, "description": "  "},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living Room"
    assert result["data"] == {
        "name": "Living Room",
        "orientation": 180.0,
        "openings": config_flow.QUICK_START_OPENINGS,
    }
    await hass.async_block_till_done()
    # The winter-morning sun is within 100° to 260°, between 10° and 80°.
    assert hass.states.get(ENTITY_ID).state == "on"

    # A second window with the same name is refused.
    result = await _start(hass, "quick_start")
    result = await _send(hass, result, {"name": "Living Room", "orientation": 90})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
