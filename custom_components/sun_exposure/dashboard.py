"""The overview dashboard: serve its strategy and cards, and load them in the frontend.

The dashboard itself is generated in the browser, by
frontend/sun-exposure-strategy.js, which loads the shared part and the cards
from the same folder. Users don't need to add them as dashboard resources,
also not for the cards on their own dashboards.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

FILENAME = "sun-exposure-strategy.js"
FRONTEND_PATH = Path(__file__).parent / "frontend"
FRONTEND_URL = f"/{DOMAIN}"
STRATEGY_URL = f"{FRONTEND_URL}/{FILENAME}"


async def async_register_strategy(hass: HomeAssistant) -> None:
    """Serve the frontend folder, and load the strategy with the frontend."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(FRONTEND_PATH), cache_headers=False)]
    )
    # Without the frontend (as in a headless setup) there's nothing to load it
    if "frontend" in hass.config.components:
        # The files' hash makes browsers fetch them again after an update,
        # also when it doesn't change the manifest's version (an install
        # from a branch); the strategy passes it on to the files it loads
        version = await hass.async_add_executor_job(_files_hash)
        add_extra_js_url(hass, f"{STRATEGY_URL}?v={version}")


def _files_hash() -> str:
    """A short hash of the frontend files' contents."""
    digest = hashlib.sha256()
    for path in sorted(FRONTEND_PATH.glob("*.js")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]
