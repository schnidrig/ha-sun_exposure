"""The device that groups a window's entities.

Each window (or plant) is one device, of the "service" kind, as it isn't
hardware. Its entities are named after their function ("View", "Next
sunlit"), and Home Assistant puts the device's name in front: "Living Room
View". The binary sensor is the window's main entity and has no name of its
own, so it's just "Living Room". These are the same entity IDs as before
devices existed, and for existing entities Home Assistant keeps the IDs in
its registry anyway. Users can give the device an area, which the overview
dashboard groups by.

A sunshine detector is a device too, identified by its config entry (its
name may be the same as a window's), and so is each of its sources (PV
strings, light sensors), linked to the detector's device.
"""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .forecast import Period


def window_device(name: str) -> DeviceInfo:
    """The device of the window with this name (names are unique)."""
    return DeviceInfo(
        identifiers={(DOMAIN, name)},
        name=name,
        entry_type=DeviceEntryType.SERVICE,
    )


def sunshine_device_args(entry_id: str, name: str) -> dict[str, Any]:
    """The device of a sunshine detector as device registry arguments.

    A plain dict, since unpacking a DeviceInfo is deprecated (it became a
    dataclass in Home Assistant 2026.12).
    """
    return {
        "identifiers": {(DOMAIN, f"sunshine_{entry_id}")},
        "name": name,
        "entry_type": DeviceEntryType.SERVICE,
        "model": "Sunshine detector",
    }


def sunshine_device(entry_id: str, name: str) -> DeviceInfo:
    """The device of a sunshine detector, for its entities."""
    return DeviceInfo(**sunshine_device_args(entry_id, name))


def source_device(
    entry_id: str, source_id: str, name: str, kind: str, detector_device_id: str
) -> DeviceInfo:
    """The device of one source of a sunshine detector, linked to the
    detector's device (by its device registry ID)."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"sunshine_{entry_id}_{source_id}")},
        name=name,
        entry_type=DeviceEntryType.SERVICE,
        model="PV string" if kind == "pv" else "Light sensor",
        via_device_id=detector_device_id,
    )


def area_device(entry_id: str, name: str) -> DeviceInfo:
    """The device of an area (awnings add-on), identified by its entry."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"area_{entry_id}")},
        name=name,
        entry_type=DeviceEntryType.SERVICE,
        model="Area",
    )


def awning_device(entry_id: str, name: str) -> DeviceInfo:
    """The device of an awning (awnings add-on), identified by its entry."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"awning_{entry_id}")},
        name=name,
        entry_type=DeviceEntryType.SERVICE,
        model="Awning",
    )


def periods_attribute(periods: list[Period]) -> list[dict[str, str]]:
    """Periods as a list of {start, end}, in local time (ISO format), for
    an attribute (a window's or an area's periods_today and
    periods_tomorrow)."""
    return [
        {
            "start": dt_util.as_local(start).isoformat(),
            "end": dt_util.as_local(end).isoformat(),
        }
        for start, end in periods
    ]
