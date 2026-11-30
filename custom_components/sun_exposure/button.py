"""A Recalibrate button for each source of a sunshine detector.

Calibration runs every night by itself (sunshine.py); the button runs it now,
e.g. after changing a source's planes, or to see what the calibration finds.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import source_device
from .sunshine import Source, SunshineMonitor


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[SunshineMonitor],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up a Recalibrate button per source (only detectors have buttons)."""
    monitor = entry.runtime_data
    for source in monitor.sources.values():
        async_add_entities(
            [RecalibrateButton(entry.entry_id, monitor, source)],
            config_subentry_id=source.id,
        )


class RecalibrateButton(ButtonEntity):
    """Calibrate a source from its sensor's history, now."""

    _attr_has_entity_name = True
    _attr_translation_key = "recalibrate"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry_id: str, monitor: SunshineMonitor, source: Source) -> None:
        """Initialize for one source of a detector."""
        self.monitor = monitor
        self.source = source
        self._attr_device_info = source_device(
            entry_id, source.id, source.name, source.kind, monitor.device_id
        )
        self._attr_unique_id = f"sunshine_{entry_id}_{source.id}_recalibrate"

    async def async_press(self) -> None:
        """Calibrate the source."""
        await self.monitor.async_calibrate(self.source.id)
