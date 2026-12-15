# Development

Please don't open large pull requests. With AI, code is cheap; what counts
is the idea and the design. Instead, open an issue with your idea or wish
and let's talk about it. Once the design is settled, the implementation is
the easy part. Pull requests for small bug fixes are welcome.

```bash
uv venv && uv pip install -r requirements_dev.txt
.venv/bin/pytest
.venv/bin/ruff check .
```

The overview dashboard is generated in the browser by
`custom_components/sun_exposure/frontend/sun-exposure-strategy.js` (plain
JavaScript, no build step). The tests only check that it's served; check
changes to it in a browser.

Other dashboards use it too: shade_control's dashboard calls
`windowEntities(entityId, entities, hass)` on the strategy class
(`customElements.get("ll-strategy-dashboard-sun-exposure")`) to find the
window behind a sun sensor: its name, area, floor, orientation and the
entity of each role. It also appends this dashboard's pages to its own,
from `generate(config, hass)`. Both methods are an interface between the
two repositories: keep their arguments and results, or change both
together.

The geometry lives in `custom_components/sun_exposure/exposure.py`, the preview
pictures in `preview.py`; neither has Home Assistant dependencies.

`docs/real-view.svg`, `docs/window-view.svg`, `docs/sky-chart.svg`,
`docs/preview.svg`, `docs/preview-summer.svg` and `docs/quick-start.svg` are generated from the example window in
`tests/const.py` using that geometry (the real view is an illustration in the
projection of the preview's `WindowView`, the window view is `WindowView` with
labels added, the previews the preview image itself, `quick-start.svg` with the quick start's crude openings, facing east); `docs/math.svg`,
`docs/azimuth-elevation.svg` and `docs/great-circle.svg` are fixed constructions.
`docs/open-limit.svg`, `docs/open-limit-balcony.svg`, `docs/open-limit-desk.svg`,
`docs/slats.svg` and `docs/profile-angle.svg` use the same geometry on their own
example heights, set in `docs/make_figures.py`.
After changing the example or the geometry, regenerate them:

```bash
.venv/bin/python docs/make_figures.py
```

The plan and side views are drawn by hand.

`tools/window_from_map.py` (windows from house plans and map data) is a standalone script
with its dependencies in its header, for `uv run`; it uses `exposure.py` and
`preview.py` directly. Its geometry is tested in
`tests/test_window_from_map.py` (without downloads).
