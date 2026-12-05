"""Shared test fixtures."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load integrations from custom_components/."""
    return


@pytest.fixture
def calendar_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Create calendars enabled, as if the user had turned them on."""
    from custom_components.sun_exposure.calendar import SunExposureCalendar

    monkeypatch.setattr(
        SunExposureCalendar, "_attr_entity_registry_enabled_default", True
    )


@pytest.fixture
def forecast_sensors_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Create the forecast sensors enabled, as if the user had turned them on."""
    from custom_components.sun_exposure.sensor import ForecastSensor

    monkeypatch.setattr(
        ForecastSensor, "_attr_entity_registry_enabled_default", True, raising=False
    )


@pytest.fixture
def now_sensors_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Create the profile angle and sun-beyond-depth entities enabled."""
    from custom_components.sun_exposure.binary_sensor import (
        ClearSkySunBeyondDepthSensor,
    )
    from custom_components.sun_exposure.sensor import ProfileAngleSensor

    for cls in (ProfileAngleSensor, ClearSkySunBeyondDepthSensor):
        monkeypatch.setattr(cls, "_attr_entity_registry_enabled_default", True)


@pytest.fixture(autouse=True)
def winter_morning(freezer) -> None:
    """Start every test at 10:00 on 21 December at the test instance's home.

    The test instance is in San Diego. At that time the example window
    (tests/const.py) is sunlit: the sun is at about 152°, 28° high, under the
    balcony. Tests that need another time move the clock themselves.
    """
    freezer.move_to("2026-12-21 10:00:00-08:00")
