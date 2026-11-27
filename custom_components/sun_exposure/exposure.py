"""Sun exposure geometry: is a window lit for a given sun azimuth/elevation.

Pure computation, no Home Assistant dependencies.

A window is described by its orientation (azimuth perpendicular to the window)
and a list of openings. Each opening starts at an azimuth and lasts until the
next one; the last opening is only an end marker. Within an opening, the sun
must be above the `above` limit and below the `below` limit (either may be
missing). A limit is given by points:

- one point without azimuth: follows the horizon at that elevation (Horizon)
- one point with azimuth: a horizontal line through that point (HLine),
  e.g. a balcony
- two points: a line through both points (Line), e.g. an oblique roof edge;
  if the first point has an `angle`, that angle is used instead of the second
  point
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
import logging
import math
from typing import Any

_LOGGER = logging.getLogger(__name__)

type Point = Mapping[str, float]


class SunExposureLimit(ABC):
    """Sun exposure limit definition."""

    def __init__(self, orientation: float) -> None:
        """Initialize.

        - orientation: orientation of window i.e. azimuth perpendicular to window
        """
        self._orientation = orientation

    @abstractmethod
    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Calculate the elevation of the limit at given azimuth."""

    def _calculateProfileAngle(self, elevation: float, azimuth: float) -> float:
        """Calculate profile angle for a hline."""
        return math.degrees(
            math.atan(
                math.tan(math.radians(elevation))
                / math.cos(math.radians(azimuth - self._orientation))
            )
        )

    def _getElevationAtAzimuth(self, azimuth: float, profileAngle: float) -> float:
        """Calculate the elevation of a hline limit at given azimuth/profile angle."""
        _LOGGER.debug("%s;%s", azimuth, profileAngle)
        return math.degrees(
            math.atan(
                math.cos(math.radians(azimuth - self._orientation))
                * math.tan(math.radians(profileAngle))
            )
        )


class Horizon(SunExposureLimit):
    """Limit following horizon on specific elevation."""

    def __init__(self, orientation: float, elevation: float) -> None:
        """Initialize."""
        super().__init__(orientation)
        self.elevation = elevation

    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Return the constant elevation."""
        return self.elevation


class HLine(SunExposureLimit):
    """Limit following a horizontal line.

    E. g. a balcony partially shading a window.
    """

    def __init__(self, orientation: float, elevation: float, azimuth: float) -> None:
        """Initialize.

        - orientation: orientation of window i.e. azimuth perpendicular to window
        - elevation: elevation of a point on the horizontal line
        - azimuth: azimuth of the same point on the horizontal line
        """
        super().__init__(orientation)
        self.profileAngle = self._calculateProfileAngle(elevation, azimuth)
        _LOGGER.debug("profileAngle: %s", self.profileAngle)

    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Return the elevation of the line at the given azimuth."""
        return self._getElevationAtAzimuth(azimuth, self.profileAngle)


class Line(SunExposureLimit):
    """Limit following a line.

    E. g. an oblique roof partially shading a window.
    """

    def __init__(self, orientation: float, line: Sequence[Point]) -> None:
        """Initialize.

        - orientation: azimuth perpendicular to window
        - line: two points on the line e.g.
            - [{ azimuth: 170, elevation: 6}, { azimuth: 210, elevation: 14}]
        """
        super().__init__(orientation)
        a1 = math.radians(line[0]["azimuth"] - self._orientation)
        e1 = math.radians(
            self._calculateProfileAngle(line[0]["elevation"], line[0]["azimuth"])
        )
        angle = line[0].get("angle")
        if angle is not None:
            self.tan_gamma = math.tan(math.radians(angle))
        else:
            a2 = math.radians(line[1]["azimuth"] - self._orientation)
            e2 = math.radians(
                self._calculateProfileAngle(line[1]["elevation"], line[1]["azimuth"])
            )
            self.tan_gamma = (math.tan(e1) - math.tan(e2)) / (
                math.tan(a2) - math.tan(a1)
            )
        self.tan_e0 = math.tan(e1) + self.tan_gamma * math.tan(a1)
        _LOGGER.debug(
            "Gamma: %s; E0:%s",
            math.degrees(math.atan(self.tan_gamma)),
            math.degrees(math.atan(self.tan_e0)),
        )

    def getElevationAtAzimuth(self, azimuth: float) -> float:
        """Return the elevation of the line at the given azimuth."""
        e = math.atan(
            self.tan_e0
            - self.tan_gamma * math.tan(math.radians(azimuth - self._orientation))
        )
        return self._getElevationAtAzimuth(azimuth, math.degrees(e))


class SunExposure:
    """Sun exposure of one window."""

    def __init__(self, config: Mapping[str, Any]) -> None:
        """Initialize from a config with `orientation` and `openings`."""
        self.config = config
        self.openings: dict[float, dict[str, SunExposureLimit | None]] = {}
        self.orientation: float = config["orientation"]
        self._parseSunOpenings(config["openings"])

    def _parseSunOpenings(self, openings: Sequence[Mapping[str, Any]]) -> None:
        """Parse openings definition and generate SunExposureLimit objects."""
        for opening_config in openings:
            opening: dict[str, SunExposureLimit | None] = {}
            for limit in ("above", "below"):
                if opening_config.get(limit) is None:
                    # stop marker, no more sections
                    opening[limit] = None
                elif len(opening_config[limit]) == 2:
                    # two points define a line
                    opening[limit] = Line(self.orientation, opening_config[limit])
                elif opening_config[limit][0].get("azimuth") is None:
                    # no azimuth: follow the horizon at a specific elevation
                    opening[limit] = Horizon(
                        self.orientation, opening_config[limit][0]["elevation"]
                    )
                else:
                    # only one point means its a horizontal line
                    opening[limit] = HLine(
                        self.orientation,
                        opening_config[limit][0]["elevation"],
                        opening_config[limit][0]["azimuth"],
                    )
            self.openings[opening_config["azimuth"]] = opening

    def isSunlit(self, azimuth: float, elevation: float) -> bool:
        """Determine if window is currently exposed to sun."""
        _LOGGER.debug("%s-%s", azimuth, elevation)
        sections = sorted(self.openings)
        section = None
        for i in sections:
            if float(i) > float(azimuth):
                break
            section = i
        _LOGGER.debug("section: %s of %s", section, sections)
        if section is None or section == sections[-1]:
            return False
        sunlit = True
        if (above := self.openings[section].get("above")) is not None:
            e1 = above.getElevationAtAzimuth(azimuth)
            _LOGGER.debug("above: %s>%s", elevation, e1)
            sunlit = float(elevation) > e1
        if (below := self.openings[section].get("below")) is not None:
            e2 = below.getElevationAtAzimuth(azimuth)
            _LOGGER.debug("below: %s<%s", elevation, e2)
            sunlit = sunlit and (float(elevation) < e2)
        return sunlit
