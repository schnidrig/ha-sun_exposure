"""Tests for the device that groups a window's entities."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.schema import WINDOW_SCHEMA
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import LIVING_ROOM

WINDOW = WINDOW_SCHEMA({k: v for k, v in LIVING_ROOM.items() if k != "platform"})

# Entity ID and friendly name of each entity, the same as before devices
ENTITIES = {
    "binary_sensor.living_room": "Living Room",
    "calendar.living_room_sun": "Living Room Sun",
    "image.living_room_view": "Living Room View",
    "image.living_room_wide_view": "Living Room Wide view",
    "sensor.living_room_next_sunlit": "Living Room Next sunlit",
    "sensor.living_room_sunlit_until": "Living Room Sunlit until",
    "sensor.living_room_sunlit_today": "Living Room Sunlit today",
    "sensor.living_room_sunlit_tomorrow": "Living Room Sunlit tomorrow",
}


async def test_one_device_per_window(
    hass: HomeAssistant,
    calendar_enabled: None,
    forecast_sensors_enabled: None,
) -> None:
    """All entities of a window belong to one device named after it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id="sun_exposure_Living Room",
        data=WINDOW,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 1
    device = devices[0]
    assert device.name == "Living Room"
    assert device.entry_type is dr.DeviceEntryType.SERVICE

    registry = er.async_get(hass)
    entities = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert {e.entity_id for e in entities} == set(ENTITIES)
    assert {e.device_id for e in entities} == {device.id}
    for entity_id, name in ENTITIES.items():
        assert hass.states.get(entity_id).attributes["friendly_name"] == name
