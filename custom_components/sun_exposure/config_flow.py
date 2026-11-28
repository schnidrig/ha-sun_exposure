"""Config flow for the sun_exposure integration.

A placeholder: it creates an empty config entry, so the integration can be
added in the UI. Asking for the window (orientation, openings) is still to do;
until then, sensors are configured in YAML.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class SunExposureConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for sun_exposure."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show an empty form, then create the entry."""
        if user_input is not None:
            return self.async_create_entry(title="Sun Exposure", data=user_input)
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
