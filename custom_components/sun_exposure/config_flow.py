"""Config flow for the sun_exposure integration: add a window in the UI.

Adding a window starts with a choice (user): step by step, or the whole
window as YAML in one editor field (yaml), in the same format as YAML
configuration. Step by step walks through the view from left to right, one
opening at a time, the same way the README describes it:

    guided       name, orientation, and the azimuth where the view starts
    opening      what blocks the sun in this opening, from below and above
    above_<shape>, below_<shape>
                 the points of each obstacle; one step per limit and shape, so
                 each dialog can say exactly what to enter
    next         menu: add the next opening, or finish
    add_opening  the azimuth where the next opening starts -> back to opening
    finish       the azimuth where the view ends -> create the entry

Each limit is checked as soon as it's entered, so a mistake shows up on the
step where it was made. The finished window is validated with the same schema
as YAML (schema.py) and stored in the entry in the same shape as YAML.

The import step takes a window configured in YAML (see
binary_sensor.async_setup_platform) and creates its entry in one go.

The options flow edits an existing window: the orientation, and the openings
in Home Assistant's YAML editor field.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME, CONF_PLATFORM
from homeassistant.core import callback
from homeassistant.helpers.selector import (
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

from .const import (
    CONF_ABOVE,
    CONF_ANGLE,
    CONF_AZIMUTH,
    CONF_BELOW,
    CONF_DESCRIPTION,
    CONF_ELEVATION,
    CONF_NOTE,
    CONF_OPENINGS,
    CONF_ORIENTATION,
    DOMAIN,
)
from .exposure import make_limit
from .schema import WINDOW_SCHEMA

# Second point of an inclined edge; in the stored config it's simply the
# second entry of the limit's list of points.
CONF_AZIMUTH_2 = "azimuth_2"
CONF_ELEVATION_2 = "elevation_2"
CONF_NOTE_2 = "note_2"

# The shapes a limit can have, as offered in the opening step. The labels are
# in translations/en.json under selector.limit_shape.
SHAPE_NONE = "none"
SHAPE_HORIZON = "horizon"
SHAPE_HORIZONTAL = "horizontal"
SHAPE_INCLINED_POINTS = "inclined_points"
SHAPE_INCLINED_ANGLE = "inclined_angle"
SHAPES = [
    SHAPE_NONE,
    SHAPE_HORIZON,
    SHAPE_HORIZONTAL,
    SHAPE_INCLINED_POINTS,
    SHAPE_INCLINED_ANGLE,
]


def _degrees(minimum: float, maximum: float) -> NumberSelector:
    """A number field for an angle in degrees."""
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=0.01,
            unit_of_measurement="°",
            mode=NumberSelectorMode.BOX,
        )
    )


AZIMUTH = _degrees(0, 360)
ELEVATION = _degrees(-10, 90)
ANGLE = _degrees(-89, 89)

# Free text (window description, notes), as a multi-line text box
TEXT = TextSelector(TextSelectorConfig(multiline=True))

SHAPE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=SHAPES,
        translation_key="limit_shape",
        mode=SelectSelectorMode.LIST,
    )
)


def _limit_schema(shape: str, start: float) -> vol.Schema:
    """The fields to ask for, for a limit of the given shape.

    Points default to a little after the start of the opening, at the horizon,
    so the fields begin with plausible values instead of the selectors'
    minimum. Not the start itself: openings often start exactly along the
    wall (90° from the orientation), where a single point can't define an edge.
    """
    first, second = min(start + 10, 360), min(start + 20, 360)
    fields: dict[vol.Marker, Any] = {}
    if shape != SHAPE_HORIZON:
        fields[vol.Required(CONF_AZIMUTH, default=first)] = AZIMUTH
    fields[vol.Required(CONF_ELEVATION, default=0)] = ELEVATION
    if shape == SHAPE_INCLINED_ANGLE:
        fields[vol.Required(CONF_ANGLE, default=0)] = ANGLE
    fields[vol.Optional(CONF_NOTE)] = TEXT
    if shape == SHAPE_INCLINED_POINTS:
        fields[vol.Required(CONF_AZIMUTH_2, default=second)] = AZIMUTH
        fields[vol.Required(CONF_ELEVATION_2, default=0)] = ELEVATION
        fields[vol.Optional(CONF_NOTE_2)] = TEXT
    return vol.Schema(fields)


def _with_note(target: dict[str, Any], note: str | None) -> dict[str, Any]:
    """Add a note to a point or opening, unless it's empty."""
    if note and note.strip():
        target[CONF_NOTE] = note.strip()
    return target


def _points(shape: str, user_input: dict[str, Any]) -> list[dict[str, float]]:
    """Turn the form fields of a limit into its list of points."""
    first: dict[str, Any] = {CONF_ELEVATION: float(user_input[CONF_ELEVATION])}
    if shape != SHAPE_HORIZON:
        first = {CONF_AZIMUTH: float(user_input[CONF_AZIMUTH]), **first}
    if shape == SHAPE_INCLINED_ANGLE:
        first[CONF_ANGLE] = float(user_input[CONF_ANGLE])
    _with_note(first, user_input.get(CONF_NOTE))
    if shape != SHAPE_INCLINED_POINTS:
        return [first]
    second = {
        CONF_AZIMUTH: float(user_input[CONF_AZIMUTH_2]),
        CONF_ELEVATION: float(user_input[CONF_ELEVATION_2]),
    }
    return [first, _with_note(second, user_input.get(CONF_NOTE_2))]


# Prefilled in the YAML step, to show the format
YAML_EXAMPLE: dict[str, Any] = {
    CONF_NAME: "Living Room",
    CONF_ORIENTATION: 180,
    CONF_DESCRIPTION: "Front window, facing the street",
    CONF_OPENINGS: [
        {
            CONF_AZIMUTH: 120,
            CONF_ABOVE: [{CONF_ELEVATION: 3, CONF_NOTE: "forest far away"}],
            CONF_BELOW: [{CONF_AZIMUTH: 180, CONF_ELEVATION: 50, CONF_NOTE: "balcony"}],
        },
        {CONF_AZIMUTH: 240},
    ],
}
CONF_WINDOW = "window"


class SunExposureConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a window, step by step or as YAML."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with an empty window."""
        self._name = ""
        self._description = ""
        self._orientation = 0.0
        self._openings: list[dict[str, Any]] = []  # finished openings
        self._current: dict[str, Any] = {}  # the opening being entered
        self._shapes: dict[str, str] = {}  # shape of its above/below limit
        self._pending: list[str] = []  # its limits still to enter

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SunExposureOptionsFlow:
        """Edit an existing window."""
        return SunExposureOptionsFlow()

    def _placeholders(self) -> dict[str, str]:
        """Values for {number} and {start} in the step texts."""
        return {
            "number": str(len(self._openings) + 1),
            "start": f"{self._current.get(CONF_AZIMUTH, 0):g}",
        }

    def _last_start(self) -> float:
        return float(self._openings[-1][CONF_AZIMUTH])

    def _suggest_next(self) -> float:
        """Default for the next azimuth: a bit after the last opening's start."""
        return min(self._last_start() + 10, 360)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose: step by step, or the whole window as YAML."""
        return self.async_show_menu(step_id="user", menu_options=["guided", "yaml"])

    async def async_step_yaml(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The whole window in one editor field, validated like YAML config."""
        errors: dict[str, str] = {}
        details = ""
        window_input: Any = YAML_EXAMPLE
        if user_input is not None:
            window_input = user_input[CONF_WINDOW]
            try:
                if not isinstance(window_input, dict):
                    raise vol.Invalid("expected the keys name, orientation, openings")
                # A block copied from YAML configuration may still have this.
                window_input = {
                    k: v for k, v in window_input.items() if k != CONF_PLATFORM
                }
                window = WINDOW_SCHEMA(window_input)
            except vol.Invalid as err:
                errors["base"] = "invalid_window"
                details = str(err)
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{window[CONF_NAME]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=window[CONF_NAME], data=window)

        return self.async_show_form(
            step_id="yaml",
            data_schema=vol.Schema(
                {vol.Required(CONF_WINDOW, default=window_input): ObjectSelector()}
            ),
            errors=errors,
            description_placeholders={"details": details},
        )

    async def async_step_guided(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name, orientation, and where the view starts."""
        if user_input is not None:
            self._name = user_input[CONF_NAME].strip()
            # Same format as the unique ID of the sensor, so a name can only
            # be used once (and matches a YAML sensor of the same name).
            await self.async_set_unique_id(f"{DOMAIN}_{self._name}")
            self._abort_if_unique_id_configured()
            self._orientation = float(user_input[CONF_ORIENTATION])
            self._description = user_input.get(CONF_DESCRIPTION, "").strip()
            self._current = {CONF_AZIMUTH: float(user_input[CONF_AZIMUTH])}
            return await self.async_step_opening()

        return self.async_show_form(
            step_id="guided",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME): TextSelector(),
                    vol.Required(CONF_ORIENTATION, default=180): AZIMUTH,
                    vol.Required(CONF_AZIMUTH, default=100): AZIMUTH,
                    vol.Optional(CONF_DESCRIPTION): TEXT,
                }
            ),
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Create the entry of a window configured in YAML.

        The YAML is already validated by the platform schema. A window with the
        same name that already has an entry (imported earlier, or added in the
        UI) is left alone.
        """
        window = WINDOW_SCHEMA(import_data)
        await self.async_set_unique_id(f"{DOMAIN}_{window[CONF_NAME]}")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=window[CONF_NAME], data=window)

    async def async_step_opening(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """What blocks the sun in the current opening."""
        if user_input is not None:
            self._shapes = {
                CONF_ABOVE: user_input[CONF_ABOVE],
                CONF_BELOW: user_input[CONF_BELOW],
            }
            _with_note(self._current, user_input.get(CONF_NOTE))
            self._pending = [
                limit for limit, shape in self._shapes.items() if shape != SHAPE_NONE
            ]
            return await self._next_limit()

        return self.async_show_form(
            step_id="opening",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ABOVE, default=SHAPE_HORIZON): SHAPE_SELECTOR,
                    vol.Required(CONF_BELOW, default=SHAPE_NONE): SHAPE_SELECTOR,
                    vol.Optional(CONF_NOTE): TEXT,
                }
            ),
            description_placeholders=self._placeholders(),
        )

    async def _next_limit(self) -> ConfigFlowResult:
        """Ask for the next limit of the opening, or finish the opening."""
        if self._pending:
            limit = self._pending[0]
            return await self._limit_step(limit, self._shapes[limit], None)
        self._openings.append(self._current)
        return await self.async_step_next()

    async def async_step_next(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Menu after an opening: add the next one, or finish the view."""
        # No placeholders: the frontend doesn't pass them to a menu's texts.
        return self.async_show_menu(
            step_id="next", menu_options=["add_opening", "finish"]
        )

    async def _limit_step(
        self, limit: str, shape: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Ask for the points of one limit, and check that they make an edge.

        Shown as step "<limit>_<shape>", e.g. "above_horizon"; the step methods
        for all combinations are added below the class.
        """
        errors: dict[str, str] = {}
        if user_input is not None:
            points = _points(shape, user_input)
            try:
                make_limit(points, self._orientation)
            except ValueError:
                # Two points fail when they don't span a plane (same azimuth).
                # One point (horizontal edge, slope) fails only along the
                # wall, 90° from the orientation, or straight overhead.
                errors["base"] = (
                    "invalid_edge"
                    if shape == SHAPE_INCLINED_POINTS
                    else "point_along_wall"
                )
            else:
                self._current[limit] = points
                self._pending.pop(0)
                return await self._next_limit()

        return self.async_show_form(
            step_id=f"{limit}_{shape}",
            data_schema=_limit_schema(shape, float(self._current[CONF_AZIMUTH])),
            errors=errors,
            description_placeholders=self._placeholders(),
        )

    async def async_step_add_opening(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Where the next opening starts."""
        errors: dict[str, str] = {}
        if user_input is not None:
            start = float(user_input[CONF_AZIMUTH])
            if start <= self._last_start():
                errors["base"] = "azimuth_order"
            else:
                self._current = {CONF_AZIMUTH: start}
                return await self.async_step_opening()

        return self.async_show_form(
            step_id="add_opening",
            data_schema=vol.Schema(
                {vol.Required(CONF_AZIMUTH, default=self._suggest_next()): AZIMUTH}
            ),
            errors=errors,
            description_placeholders={"previous": f"{self._last_start():g}"},
        )

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Where the view ends; then create the window."""
        errors: dict[str, str] = {}
        if user_input is not None:
            end = float(user_input[CONF_AZIMUTH])
            if end <= self._last_start():
                errors["base"] = "azimuth_order"
            else:
                window: dict[str, Any] = {
                    CONF_NAME: self._name,
                    CONF_ORIENTATION: self._orientation,
                    CONF_OPENINGS: [*self._openings, {CONF_AZIMUTH: end}],
                }
                if self._description:
                    window[CONF_DESCRIPTION] = self._description
                window = WINDOW_SCHEMA(window)
                return self.async_create_entry(title=self._name, data=window)

        return self.async_show_form(
            step_id="finish",
            data_schema=vol.Schema(
                {vol.Required(CONF_AZIMUTH, default=self._suggest_next()): AZIMUTH}
            ),
            errors=errors,
            description_placeholders={"previous": f"{self._last_start():g}"},
        )


def _limit_step_method(limit: str, shape: str):
    """Make the step method for one limit and shape, e.g. async_step_above_horizon.

    Home Assistant calls async_step_<step_id> when a form is submitted, so every
    step ID needs a method; they all hand over to _limit_step.
    """

    async def step(
        self: SunExposureConfigFlow, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._limit_step(limit, shape, user_input)

    step.__doc__ = f"Points of the {limit!r} limit, shaped {shape!r}."
    return step


for _limit in (CONF_ABOVE, CONF_BELOW):
    for _shape in SHAPES:
        if _shape != SHAPE_NONE:
            setattr(
                SunExposureConfigFlow,
                f"async_step_{_limit}_{_shape}",
                _limit_step_method(_limit, _shape),
            )


class SunExposureOptionsFlow(OptionsFlowWithReload):
    """Edit a window: the description, the orientation, and the openings as YAML.

    The name stays fixed, because the sensor's unique ID is based on it.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the window's settings; validate and store the changes."""
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}
        details = ""
        if user_input is not None:
            description = user_input.get(CONF_DESCRIPTION, "").strip()
            try:
                window = WINDOW_SCHEMA(
                    {
                        CONF_NAME: current[CONF_NAME],
                        CONF_ORIENTATION: user_input[CONF_ORIENTATION],
                        CONF_OPENINGS: user_input[CONF_OPENINGS],
                    }
                )
            except vol.Invalid as err:
                errors["base"] = "invalid_window"
                details = str(err)
            else:
                # The description is stored even when empty, so that clearing
                # it overrides one from the config flow (in entry.data).
                return self.async_create_entry(
                    data={
                        CONF_DESCRIPTION: description,
                        CONF_ORIENTATION: window[CONF_ORIENTATION],
                        CONF_OPENINGS: window[CONF_OPENINGS],
                    }
                )
            current = {**current, **user_input}

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    # suggested_value (not default): the field can be cleared
                    vol.Optional(
                        CONF_DESCRIPTION,
                        description={
                            "suggested_value": current.get(CONF_DESCRIPTION, "")
                        },
                    ): TEXT,
                    vol.Required(
                        CONF_ORIENTATION, default=current[CONF_ORIENTATION]
                    ): AZIMUTH,
                    vol.Required(
                        CONF_OPENINGS, default=current[CONF_OPENINGS]
                    ): ObjectSelector(),
                }
            ),
            errors=errors,
            description_placeholders={"details": details},
        )
