# Window definitions from your house plans, with Claude Code

If you have plans of your house, an AI coding assistant like
[Claude Code](https://claude.com/claude-code) can turn them into window definitions for all your
windows at once: it reads the plans, writes a description of the house, computes what blocks the
sun at each window, and gives you the YAML for *Enter as YAML* and the preview images to check.

This page gives you the instructions to paste. There are two versions:

- **In Switzerland**, the surroundings (neighbouring houses, trees, hills) come from open swisstopo
  map data, computed by the script in `tools/`. The result is good enough to use as it is, once
  you've checked the previews.
- **Elsewhere**, the same script computes the own house (roof, overhangs, balconies) from the
  plans in the same way. For the surroundings it uses open lidar data if your country or region
  publishes it, the PVGIS terrain horizon for the hills, and your own measurements for what's
  left.

## What you need

- **Plans**, as PDFs or images: floor plans of every floor with a window (the window widths and
  their positions along the walls), elevations or sections (the heights of the glass, the roof,
  the balconies), and ideally the roof plan and the site plan (the floor's height above sea
  level). The finer the scale, the better (1:50 or 1:20).
- **The names of your windows** as you want them in Home Assistant (or as they already are).
- **The location**: a point on your roof's ridge, as latitude and longitude. Your Home Assistant
  home location is usually close enough to start; the assistant can refine it.
- **Claude Code**, and [uv](https://docs.astral.sh/uv/) (Claude Code can install it).

Make a folder, copy the plans into a `plans/` subfolder, open Claude Code in that folder and paste
one of the instructions below. Fill in the parts in `<angle brackets>` first.

Your plans and address go to the AI service. The script also sends the location to public
services for the map data: swisstopo in Switzerland, PVGIS (EU Joint Research Centre) elsewhere.

## In Switzerland

```text
I want window definitions for the Home Assistant integration sun_exposure
(https://github.com/schnidrig/ha-sun_exposure) for all windows of my house, computed
from my house plans and swisstopo map data.

- Plans: plans/ in this folder.
- Location: <lat, lon> (a point on the roof; refine it from the lidar if needed).
- Windows and their names in Home Assistant: <list them, e.g. "Living room (the big
  window facing the garden), Kitchen, Bedroom (upstairs, west)", or: "all glazed
  windows and doors; suggest names">.

How to do it:

1. Clone the repository into ./ha-sun_exposure. Read the sections "The format
   of a window", "Measuring your window" and "Generate it from your plans and map data" in
   its docs/describing-a-window.md, and
   tools/house_example.yaml, which explains the house file for
   tools/window_from_map.py.
2. Read all the plans. Collect, with the plan each number comes from: the outer wall
   dimensions, the roof (type, pitch, how far it reaches beyond the walls on each
   side, including the gutter; give both verges when the plans show them, so the roof
   ends there), balconies and canopies (depth, height of their
   underside, where along the wall), and every window: wall, width, position along
   the wall, height of the bottom and top of the glass above the ground floor. For
   every upper floor, the height of its finished floor above the ground floor (for
   the windows' room_floor, which the sill height is measured from). Roof windows:
   the slope, their size and position. The ground floor's height above sea
   level from the site plan or the sections.
3. Write house.yaml in this folder, with comments saying where each value comes
   from. Pin the swisstopo data years (data:) so every run gives the same files.
   Write generate.sh to rerun the script on house.yaml with a download cache in
   .cache/.
4. Run it. Compare what it fitted from the lidar (roof direction, pitch, ridge height,
   eaves) with the plans; if they disagree by more than a little, find out why
   before going on. Plans' north arrows are often a few degrees off.
5. Look at every preview image. Do they make sense (the sun coming in at plausible
   times, the own roof and balcony where they should be)?
6. Write README.md: how to rerun, where the numbers come from, and a "Worth
   checking" list of everything you weren't sure about (which room a window
   belongs to, values you had to guess, windows the lidar shows something odd in
   front of, sizes or heights that disagree between plans).

Ask me whenever the plans are ambiguous instead of guessing, e.g. which window is
which room. Don't change the integration's code.
<optional, if you have PV: Also add my PV strings, for the sunshine detector's
source views: <layout, e.g. "plans/roof-pv.png shows which modules belong to which
string">; use parts and sunlit: all as in house_example.yaml.>
```

When it's done, paste each `<window>.yaml` into *Add window → Enter as YAML*. To update a window
you already have, open its options: paste the file from `openings:` on into the openings field,
and enter `glass_height` and `sill_height` in the collapsed heights section, because they come
before `openings:` in the file. How far the sun may reach into each room isn't in the files: set
it on each window's device ([Depth and Measuring height](using-it.md#depth-and-measuring-height)).
Then go through the "Worth checking" list, and compare a few previews with what you actually see
from the window.

## Outside Switzerland

```text
I want window definitions for the Home Assistant integration sun_exposure
(https://github.com/schnidrig/ha-sun_exposure) for all windows of my house, computed
from my house plans with its script tools/window_from_map.py. I live in <country>.

- Plans: plans/ in this folder.
- Location: <lat, lon> (a point on the roof), <address or town, for finding map data>.
- Windows and their names in Home Assistant: <list them, or: "all glazed windows and
  doors; suggest names">.

How to do it:

1. Clone the repository into ./ha-sun_exposure. Read the sections "The format
   of a window", "Measuring your window" and "Generate it from your plans and map
   data" in its docs/describing-a-window.md, and tools/house_example.yaml, which explains the house file, including
   the options for outside Switzerland (data:, far_horizon:, horizon:).
2. Find out whether my country or region publishes an open lidar surface model (DSM,
   with buildings and trees) and terrain model (DTM) covering my house, at 1 m or
   better. Tell me what you found, how old it is and its licence before
   downloading. If there is one, download the tiles covering 400 m around the house
   into lidar/, as GeoTIFF. Check that both have the same height reference and
   find out which one it is.
3. Read all the plans. Collect, with the plan each number comes from: the outer wall
   dimensions, the roof (type, pitch, how far it reaches beyond the walls on each
   side, including the gutter; give both verges when the plans show them, so the roof
   ends there), balconies and canopies (depth, height of their
   underside, where along the wall), and every window: wall, width, position along
   the wall, height of the bottom and top of the glass above the ground floor. For
   every upper floor, the height of its finished floor above the ground floor (for
   the windows' room_floor, which the sill height is measured from). Roof windows:
   the slope, their size and position. The ground floor's height in the
   lidar's height reference (from the site plan or the sections).
4. Write house.yaml in this folder, with comments saying where each value comes
   from, and generate.sh to rerun the script with a download cache in .cache/.
   - With lidar: data: with the files; the roof's direction, pitch and height can
     come from the lidar (auto).
   - Without lidar: data: none, the location in the middle of the house, and all
     roof values from the plans; the roof's direction from the plans and a map
     (true north, not the plans' north arrow without checking it).
   - time_zone: mine.
5. Run it. With lidar, compare what it fitted (roof direction, pitch, ridge height,
   eaves) with the plans; if they disagree by more than a little, find out why.
6. Look at every preview image. Then tell me what the data can't know and I should
   measure at which window: without lidar, the neighbouring houses and trees; with
   lidar, anything newer than the data. Say exactly what to measure (azimuth and
   elevation of the points where the skyline changes, see "Measuring your window").
   Add my measurements as horizon: points and run it again.
7. Write README.md: how to rerun, where every number comes from, and a "Worth
   checking" list (guesses, ambiguities, which parts of the horizon come from data
   and which from measurements, and how old the data is).

Ask me whenever the plans are ambiguous instead of guessing, e.g. which window is
which room. Don't change the integration's code or the script.
```

Without lidar data, the definitions are only as good as the measurements of the surroundings. The
part from the plans (your own roof, overhangs and balconies) is usually the more precise one. You
can correct the rest later from the sun's readings, as described in "Let the sun measure it" in
[Describing a window](describing-a-window.md#measuring-your-window).

## Checking the result

Whichever way you made them, treat the definitions like any measurement:

- Compare the previews with the real view on a sunny day: is the sun where the preview puts it?
- In the first weeks, check when the window sensor turns on and off against what you see.
  `sun.sun`'s azimuth and elevation at the moment the sun really comes in or goes are points on
  the edge; correct the window with them.
- Trees grow and get cut, and the map data has a date. Rerun or correct after big changes.
