"""Tests for serving the overview dashboard's strategy."""

from http import HTTPStatus

from custom_components.sun_exposure.const import DOMAIN
from custom_components.sun_exposure.dashboard import STRATEGY_URL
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
