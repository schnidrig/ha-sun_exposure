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

    monkeypatch.setattr(ForecastSensor, "_attr_entity_registry_enabled_default", True)
