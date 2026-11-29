"""Preview image of a window: the view out of it, with today's sun.

One image entity per window, image.<name>_view. It shows the window's
obstacles as seen through the glass (preview.py), today's sun path, thick
while the sun shines in, and the sun's current position. Windows that see
more than 75° to a side get a wide-angle (fisheye) view; openings beyond 90°,
like a plant's all around, a sky chart.

The picture is drawn when it's requested, in an executor thread. It changes
whenever the forecast changes (a sunlit period starts or ends, midnight) and
every REFRESH_INTERVAL, so the sun moves along its path. Each change is a new
state (the image's update time) for the recorder.
"""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo

import astral

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.sun import get_astral_observer
import homeassistant.util.dt as dt_util

from .coordinator import SunExposureForecast, daylight, sun_position
from .preview import Sun, render

# How often the sun moves in the picture (it moves about 2.5° in 10 minutes)
REFRESH_INTERVAL = timedelta(minutes=10)

# Spacing of the points on the sun path
PATH_STEP = timedelta(minutes=5)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunExposureForecast],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the preview image of a window."""
    async_add_entities([SunExposureView(hass, entry.runtime_data)])


def sun_today(
    observer: astral.Observer, time_zone: tzinfo, now: datetime
) -> tuple[list[Sun], Sun]:
    """Today's sun path, from sunrise to sunset, and the sun's position now."""
    position = sun_position(observer)
    path: list[Sun] = []
    for start, end in daylight(observer, dt_util.as_local(now).date(), time_zone):
        when = start
        while when < end:
            path.append(position(when))
            when += PATH_STEP
        path.append(position(end))
    return path, position(now)


class SunExposureView(ImageEntity):
    """The view out of one window, with today's sun, as an SVG image."""

    _attr_content_type = "image/svg+xml"
    _attr_icon = "mdi:window-closed-variant"

    def __init__(self, hass: HomeAssistant, forecast: SunExposureForecast) -> None:
        """Initialize for a window's forecast."""
        super().__init__(hass)
        self.forecast = forecast
        self._attr_name = f"{forecast.name} view"
        self._attr_unique_id = f"sun_exposure_{forecast.name}_view"
        self._attr_image_last_updated = dt_util.utcnow()
        self._rendered: tuple[datetime, bytes] | None = None

    async def async_added_to_hass(self) -> None:
        """Follow the forecast, and move the sun regularly."""
        self.async_on_remove(self.forecast.async_add_listener(self._async_changed))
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
    ) -> bytes:
        """Render the SVG (in an executor)."""
        path, sun = sun_today(observer, time_zone, now)
        caption = (
            f"{dt_util.as_local(now):%Y-%m-%d %H:%M},"
            f" sun at azimuth {sun[0]:.0f}°, elevation {sun[1]:.0f}°"
        )
        return render(
            self.forecast.exposure,
            self.forecast.name,
            path=path,
            sun=sun,
            caption=caption,
        ).encode()
