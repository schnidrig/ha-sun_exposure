"""Tests for importing windows configured in YAML into config entries."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sun_exposure.const import DOMAIN
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component

from .const import LIVING_ROOM

# Setting up the entry loads the "sun" dependency, whose sensor platforms
# leave a polling timer behind.
pytestmark = pytest.mark.parametrize("expected_lingering_timers", [True])

UNIQUE_ID = "sun_exposure_Living Room"


async def _start_with_yaml(hass: HomeAssistant) -> None:
    hass.states.async_set("sun.sun", "above_horizon", {"azimuth": 150, "elevation": 20})
    assert await async_setup_component(
        hass, "binary_sensor", {"binary_sensor": [LIVING_ROOM]}
    )
    await hass.async_block_till_done()


@pytest.mark.usefixtures("calendar_enabled")
async def test_yaml_window_is_imported(hass: HomeAssistant) -> None:
    """A YAML window becomes a config entry with its sensor and calendar."""
    await _start_with_yaml(hass)

    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.source == SOURCE_IMPORT
    assert entry.title == "Living Room"
    assert entry.unique_id == UNIQUE_ID
    assert len(entry.data["openings"]) == len(LIVING_ROOM["openings"])

    sensor = er.async_get(hass).async_get("binary_sensor.living_room")
    assert sensor.config_entry_id == entry.entry_id
    assert sensor.unique_id == UNIQUE_ID
    assert hass.states.get("binary_sensor.living_room").state == "on"
    assert hass.states.get("calendar.living_room_sun") is not None

    assert ir.async_get(hass).async_get_issue(DOMAIN, "yaml_imported")


async def test_existing_sensor_keeps_its_entity_id(hass: HomeAssistant) -> None:
    """The sensor from YAML times is taken over, so its history stays.

    History is stored by entity ID; here the old sensor had a renamed entity
    ID, which must survive the import.
    """
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "binary_sensor", DOMAIN, UNIQUE_ID, suggested_object_id="wohnzimmer"
    )
    assert old.entity_id == "binary_sensor.wohnzimmer"
    assert old.config_entry_id is None

    await _start_with_yaml(hass)

    [entry] = hass.config_entries.async_entries(DOMAIN)
    sensor = registry.async_get("binary_sensor.wohnzimmer")
    assert sensor.id == old.id
    assert sensor.config_entry_id == entry.entry_id
    assert hass.states.get("binary_sensor.wohnzimmer").state == "on"
    assert hass.states.get("binary_sensor.living_room") is None


async def test_already_imported_window_is_left_alone(hass: HomeAssistant) -> None:
    """On later starts the YAML window exists already: no second entry."""
    MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id=UNIQUE_ID,
        data={k: v for k, v in LIVING_ROOM.items() if k != "platform"},
    ).add_to_hass(hass)

    await _start_with_yaml(hass)

    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_no_issue_without_yaml(hass: HomeAssistant) -> None:
    """Without YAML windows, there's nothing to remove and no repair issue."""
    assert await async_setup_component(hass, "binary_sensor", {"binary_sensor": []})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "yaml_imported") is None


async def test_notes_are_imported(hass: HomeAssistant) -> None:
    """Description and notes in YAML arrive in the config entry."""
    import copy

    window = copy.deepcopy(LIVING_ROOM)
    window["description"] = "Front window\nfacing the street"
    window["openings"][0]["note"] = "under the balcony"
    window["openings"][0]["above"][0]["note"] = "forest, estimated"
    hass.states.async_set("sun.sun", "above_horizon", {"azimuth": 150, "elevation": 20})
    assert await async_setup_component(
        hass, "binary_sensor", {"binary_sensor": [window]}
    )
    await hass.async_block_till_done()

    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.data["description"] == "Front window\nfacing the street"
    assert entry.data["openings"][0]["note"] == "under the balcony"
    assert entry.data["openings"][0]["above"][0]["note"] == "forest, estimated"


async def test_calendar_is_disabled_by_default(hass: HomeAssistant) -> None:
    """New calendars start disabled and aren't added (so compute nothing)."""
    await _start_with_yaml(hass)
    calendar = er.async_get(hass).async_get("calendar.living_room_sun")
    assert calendar.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get("calendar.living_room_sun") is None
