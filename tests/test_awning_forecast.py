"""Tests for the timer of an awning's or area's PeriodForecast."""

from __future__ import annotations

import asyncio
from unittest.mock import Mock, patch

from custom_components.sun_exposure.awning_forecast import PeriodForecast
from homeassistant.core import HomeAssistant

TRACK = "custom_components.sun_exposure.awning_forecast.async_track_point_in_utc_time"


def _slow_forecast(hass: HomeAssistant) -> tuple[PeriodForecast, asyncio.Event]:
    """A forecast whose computation lasts until the event is set."""
    forecast = PeriodForecast(hass, Mock(version=1), "Terrace", lambda: None)
    computed = asyncio.Event()

    async def periods(*_args) -> list:
        await computed.wait()
        return []

    forecast.periods = periods
    return forecast, computed


async def test_stop_while_computing_sets_no_timer(hass: HomeAssistant) -> None:
    """Stopped during a refresh: the refresh sets no timer afterwards."""
    forecast, computed = _slow_forecast(hass)
    with patch(TRACK) as track:
        refresh = asyncio.create_task(forecast.async_refresh())
        await asyncio.sleep(0)
        forecast.async_stop()
        computed.set()
        await refresh
    track.assert_not_called()


async def test_overlapping_refreshes_set_one_timer(hass: HomeAssistant) -> None:
    """Of two refreshes at once, only the later one sets a timer."""
    forecast, computed = _slow_forecast(hass)
    with patch(TRACK) as track:
        refreshes = [asyncio.create_task(forecast.async_refresh()) for _ in range(2)]
        await asyncio.sleep(0)
        computed.set()
        await asyncio.gather(*refreshes)
    track.assert_called_once()
