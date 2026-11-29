"""The device that groups a window's entities.

Each window (or plant) is one device, of the "service" kind, as it isn't
hardware. Its entities are named after their function ("View", "Next
sunlit"), and Home Assistant puts the device's name in front: "Living Room
View". The binary sensor is the window's main entity and has no name of its
own, so it's just "Living Room". These are the same entity IDs as before
devices existed, and for existing entities Home Assistant keeps the IDs in
its registry anyway. Users can give the device an area, which the overview
dashboard groups by.
"""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN


def window_device(name: str) -> DeviceInfo:
    """The device of the window with this name (names are unique)."""
    return DeviceInfo(
        identifiers={(DOMAIN, name)},
        name=name,
        entry_type=DeviceEntryType.SERVICE,
    )
