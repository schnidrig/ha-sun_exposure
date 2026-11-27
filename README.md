# ha-sun_exposure

Custom Home Assistant integration `sun_exposure`: a binary sensor per window that
is **on while the sun shines through it**. It reads the sun's azimuth and
elevation from `sun.sun` and compares them with the window's opening, which you
describe as sections bounded by obstacles (horizon, balconies, roofs).

## Configuration (YAML)

Configured as a `binary_sensor` platform for now; a config flow is planned.
`examples/` is gitignored: keep your real window definitions there (or directly
in your Home Assistant config), not in this repo.

```yaml
binary_sensor:
  - platform: sun_exposure
    name: Living Room        # entity name; unique ID is "sun_exposure_<name>"
    orientation: 180         # azimuth perpendicular to the window
    openings:
      - azimuth: 100         # section from 100° ...
        above:               # sun must be above this limit (horizon at 4°)
          - { elevation: 4 }
        below:               # ... and below this one (a balcony)
          - { azimuth: 180, elevation: 55 }
      - azimuth: 170         # ... to 170°, next section
        above:               # a roof edge through two points
          - { azimuth: 170, elevation: 6 }
          - { azimuth: 210, elevation: 14 }
        below:
          - { azimuth: 180, elevation: 55 }
      - azimuth: 270         # end marker: the sun is never in after 270°
```

- `openings` are sections sorted by `azimuth`. Each lasts until the next one; the
  last only marks the end. Before the first and after the last, the sensor is off.
- `above` / `below` are optional limits, each given by one or two points
  (azimuth/elevation, as seen from the window):
  - one point without `azimuth`: the horizon at that elevation
  - one point with `azimuth`: a horizontal line through it (e.g. a balcony)
  - two points: a line through both (e.g. a roof edge). Instead of the second
    point's position you can give an `angle` on the first point.
- The state is `unknown` while `sun.sun` has no position.

The `sun` integration must be set up (it is part of `default_config`).

## Development

```bash
uv venv && uv pip install -r requirements_dev.txt   # done by link-integration.sh
.venv/bin/pytest
.venv/bin/ruff check .
```

The geometry lives in `custom_components/sun_exposure/exposure.py` and has no
Home Assistant dependencies.
