# Sun Exposure: notes for AI assistants

The docs are the spec. Where docs and code disagree, ask which one is meant.

| Docs | Code |
|---|---|
| `README.md`: pitch, what you get, install, getting started | everything; keep it short |
| `docs/describing-a-window.md`: the window model, the format, measuring, plants | `exposure.py`, `schema.py`, `config_flow.py`, `tools/window_from_map.py` |
| `docs/using-it.md`: entities, calendar, previews, dashboard, real sunshine | `binary_sensor.py`, `sensor.py`, `calendar.py`, `image.py`, `preview.py`, `frontend/sun-exposure-strategy.js` |
| `docs/sunshine-detector.md`: sources, calibration, thresholds, test results | `sunshine.py`, `detection.py`, `button.py` |
| `docs/math.md`: profile angle, inclined lines, great circles | `exposure.py` |
| `docs/development.md` | tests, `docs/make_figures.py` |

## Keep in sync

- A user-visible change updates the docs, `translations/en.json` and, if it
  touches the dashboard, the strategy JS, in the same commit.
- The dashboard links to `README.md#overview-dashboard`: keep that heading.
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

- The detector's test results in `docs/sunshine-detector.md`: the 14 kWp
  array, MeteoSwiss 7 km away, April 2024 to November 2026, the 98 % / 6 %
  results, the summer and winter split, the shaded string, the on-delay table.
- "Take the worst case" when measuring, the clear-sky index ranges, the
  30,000 lx rule of thumb, bright thin cloud as the main cause of false alarms.

## Naming and style

- Window entities are named by what they're based on: *Clear-sky sun …*
  (geometry, knows the future) or *Sunshine …* (what actually happens).
  The clear-sky entities stay pure geometry.
- Docs use plain words, short sentences, British spelling (neighbour), and
  explain with the made-up "Living Room" window from `tests/const.py`.
- The integration does one job, window sensors; it doesn't automate blinds.
