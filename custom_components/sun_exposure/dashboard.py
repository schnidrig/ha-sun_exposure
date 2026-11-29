"""The overview dashboard: serve its strategy and load it in the frontend.

The dashboard itself is generated in the browser, by
frontend/sun-exposure-strategy.js. Users don't need to add it as a dashboard
resource.
"""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

FILENAME = "sun-exposure-strategy.js"
STRATEGY_PATH = Path(__file__).parent / "frontend" / FILENAME
STRATEGY_URL = f"/{DOMAIN}/{FILENAME}"


async def async_register_strategy(hass: HomeAssistant) -> None:
    """Serve the dashboard strategy, and load it with the frontend."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STRATEGY_URL, str(STRATEGY_PATH), cache_headers=False)]
    )
    # Without the frontend (as in a headless setup) there's nothing to load it
    if "frontend" in hass.config.components:
        integration = await async_get_integration(hass, DOMAIN)
        # The version makes browsers fetch the file again after an update
        add_extra_js_url(hass, f"{STRATEGY_URL}?v={integration.version}")
