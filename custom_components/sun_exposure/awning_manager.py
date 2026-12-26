"""The awnings at runtime (optional add-on): one AwningManager for all.

Awnings, the windows under them and areas are computed together
(awning.AwningShade), because a target under two awnings is shared between
them. So there is one manager for the whole integration, in
hass.data[DOMAIN][MANAGER], created by the first entry that needs it: an
area, an awning, or a window under an awning (which has the "with awning"
entities). Installations without awnings never create it.

It builds its model from the config entries: facades by name, windows by
name (only loaded ones: their geometry, with the device's depth, lives in
their forecast), areas and awnings. References that can't be resolved are
reported as a repair issue on the awning, once Home Assistant has started
(before that, a window may simply not be loaded yet), and the awning goes on
without them. Any entry of these kinds set up or unloaded marks the model
dirty; it's rebuilt at the next update.

It updates once a minute, when an awning's cover (or valance cover) moves,
and when a setting changes: the clear-sky result (for each awning with a
motorised valance also under the other strategy), the live shade of every
target, and the top of the lit glass of every window under an awning. Then
it tells its listeners (the entities).

Which windows are under an awning decides which windows get the "with
awning" entities, at their setup. When an awning is added, edited or
removed, async_sync_windows reloads the windows whose answer changed.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_NAME, EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .awning import (
    STRATEGY_ARMS_FIRST,
    STRATEGY_VALANCE_FIRST,
    AreaTarget,
    Awning,
    AwningShade,
    ClearSky,
    Position,
    Target,
    WindowTarget,
    check_layout,
)
from .const import (
    ATTR_ALONG,
    ATTR_FACADE,
    ATTR_FACADE_ORIENTATION,
    CONF_AREAS,
    CONF_CORNERS,
    CONF_COVER,
    CONF_EAST,
    CONF_FACADE,
    CONF_GLASS_WIDTH,
    CONF_HEIGHT,
    CONF_LEVEL,
    CONF_MOUNT_HEIGHT,
    CONF_NORTH,
    CONF_OFFSET,
    CONF_OPENINGS,
    CONF_ORIENTATION,
    CONF_ORIGIN,
    CONF_OUT,
    CONF_PLACED,
    CONF_POSITION,
    CONF_SETBACK,
    CONF_VALANCE_COVER,
    CONF_VALANCE_DROP,
    CONF_VALANCE_HEIGHT,
    CONF_WIDTH,
    CONF_WINDOWS,
    DEFAULT_MIN_GAIN,
    DOMAIN,
    KIND_AREA,
    KIND_AWNING,
    KIND_FACADE,
    SETTING_ACTIVE,
    SETTING_MIN_GAIN,
    SETTING_REQUIRED_SHADE,
    SETTING_SUN_ALLOWED,
    SETTING_VALANCE_STRATEGY,
)
from .coordinator import SunExposureForecast, sun_position
from .placement import Facade, outward, right
from .schema import edge_points, is_kind, is_window

_LOGGER = logging.getLogger(__name__)

MANAGER = "awning_manager"

# Entry states in which a window won't come back by itself
_FAILED = (
    ConfigEntryState.SETUP_ERROR,
    ConfigEntryState.SETUP_RETRY,
    ConfigEntryState.MIGRATION_ERROR,
    ConfigEntryState.FAILED_UNLOAD,
)
UPDATE_INTERVAL = timedelta(minutes=1)


def entry_config(entry: ConfigEntry) -> dict[str, Any]:
    """An entry's config: its data with its options over it."""
    return {**entry.data, **entry.options}


def awning_entries(
    hass: HomeAssistant, exclude: str | None = None
) -> list[ConfigEntry]:
    """The awnings' config entries."""
    return [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.entry_id != exclude and is_kind(entry_config(entry), KIND_AWNING)
    ]


def windows_under_awnings(hass: HomeAssistant, exclude: str | None = None) -> set[str]:
    """The names of the windows some awning lists."""
    return {
        name
        for entry in awning_entries(hass, exclude)
        for name in entry_config(entry).get(CONF_WINDOWS) or []
    }


def get_manager(hass: HomeAssistant) -> AwningManager:
    """The manager, created on first use."""
    data = hass.data.setdefault(DOMAIN, {})
    if MANAGER not in data:
        data[MANAGER] = AwningManager(hass)
    return data[MANAGER]


def existing_manager(hass: HomeAssistant) -> AwningManager | None:
    """The manager if something created it (an installation with awnings)."""
    return hass.data.get(DOMAIN, {}).get(MANAGER)


@callback
def async_sync_windows(hass: HomeAssistant, exclude: str | None = None) -> None:
    """Reload the windows whose being under an awning changed, so that they
    get or lose the "with awning" entities. exclude: an awning entry being
    removed."""
    listed = windows_under_awnings(hass, exclude)
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        config = entry_config(entry)
        if not is_window(config):
            continue
        forecast = entry.runtime_data
        if getattr(forecast, "under_awning", False) != (config[CONF_NAME] in listed):
            hass.config_entries.async_schedule_reload(entry.entry_id)


def window_place(
    hass: HomeAssistant, config: Mapping[str, Any]
) -> dict[str, Any] | None:
    """Where a window with a position is on its facade, for sorting the
    windows along the house: the facade's name and orientation, and how far
    along it to the right looking out (metres; from the reference point of
    the facade at the start of its chain of placements). None
    without a position or if the facade doesn't exist."""
    position = config.get(CONF_POSITION)
    if not position:
        return None
    facade = facades_of(
        config
        for entry in hass.config_entries.async_entries(DOMAIN)
        if is_kind(config := entry_config(entry), KIND_FACADE)
    ).get(position.get(CONF_FACADE))
    if facade is None:
        return None
    east, north, _ = facade.point(float(position[CONF_OFFSET]), 0.0, 0.0)
    r = right(facade.orientation)
    return {
        ATTR_FACADE: facade.name,
        ATTR_FACADE_ORIENTATION: facade.orientation,
        ATTR_ALONG: round(east * r[0] + north * r[1], 2) + 0.0,  # not -0.0
    }


def facade_of(config: Mapping[str, Any]) -> Facade:
    """A facade from its entry's config, on its own (not placed)."""
    return Facade(config[CONF_NAME], float(config[CONF_ORIENTATION]))


def facades_of(configs: Iterable[Mapping[str, Any]]) -> dict[str, Facade]:
    """All facades by name, from their entries' configs. A facade placed on
    another one gets its reference point from that one's (and lies on its
    ground plan); one placed on a facade that doesn't exist, or in a loop,
    counts as not placed."""
    by_name = {config[CONF_NAME]: config for config in configs}
    done: dict[str, Facade] = {}

    def resolve(name: str, seen: frozenset[str]) -> Facade:
        if name in done:
            return done[name]
        config = by_name[name]
        placed = config.get(CONF_PLACED)
        base_name = placed.get(CONF_FACADE) if placed else None
        if base_name in by_name and base_name not in seen | {name}:
            base = resolve(base_name, seen | {name})
            east, north, _ = base.point(
                float(placed.get(CONF_OFFSET) or 0.0),
                float(placed.get(CONF_OUT) or 0.0),
                0.0,
            )
            facade = Facade(
                name, float(config[CONF_ORIENTATION]), (east, north), base.plan
            )
        else:
            facade = facade_of(config)
        done[name] = facade
        return facade

    for name in by_name:
        resolve(name, frozenset())
    return done


@callback
def migrate_origins(hass: HomeAssistant) -> None:
    """Facades from before placements had an optional origin: their
    reference point in metres east and north of one point of the house.
    Once, before the entries are set up: the first of them (by name) stays
    as it is, every other one is placed on it at the same spot (offset and
    out from its reference point), and no origin is left."""
    entries = sorted(
        (
            entry
            for entry in hass.config_entries.async_entries(DOMAIN)
            if is_kind(entry_config(entry), KIND_FACADE)
            and entry_config(entry).get(CONF_ORIGIN)
        ),
        key=lambda entry: entry_config(entry)[CONF_NAME],
    )
    if not entries:
        return
    base = entry_config(entries[0])
    base_east, base_north = _origin(base)
    r, o = right(float(base[CONF_ORIENTATION])), outward(float(base[CONF_ORIENTATION]))
    for entry in entries:
        config = entry_config(entry)
        data = {k: v for k, v in entry.data.items() if k != CONF_ORIGIN}
        options = {k: v for k, v in entry.options.items() if k != CONF_ORIGIN}
        if entry is not entries[0]:
            east, north = _origin(config)
            dx, dy = east - base_east, north - base_north
            data[CONF_PLACED] = {
                CONF_FACADE: base[CONF_NAME],
                CONF_OFFSET: round(dx * r[0] + dy * r[1], 3) + 0.0,
                CONF_OUT: round(dx * o[0] + dy * o[1], 3) + 0.0,
            }
            options.pop(CONF_PLACED, None)
            _LOGGER.info(
                "Facade %s: placed on %s at offset %s, out %s (was an origin)",
                config[CONF_NAME],
                base[CONF_NAME],
                data[CONF_PLACED][CONF_OFFSET],
                data[CONF_PLACED][CONF_OUT],
            )
        hass.config_entries.async_update_entry(entry, data=data, options=options)


def _origin(config: Mapping[str, Any]) -> tuple[float, float]:
    origin = config[CONF_ORIGIN]
    return float(origin[CONF_EAST]), float(origin[CONF_NORTH])


def awning_of(config: Mapping[str, Any], facade: Facade) -> Awning:
    """An awning from its entry's config, on its facade."""
    return Awning(
        config[CONF_NAME],
        facade,
        offset=float(config[CONF_OFFSET]),
        level=float(config.get(CONF_LEVEL) or 0.0),
        width=float(config[CONF_WIDTH]),
        mount_height=float(config[CONF_MOUNT_HEIGHT]),
        valance_height=float(config.get(CONF_VALANCE_HEIGHT) or 0.0),
        edge=edge_points(config),
        valance_drop=float(config.get(CONF_VALANCE_DROP) or 0.0),
        min_gain=float(config.get(SETTING_MIN_GAIN, DEFAULT_MIN_GAIN)) / 100,
    )


def area_of(config: Mapping[str, Any], facade: Facade) -> AreaTarget:
    """An area from its entry's config (with its settings), on its facade."""
    return AreaTarget(
        config[CONF_NAME],
        facade,
        level=float(config.get(CONF_LEVEL) or 0.0),
        height=float(config.get(CONF_HEIGHT) or 0.0),
        corners=[
            (float(c[CONF_OFFSET]), float(c[CONF_OUT])) for c in config[CONF_CORNERS]
        ],
        openings=config.get(CONF_OPENINGS) or None,
        required=float(config.get(SETTING_REQUIRED_SHADE, 100)) / 100,
        active=bool(config.get(SETTING_ACTIVE, True)),
    )


class AwningManager:
    """All awnings, areas and the windows under them, at runtime."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Start empty; attach() starts the updates."""
        self.hass = hass
        self.shade: AwningShade | None = None
        self.awnings: dict[str, Awning] = {}
        self.covers: dict[str, str] = {}  # awning: its cover
        self.valance_covers: dict[str, str] = {}
        self.strategies: dict[str, str] = {}
        self.problems: dict[str, list[str]] = {}
        self.clear_sky = ClearSky()
        # For awnings with a motorised valance: the result under the other
        # strategy (attributes: what switching would do)
        self.other = ClearSky()
        self.shade_now: dict[str, float] = {}
        self.lit_tops: dict[str, float | None] = {}
        self.positions: dict[str, Position] = {}
        self.sun: tuple[float, float] = (0.0, -90.0)
        # Counts changes of the model or a setting that change the clear-sky
        # result ahead of time (the calendars start over: awning_forecast.py)
        self.version = 0
        self._users: set[str] = set()
        self._listeners: list[Callable[[], None]] = []
        self._dirty = True
        self._requested = False
        self._waiting = False
        self._cancel_timer: CALLBACK_TYPE | None = None
        self._cancel_covers: CALLBACK_TYPE | None = None

    # --- life cycle ---------------------------------------------------------

    @callback
    def attach(self, entry_id: str) -> None:
        """An entry that uses the manager was set up."""
        self._users.add(entry_id)
        self._dirty = True
        if not self.hass.is_running and not self._waiting:
            # Rebuild once everything is loaded; only then are problems
            # reported (a window may load after its awning)
            self._waiting = True

            @callback
            def _started(_event: Event) -> None:
                self._waiting = False
                self.invalidate()

            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _started)
        if self._cancel_timer is None:
            self._cancel_timer = async_track_time_interval(
                self.hass, self._tick, UPDATE_INTERVAL
            )
        self.request()

    @callback
    def detach(self, entry_id: str) -> None:
        """An entry that used the manager was unloaded."""
        self._users.discard(entry_id)
        self._dirty = True
        if not self._users:
            self._stop()
        else:
            self.request()

    @callback
    def invalidate(self) -> None:
        """Something the model is built from changed (an entry was set up or
        unloaded): rebuild it at the next update."""
        self._dirty = True
        if self._users:
            self.request()

    @callback
    def _stop(self) -> None:
        for cancel in (self._cancel_timer, self._cancel_covers):
            if cancel is not None:
                cancel()
        self._cancel_timer = self._cancel_covers = None

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` after each update; returns the remover."""
        self._listeners.append(update)

        @callback
        def remove() -> None:
            self._listeners.remove(update)

        return remove

    # --- settings -----------------------------------------------------------

    @callback
    def set_area(
        self, name: str, *, required: float | None = None, active: bool | None = None
    ) -> None:
        """Change an area's settings (its device's entities); recompute."""
        target = self.shade.targets.get(name) if self.shade else None
        if isinstance(target, AreaTarget):
            if required is not None:
                target.required = required / 100
            if active is not None:
                target.active = active
        if required is not None:
            self.version += 1
        self.request()

    @callback
    def set_strategy(self, name: str, strategy: str) -> None:
        """Change an awning's valance strategy; recompute."""
        self.strategies[name] = strategy
        self.version += 1
        self.request()

    @callback
    def set_min_gain(self, name: str, value: float) -> None:
        """Change an awning's Least shade worth extending (%); recompute."""
        if awning := self.awnings.get(name):
            awning.min_gain = value / 100
        self.version += 1
        self.request()

    @callback
    def set_window(self, name: str, *, allowed: float) -> None:
        """Change a window's Sun allowed on the glass (%); recompute."""
        target = self.shade.targets.get(name) if self.shade else None
        if isinstance(target, WindowTarget):
            target.allow(allowed / 100)
        self.version += 1
        self.request()

    @callback
    def changed(self) -> None:
        """A window's room setting changed (depth, measuring height): it
        changes what its awnings must shade; recompute."""
        self.version += 1
        self.request()

    # --- updates ------------------------------------------------------------

    @callback
    def request(self) -> None:
        """Update soon (several requests in a row make one update)."""
        if self._requested:
            return
        self._requested = True
        self.hass.loop.call_soon(self._run)

    @callback
    def _run(self) -> None:
        self._requested = False
        if self._users:
            self.update()

    @callback
    def _tick(self, _now: datetime) -> None:
        self.update()

    @callback
    def update(self) -> None:
        """Recompute everything and tell the listeners."""
        if self._dirty:
            self._build()
        azimuth, elevation = sun_position(get_astral_observer(self.hass))(
            dt_util.utcnow()
        )
        self.sun = (azimuth, elevation)
        self.positions = self._positions()
        shade = self.shade
        if shade is None:
            self.clear_sky, self.other = ClearSky(), ClearSky()
            self.shade_now, self.lit_tops = {}, {}
        else:
            self.clear_sky = shade.clear_sky(azimuth, elevation, self.strategies)
            other = {
                name: (
                    STRATEGY_ARMS_FIRST
                    if self.strategies.get(name) == STRATEGY_VALANCE_FIRST
                    else STRATEGY_VALANCE_FIRST
                )
                for name, awning in shade.awnings.items()
                if awning.motorised
            }
            self.other = (
                shade.clear_sky(azimuth, elevation, other) if other else ClearSky()
            )
            self.shade_now = {
                name: shade.shade(name, azimuth, elevation, self.positions)
                for name in shade.targets
            }
            self.lit_tops = {
                name: shade.lit_top(name, azimuth, elevation, self.positions)
                for name, target in shade.targets.items()
                if isinstance(target, WindowTarget)
            }
        for listener in list(self._listeners):
            listener()

    def _positions(self) -> dict[str, Position]:
        """Where the awnings are now: (cover position, valance drop), from
        their covers. Awnings without a cover, or whose position isn't known,
        are left out (they count as in)."""
        positions: dict[str, Position] = {}
        for name, cover in self.covers.items():
            position = _cover_position(self.hass, cover)
            if position is None:
                continue
            drop = 0.0
            if valance := self.valance_covers.get(name):
                # A valance's cover counts like an awning's: 0 = in (up),
                # 100 = fully out (down)
                valance_position = _cover_position(self.hass, valance)
                drop = 0.0 if valance_position is None else valance_position
            positions[name] = (position, drop)
        return positions

    @callback
    def _cover_changed(self, event: Event[EventStateChangedData]) -> None:
        self.request()

    # --- the model ----------------------------------------------------------

    @callback
    def _build(self) -> None:
        """Build the model from the config entries."""
        self._dirty = False
        self.version += 1
        started = self.hass.is_running
        entries = self.hass.config_entries.async_entries(DOMAIN)
        configs = [(entry, entry_config(entry)) for entry in entries]
        facades = facades_of(
            config for _, config in configs if is_kind(config, KIND_FACADE)
        )
        problems: dict[str, list[str]] = {}
        targets: dict[str, Target] = {}
        pending: set[str] = set()  # windows that exist but aren't loaded (yet)
        target_problems: dict[str, str] = {}
        for entry, config in configs:
            name = config.get(CONF_NAME)
            if is_window(config) and config.get(CONF_POSITION):
                # Its forecast exists from early in its setup on
                forecast = getattr(entry, "runtime_data", None)
                if not isinstance(forecast, SunExposureForecast):
                    if started and (entry.disabled_by or entry.state in _FAILED):
                        target_problems[name] = f"the window {name} isn't loaded"
                    else:
                        # Starting, or reloading: it comes back
                        pending.add(name)
                    continue
                try:
                    targets[name] = _window_of(entry, config, facades)
                except (KeyError, ValueError) as err:
                    target_problems[name] = str(err)
            elif is_window(config):
                target_problems[name] = (
                    f"the window {name} has no position (facade, offset) or no"
                    " glass width; give them in its options"
                )
            elif is_kind(config, KIND_AREA):
                facade = facades.get(config[CONF_FACADE])
                if facade is None:
                    target_problems[name] = (
                        f"the area {name} is on the facade {config[CONF_FACADE]},"
                        " which doesn't exist"
                    )
                    continue
                try:
                    targets[name] = area_of(config, facade)
                except ValueError as err:
                    target_problems[name] = f"{name}: {err}"
        awnings: dict[str, Awning] = {}
        links: dict[str, list[str]] = {}
        self.covers, self.valance_covers, strategies = {}, {}, {}
        for _, config in configs:
            if not is_kind(config, KIND_AWNING):
                continue
            name = config[CONF_NAME]
            facade = facades.get(config[CONF_FACADE])
            if facade is None:
                problems[name] = [f"the facade {config[CONF_FACADE]} doesn't exist"]
                continue
            try:
                awning = awnings[name] = awning_of(config, facade)
            except ValueError as err:
                problems[name] = [str(err)]
                continue
            if cover := config.get(CONF_COVER):
                self.covers[name] = cover
            if valance := config.get(CONF_VALANCE_COVER):
                self.valance_covers[name] = valance
            strategies[name] = self.strategies.get(
                name, config.get(SETTING_VALANCE_STRATEGY, STRATEGY_ARMS_FIRST)
            )
            links[name] = []
            for target_name in [
                *(config.get(CONF_WINDOWS) or []),
                *(config.get(CONF_AREAS) or []),
            ]:
                target = targets.get(target_name)
                if target is None:
                    if target_name in pending:
                        continue
                    problems.setdefault(name, []).append(
                        target_problems.get(target_name, f"{target_name} doesn't exist")
                    )
                    continue
                try:
                    check_layout(awning, target)
                except ValueError as err:
                    problems.setdefault(name, []).append(str(err))
                    continue
                links[name].append(target_name)
        self.strategies = strategies
        self.awnings = awnings
        # Also without awnings: areas have their own sun and shade
        self.shade = AwningShade(awnings, targets, links)
        self._follow_covers()
        if started:
            self._report(problems)
        self.problems = problems

    @callback
    def _follow_covers(self) -> None:
        if self._cancel_covers is not None:
            self._cancel_covers()
            self._cancel_covers = None
        entity_ids = [*self.covers.values(), *self.valance_covers.values()]
        if entity_ids:
            self._cancel_covers = async_track_state_change_event(
                self.hass, entity_ids, self._cover_changed
            )

    @callback
    def _report(self, problems: dict[str, list[str]]) -> None:
        """A repair issue per awning with problems; remove the solved ones."""
        for name in set(self.problems) - set(problems):
            ir.async_delete_issue(self.hass, DOMAIN, f"awning_{name}")
        for name, messages in problems.items():
            _LOGGER.warning("Awning %s: %s", name, "; ".join(messages))
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                f"awning_{name}",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="awning_problem",
                translation_placeholders={
                    "awning": name,
                    "problems": "\n".join(f"- {m}" for m in messages),
                },
            )


def _window_of(
    entry: ConfigEntry, config: Mapping[str, Any], facades: Mapping[str, Facade]
) -> WindowTarget:
    """A window under an awning, from its loaded entry."""
    name = config[CONF_NAME]
    position = config[CONF_POSITION]
    facade = facades.get(position[CONF_FACADE])
    if facade is None:
        raise ValueError(
            f"the window {name} is on the facade {position[CONF_FACADE]},"
            " which doesn't exist"
        )
    if not config.get(CONF_GLASS_WIDTH):
        raise ValueError(f"the window {name} has no glass width")
    return WindowTarget(
        name,
        entry.runtime_data.exposure,
        facade,
        offset=float(position[CONF_OFFSET]),
        setback=float(position.get(CONF_SETBACK) or 0.0),
        level=float(position.get(CONF_LEVEL) or 0.0),
        glass_width=float(config[CONF_GLASS_WIDTH]),
        allowed=float(config.get(SETTING_SUN_ALLOWED) or 0.0) / 100,
    )


def _cover_position(hass: HomeAssistant, entity_id: str) -> float | None:
    """A cover's position (100 = open), or None if it isn't known."""
    state = hass.states.get(entity_id)
    if state is None:
        return None
    position = state.attributes.get("current_position")
    if position is not None:
        try:
            return float(position)
        except (TypeError, ValueError):
            return None
    if state.state == "closed":
        return 0.0
    if state.state == "open":
        return 100.0
    return None
