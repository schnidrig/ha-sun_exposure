"""Preview images of a window: the view out of it, with today's sun.

Two image entities per window, both showing the window's obstacles as seen
through the glass (preview.py), today's sun path, thick while the sun shines
in, and the sun's current position:

- image.<name>_view: the flat view, where straight edges stay straight,
  cropped at 75° to either side
- image.<name>_wide_view: a wide-angle (fisheye) view of everything in front
  of the wall; a sky chart for openings that reach behind it (a plant's)

Both mark the sun at each full hour on its path, and show the year's sun
paths faintly behind it: one line for a day in each month, and a band
between the lowest and the highest, where the sky is open to the sun at
some time of year. The title is just the window's name, with the time of
the picture in small print.

A source of a sunshine detector that has a view (sunshine.py) gets one
image too, image.<source>_view: the wide view of its obstacles, today's sun
path, thick while the source sees the sun, and the sun now.

The picture is drawn when it's requested, in an executor thread. It changes
whenever the forecast changes (a sunlit period starts or ends, midnight) and
every REFRESH_INTERVAL, so the sun moves along its path. Each change is a new
state (the image's update time) for the recorder.

Awnings add-on: an area gets image.<area>_view, the wide view of its own
openings (the sky in front of its facade if it has none), with today's sun,
thick while the sun reaches it. An awning gets image.<awning>_preview
(awning_preview.py): from above and from the side, where it is now, its
clear-sky extension and its shadow. It's drawn again every REFRESH_INTERVAL
and when the awning moves or its clear-sky extension changes.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, tzinfo

import astral

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .awning import AreaTarget
from .awning_manager import AwningManager, entry_config
from .awning_preview import render_awning
from .const import AREA_PREFIX, AWNING_PREFIX, KIND_AREA, KIND_AWNING
from .coordinator import SunExposureForecast, daylight, sun_position
from .entity import area_device, awning_device, source_device, window_device
from .exposure import SunExposure
from .preview import YEAR_DAYS, HourMark, Sun, YearPath, render
from .schema import is_kind, is_sunshine
from .sunshine import Source, SunshineMonitor

# How often the sun moves in the picture (it moves about 2.5° in 10 minutes)
REFRESH_INTERVAL = timedelta(minutes=10)

# Spacing of the points on the sun path
PATH_STEP = timedelta(minutes=5)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast | SunshineMonitor],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the preview images of a window, a detector's sources, an
    area or an awning."""
    config = entry_config(entry)
    if is_kind(config, KIND_AWNING):
        async_add_entities([AwningPreview(hass, entry)])
        return
    if is_kind(config, KIND_AREA):
        async_add_entities([AreaView(hass, entry)])
        return
    if is_sunshine(config):
        monitor: SunshineMonitor = entry.runtime_data
        for source in monitor.sources.values():
            if source.view is not None:
                async_add_entities(
                    [SourceView(hass, entry.entry_id, monitor, source)],
                    config_subentry_id=source.id,
                )
        return
    async_add_entities(
        SunExposureView(hass, entry.runtime_data, wide=wide) for wide in (False, True)
    )


def sun_path(observer: astral.Observer, day: date, time_zone: tzinfo) -> list[Sun]:
    """The sun's path on a local day, from sunrise to sunset."""
    position = sun_position(observer)
    path: list[Sun] = []
    for start, end in daylight(observer, day, time_zone):
        when = start
        while when < end:
            path.append(position(when))
            when += PATH_STEP
        path.append(position(end))
    return path


def sun_year(observer: astral.Observer, time_zone: tzinfo, year: int) -> list[YearPath]:
    """The sun's path on a day in each month of a year (YEAR_DAYS)."""
    return [
        (label, sun_path(observer, date(year, month, day), time_zone))
        for label, month, day in YEAR_DAYS
    ]


def sun_today(
    observer: astral.Observer, time_zone: tzinfo, now: datetime
) -> tuple[list[Sun], list[HourMark], Sun]:
    """Today's sun path from sunrise to sunset, the sun at each full hour
    while it's up, and the sun's position now."""
    position = sun_position(observer)
    day = dt_util.as_local(now).date()
    path = sun_path(observer, day, time_zone)
    hours: list[HourMark] = []
    midnight = dt_util.as_utc(dt_util.start_of_local_day(day))
    for hour in range(25):  # 25: a day with the clocks put back
        when = midnight + timedelta(hours=hour)
        local = dt_util.as_local(when)
        if local.date() != day:
            continue
        azimuth, elevation = position(when)
        if elevation > 0:
            hours.append((f"{local:%H}:00", (azimuth, elevation)))
    return path, hours, position(now)


class _ViewImage(ImageEntity):
    """A view with today's sun as an SVG image, drawn when requested.

    Subclasses give the geometry, the title and flat or wide (_drawing).
    """

    _attr_content_type = "image/svg+xml"
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize; the picture is drawn when it's first requested."""
        super().__init__(hass)
        self._attr_image_last_updated = dt_util.utcnow()
        self._rendered: tuple[datetime, bytes] | None = None
        # The year's sun paths, for the place, time zone and year they're for
        self._year: tuple[tuple, list[YearPath]] | None = None

    def _drawing(self) -> tuple[SunExposure, str, bool] | None:
        """The geometry, the title, and whether to draw the wide view (None:
        nothing to draw)."""
        raise NotImplementedError

    async def async_added_to_hass(self) -> None:
        """Move the sun regularly."""
        self.async_on_remove(
            async_track_time_interval(self.hass, self._async_tick, REFRESH_INTERVAL)
        )

    @callback
    def _async_tick(self, _now: datetime) -> None:
        self._async_changed()

    @callback
    def _async_changed(self) -> None:
        """Mark the picture as changed; it's drawn again when requested."""
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Draw the picture for the current update time (cached until it changes)."""
        updated = self._attr_image_last_updated or dt_util.utcnow()
        if self._rendered is None or self._rendered[0] != updated:
            image = await self.hass.async_add_executor_job(
                self._draw,
                get_astral_observer(self.hass),
                dt_util.get_default_time_zone(),
                dt_util.now(),
            )
            self._rendered = (updated, image)
        return self._rendered[1]

    def _draw(
        self, observer: astral.Observer, time_zone: tzinfo, now: datetime
    ) -> bytes | None:
        """Render the SVG (in an executor)."""
        drawing = self._drawing()
        if drawing is None:
            return None
        exposure, title, wide = drawing
        path, hours, sun = sun_today(observer, time_zone, now)
        key = (observer.latitude, observer.longitude, str(time_zone), now.year)
        if self._year is None or self._year[0] != key:
            self._year = (key, sun_year(observer, time_zone, now.year))
        return render(
            exposure,
            title,
            wide=wide,
            path=path,
            hours=hours,
            sun=sun,
            caption=f"{dt_util.as_local(now):%Y-%m-%d %H:%M}",
            compact=True,
            year=self._year[1],
        ).encode()


class SunExposureView(_ViewImage):
    """The view out of one window, with today's sun, as an SVG image."""

    def __init__(
        self, hass: HomeAssistant, forecast: SunExposureForecast, *, wide: bool
    ) -> None:
        """Initialize for a window's forecast, flat or wide angle."""
        super().__init__(hass)
        self.forecast = forecast
        self.wide = wide
        kind = "wide view" if wide else "view"
        self._attr_translation_key = "wide_view" if wide else "view"
        self._attr_device_info = window_device(forecast.name)
        self._attr_unique_id = f"sun_exposure_{forecast.name}_{kind.replace(' ', '_')}"

    def _drawing(self) -> tuple[SunExposure, str, bool]:
        return self.forecast.exposure, self.forecast.name, self.wide

    async def async_added_to_hass(self) -> None:
        """Follow the forecast, and move the sun regularly."""
        await super().async_added_to_hass()
        self.async_on_remove(self.forecast.async_add_listener(self._async_changed))


class SourceView(_ViewImage):
    """What a detector's source sees, with today's sun: the wide view.

    The wide view, so a flat light sensor's view all round fits (as a sky
    chart). The sun path is thick while the source sees the sun.
    """

    _attr_translation_key = "source_view"

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        monitor: SunshineMonitor,
        source: Source,
    ) -> None:
        """Initialize for a source that has a view."""
        super().__init__(hass)
        self.source = source
        self._attr_device_info = source_device(
            entry_id, source.id, source.name, source.kind, monitor.device_id
        )
        self._attr_unique_id = f"sunshine_{entry_id}_{source.id}_view"

    def _drawing(self) -> tuple[SunExposure, str, bool]:
        assert self.source.view is not None
        return self.source.view, self.source.name, True


# --- awnings add-on ----------------------------------------------------------


class AreaView(_ViewImage):
    """What an area sees, with today's sun: the wide view of its openings."""

    _attr_translation_key = "view"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize for an area's entry."""
        super().__init__(hass)
        self.manager: AwningManager = entry.runtime_data
        self.area = entry_config(entry)[CONF_NAME]
        self._attr_device_info = area_device(entry.entry_id, self.area)
        self._attr_unique_id = f"{AREA_PREFIX}{entry.entry_id}_view"
        self._version = self.manager.version

    def _drawing(self) -> tuple[SunExposure, str, bool] | None:
        shade = self.manager.shade
        target = shade.targets.get(self.area) if shade else None
        if not isinstance(target, AreaTarget):
            return None
        return target.view, self.area, True

    async def async_added_to_hass(self) -> None:
        """Draw again when the area changes, and move the sun regularly."""
        await super().async_added_to_hass()
        self.async_on_remove(self.manager.async_add_listener(self._model_changed))

    @callback
    def _model_changed(self) -> None:
        if self.manager.version != self._version:
            self._version = self.manager.version
            self._async_changed()


class AwningPreview(ImageEntity):
    """An awning from above and from the side, with its shadow, as SVG."""

    _attr_content_type = "image/svg+xml"
    _attr_has_entity_name = True
    _attr_translation_key = "awning_preview"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize for an awning's entry; drawn when first requested."""
        super().__init__(hass)
        self.manager: AwningManager = entry.runtime_data
        self.awning = entry_config(entry)[CONF_NAME]
        self._attr_device_info = awning_device(entry.entry_id, self.awning)
        self._attr_unique_id = f"{AWNING_PREFIX}{entry.entry_id}_preview"
        self._attr_image_last_updated = dt_util.utcnow()
        self._changes = 0  # counts the changes; the drawing is cached per change
        self._rendered: tuple[int, bytes | None] | None = None
        self._last: tuple = ()

    @property
    def available(self) -> bool:
        """Unavailable while the awning can't be computed (see its repair)."""
        return self.awning in self.manager.awnings

    def _state(self) -> tuple:
        """What the picture shows that can change between ticks."""
        manager = self.manager
        result = manager.clear_sky.awnings.get(self.awning)
        return (
            manager.version,
            manager.positions.get(self.awning),
            None
            if result is None
            else (round(result.extension), round(result.valance)),
            self.available,
        )

    async def async_added_to_hass(self) -> None:
        """Follow the awning, and move the sun regularly."""
        self._last = self._state()
        self.async_on_remove(
            async_track_time_interval(self.hass, self._async_tick, REFRESH_INTERVAL)
        )
        self.async_on_remove(self.manager.async_add_listener(self._manager_updated))

    @callback
    def _async_tick(self, _now: datetime) -> None:
        self._async_changed()

    @callback
    def _manager_updated(self) -> None:
        state = self._state()
        if state != self._last:
            self._last = state
            self._async_changed()

    @callback
    def _async_changed(self) -> None:
        self._changes += 1
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Draw the picture for the current update time (cached until it changes)."""
        changes = self._changes
        if self._rendered is None or self._rendered[0] != changes:
            image = await self.hass.async_add_executor_job(self._draw, dt_util.now())
            self._rendered = (changes, image)
        return self._rendered[1]

    def _draw(self, now: datetime) -> bytes | None:
        """Render the SVG (in an executor), from the manager's last update."""
        manager = self.manager
        shade = manager.shade
        awning = manager.awnings.get(self.awning)
        if shade is None or awning is None:
            return None
        targets = [
            target
            for name, target in shade.targets.items()
            if self.awning in shade.under.get(name, [])
        ]
        result = manager.clear_sky.awnings.get(self.awning)
        clear = None if result is None else (result.extension, result.valance)
        position = manager.positions.get(self.awning)
        if position is None and self.awning not in manager.covers:
            position = (0.0, 0.0)  # no cover: drawn in
        return render_awning(
            awning,
            targets,
            position=position,
            clear=clear,
            sun=manager.sun,
            caption=f"{dt_util.as_local(now):%Y-%m-%d %H:%M}",
        ).encode()
