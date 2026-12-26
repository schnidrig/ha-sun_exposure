"""The forms of the awnings add-on: facades, areas, awnings, and the
position of a window under an awning.

Mixed into the config flow (adding them, from the menu item "Awnings") and
the options flow (editing them). The window's own forms only get a
collapsed Position section, and only once a facade exists, so users without
awnings never see any of it.

Names are fixed once added (other entries refer to them), as for windows.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.binary_sensor import DOMAIN as BINARY_SENSOR_DOMAIN
from homeassistant.components.cover import DOMAIN as COVER_DOMAIN
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    ObjectSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .awning_manager import entry_config
from .const import (
    CONF_AREAS,
    CONF_CORNERS,
    CONF_COVER,
    CONF_DESCRIPTION,
    CONF_EDGE,
    CONF_FACADE,
    CONF_GLASS_WIDTH,
    CONF_HEIGHT,
    CONF_KIND,
    CONF_LEVEL,
    CONF_MOUNT_HEIGHT,
    CONF_OFFSET,
    CONF_OPENINGS,
    CONF_ORIENTATION,
    CONF_OUT,
    CONF_PLACED,
    CONF_POSITION,
    CONF_SETBACK,
    CONF_SUNSHINE,
    CONF_VALANCE_COVER,
    CONF_VALANCE_DROP,
    CONF_VALANCE_HEIGHT,
    CONF_WIDTH,
    CONF_WINDOWS,
    DOMAIN,
    KIND_AREA,
    KIND_AWNING,
    KIND_FACADE,
    SETTING_ACTIVE,
    SETTING_MIN_GAIN,
    SETTING_REQUIRED_SHADE,
    SETTING_VALANCE_STRATEGY,
)
from .schema import AREA_SCHEMA, AWNING_SCHEMA, FACADE_SCHEMA, is_kind, is_window

# Linked from the add-on's forms
AWNINGS_URL = "https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/awnings.md"

SECTION_POSITION = "position_section"
SECTION_RECTANGLE = "rectangle"
SECTION_PLACED = "placed_section"
SECTION_VALANCE = "valance"
CONF_RECT_WIDTH = "rect_width"
CONF_RECT_DEPTH = "rect_depth"

# Settings kept in an entry's options beside the description
SETTINGS = (
    SETTING_REQUIRED_SHADE,
    SETTING_ACTIVE,
    SETTING_VALANCE_STRATEGY,
    SETTING_MIN_GAIN,
)


def _metres(minimum: float, maximum: float) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=0.01,
            unit_of_measurement="m",
            mode=NumberSelectorMode.BOX,
        )
    )


DISTANCE = _metres(-500, 500)
LEVEL = _metres(-50, 200)
SIZE = _metres(0, 50)
AZIMUTH = NumberSelector(
    NumberSelectorConfig(
        min=0, max=360, step=0.1, unit_of_measurement="°", mode=NumberSelectorMode.BOX
    )
)
TEXT = TextSelector(TextSelectorConfig(multiline=True))
COVER = EntitySelector(EntitySelectorConfig(domain=COVER_DOMAIN))
BINARY_SENSOR = EntitySelector(EntitySelectorConfig(domain=BINARY_SENSOR_DOMAIN))

EDGE_EXAMPLE = [{"position": 100, CONF_OUT: 3.0, CONF_HEIGHT: 2.0}]


def names(hass: HomeAssistant, test) -> list[str]:
    """The names of this integration's entries that pass a test, sorted."""
    return sorted(
        entry_config(entry)[CONF_NAME]
        for entry in hass.config_entries.async_entries(DOMAIN)
        if test(entry_config(entry)) and CONF_NAME in entry_config(entry)
    )


def facade_names(hass: HomeAssistant) -> list[str]:
    """The facades' names."""
    return names(hass, lambda c: is_kind(c, KIND_FACADE))


def _choose(options: list[str], multiple: bool = False) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=options, multiple=multiple, mode=SelectSelectorMode.DROPDOWN
        )
    )


def _suggested(current: dict[str, Any], key: str) -> dict[str, Any]:
    """Prefill a field without making it required to keep."""
    value = current.get(key)
    return {"suggested_value": value} if value not in (None, "") else {}


def _strip(text: Any) -> str:
    return str(text or "").strip()


# --- a window's position -----------------------------------------------------


def position_section(hass: HomeAssistant, current: dict[str, Any]) -> dict:
    """The window form's Position section (only once a facade exists)."""
    facades = facade_names(hass)
    if not facades:
        return {}
    position = current.get(CONF_POSITION) or {}
    values = {**position, CONF_GLASS_WIDTH: current.get(CONF_GLASS_WIDTH)}
    return {
        vol.Optional(SECTION_POSITION): section(
            vol.Schema(
                {
                    vol.Optional(
                        CONF_FACADE, description=_suggested(values, CONF_FACADE)
                    ): _choose(facades),
                    vol.Optional(
                        CONF_OFFSET, description=_suggested(values, CONF_OFFSET)
                    ): DISTANCE,
                    vol.Optional(
                        CONF_SETBACK, description=_suggested(values, CONF_SETBACK)
                    ): _metres(0, 3),
                    vol.Optional(
                        CONF_LEVEL, description=_suggested(values, CONF_LEVEL)
                    ): LEVEL,
                    vol.Optional(
                        CONF_GLASS_WIDTH,
                        description=_suggested(values, CONF_GLASS_WIDTH),
                    ): _metres(0, 20),
                }
            ),
            {"collapsed": not position},
        )
    }


def position_input(user_input: dict[str, Any], current: dict[str, Any]) -> dict:
    """The window's position and glass width from the form (None: cleared).

    Without the section (no facades yet), whatever the window had stays.
    """
    if SECTION_POSITION not in user_input:
        return {
            CONF_POSITION: current.get(CONF_POSITION),
            CONF_GLASS_WIDTH: current.get(CONF_GLASS_WIDTH),
        }
    values = user_input[SECTION_POSITION] or {}
    position = None
    if values.get(CONF_FACADE) and values.get(CONF_OFFSET) is not None:
        position = {
            CONF_FACADE: values[CONF_FACADE],
            CONF_OFFSET: values[CONF_OFFSET],
            CONF_SETBACK: values.get(CONF_SETBACK) or 0.0,
            CONF_LEVEL: values.get(CONF_LEVEL) or 0.0,
        }
    return {
        CONF_POSITION: position,
        CONF_GLASS_WIDTH: values.get(CONF_GLASS_WIDTH),
    }


# --- the forms ---------------------------------------------------------------


def facade_schema(
    hass: HomeAssistant, current: dict[str, Any], adding: bool
) -> vol.Schema:
    """The facade form. Placing it on another facade is offered once there
    is another one."""
    placed = current.get(CONF_PLACED) or {}
    others = [name for name in facade_names(hass) if name != current.get(CONF_NAME)]
    fields: dict = {}
    if adding:
        fields[vol.Required(CONF_NAME, description=_suggested(current, CONF_NAME))] = (
            TextSelector()
        )
    fields[
        vol.Required(CONF_ORIENTATION, default=current.get(CONF_ORIENTATION, 180))
    ] = AZIMUTH
    if others:
        fields[vol.Optional(SECTION_PLACED)] = section(
            vol.Schema(
                {
                    vol.Optional(
                        CONF_FACADE, description=_suggested(placed, CONF_FACADE)
                    ): _choose(others),
                    vol.Optional(
                        CONF_OFFSET, description=_suggested(placed, CONF_OFFSET)
                    ): DISTANCE,
                    vol.Optional(
                        CONF_OUT, description=_suggested(placed, CONF_OUT)
                    ): DISTANCE,
                }
            ),
            {"collapsed": not placed},
        )
    fields.update(
        {
            vol.Optional(
                CONF_DESCRIPTION, description=_suggested(current, CONF_DESCRIPTION)
            ): TEXT,
        }
    )
    return vol.Schema(fields)


def facade_input(name: str, user_input: dict[str, Any]) -> dict[str, Any]:
    """A facade from its form (raises vol.Invalid)."""
    placed = user_input.get(SECTION_PLACED) or {}
    facade: dict[str, Any] = {
        CONF_KIND: KIND_FACADE,
        CONF_NAME: name,
        CONF_ORIENTATION: user_input[CONF_ORIENTATION],
        CONF_PLACED: (
            {
                CONF_FACADE: placed[CONF_FACADE],
                CONF_OFFSET: placed.get(CONF_OFFSET) or 0.0,
                CONF_OUT: placed.get(CONF_OUT) or 0.0,
            }
            if placed.get(CONF_FACADE)
            else None
        ),
        CONF_DESCRIPTION: _strip(user_input.get(CONF_DESCRIPTION)),
    }
    return FACADE_SCHEMA(facade)


def check_facade_place(hass: HomeAssistant, facade: dict[str, Any]) -> None:
    """Refuse a facade placed in a loop: on one that is (through others)
    placed on it (raises vol.Invalid)."""
    placed_on = {
        config[CONF_NAME]: (config.get(CONF_PLACED) or {}).get(CONF_FACADE)
        for entry in hass.config_entries.async_entries(DOMAIN)
        if is_kind(config := entry_config(entry), KIND_FACADE)
    }
    name = facade[CONF_NAME]
    placed_on[name] = (facade.get(CONF_PLACED) or {}).get(CONF_FACADE)
    chain = [name]
    while (base := placed_on.get(chain[-1])) is not None:
        if base == name:
            raise vol.Invalid(
                "the facades are placed on each other in a loop: "
                + " → ".join([*chain, name])
            )
        if base in chain:
            return  # a loop elsewhere, refused when it was made
        chain.append(base)


def area_schema(
    hass: HomeAssistant, current: dict[str, Any], adding: bool
) -> vol.Schema:
    """The area form."""
    fields: dict = {}
    if adding:
        fields[vol.Required(CONF_NAME, description=_suggested(current, CONF_NAME))] = (
            TextSelector()
        )
    fields.update(
        {
            vol.Required(
                CONF_FACADE, description=_suggested(current, CONF_FACADE)
            ): _choose(facade_names(hass)),
            vol.Required(CONF_LEVEL, default=current.get(CONF_LEVEL, 0.0)): LEVEL,
            vol.Required(CONF_HEIGHT, default=current.get(CONF_HEIGHT, 0.0)): _metres(
                0, 10
            ),
            vol.Optional(SECTION_RECTANGLE): section(
                vol.Schema(
                    {
                        vol.Optional(CONF_OFFSET): DISTANCE,
                        vol.Optional(CONF_OUT): DISTANCE,
                        vol.Optional(CONF_RECT_WIDTH): SIZE,
                        vol.Optional(CONF_RECT_DEPTH): SIZE,
                    }
                ),
                {"collapsed": bool(current.get(CONF_CORNERS))},
            ),
            vol.Optional(
                CONF_CORNERS, description=_suggested(current, CONF_CORNERS)
            ): ObjectSelector(),
            vol.Optional(
                CONF_OPENINGS, description=_suggested(current, CONF_OPENINGS)
            ): ObjectSelector(),
            vol.Optional(
                CONF_SUNSHINE, description=_suggested(current, CONF_SUNSHINE)
            ): BINARY_SENSOR,
            vol.Optional(
                CONF_DESCRIPTION, description=_suggested(current, CONF_DESCRIPTION)
            ): TEXT,
        }
    )
    return vol.Schema(fields)


def area_input(name: str, user_input: dict[str, Any]) -> dict[str, Any]:
    """An area from its form (raises vol.Invalid). Corners as given, or
    from the rectangle: `offset` its centre along the facade, `out` its
    near side, then its width and depth."""
    corners = user_input.get(CONF_CORNERS)
    rectangle = user_input.get(SECTION_RECTANGLE) or {}
    if not corners:
        keys = (CONF_OFFSET, CONF_OUT, CONF_RECT_WIDTH, CONF_RECT_DEPTH)
        if any(rectangle.get(key) is None for key in keys):
            raise vol.Invalid(
                "give the corners, or the rectangle's offset, out, width and depth"
            )
        offset, out = rectangle[CONF_OFFSET], rectangle[CONF_OUT]
        width, depth = rectangle[CONF_RECT_WIDTH], rectangle[CONF_RECT_DEPTH]
        corners = [
            {CONF_OFFSET: offset - width / 2, CONF_OUT: out},
            {CONF_OFFSET: offset + width / 2, CONF_OUT: out},
            {CONF_OFFSET: offset + width / 2, CONF_OUT: out + depth},
            {CONF_OFFSET: offset - width / 2, CONF_OUT: out + depth},
        ]
    area: dict[str, Any] = {
        CONF_KIND: KIND_AREA,
        CONF_NAME: name,
        CONF_FACADE: user_input[CONF_FACADE],
        CONF_LEVEL: user_input.get(CONF_LEVEL) or 0.0,
        CONF_HEIGHT: user_input.get(CONF_HEIGHT) or 0.0,
        CONF_CORNERS: corners,
        # Stored even when cleared, to override what the config flow stored
        CONF_SUNSHINE: user_input.get(CONF_SUNSHINE) or "",
        CONF_DESCRIPTION: _strip(user_input.get(CONF_DESCRIPTION)),
    }
    if user_input.get(CONF_OPENINGS):
        area[CONF_OPENINGS] = user_input[CONF_OPENINGS]
    return AREA_SCHEMA(area)


def awning_schema(
    hass: HomeAssistant, current: dict[str, Any], adding: bool
) -> vol.Schema:
    """The awning form."""
    windows = names(hass, lambda c: is_window(c) and c.get(CONF_POSITION) is not None)
    areas = names(hass, lambda c: is_kind(c, KIND_AREA))
    fields: dict = {}
    if adding:
        fields[vol.Required(CONF_NAME, description=_suggested(current, CONF_NAME))] = (
            TextSelector()
        )
    fields.update(
        {
            vol.Required(
                CONF_FACADE, description=_suggested(current, CONF_FACADE)
            ): _choose(facade_names(hass)),
            vol.Required(CONF_OFFSET, default=current.get(CONF_OFFSET, 0.0)): DISTANCE,
            vol.Required(CONF_LEVEL, default=current.get(CONF_LEVEL, 0.0)): LEVEL,
            vol.Required(CONF_WIDTH, description=_suggested(current, CONF_WIDTH)): SIZE,
            vol.Required(
                CONF_MOUNT_HEIGHT, description=_suggested(current, CONF_MOUNT_HEIGHT)
            ): _metres(0, 20),
            vol.Required(
                CONF_VALANCE_HEIGHT, default=current.get(CONF_VALANCE_HEIGHT, 0.2)
            ): _metres(0, 2),
            vol.Required(
                CONF_EDGE, default=current.get(CONF_EDGE, EDGE_EXAMPLE)
            ): ObjectSelector(),
            vol.Optional(CONF_WINDOWS, default=current.get(CONF_WINDOWS, [])): _choose(
                sorted({*windows, *current.get(CONF_WINDOWS, [])}), True
            ),
            vol.Optional(CONF_AREAS, default=current.get(CONF_AREAS, [])): _choose(
                sorted({*areas, *current.get(CONF_AREAS, [])}), True
            ),
            vol.Optional(
                CONF_COVER, description=_suggested(current, CONF_COVER)
            ): COVER,
            vol.Optional(
                CONF_SUNSHINE, description=_suggested(current, CONF_SUNSHINE)
            ): BINARY_SENSOR,
            vol.Optional(SECTION_VALANCE): section(
                vol.Schema(
                    {
                        vol.Optional(
                            CONF_VALANCE_COVER,
                            description=_suggested(current, CONF_VALANCE_COVER),
                        ): COVER,
                        vol.Optional(
                            CONF_VALANCE_DROP,
                            description=_suggested(current, CONF_VALANCE_DROP),
                        ): _metres(0, 5),
                    }
                ),
                {"collapsed": not current.get(CONF_VALANCE_COVER)},
            ),
            vol.Optional(
                CONF_DESCRIPTION, description=_suggested(current, CONF_DESCRIPTION)
            ): TEXT,
        }
    )
    return vol.Schema(fields)


def awning_input(name: str, user_input: dict[str, Any]) -> dict[str, Any]:
    """An awning from its form (raises vol.Invalid)."""
    valance = user_input.get(SECTION_VALANCE) or {}
    awning: dict[str, Any] = {
        CONF_KIND: KIND_AWNING,
        CONF_NAME: name,
        CONF_FACADE: user_input[CONF_FACADE],
        CONF_OFFSET: user_input[CONF_OFFSET],
        CONF_LEVEL: user_input.get(CONF_LEVEL) or 0.0,
        CONF_WIDTH: user_input[CONF_WIDTH],
        CONF_MOUNT_HEIGHT: user_input[CONF_MOUNT_HEIGHT],
        CONF_VALANCE_HEIGHT: user_input.get(CONF_VALANCE_HEIGHT) or 0.0,
        CONF_EDGE: user_input[CONF_EDGE],
        CONF_WINDOWS: list(user_input.get(CONF_WINDOWS) or []),
        CONF_AREAS: list(user_input.get(CONF_AREAS) or []),
        CONF_COVER: user_input.get(CONF_COVER) or "",
        CONF_SUNSHINE: user_input.get(CONF_SUNSHINE) or "",
        CONF_VALANCE_COVER: valance.get(CONF_VALANCE_COVER) or "",
        CONF_VALANCE_DROP: valance.get(CONF_VALANCE_DROP),
        CONF_DESCRIPTION: _strip(user_input.get(CONF_DESCRIPTION)),
    }
    return AWNING_SCHEMA(awning)


KINDS = {
    KIND_FACADE: (facade_schema, facade_input),
    KIND_AREA: (area_schema, area_input),
    KIND_AWNING: (awning_schema, awning_input),
}


class AwningsConfigFlowMixin:
    """Adding a facade, an area or an awning (config flow)."""

    hass: HomeAssistant

    async def async_step_awnings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Menu: what to add. Areas and awnings need a facade first."""
        options = ["add_facade"]
        if facade_names(self.hass):
            options += ["add_area", "add_awning"]
        return self.async_show_menu(step_id="awnings", menu_options=options)

    async def async_step_add_facade(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a facade."""
        return await self._add(KIND_FACADE, "add_facade", user_input)

    async def async_step_add_area(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add an area."""
        return await self._add(KIND_AREA, "add_area", user_input)

    async def async_step_add_awning(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add an awning."""
        return await self._add(KIND_AWNING, "add_awning", user_input)

    async def _add(
        self, kind: str, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        make_schema, parse = KINDS[kind]
        errors: dict[str, str] = {}
        details = ""
        current: dict[str, Any] = {}
        if user_input is not None:
            name = _strip(user_input.get(CONF_NAME))
            try:
                if not name:
                    raise vol.Invalid("give it a name")
                item = parse(name, user_input)
                if kind == KIND_FACADE:
                    check_facade_place(self.hass, item)
            except vol.Invalid as err:
                errors["base"] = "invalid_awning_part"
                details = str(err)
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{kind}_{name}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=name, data=item)
            current = {
                **user_input,
                **(user_input.get(SECTION_VALANCE) or {}),
            }
        return self.async_show_form(
            step_id=step_id,
            data_schema=make_schema(self.hass, current, True),
            errors=errors,
            description_placeholders={"details": details, "awnings_url": AWNINGS_URL},
        )


class AwningsOptionsFlowMixin:
    """Editing a facade, an area or an awning (options flow)."""

    hass: HomeAssistant
    config_entry: ConfigEntry

    async def async_step_awning_part(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the entry's facade, area or awning. The name stays."""
        current = entry_config(self.config_entry)
        kind = current[CONF_KIND]
        make_schema, parse = KINDS[kind]
        errors: dict[str, str] = {}
        details = ""
        if user_input is not None:
            try:
                item = parse(current[CONF_NAME], user_input)
                if kind == KIND_FACADE:
                    check_facade_place(self.hass, item)
            except vol.Invalid as err:
                errors["base"] = "invalid_awning_part"
                details = str(err)
            else:
                options = {
                    key: value
                    for key, value in item.items()
                    if key not in (CONF_KIND, CONF_NAME)
                }
                # Cleared fields override what the config flow stored
                for key in (CONF_PLACED, CONF_OPENINGS):
                    options.setdefault(key, None)
                options.update(
                    {
                        key: self.config_entry.options[key]
                        for key in SETTINGS
                        if key in self.config_entry.options
                    }
                )
                return self.async_create_entry(data=options)
            current = {**current, **user_input}
        return self.async_show_form(
            step_id=f"{kind}_options",
            data_schema=make_schema(self.hass, current, False),
            errors=errors,
            description_placeholders={"details": details, "awnings_url": AWNINGS_URL},
        )

    async def async_step_facade_options(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit a facade."""
        return await self.async_step_awning_part(user_input)

    async def async_step_area_options(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit an area."""
        return await self.async_step_awning_part(user_input)

    async def async_step_awning_options(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit an awning."""
        return await self.async_step_awning_part(user_input)
