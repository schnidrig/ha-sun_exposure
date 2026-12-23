"""Config flow for the sun_exposure integration: add a window in the UI.

Adding a window starts with a choice (user): a quick start, step by step,
or the whole window as YAML in one editor field (yaml), in the same format
as YAML configuration. The quick start (quick_start) asks only for the name
and orientation and creates a crude window (QUICK_START_OPENINGS), to be
improved later in the options. Step by step walks through the view from
left to right, one opening at a time, the same way
docs/describing-a-window.md describes it:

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

The options flow edits an existing window: the orientation, the openings in
Home Assistant's YAML editor field, and the sunshine sensor that the
window's Sunshine entities follow.

The menu also adds a sunshine detector (sunshine.py): its name and fallback
sensors (sunshine), then its first source, a PV string (sunshine_pv) or a
light sensor (sunshine_lux). The sources are subentries of the detector.

Users reach a detector through its entry's Configure button on the
integration page, which opens the options flow: a menu to edit the detector's
settings (the fallback sensors), add a PV string or a light sensor, edit a
source (including its thresholds, in an advanced section), or remove one. The same
can be done with the subentry flows (SourceSubentryFlow), where the frontend
shows them. Only editing a source has the fields that override its
calibration, with what the calibration found, and its thresholds: when
adding one, there's nothing calibrated yet. The thresholds aren't
calibrated.
"""

from __future__ import annotations

from copy import deepcopy
from types import MappingProxyType
from typing import Any

import voluptuous as vol

from homeassistant.components.binary_sensor import DOMAIN as BINARY_SENSOR_DOMAIN
from homeassistant.components.sensor import (
    DOMAIN as SENSOR_DOMAIN,
    SensorDeviceClass,
)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    OptionsFlowWithReload,
    SubentryFlowResult,
)
from homeassistant.const import CONF_ENTITY_ID, CONF_NAME, CONF_PLATFORM
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    ObjectSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
import homeassistant.util.dt as dt_util

from .config_flow_awnings import (
    AwningsConfigFlowMixin,
    AwningsOptionsFlowMixin,
    position_input,
    position_section,
)
from .const import (
    CONF_ABOVE,
    CONF_ANGLE,
    CONF_AZIMUTH,
    CONF_BELOW,
    CONF_DESCRIPTION,
    CONF_ELEVATION,
    CONF_FALLBACK,
    CONF_GLASS_WIDTH,
    CONF_KIND,
    CONF_LUX_FACTOR,
    CONF_MIN_DIRECT,
    CONF_MIN_DIRECT_SHARE,
    CONF_MIN_ELEVATION,
    CONF_NOTE,
    CONF_OFF_DELAY,
    CONF_OFF_INDEX,
    CONF_ON_DELAY,
    CONF_ON_INDEX,
    CONF_OPENINGS,
    CONF_ORIENTATION,
    CONF_PEAK_POWER,
    CONF_PERFORMANCE_RATIO,
    CONF_POSITION,
    CONF_RELATIVE_AZIMUTH,
    CONF_SATURATION,
    CONF_SUNSHINE,
    CONF_TILT,
    CONF_VIEW,
    DOMAIN,
    FORMAT_URL,
    KIND_SUNSHINE,
    ROOM_SETTINGS,
    SOURCE_LUX,
    SOURCE_PV,
)
from .detection import CALIBRATION_MIN_HOURS
from .exposure import make_limit
from .schema import (
    HEIGHT_KEYS,
    LUX_SCHEMA,
    PV_SCHEMA,
    SUNSHINE_OPTIONS_SCHEMA,
    SUNSHINE_SCHEMA,
    THRESHOLD_DEFAULTS,
    WINDOW_SCHEMA,
    is_sunshine,
    is_window,
    with_thresholds,
)
from .sunshine import Source, SunshineMonitor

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


# The window's heights, in the options (a collapsed section)
SECTION_HEIGHTS = "heights"
METRES = NumberSelector(
    NumberSelectorConfig(
        min=0, max=100, step=0.01, unit_of_measurement="m", mode=NumberSelectorMode.BOX
    )
)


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

TILT = _degrees(0, 90)
PEAK_POWER = NumberSelector(
    NumberSelectorConfig(
        min=0.01, step=0.01, unit_of_measurement="kWp", mode=NumberSelectorMode.BOX
    )
)
POWER_SENSOR = EntitySelector(
    EntitySelectorConfig(domain=SENSOR_DOMAIN, device_class=SensorDeviceClass.POWER)
)
LIGHT_SENSOR = EntitySelector(
    EntitySelectorConfig(
        domain=SENSOR_DOMAIN, device_class=SensorDeviceClass.ILLUMINANCE
    )
)
BINARY_SENSOR = EntitySelector(EntitySelectorConfig(domain=BINARY_SENSOR_DOMAIN))
BINARY_SENSORS = EntitySelector(
    EntitySelectorConfig(domain=BINARY_SENSOR_DOMAIN, multiple=True)
)


def _number(unit: str, minimum: float, maximum: float, step: float) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=step,
            unit_of_measurement=unit,
            mode=NumberSelectorMode.BOX,
        )
    )


CONF_ADVANCED = "advanced"  # section of the detector's options
CONF_SOURCE = "source"  # the source to edit or remove, in the options flow
CONF_COPY_VIEW = "copy_view"  # a window whose view a source copies


def _suggested(current: dict[str, Any], key: str) -> dict[str, Any]:
    """Prefill a field that can be left empty (suggested, not default)."""
    return {"suggested_value": current.get(key)}


def _window_views(hass: HomeAssistant) -> dict[str, tuple[str, dict[str, Any]]]:
    """The windows' views ({orientation, openings}), by entry ID, with titles.

    To copy one as a source's view.
    """
    views: dict[str, tuple[str, dict[str, Any]]] = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        config = {**entry.data, **entry.options}
        if not is_sunshine(config) and CONF_OPENINGS in config:
            views[entry.entry_id] = (
                entry.title,
                {
                    CONF_ORIENTATION: config[CONF_ORIENTATION],
                    CONF_OPENINGS: config[CONF_OPENINGS],
                },
            )
    return views


def _source_schema(
    kind: str,
    current: dict[str, Any],
    *,
    editing: bool = False,
    windows: dict[str, tuple[str, dict[str, Any]]] | None = None,
) -> vol.Schema:
    """The form of a source: a PV string or a light sensor, prefilled.

    When editing a source, also the fields that override its calibration,
    and its thresholds in a collapsed section. Not when adding one: there's
    no calibration to override yet, and the default thresholds suit most.
    """
    fields: dict[vol.Marker, Any] = {
        vol.Required(CONF_NAME, description=_suggested(current, CONF_NAME)): (
            TextSelector()
        ),
        vol.Required(CONF_ENTITY_ID, description=_suggested(current, CONF_ENTITY_ID)): (
            POWER_SENSOR if kind == SOURCE_PV else LIGHT_SENSOR
        ),
    }
    if kind == SOURCE_PV:
        fields.update(
            {
                vol.Required(CONF_AZIMUTH, default=current.get(CONF_AZIMUTH, 180)): (
                    AZIMUTH
                ),
                vol.Required(CONF_TILT, default=current.get(CONF_TILT, 30)): TILT,
                vol.Required(
                    CONF_PEAK_POWER, description=_suggested(current, CONF_PEAK_POWER)
                ): PEAK_POWER,
            }
        )
        if editing:
            fields[
                vol.Optional(
                    CONF_PERFORMANCE_RATIO,
                    description=_suggested(current, CONF_PERFORMANCE_RATIO),
                )
            ] = _number("%", 1, 200, 0.1)
    else:
        fields.update(
            {
                vol.Required(CONF_AZIMUTH, default=current.get(CONF_AZIMUTH, 180)): (
                    AZIMUTH
                ),
                vol.Required(CONF_TILT, default=current.get(CONF_TILT, 0)): TILT,
            }
        )
        if editing:
            fields.update(
                {
                    vol.Optional(
                        CONF_LUX_FACTOR,
                        description=_suggested(current, CONF_LUX_FACTOR),
                    ): _number("lx/(W/m²)", 0.01, 100000, 0.01),
                    vol.Optional(
                        CONF_SATURATION,
                        description=_suggested(current, CONF_SATURATION),
                    ): _number("lx", 1, 10000000, 1),
                }
            )
    # What the source sees, typed in or copied from a window
    fields[vol.Optional(CONF_VIEW, description=_suggested(current, CONF_VIEW))] = (
        ObjectSelector()
    )
    if windows:
        fields[vol.Optional(CONF_COPY_VIEW)] = SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=entry_id, label=title)
                    for entry_id, (title, _) in sorted(
                        windows.items(), key=lambda item: item[1][0]
                    )
                ],
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
    if editing:
        values = with_thresholds({**current, **current.get(CONF_ADVANCED, {})})
        fields[vol.Optional(CONF_ADVANCED)] = section(
            vol.Schema(
                {
                    vol.Required(CONF_ON_INDEX, default=values[CONF_ON_INDEX]): (
                        _number("%", 1, 200, 1)
                    ),
                    vol.Required(CONF_ON_DELAY, default=values[CONF_ON_DELAY]): (
                        _number("min", 0, 60, 0.5)
                    ),
                    vol.Required(CONF_OFF_INDEX, default=values[CONF_OFF_INDEX]): (
                        _number("%", 0, 200, 1)
                    ),
                    vol.Required(CONF_OFF_DELAY, default=values[CONF_OFF_DELAY]): (
                        _number("min", 0, 120, 0.5)
                    ),
                    vol.Required(
                        CONF_MIN_ELEVATION, default=values[CONF_MIN_ELEVATION]
                    ): _number("°", 0, 60, 0.5),
                    vol.Required(CONF_MIN_DIRECT, default=values[CONF_MIN_DIRECT]): (
                        _number("W/m²", 0, 1000, 10)
                    ),
                    vol.Required(
                        CONF_MIN_DIRECT_SHARE, default=values[CONF_MIN_DIRECT_SHARE]
                    ): _number("%", 0, 100, 1),
                }
            ),
            {"collapsed": True},
        )
    return vol.Schema(fields)


def _source_input(
    kind: str,
    user_input: dict[str, Any],
    windows: dict[str, tuple[str, dict[str, Any]]] | None = None,
) -> tuple[str, dict[str, Any]]:
    """The name and the validated data of a source, from its form.

    Raises vol.Invalid. Override fields left empty are absent: automatic.
    Thresholds are kept only where they differ from the defaults, so the
    others follow the defaults, also when those change in a later version.
    A window chosen to copy the view from replaces the view typed in (it's
    copied, not linked).
    """
    name = str(user_input.get(CONF_NAME, "")).strip()
    if not name:
        raise vol.Invalid("the name can't be empty")
    if kind == SOURCE_PV:
        keys: tuple[str, ...] = (
            CONF_ENTITY_ID,
            CONF_AZIMUTH,
            CONF_TILT,
            CONF_PEAK_POWER,
            CONF_PERFORMANCE_RATIO,
        )
        schema = PV_SCHEMA
    else:
        keys = (
            CONF_ENTITY_ID,
            CONF_AZIMUTH,
            CONF_TILT,
            CONF_LUX_FACTOR,
            CONF_SATURATION,
        )
        schema = LUX_SCHEMA
    data = {key: user_input[key] for key in keys if user_input.get(key) is not None}
    if (window := user_input.get(CONF_COPY_VIEW)) and windows and window in windows:
        data[CONF_VIEW] = windows[window][1]
    elif user_input.get(CONF_VIEW):
        data[CONF_VIEW] = user_input[CONF_VIEW]
    for key, value in user_input.get(CONF_ADVANCED, {}).items():
        if key in THRESHOLD_DEFAULTS and float(value) != THRESHOLD_DEFAULTS[key]:
            data[key] = value
    return name, schema(data)


def _source_values(subentry: ConfigSubentry) -> dict[str, Any]:
    """A source's stored data as form values (to prefill its form)."""
    return {CONF_NAME: subentry.title, **subentry.data}


def _calibration_text(kind: str, source: Source | None) -> str:
    """What the calibration found, for the form's description."""
    if source is None:
        return (
            "Once added, it calibrates itself from the sensor's history. To see"
            " what the calibration found, and to override it, open the"
            " detector's settings and choose Edit a source."
        )
    calibration = source.calibration
    if not calibration.calibrated:
        found = (
            f"not calibrated yet (it needs {CALIBRATION_MIN_HOURS} hours with"
            f" the sun well on the source, and has {calibration.hours}), so the"
            f" default is used, {_scale_text(kind, source.default_scale)}"
        )
    else:
        when = (
            f", on {dt_util.as_local(calibration.at):%Y-%m-%d %H:%M}"
            if calibration.at
            else ""
        )
        found = (
            f"{_scale_text(kind, calibration.scale)} from"
            f" {calibration.hours} hours{when}"
        )
    text = f"Calibration found: {found}."
    if kind == SOURCE_LUX:
        saturation = calibration.saturation
        text += (
            f" Saturation found: {saturation:g} lx."
            if saturation is not None
            else " No saturation found."
        )
    return text


def _validate_source(
    entry: ConfigEntry,
    kind: str,
    user_input: dict[str, Any],
    editing: ConfigSubentry | None,
    windows: dict[str, tuple[str, dict[str, Any]]] | None = None,
) -> tuple[str, dict[str, Any], dict[str, str], str]:
    """Validate a source's form for a detector: name, data, errors, details.

    Each sensor can be a source of a detector only once (the subentry's
    unique ID is its entity ID).
    """
    if editing is not None and CONF_ADVANCED not in user_input:
        # Without the thresholds section, the source keeps its thresholds.
        user_input = {**user_input, CONF_ADVANCED: with_thresholds(editing.data)}
    try:
        name, data = _source_input(kind, user_input, windows)
    except vol.Invalid as err:
        return "", {}, {"base": "invalid_source"}, str(err)
    taken = any(
        other.unique_id == data[CONF_ENTITY_ID]
        and (editing is None or other.subentry_id != editing.subentry_id)
        for other in entry.subentries.values()
    )
    if taken:
        return name, data, {CONF_ENTITY_ID: "source_configured"}, ""
    return name, data, {}, ""


def _running_source(entry: ConfigEntry, subentry: ConfigSubentry) -> Source | None:
    """The running source of a subentry, for its calibration."""
    if entry.state is not ConfigEntryState.LOADED:
        return None
    monitor: SunshineMonitor = entry.runtime_data
    return monitor.sources.get(subentry.subentry_id)


def _scale_text(kind: str, scale: float | None) -> str:
    if scale is None:
        return "none"
    if kind == SOURCE_PV:
        return f"a performance ratio of {scale * 100:.1f}%"
    return f"{scale:.1f} lx per W/m²"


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
    # As compass directions: the limits don't care about whole turns.
    first, second = (start + 10) % 360, (start + 20) % 360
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

# The quick start's crude window: everything but 10° at each edge, left and
# right, bottom and top. Relative, so it's the same for every window.
QUICK_START_OPENINGS: list[dict[str, Any]] = [
    {
        CONF_RELATIVE_AZIMUTH: -80,
        CONF_ABOVE: [{CONF_ELEVATION: 10}],
        CONF_BELOW: [{CONF_ELEVATION: 80}],
    },
    {CONF_RELATIVE_AZIMUTH: 80},
]


class SunExposureConfigFlow(AwningsConfigFlowMixin, ConfigFlow, domain=DOMAIN):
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
        # A sunshine detector being added, before its first source
        self._detector: dict[str, Any] = {}
        self._fallback: list[str] = []

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SunExposureOptionsFlow:
        """Edit an existing window."""
        return SunExposureOptionsFlow()

    def _placeholders(self) -> dict[str, str]:
        """Values for {number} and {start} in the step texts."""
        return {
            "number": str(len(self._openings) + 1),
            "start": f"{self._current.get(CONF_AZIMUTH, 0) % 360:g}",
        }

    def _last_start(self) -> float:
        return float(self._openings[-1][CONF_AZIMUTH])

    def _suggest_next(self) -> float:
        """Default for the next azimuth: a bit after the last opening's start."""
        return (self._last_start() + 10) % 360

    def _order_placeholders(self) -> dict[str, str]:
        """Values for {previous} and {first} in the texts of the next azimuth."""
        return {
            "previous": f"{self._last_start() % 360:g}",
            "first": f"{float(self._openings[0][CONF_AZIMUTH]) % 360:g}",
        }

    def _unwrap(self, azimuth: float, full_circle: bool) -> float | None:
        """The next azimuth as stored: past the last start, turning past north.

        The user enters compass directions, clockwise from the last start; one
        smaller than it (or equal) continues past north, so 330 then 20 is
        stored as 330, 380. None when that would make the view wider than a
        circle; `full_circle` allows exactly 360° (for the end of the view).
        """
        last = self._last_start()
        while azimuth <= last:
            azimuth += 360
        span = azimuth - float(self._openings[0][CONF_AZIMUTH])
        if span > 360 or (span == 360 and not full_circle):
            return None
        return azimuth

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose: quick start, step by step, or the whole window as YAML."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["quick_start", "guided", "yaml", "sunshine", "awnings"],
        )

    async def async_step_quick_start(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name and orientation; the openings are the crude default."""
        if user_input is not None:
            window: dict[str, Any] = {
                CONF_NAME: user_input[CONF_NAME].strip(),
                CONF_ORIENTATION: user_input[CONF_ORIENTATION],
                CONF_OPENINGS: deepcopy(QUICK_START_OPENINGS),
            }
            if description := user_input.get(CONF_DESCRIPTION, "").strip():
                window[CONF_DESCRIPTION] = description
            window = WINDOW_SCHEMA(window)
            await self.async_set_unique_id(f"{DOMAIN}_{window[CONF_NAME]}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=window[CONF_NAME], data=window)

        return self.async_show_form(
            step_id="quick_start",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME): TextSelector(),
                    vol.Required(CONF_ORIENTATION, default=180): AZIMUTH,
                    vol.Optional(CONF_DESCRIPTION): TEXT,
                }
            ),
            description_placeholders={"format_url": FORMAT_URL},
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """A detector's sources: PV strings and light sensors. Windows: none."""
        if not is_sunshine({**config_entry.data, **config_entry.options}):
            return {}
        return {SOURCE_PV: PvSubentryFlow, SOURCE_LUX: LuxSubentryFlow}

    async def async_step_sunshine(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """A sunshine detector: its name and fallback sensors."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                detector = SUNSHINE_SCHEMA(
                    {CONF_KIND: KIND_SUNSHINE, CONF_NAME: user_input[CONF_NAME]}
                )
            except vol.Invalid:
                errors[CONF_NAME] = "empty_name"
            else:
                if await self.async_set_unique_id(
                    f"{DOMAIN}_sunshine_{detector[CONF_NAME]}"
                ):
                    return self.async_abort(reason="sunshine_configured")
                self._detector = detector
                self._fallback = list(user_input.get(CONF_FALLBACK, []))
                return await self.async_step_sunshine_source()

        return self.async_show_form(
            step_id="sunshine",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default="Sunshine"): TextSelector(),
                    vol.Optional(CONF_FALLBACK): BINARY_SENSORS,
                }
            ),
            errors=errors,
        )

    async def async_step_sunshine_source(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Menu: the detector's first source is a PV string or a light sensor."""
        return self.async_show_menu(
            step_id="sunshine_source", menu_options=["sunshine_pv", "sunshine_lux"]
        )

    async def async_step_sunshine_pv(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The detector's first source: a PV string."""
        return await self._first_source(SOURCE_PV, "sunshine_pv", user_input)

    async def async_step_sunshine_lux(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The detector's first source: a light sensor."""
        return await self._first_source(SOURCE_LUX, "sunshine_lux", user_input)

    async def _first_source(
        self, kind: str, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Ask for the first source, then create the detector with it."""
        windows = _window_views(self.hass)
        errors: dict[str, str] = {}
        details = ""
        current: dict[str, Any] = {}
        if user_input is not None:
            try:
                name, data = _source_input(kind, user_input, windows)
            except vol.Invalid as err:
                errors["base"] = "invalid_source"
                details = str(err)
            else:
                return self.async_create_entry(
                    title=self._detector[CONF_NAME],
                    data=self._detector,
                    options=SUNSHINE_OPTIONS_SCHEMA({CONF_FALLBACK: self._fallback}),
                    subentries=[
                        {
                            "data": data,
                            "subentry_type": kind,
                            "title": name,
                            "unique_id": data[CONF_ENTITY_ID],
                        }
                    ],
                )
            current = user_input
        return self.async_show_form(
            step_id=step_id,
            data_schema=_source_schema(kind, current, windows=windows),
            errors=errors,
            description_placeholders={
                "details": details,
                "calibration": _calibration_text(kind, None),
                "format_url": FORMAT_URL,
            },
        )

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
            description_placeholders={"details": details, "format_url": FORMAT_URL},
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
            start = self._unwrap(float(user_input[CONF_AZIMUTH]), False)
            if start is None:
                errors["base"] = "view_too_wide"
            else:
                self._current = {CONF_AZIMUTH: start}
                return await self.async_step_opening()

        return self.async_show_form(
            step_id="add_opening",
            data_schema=vol.Schema(
                {vol.Required(CONF_AZIMUTH, default=self._suggest_next()): AZIMUTH}
            ),
            errors=errors,
            description_placeholders=self._order_placeholders(),
        )

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Where the view ends; then create the window."""
        errors: dict[str, str] = {}
        if user_input is not None:
            end = self._unwrap(float(user_input[CONF_AZIMUTH]), True)
            if end is None:
                errors["base"] = "view_too_wide"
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
            description_placeholders=self._order_placeholders(),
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


class SunExposureOptionsFlow(AwningsOptionsFlowMixin, OptionsFlowWithReload):
    """Edit a window or a sunshine detector.

    A window: the description, the orientation, the openings as YAML, and
    the sunshine sensor. The name stays fixed, because the sensors' unique IDs
    are based on it. A detector: a menu for its settings and its sources.
    """

    _editing: ConfigSubentry  # the source being edited

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the window's settings; validate and store the changes."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if is_sunshine(current):
            # A detector reloads by its update listener (sources change too).
            self.automatic_reload = False
            return await self.async_step_sunshine_menu()
        if not is_window(current):
            # A facade, an area or an awning (config_flow_awnings.py)
            return await self.async_step_awning_part()
        errors: dict[str, str] = {}
        details = ""
        if user_input is not None:
            description = user_input.get(CONF_DESCRIPTION, "").strip()
            heights = user_input.get(SECTION_HEIGHTS) or {}
            position = position_input(user_input, current)
            try:
                window = WINDOW_SCHEMA(
                    {
                        CONF_NAME: current[CONF_NAME],
                        CONF_ORIENTATION: user_input[CONF_ORIENTATION],
                        CONF_OPENINGS: user_input[CONF_OPENINGS],
                        **{key: heights.get(key) for key in HEIGHT_KEYS},
                        **position,
                    }
                )
            except vol.Invalid as err:
                errors["base"] = "invalid_window"
                details = str(err)
            else:
                # The description is stored even when empty, so that clearing
                # it overrides one from the config flow (in entry.data).
                # Same for the sunshine sensor.
                return self.async_create_entry(
                    data={
                        CONF_DESCRIPTION: description,
                        CONF_ORIENTATION: window[CONF_ORIENTATION],
                        CONF_OPENINGS: window[CONF_OPENINGS],
                        CONF_SUNSHINE: user_input.get(CONF_SUNSHINE) or "",
                        # Stored even when cleared (None), to override entry.data
                        **{key: window.get(key) for key in HEIGHT_KEYS},
                        # Under an awning only: stored once given (or cleared)
                        **{
                            key: window.get(key)
                            for key in (CONF_POSITION, CONF_GLASS_WIDTH)
                            if key in current or window.get(key) is not None
                        },
                        # The device's settings (number.py) aren't edited
                        # here; keep them.
                        **{
                            key: self.config_entry.options[key]
                            for key in ROOM_SETTINGS
                            if key in self.config_entry.options
                        },
                    }
                )
            current = {**current, **user_input, **heights}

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
                    vol.Optional(
                        CONF_SUNSHINE,
                        description={
                            "suggested_value": current.get(CONF_SUNSHINE) or None
                        },
                    ): BINARY_SENSOR,
                    **position_section(self.hass, current),
                    vol.Optional(SECTION_HEIGHTS): section(
                        vol.Schema(
                            {
                                vol.Optional(
                                    key,
                                    description={"suggested_value": current.get(key)},
                                ): METRES
                                for key in HEIGHT_KEYS
                            }
                        ),
                        {"collapsed": not any(current.get(k) for k in HEIGHT_KEYS)},
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"details": details, "format_url": FORMAT_URL},
        )

    async def async_step_sunshine_menu(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """A detector's settings: the detector itself, or its sources."""
        options = ["sunshine", "add_pv", "add_lux"]
        if self.config_entry.subentries:
            options += ["edit_source", "remove_source"]
        return self.async_show_menu(step_id="sunshine_menu", menu_options=options)

    def _done(self) -> ConfigFlowResult:
        """Finish after changing the sources (the options stay as they are).

        Changing a source fires the detector's update listener, which
        reloads it.
        """
        return self.async_create_entry(data=dict(self.config_entry.options))

    def _source_selector(self) -> SelectSelector:
        """Choose one of the detector's sources."""
        return SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(
                        value=subentry_id,
                        label=f"{subentry.title} ("
                        + (
                            "PV string"
                            if subentry.subentry_type == SOURCE_PV
                            else "light sensor"
                        )
                        + ")",
                    )
                    for subentry_id, subentry in self.config_entry.subentries.items()
                ],
                mode=SelectSelectorMode.LIST,
            )
        )

    async def async_step_add_pv(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a PV string."""
        return await self._add_source(SOURCE_PV, "add_pv", user_input)

    async def async_step_add_lux(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a light sensor."""
        return await self._add_source(SOURCE_LUX, "add_lux", user_input)

    async def _add_source(
        self, kind: str, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        windows = _window_views(self.hass)
        errors: dict[str, str] = {}
        details = ""
        current: dict[str, Any] = {}
        if user_input is not None:
            name, data, errors, details = _validate_source(
                self.config_entry, kind, user_input, None, windows
            )
            if not errors:
                self.hass.config_entries.async_add_subentry(
                    self.config_entry,
                    ConfigSubentry(
                        data=MappingProxyType(data),
                        subentry_type=kind,
                        title=name,
                        unique_id=data[CONF_ENTITY_ID],
                    ),
                )
                return self._done()
            current = user_input
        return self.async_show_form(
            step_id=step_id,
            data_schema=_source_schema(kind, current, windows=windows),
            errors=errors,
            description_placeholders={
                "details": details,
                "calibration": _calibration_text(kind, None),
                "format_url": FORMAT_URL,
            },
        )

    async def async_step_edit_source(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the source to edit."""
        if user_input is not None:
            self._editing = self.config_entry.subentries[user_input[CONF_SOURCE]]
            return await self.async_step_source()
        return self.async_show_form(
            step_id="edit_source",
            data_schema=vol.Schema(
                {vol.Required(CONF_SOURCE): self._source_selector()}
            ),
        )

    async def async_step_source(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit a source, with what its calibration found and the overrides."""
        windows = _window_views(self.hass)
        subentry = self._editing
        kind = subentry.subentry_type
        errors: dict[str, str] = {}
        details = ""
        current = _source_values(subentry)
        if user_input is not None:
            name, data, errors, details = _validate_source(
                self.config_entry, kind, user_input, subentry, windows
            )
            if not errors:
                self.hass.config_entries.async_update_subentry(
                    self.config_entry,
                    subentry,
                    title=name,
                    data=data,
                    unique_id=data[CONF_ENTITY_ID],
                )
                return self._done()
            current = user_input
        return self.async_show_form(
            step_id="source",
            data_schema=_source_schema(kind, current, editing=True, windows=windows),
            errors=errors,
            description_placeholders={
                "name": subentry.title,
                "details": details,
                "calibration": _calibration_text(
                    kind, _running_source(self.config_entry, subentry)
                ),
                "format_url": FORMAT_URL,
            },
        )

    async def async_step_remove_source(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a source to remove, and remove it."""
        if user_input is not None:
            self.hass.config_entries.async_remove_subentry(
                self.config_entry, user_input[CONF_SOURCE]
            )
            return self._done()
        return self.async_show_form(
            step_id="remove_source",
            data_schema=vol.Schema(
                {vol.Required(CONF_SOURCE): self._source_selector()}
            ),
        )

    async def async_step_sunshine(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit a detector's own settings: the fallback sensors."""
        current = SUNSHINE_OPTIONS_SCHEMA(dict(self.config_entry.options))
        if user_input is not None:
            # Cleared fallbacks are left out of the input: store them empty.
            return self.async_create_entry(
                data=SUNSHINE_OPTIONS_SCHEMA(
                    {CONF_FALLBACK: user_input.get(CONF_FALLBACK, [])}
                )
            )

        return self.async_show_form(
            step_id="sunshine",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_FALLBACK, description=_suggested(current, CONF_FALLBACK)
                    ): BINARY_SENSORS,
                }
            ),
        )


class SourceSubentryFlow(ConfigSubentryFlow):
    """Add or edit a source of a sunshine detector, as a subentry flow.

    For frontends that show subentries; the options flow does the same.
    """

    kind: str

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a source."""
        return await self._form("user", None, user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Edit a source, showing what its calibration found."""
        return await self._form(
            "reconfigure", self._get_reconfigure_subentry(), user_input
        )

    async def _form(
        self,
        step_id: str,
        subentry: ConfigSubentry | None,
        user_input: dict[str, Any] | None,
    ) -> SubentryFlowResult:
        entry = self._get_entry()
        windows = _window_views(self.hass)
        errors: dict[str, str] = {}
        details = ""
        current = _source_values(subentry) if subentry else {}
        if user_input is not None:
            name, data, errors, details = _validate_source(
                entry, self.kind, user_input, subentry, windows
            )
            if not errors and subentry is None:
                return self.async_create_entry(
                    title=name, data=data, unique_id=data[CONF_ENTITY_ID]
                )
            if not errors and subentry is not None:
                # The update listener reloads the detector.
                return self.async_update_and_abort(
                    entry,
                    subentry,
                    title=name,
                    data=data,
                    unique_id=data[CONF_ENTITY_ID],
                )
            current = user_input
        running = _running_source(entry, subentry) if subentry else None
        return self.async_show_form(
            step_id=step_id,
            data_schema=_source_schema(
                self.kind, current, editing=subentry is not None, windows=windows
            ),
            errors=errors,
            description_placeholders={
                "details": details,
                "calibration": _calibration_text(self.kind, running),
                "format_url": FORMAT_URL,
                # In the title: the integration page's Add buttons pick the
                # detector themselves when there's only one
                "detector": entry.title,
            },
        )


class PvSubentryFlow(SourceSubentryFlow):
    """Add or edit a PV string."""

    kind = SOURCE_PV


class LuxSubentryFlow(SourceSubentryFlow):
    """Add or edit a light sensor."""

    kind = SOURCE_LUX
