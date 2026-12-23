# Sun Exposure: notes for AI assistants

The docs are the spec. Where docs and code disagree, ask which one is meant.

| Docs | Code |
|---|---|
| `README.md`: pitch, what you get, install, getting started | everything; keep it short |
| `docs/how-it-works.md`: the window model (azimuth, elevation, openings, edges, sky chart) | `exposure.py`, `preview.py` |
| `docs/describing-a-window.md`: in the UI, the format, heights, plants | `schema.py`, `config_flow.py` |
| `docs/measuring.md`: at the window, by the sun, worst case, plans and map data | `tools/window_from_map.py` |
| `docs/entities.md`: the window's entities, clear-sky sensors, calendar | `binary_sensor.py`, `sensor.py`, `calendar.py` |
| `docs/shading.md`: open limit, depth and measuring height, profile angle | `exposure.py`, `sensor.py`, `number.py` |
| `docs/previews.md`: the preview images | `image.py`, `preview.py` |
| `docs/dashboard.md`: the overview dashboard and its cards | `frontend/` |
| `docs/sunshine-detector.md`: the window's sunshine sensor, setting up a detector, its sources, its cards | `sunshine.py`, `config_flow.py`, `frontend/sun-exposure-detector-card.js`, `frontend/sun-exposure-source-card.js` |
| `docs/how-the-detector-decides.md`: combining, limitations, calibration, thresholds, test results | `sunshine.py`, `detection.py`, `button.py` |
| `docs/math.md`: profile angle, inclined lines, great circles, awnings | `exposure.py`, `awning.py` |
| `docs/awnings.md` (optional add-on): facades, areas, awnings, their entities, valance strategy, calendars and pictures | `awning.py`, `awning_manager.py`, `awning_entities.py`, `awning_forecast.py`, `awning_preview.py`, `config_flow_awnings.py`, `switch.py`, `select.py`, `calendar.py`, `image.py`, `frontend/sun-exposure-awning-card.js` |
| `docs/awnings-measuring.md`: the height zero, positions, the valance's edge, areas | `placement.py`, `schema.py`, `tools/window_from_map.py` |
| `docs/development.md` | tests, `docs/make_figures.py`, `docs/awning_figures.py` |

## Keep in sync

- A user-visible change updates the docs, `translations/en.json` and, if it
  touches the dashboard, the strategy JS, in the same commit.
- The dashboard links to `README.md#overview-dashboard`: keep that heading.
- The README's Documentation section is the table of contents of `docs/`:
  a page or chapter added, moved or renamed updates it.
- The forms link to the format with `{format_url}` (`FORMAT_URL` in
  `const.py`): keep the anchor `#the-format-of-a-window` in
  `docs/describing-a-window.md`. Menus can't take placeholders (see
  `test_menu_texts_have_no_placeholders`), and hassfest rejects URLs
  written into translations.
- Figures generated from `tests/const.py` are regenerated with
  `docs/make_figures.py` after changing the example or the geometry.

## Not recoverable from the code

Don't drop these when rewriting the docs: they come from measurements and
experience, not from the code.

- The detector's test results in `docs/how-the-detector-decides.md`: the 14 kWp
  array, MeteoSwiss 7 km away, April 2024 to November 2026, the 98 % / 6 %
  results, the summer and winter split, the shaded string, the on-delay table.
- "Take the worst case" when measuring (`docs/measuring.md`), the clear-sky index ranges, the
  30,000 lx rule of thumb, bright thin cloud as the main cause of false alarms.

## Naming and style

- Window entities are named by what they're based on: *Clear-sky sun …*
  (geometry, knows the future) or *Sunshine …* (what actually happens).
  The clear-sky entities stay pure geometry.
- Docs use plain words, short sentences, British spelling (neighbour), and
  explain with the made-up "Living Room" window from `tests/const.py`.
- The integration does one job, window sensors; it doesn't automate blinds.
