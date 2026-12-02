"""Tests for the preview image entity."""

from datetime import timedelta
from http import HTTPStatus

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.image import REFRESH_INTERVAL
from custom_components.sun_exposure.schema import WINDOW_SCHEMA
from homeassistant.core import HomeAssistant
import homeassistant.util.dt as dt_util

from .const import LIVING_ROOM

WINDOW = WINDOW_SCHEMA({k: v for k, v in LIVING_ROOM.items() if k != "platform"})
IMAGE = "image.living_room_view"
WIDE = "image.living_room_wide_view"


async def _setup(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Living Room",
        unique_id="sun_exposure_Living Room",
        data=WINDOW,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_serves_the_view_as_svg(hass: HomeAssistant, hass_client) -> None:
    """Both images show the window's view, with the sun in it (10:00 in December)."""
    await _setup(hass)
    client = await hass_client()
    response = await client.get(f"/api/image_proxy/{IMAGE}")
    assert response.status == HTTPStatus.OK
    assert response.content_type == "image/svg+xml"
    body = await response.text()
    assert body.startswith("<svg")
    assert "Living Room: View out of the window" in body
    assert 'class="sun"' in body
    assert 'class="pathlit"' in body
    assert 'class="ypath"' in body  # the year's sun paths
    assert ">Mar · Sep</text>" in body
    assert ">12:00</text>" in body  # the sun at noon, marked on its path
    # Just the name and the time as the header, no legend or sun position
    assert ">Living Room</text>" in body
    assert ">2026-12-21 10:00</text>" in body
    assert "dashed: today's sun path" not in body
    assert "azimuth 152" not in body

    response = await client.get(f"/api/image_proxy/{WIDE}")
    assert response.status == HTTPStatus.OK
    assert "Living Room: View out of the window (wide angle)" in await response.text()


async def test_sun_moves_every_interval(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_client
) -> None:
    """Every REFRESH_INTERVAL the image changes, and shows the new time."""
    await _setup(hass)
    client = await hass_client()
    before = hass.states.get(IMAGE).state
    first = await (await client.get(f"/api/image_proxy/{IMAGE}")).text()

    later = dt_util.utcnow() + REFRESH_INTERVAL + timedelta(seconds=1)
    freezer.move_to(later)
    async_fire_time_changed(hass, later)
    await hass.async_block_till_done()

    assert hass.states.get(IMAGE).state != before
    second = await (await client.get(f"/api/image_proxy/{IMAGE}")).text()
    assert "10:00" in first
    assert "10:10" in second
