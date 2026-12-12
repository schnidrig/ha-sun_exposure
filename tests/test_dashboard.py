"""Tests for serving the overview dashboard's strategy."""

from http import HTTPStatus

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.dashboard import FRONTEND_URL, STRATEGY_URL
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_serves_the_dashboard_strategy(hass: HomeAssistant, hass_client) -> None:
    """The integration serves the strategy's JavaScript."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    response = await client.get(STRATEGY_URL)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.content_type
    text = await response.text()
    assert "ll-strategy-dashboard-sun-exposure" in text
    # Other dashboards (shade_control's) call it
    assert "static windowEntities(entityId, entities, hass)" in text


async def test_serves_the_shared_part_and_the_cards(
    hass: HomeAssistant, hass_client
) -> None:
    """The strategy loads the shared part and the window card from the same folder."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    strategy = await (await client.get(STRATEGY_URL)).text()
    for name, defines in (
        ("sun-exposure-common.js", "export function windowOf("),
        ("sun-exposure-window-card.js", '"sun-exposure-window-card"'),
    ):
        assert f"./{name}" in strategy
        response = await client.get(f"{FRONTEND_URL}/{name}")
        assert response.status == HTTPStatus.OK
        assert "javascript" in response.content_type
        assert defines in await response.text()
