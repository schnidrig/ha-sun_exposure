# Sun Exposure for Home Assistant

Know when the sun shines through each of your windows, without a sensor at a
single one of them. `sun_exposure` describes what a window can see (the walls,
the balcony, the neighbour's roof, the forest on the horizon) and computes, to
the second, when the sun gets in: now, later today, and on any day ahead. It
works for a [plant in the garden](#plants-and-gardens) too.

![Illustration of the view out of the example window on 21 December at 11:00: a snowy winter scene between two plastered walls. A concrete balcony hangs over the left part, the wooden overhang of the own roof slopes down across the top right. A neighbour's house stands on the right, its right end closer than its left, and a forest lies far away along the horizon. The low sun shines in a clear sky below the balcony.](docs/real-view.svg)

*An example: the view out of a window on 21 December at 11:00, with a balcony
above, the own roof, a neighbour's house, a distant forest and a wall at each
side. The next picture shows how the integration sees it.*

![Preview image of the example window "Living Room" at 11:00 on 21 December: the flat view out of the window with the balcony and the own roof in grey at the top, the forest and the neighbour's house in green at the bottom, and walls at both sides. Today's sun path crosses from left to right low over the forest, with a dot and the time at each full hour from 08:00 to 16:00. It's thick from about 08:10 to 14:08, while the sun shines in under the balcony, and dashed before, and after it goes behind the neighbour's roof. A big dot marks the sun now, at azimuth 166° and elevation 18°. Behind it, thin lines show the sun's path in each month of the year, labelled at their right end, from December low over the forest up to May and July above the balcony; the open sky between the December and the June path, where the sun passes at some time of year, is pale yellow instead of blue.](docs/preview.svg)

*The preview image of a window in Home Assistant on 21 December: the obstacles
as seen through the glass, today's sun path with the full hours, thick while the
sun shines in, and the sun right now. The low winter sun comes in under the
balcony from 08:10 until it goes behind the neighbour's roof at 14:08. The thin
lines are the sun's path in the other months, and the pale yellow sky the part
it passes through in a year.*

![Preview image of the same window at 13:00 on 15 August. The sun path now runs high, above the balcony, from 09:00 on the left to 15:00 on the right. It's dashed nearly all day, and thick only from about 12:30 to 13:50, where it passes through the gap between the end of the balcony and the own roof. A big dot marks the sun now in that gap, at azimuth 204° and elevation 55°. The thin lines of the sun's path in each month are the same as in December.](docs/preview-summer.svg)

*The same window on 15 August. The high summer sun passes over the balcony and
gets in only through the gap between the balcony and the roof, for about an
hour and a half around noon. Different time of year, different sunny hours:
the integration knows them for every day.*

## What you get

For each window (or plant), Home Assistant gets:

- **Clear-sky sun**, a binary sensor that is **on while the sun would shine
  in under a clear sky**, and **Sunshine**, on while it actually does: close
  the blinds, or know when a room heats up.
- **A [calendar](#calendar-when-the-sun-will-come)** of the clear-sky
  periods, so automations can act *before* the sun arrives.
- **[Clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long)**: when
  the sun comes next, until when it stays, and how many hours today and
  tomorrow; and **Sunshine today**, the hours it actually shone in so far.
- **Two [preview images](#preview-the-view-out-of-the-window)** of the view out
  of the window, like the one above, to check the description against reality
  and to show on a dashboard.

They're grouped in one device per window, named after it. Give the device an
area (its room) and it shows up there in Home Assistant, and in the overview
dashboard.

An [overview dashboard](#overview-dashboard) shows the images of all windows,
without any configuration.

### Clear-sky sun or sunshine?

Every entity's name starts with what it's based on:

- **Clear-sky sun …** is computed from the window's geometry, as if the sky
  were clear: *Clear-sky sun*, *Clear-sky sun next*, *Clear-sky sun until*,
  *Clear-sky sun today*, *Clear-sky sun tomorrow*, and the calendar. It
  knows the future, but not the clouds.
- **Sunshine …** is what actually happens: *Sunshine* and *Sunshine today*.
  Give the window a [sunshine sensor](#combining-with-real-sunshine) (such as
  a [sunshine detector](#sunshine-detector)) and they follow it. Without
  one, they assume a clear sky and are the same as their clear-sky
  counterparts, so automations can use them from the start and become
  accurate once you add a sunshine sensor.

*Clear-sky sun today* is the whole day's total, known in the morning;
*Sunshine today* is the time so far, and grows during the day.

**Upgrading from the first version.** Its binary sensor, named just like the
window (`binary_sensor.<name>`), is still there for now, with its entity ID
and history: it is now a copy of *Sunshine* (the same as *Clear-sky sun* until
you add a sunshine sensor). Move your automations to *Sunshine* or *Clear-sky
sun*: it will go away in a later version.

**One sensor on the roof instead of one at every window.** Whether the sun can
reach a window is geometry, and that's what this integration computes. Whether
it's actually shining, or hiding behind clouds, is the same for the whole house.
Combine the window sensors with a single brightness or sunshine sensor in a spot
without obstacles, for example on the roof, and you get the same answer as a
physical sensor at every corner of every window in the house: as precise as your
window measurements, with no hardware at the windows, and with a forecast of
when the sun will come that no physical sensor can give. No sensor on the roof? A
good weather integration (sunshine, cloud cover) works too: a little less precise,
because it describes your area rather than your roof, but still very good. And
if you have a PV system, it already is a sensor on the roof: the integration's
[sunshine detector](#sunshine-detector) turns its strings, and any light
sensors, into one. See
[Combining with real sunshine](#combining-with-real-sunshine).

Contents
  - [What you get](#what-you-get)
  - [Installation](#installation)
  - [Quick start](#quick-start)
  - [How it works](#how-it-works)
  - [Configuration](#configuration)
  - [Using it](#using-it)
  - [The math](#the-math)
  - [Development](#development)
  - [License](#license)

## Installation

**With HACS:** add `https://github.com/schnidrig/ha-sun_exposure` as a custom
repository of type *Integration*, download *Sun Exposure*, and restart Home
Assistant.

**Manually:** copy `custom_components/sun_exposure` into the `custom_components`
folder of your Home Assistant configuration, and restart.

Requires Home Assistant 2026.10 or later.

## Quick start

1. [Install](#installation) the integration and restart Home Assistant.
2. Read how a window is described: [openings](#1-openings-where-the-view-changes),
   [`above` and `below`](#2-in-each-opening-above-and-below) and
   [edges as lines](#3-the-view-out-of-the-window-edges-as-lines).
3. [Measure your window](#measuring-your-window).
4. [Add it in the UI](#in-the-ui), and compare its
   [preview image](#preview-the-view-out-of-the-window) with the real view.

## How it works

The integration computes the sun's position (azimuth and elevation) for your home
location, the same values Home Assistant's `sun.sun` shows, and checks it against
a description of what the window can see: in which directions it looks out, and
which obstacles (forest, roofs, balconies, other houses) block the sun in each
direction.

### Azimuth and elevation

Two angles describe where the sun is in the sky, and every number in this
integration is one of them:

![A house with a gable roof and a window in its south wall, the sun in the south-west sky and a sunray from the sun to the window. At the window, a compass circle at window height marks north 0°, east 90°, south 180° and west 270°. A green arc runs clockwise from north to the sun's direction: the azimuth, 225°. A purple arc rises from the horizontal up to the sunray: the elevation, 38°.](docs/azimuth-elevation.svg)

- **Azimuth** is the compass direction of the sun. Stand at the window, face
  north, and turn clockwise until you face the sun: the angle you turned is the
  azimuth. 0° is north, 90° east, 180° south, 270° west. In the picture the sun
  is in the south-west, at 225°.
- **Elevation** is how high the sun stands above the horizon: 0° on the horizon,
  90° straight overhead. In the picture it's 38°.

Over a day the azimuth moves from east to west (in the northern hemisphere, through
the south), and the elevation rises until midday and falls again. Home
Assistant's `sun.sun` entity has both as attributes, `azimuth` and `elevation`;
you can see them under Developer tools > States.

Everything else in this README uses the same two angles, as seen from the window:
the direction the window faces, the directions where the view changes, and the
points on the edges of obstacles.

The sensor treats the window as a single point (see [Measuring your window](#measuring-your-window)
for what that means in practice).

The pictures below describe one made-up window, "Living Room", facing south.

### 1. Openings: where the view changes

![Plan view of a south-facing window. Walls left and right of the window limit the view to 120° to 240°. Three wedges fan out: opening 1 from 120° to 190° under a balcony, opening 2 from 190° to 205° where the balcony has ended, opening 3 from 205° to 240° where a neighbour's house stands. A forest lies far away to the south, and the house's own roof edge runs above the window.](docs/plan-view.svg)

`orientation` is the direction the window faces, the azimuth perpendicular to the
glass. Here: 180°, south.

`openings` divide the view into sections by azimuth. A new opening starts wherever
the obstacles change:

- **Opening 1 starts** at the first azimuth where the sun could get in at all.
  Before it, something blocks every elevation: here a wall at 120°; it could also
  be a tall building or the window reveal. In this opening the forest blocks the
  sun from below and the balcony from above.
- **Opening 2 starts** at 190°, where the balcony ends. Above, the view now opens
  up to the house's own roof edge. Below, it's still the forest.
- **Opening 3 starts** at 205°, where the neighbour's house begins to block the
  sun from below. The roof edge still limits it from above.
- **The last entry** (240°) only marks where the view ends, at another wall.

Before the first and after the last azimuth the sensor is always off.

**Across north.** The azimuths keep increasing from left to right, even where the
view crosses north: they go on past 360° (or start below 0°). A window facing
north, with walls at 270° and 90°, has its openings from 270° to 450° (or from −90°
to 90°): 270, 330, 380 means 270°, 330° and 20°. The view can't be more than 360°
wide, from the first azimuth to the last.

### 2. In each opening: `above` and `below`

![Side view through the window wall. The sun gets in between two dashed lines from the window: one at 3° grazing the distant forest, one at 50° grazing the balcony edge above the window. A sun at 30° shines in; a high sun is blocked by the balcony; a sun at 2° is hidden by the forest.](docs/side-view.svg)

Within an opening, the sun has to be:

- **`above`** what blocks it from below (forest, hills, other houses), and
- **`below`** what blocks it from above (a balcony, the roof, the top of the window frame).

Both are optional. Without `above`, only the horizon limits the sun from below;
without `below`, nothing limits it from above.

### 3. The view out of the window: edges as lines

This is what the obstacles look like through the glass, as on a photo taken
straight out of the window. Edges that are straight in reality are straight
lines here too, which is how you describe them:

![View out of the window. Walls block the left and right edges. In opening 1 the underside of the balcony covers the top, its edge a horizontal line at 50°. In openings 2 and 3 the own roof covers the top, its edge a straight line falling to the right. A thin band of forest runs along the bottom of openings 1 and 2, and in opening 3 the neighbour's house rises from the horizon, its roof edge a straight line rising to the right. Dotted curves of constant elevation bend upwards towards the sides; dots mark the configured points on the edges.](docs/window-view.svg)

The scale on the left is the elevation straight out of the window (the dotted
vertical line). Towards the sides, the same elevation appears higher, as on any
photo: the dotted blue curves are lines of constant elevation, labelled at their
right end. Read a point's elevation from them, not from the scale on the left:
the dots are the configured points, e.g. the roof's `{ azimuth: 235, elevation: 40 }`
lies on the 40° curve. That's also why the forest, at a constant 3°, curves up at the edges: think of a ring
of trees at the same distance all around, which at the sides is much closer to
the plane of the window. A forest edge that runs in a straight line parallel to
the wall would look straight instead; describe that as a horizontal line. Far
away, the difference is small, so a horizon is usually good enough.

| | What you see | How to describe it | Limit |
|---|---|---|---|
| ① | something far away (forest, hills) | one point **without** `azimuth`: its elevation | horizon |
| ② | a horizontal edge parallel to the window, e.g. a balcony or a straight forest edge | one point **with** `azimuth` anywhere on the edge | horizontal line |
| ③ ④ | an inclined edge, e.g. a roof | **two points** on the edge, or **one point with an `angle`** | inclined line |

Roofs, your own or the neighbours', are rarely horizontal from where you stand,
so they're usually inclined lines.

`angle` is the slope of the line in this view, in degrees. Positive means it falls
towards larger azimuths (to the right, for a window facing south), negative means
it rises. Here the own roof is `{ azimuth: 190, elevation: 62, angle: 19.6 }` and
the neighbour's roof `{ azimuth: 205, elevation: 12, angle: -22.6 }`, the same
lines as their two points.

An edge parallel to the window wall appears at its true slope. So for the gable
edge of your own pitched roof above a window in the gable wall,
`angle` is simply the roof pitch, and one point on the edge is enough.

### 4. The result over the year: the sky chart

The same limits on a chart of azimuth and elevation, the numbers `sun.sun`
reports. The blue open sky is where the sensor turns on; the orange lines are the sun's
path on three days (at 47° N), thick while the window is lit:

![Sky chart with azimuth across and elevation up. Blue areas of open sky: opening 1 between the 3° forest line and the curved balcony line peaking at 50°; opening 2 between the forest and the falling roof line; opening 3 between the rising neighbour's roof line and the roof line. The June sun path runs above all blue areas; the March path runs through all of them; the December path is inside from about 130° to 210°.](docs/sky-chart.svg)

The straight edges look curved here, like straight lines in a panorama photo: the
chart spreads azimuth and elevation evenly, while the view out of the window keeps
straight edges straight. The balcony edge, for example, is at 50° straight out but
further away, and so lower, towards the sides. It works the other way round for
the forest: at a constant 3°, it's straight here and curved in the window view.

- **June:** the sun is higher than the balcony and the roof all day, so the window
  stays in the shade.
- **March/September:** the sun stays between the limits from 120° to 240°.
- **December:** the window is lit from about 130°, when the sun clears the forest,
  until about 210°, when it goes behind the neighbour's roof.

## Configuration

### In the UI

Go to **Settings > Devices & Services > Helpers > Create helper > Sun Exposure**,
and choose **Step by step** or **Enter as YAML**. (The third choice adds a
[sunshine detector](#sunshine-detector) instead of a window.)

*Enter as YAML* takes the whole window at once, in the [format below](#the-format-of-a-window),
for example copied from an existing configuration. *Step by step* walks through
the view from left to right, as described above:

1. the name, the `orientation`, and the azimuth where the view starts;
2. for each opening, what blocks the sun from below and from above, and the
   points of each obstacle (only the fields its shape needs);
3. after each opening, either the azimuth where the next one starts, or the
   azimuth where the view ends. Enter compass directions, going on clockwise: one
   smaller than the previous goes on past north (20° after 330°), and is stored
   as 380°.

Along the way you can add an optional description of the window and a note on
each opening and point, e.g. where or when you measured it; all of them can have
several lines.

Each window becomes its own entry with a sensor, and a [calendar](#calendar-when-the-sun-will-come) 
(disabled by default), [clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long) 
(only *Clear-sky sun today* enabled by default) and two [preview images](#preview-the-view-out-of-the-window).

To change a window later, open it under **Settings > Devices & services >
Helpers**, click kebab-menu icon then *Settings* and choose **Sun Exposure options**.
There you can edit the description, the orientation, and the openings in the
[format below](#the-format-of-a-window), and choose a sunshine sensor (see
[Combining with real sunshine](#combining-with-real-sunshine)).

### The format of a window

*Enter as YAML* takes a window in this format, and a window's options use the same
format for its openings. This is the window from the pictures:

```yaml
name: Living Room
orientation: 180
description: |                            # optional, may be multi-line
  Front window, facing the street.
  Measured in 2024 from the sofa.
openings:
  - azimuth: 120                          # opening 1: from the wall ...
    above:                                # ① forest far away
      - { elevation: 3 }
    below:                                # ② balcony edge
      - { azimuth: 180, elevation: 50 }
  - azimuth: 190                          # opening 2: the balcony ends
    note: The balcony ends here           # optional note on an opening
    above:                                # ① forest
      - { elevation: 3 }
    below:                                # ③ own roof edge, two points
      - { azimuth: 190, elevation: 62, note: measured 21 June }
      - { azimuth: 235, elevation: 40 }
  - azimuth: 205                          # opening 3: the neighbour's house
    above:                                # ④ neighbour's roof edge
      - { azimuth: 205, elevation: 12 }
      - { azimuth: 235, elevation: 20 }
    below:                                # ③ own roof edge, as a point and an angle
      - { azimuth: 190, elevation: 62, angle: 19.6 }
  - azimuth: 240                          # end: the other wall
```

| Key | Meaning |
|---|---|
| `name` | Name of the window and its entities. It can't be changed in the window's options; rename the entities in Home Assistant instead. |
| `orientation` | Azimuth perpendicular to the window. |
| `description` | Optional. Free text about the window, may be multi-line. Shown as an attribute of the sensor. |
| `openings` | At least two entries, by increasing `azimuth`. The last only marks the end. Across north, go on past 360 (or start below 0); at most 360° from the first to the last. |
| `openings[].azimuth` | Where this opening starts. |
| `openings[].above` | Optional. What blocks the sun from below: one or two points. |
| `openings[].below` | Optional. What blocks the sun from above: one or two points. |
| point `elevation` | Elevation of a point on the obstacle's edge. |
| point `azimuth` | Azimuth of that point. Leave it out for something far away (a horizon at a fixed elevation). |
| point `angle` | Slope of an inclined edge in the window view, instead of a second point. |
| `note` | Optional, on an opening or a point. Free text, e.g. where or when it was measured; may be multi-line. |


The sensor computes the sun's position itself, from Home Assistant's home location
(Settings > System > General), and switches exactly when the sun starts or stops
shining in. It doesn't need the `sun` integration.

### Measuring your window

You need the azimuth of every opening boundary, and one or two points on the edge
of every obstacle. There are two ways to get them.

**Measure at the window.** With a compass and an inclinometer (a phone app can do
both, a theodolite app or a clinometer is more precise), stand at the window's
point and sight along each edge:

- the azimuth of each opening boundary: the wall, where the balcony ends, where
  the neighbour's house starts
- for each edge, the azimuth and elevation of one point on it, or of two points
  if it's inclined

Use true north, not magnetic north: correct the compass reading by the magnetic
declination for your location, or use a phone app that does it for you. For the
gable edge of your own roof, the roof pitch gives you the `angle` directly.

**Let the sun measure it.** Over the year, note the sun's position whenever it
starts or stops shining in. Each reading is a point on the edge that blocked it:
read `azimuth` and `elevation` from the attributes of `sun.sun` (Developer tools >
States). Home Assistant doesn't keep a history of these attributes, so note them
at the moment. To look them up afterwards instead, enable the Sun integration's
*Solar azimuth* and *Solar elevation* sensors (Settings > Devices & services > Sun;
they're disabled by default): their values are recorded and appear in the history.
The sensor itself doesn't need them. Readings in different seasons give you
different points on the same edge, which is what an inclined line needs.
This needs no equipment and measures exactly what the sensor needs, but it takes
a year to cover every edge.

You can combine both: measure at the window to start, and correct points from the
sun's readings later.

**Take the worst case.** A real window isn't a point: the first rays of the sun
come in at a different corner of the window than the one where the last rays
leave. Experience shows it's best to always take the worst case: the position
where the sun first reaches any part of the window, and the one where it leaves
the last part. Measuring at the window, sight from the corner that sees the most
sky past each edge.

**Generate it from your plans and map data.** Your own house comes from your
plans: the wall sizes, balconies and windows, written into a small house file.
What blocks the sun from below depends on where you live:

- **In Switzerland**, open data of swisstopo describes every house and tree (a
  lidar surface model) and the terrain. The script downloads it, and the roof's
  direction, pitch and height can come from the lidar too.
- **Elsewhere, with open lidar data** (many countries and regions publish a
  surface and terrain model), download the tiles around your house and name the
  files in the house file. The hills further away come from the
  [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/en/) terrain horizon.
- **Without lidar data**, the script uses the PVGIS horizon for the hills; add
  what's closer (neighbours, trees) as measured horizon points, for the whole
  house or for one window.

The script in `tools/` turns the house file into one window definition per
window, ready for *Enter as YAML*, with both preview images. Where the sun never
gets (such as due north), the obstacles are fitted less closely: they don't change
when the window is sunlit, only how the previews look.

```bash
uv run tools/window_from_map.py tools/house_example.yaml --out my-windows
```

[`tools/house_example.yaml`](tools/house_example.yaml) explains the
format. The windows take the worst case over the whole glass. As with any
measurement, compare their previews with the real view: trees grow, and the
lidar doesn't know what's under a roof.

**Let an AI assistant do it from your plans.** Writing the house file from the
plans is the tedious part. [docs/windows-with-claude-code.md](docs/windows-with-claude-code.md)
has instructions to paste into Claude Code, in and outside Switzerland.

### Plants and gardens

Nothing in the geometry needs a window. For a plant, the openings can go all the
way round, for example from 0° to 360° (entered with *Enter as YAML*):

```yaml
name: Rose
orientation: 0                            # no window: any value works here
openings:
  - azimuth: 0                            # houses to the north
    above:
      - { elevation: 10 }
  - azimuth: 45                           # hedge running north-south, to the east
    above:
      - { azimuth: 45, elevation: 20 }
      - { azimuth: 135, elevation: 20 }
  - azimuth: 135                          # open fields to the south
    above:
      - { elevation: 5 }
  - azimuth: 225                          # garden shed roof
    above:
      - { azimuth: 225, elevation: 30 }
      - { azimuth: 260, elevation: 18 }
  - azimuth: 260                          # trees to the west
    above:
      - { elevation: 12 }
  - azimuth: 360                          # end: full circle
```

- For a view all the way round, end one full turn after the start: 0 to 360 as
  above, or for example 270 to 630 if the houses reach from the west round to the
  north. A plant with obstacles only on some sides can also start and end
  anywhere, like a window.
- Use a horizon for things far away, and **two points for every straight edge**,
  horizontal ones included. The hedge above is horizontal; its two points at the
  same elevation make it highest due east, where it's closest to the plant.
- Don't use one point with `azimuth` or an `angle`: both describe an edge relative
  to the window wall, the plane perpendicular to `orientation`. With only horizons
  and two-point edges, `orientation` doesn't matter, but it's still required.

For a plant, the number you usually want is the hours of direct sun per day:
*Clear-sky sun today* (`sensor.<name>_clear_sky_sun_today`) for a clear day,
and *Sunshine today* (`sensor.<name>_sunshine_today`) for the hours it
actually got so far today, with a [sunshine sensor](#sunshine-detector) in
the plant's options. Both add up every sunny period of the day: 2 h in the
morning and 3 h in the afternoon count as 5 h, even if a tree shades the rose
in between.

## Using it

*Clear-sky sun* works on its own; everything below builds on it.

### Calendar: when the sun will come

Each window also has a calendar, *Clear-sky sun* (`calendar.<name>_clear_sky_sun`),
whose events are the periods in which the sun will shine in under a clear sky: today, tomorrow and as far
ahead as you look in Home Assistant's calendar view. They're computed from the
same sun positions `sun.sun` reports, to the second.

That lets automations act *before* the sun arrives, with a calendar trigger and an
offset:

```yaml
automation:
  - alias: Close the living room blinds before the sun comes in
    triggers:
      - trigger: calendar
        event: start
        entity_id: calendar.living_room_clear_sky_sun
        offset: "-0:10:00"
    actions:
      - action: cover.close_cover
        target:
          entity_id: cover.living_room
```

Calendars are **disabled by default**. Enable the ones you want under **Settings >
Devices & Services > Helpers**: find `calendar.<name>_clear_sky_sun`, open it, and turn on
*Enabled* in its settings. A disabled calendar computes nothing.

The calendar is pure geometry: it says when the sun *would* shine in, not whether
clouds will be in the way. Combine it with a weather forecast or a brightness
sensor where that matters.

### Clear-sky sensors: when, until when, and how long

Each window also has four sensors from the same forecast, all under a clear
sky. *Clear-sky sun today* is enabled by default; the other three are
**disabled by default** like the calendar (enable them the same way):

| Sensor | Value | Example use |
|---|---|---|
| `sensor.<name>_clear_sky_sun_next` | when the sun next starts shining in | dashboard: "sun from 14:20" |
| `sensor.<name>_clear_sky_sun_until` | while it shines in, when it stops; otherwise unknown | dashboard: "sun until 16:05" |
| `sensor.<name>_clear_sky_sun_today` | total time today, in hours | plants: daily direct sun |
| `sensor.<name>_clear_sky_sun_tomorrow` | total time tomorrow, in hours | planning |

They update exactly when a period starts or ends, and at midnight. The two
timestamps work directly as time triggers:

```yaml
triggers:
  - trigger: time
    at: sensor.living_room_clear_sky_sun_next
```

*Clear-sky sun* (`binary_sensor.<name>_clear_sky_sun`) also has the window's
`orientation` as an attribute, and lists today's and tomorrow's
periods in its attributes `periods_today` and `periods_tomorrow`, as a list of
`start` and `end` times, for templates:

```yaml
{{ state_attr('binary_sensor.living_room_clear_sky_sun', 'periods_tomorrow') | count }} sunny periods tomorrow
```

### Overview dashboard

To see all windows at once, go to **Settings → Dashboards → Add dashboard**,
and pick **Sun Exposure** under *Community dashboards*. You don't need to write
YAML or install custom cards. The dashboard has three pages for the windows,
and one per [sunshine detector](#sunshine-detector):

- **Views:** the [flat view](#preview-the-view-out-of-the-window) of every
  window and plant, sorted by name.
- **Wide views:** their wide-angle views, and the sky charts.
- **Today:** one row per window: whether the sun shines in now (*Sunshine*)
  and how long it has today (*Sunshine today*), and from the
  [clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long) how long
  it would today and when the sun comes next, or, while it shines in, until
  when. Of the clear-sky sensors, only *Clear-sky sun today* is enabled by
  default: enable the others you want to see, and the page shows them.
- **One page per sunshine detector**, named after it: whether the sun shines,
  how long it has shone today, a **Sources and settings** tile that opens the detector on the integration
  page (its sources, *Add PV string*, *Add light sensor*; for
  administrators), its fallback sensors, the windows that use it (their
  *Sunshine*), and the last 24 hours of the detector, each of its
  sources and the fallbacks. Then a section per source: its own verdict, its
  clear-sky index and calibration, a *Recalibrate* button, what it measured
  against what it would have under a clear sky over the last 24 hours, its
  clear-sky index over the day, and the picture of its view, if it has one.

The pages group the windows by where they are. Give each window's device an
area (its room), and the areas a floor, under **Settings → Areas, labels &
zones**. A floor doesn't have to be a storey: a *Garden* floor works too.

- **By floor**, if any window's area has a floor: one group per floor, lowest
  first.
- **By area**, if the areas have no floors: one group per area.
- Not grouped, if no window has an area.

Windows without an area or floor come last, under *Other*.

Within each group, the windows follow the sun round the house, by their
`orientation`: north, east, south, then west (in the southern hemisphere
south, east, north, then west). Windows facing the same way are sorted by
name. After changing a window's orientation, reload the dashboard.

Tap a picture or a value to open its details. The dashboard is generated from
your windows: when you add, rename or delete one, change its area or floor,
or enable or disable its entities, it follows. Entities that you disable or
hide are left out.

If *Sun Exposure* isn't offered, check that you've added at least one window,
then reload the page in your browser (in the app, restart it).

To change how many pictures fit side by side, or how the windows are
grouped, edit the dashboard's YAML (the raw configuration editor):

```yaml
strategy:
  type: custom:sun-exposure
  columns: 4         # default 3
  group_by: area     # floor, area or none; by default as described above
  order: name        # sun (the default) or name; by name, each room's
                     # windows are together within a floor
```

### Preview: the view out of the window

Each window also has two images of its view as described in
[The view out of the window](#3-the-view-out-of-the-window-edges-as-lines): the
obstacles you configured as seen through the glass, today's sun path (thick
while the sun shines in, with a dot and the time at each full hour) and where
the sun is right now, as in the picture [at the top](#sun-exposure-for-home-assistant).
Behind today's path, thin lines show the sun's path around the 21st of each
month (January and November, February and October, and so on, share a path),
labelled at one end, and the open sky between the lowest and the highest of
them is pale yellow: where the sun passes at some time of year.
Use them to check a new window against what you actually see, or show them on a
dashboard:

- `image.<name>_view`: the flat view, as in the picture at the top, where straight
  edges stay straight and the dotted curves give the elevation. It reaches
  infinity at 90° to the side, so it's cropped at 75° to either side.
- `image.<name>_wide_view`: a wide-angle photo (a stereographic projection) of
  everything in front of the wall, up to 90° to either side. It's a half disc,
  with the horizon as its straight bottom edge and straight up at the top of
  the arc. Straight edges look slightly curved, as on any wide-angle photo.

Whatever lies outside the flat view is cut off. Openings that reach behind the
wall plane, such as a plant's all around, can't be shown in a view out of a
window at all: there, `image.<name>_wide_view` is a
[sky chart](#4-the-result-over-the-year-the-sky-chart) instead, with today's
sun path and the year's, and the flat view shows what lies towards `orientation`.

```yaml
type: picture-entity
entity: image.living_room_view
show_state: false
show_name: false
```

Obstacles that block the sun from above are grey, those that block it from
below green; there's no telling a roof from a balcony in the configuration.
The pictures follow the browser's light or dark mode.

The sun moves in the pictures every 10 minutes, and each update is a new state
of the image (its update time) in the recorder. To keep that out of your
history, exclude them in the [recorder](https://www.home-assistant.io/integrations/recorder/)
configuration in `configuration.yaml`, or disable the ones you don't use:

```yaml
recorder:
  exclude:
    entity_globs:
      - image.*_view        # also matches *_wide_view
```

The pattern matches every image entity whose ID ends in `_view`, including
other integrations' images named that way. To exclude only some windows, list
them instead:

```yaml
recorder:
  exclude:
    entities:
      - image.living_room_view
      - image.living_room_wide_view
```

If `recorder:` is already in your configuration, add `exclude:` to it rather
than adding a second `recorder:`. Restart Home Assistant afterwards. Excluded
entities also disappear from the history and logbook; the images themselves
keep working.

### Combining with real sunshine

*Clear-sky sun* says when the sun *can* shine in. Whether it actually does
depends on the clouds, which are the same for the whole house.

**With a sunshine sensor in the window's options.** Choose any binary sensor
that is on while the sun shines, such as a
[sunshine detector](#sunshine-detector), as the window's
*Sunshine sensor* in its options. The window's Sunshine entities then follow
it:

- **Sunshine** (e.g. `binary_sensor.living_room_sunshine`): on while the sun
  can shine in and actually does, off while it can't or the sky is cloudy,
  and unknown while the sun could shine in but the sunshine sensor doesn't
  know.
- **Sunshine today** (e.g. `sensor.living_room_sunshine_today`): how long the
  sun has actually shone in so far today, in hours, the time *Sunshine* was
  on (unknown counts as no sunshine). It counts up every minute while the sun
  shines in, starts at 0 at midnight, and keeps long-term statistics, so it
  also gives the sunshine per day over months. After a restart it picks up
  today's sunshine from the sunshine sensor's recorded history.

Without a sunshine sensor they assume a clear sky. Their attribute
`sunshine` names the sensor they follow (none without one). The clear-sky
entities stay pure geometry.

**With a template sensor** instead, you combine the two yourself, for
example with any sensor that measures sunshine.

**With a sensor on the roof** (or anywhere without obstacles), for example a
brightness sensor in lux:

```yaml
template:
  - binary_sensor:
      - name: Living room in the sun
        device_class: light
        state: >
          {{ is_state('binary_sensor.living_room_clear_sky_sun', 'on')
             and states('sensor.roof_illuminance') | float(0) > 30000 }}
        delay_off: "00:05:00"
```

Direct sunlight is typically far above 30,000 lx and an overcast sky well below,
but sensors differ: check your sensor's values on a sunny and on a cloudy day and
put the threshold in between. `delay_off` keeps a passing cloud from switching
the blinds back and forth.

**With a weather integration** instead, using its cloud cover (not every weather
integration provides `cloud_coverage`; check the attributes of yours):

```yaml
template:
  - binary_sensor:
      - name: Living room in the sun
        device_class: light
        state: >
          {{ is_state('binary_sensor.living_room_clear_sky_sun', 'on')
             and state_attr('weather.home', 'cloud_coverage') | float(100) < 50 }}
```

The calendar and the clear-sky sensors stay pure geometry. For automations that
act ahead of time, check the weather forecast for that hour in the automation's
conditions.

### Sunshine detector

A sunshine detector tells whether the sun is actually shining on the house,
from things that measure light anyway: the strings of a PV system, and light
sensors. Each of them (a **source**) compares what it measures with what it
would measure under a clear sky right now, from the sun's position and where
the source faces. The ratio is the **clear-sky index**: around 80 to 110% in
sunshine, 10 to 30% under clouds, where only diffuse light reaches it.

**Adding one.** Under **Settings > Devices & Services > Helpers > Create helper
> Sun Exposure > Sunshine detector**, give it a name and, optionally, fallback
sensors (see below), then its first source: a PV string or a light sensor.

**The detector's settings.** Open the detector under **Settings > Devices &
Services > Helpers**, click the kebab-menu icon, then *Settings*, and choose
**Sun Exposure options**. A menu offers:

- **Detector settings**: the fallback sensors;
- **Add a PV string**, **Add a light sensor**: as many as you like;
- **Edit a source**: its sensor, where it faces, its calibration and
  overrides, and its thresholds (see below);
- **Remove a source**.

**The sources** are of two kinds:

- **PV string**: its own power sensor (W or kW), the compass direction the
  panels face, their tilt (0° flat) and peak power in kWp. Add each string as
  its own source: strings facing different directions cover different hours of
  the day.

- **Light sensor**: any sensor that measures illuminance in lx, outdoors, with
  the direction it faces and its tilt. A flat sensor
  (tilt 0°) sees the sun from all sides, but only while it's high enough; one
  on a wall facing west covers the evening. Sensors that saturate (that can't
  show more than, say, 65535 lx) are fine: a reading at the maximum counts as
  sunshine.

**A source's view.** If something hides the sun from a source at times (a
building in front of a light sensor, a chimney next to a string, a hill), give
the source a **view**: what it sees, in the same format as a
[window](#the-format-of-a-window), with an `orientation` (which horizontal
edges and slopes are measured from) and `openings`. For example, a light
sensor on a west wall with the neighbour's house rising to 15° between 240° and
270°:

```yaml
orientation: 270
openings:
  - azimuth: 180
    above: [{ elevation: 3 }]
  - azimuth: 240
    above: [{ elevation: 15 }]
  - azimuth: 270
    above: [{ elevation: 3 }]
  - azimuth: 360
```

While the sun is behind an obstacle, the source can't tell (`shaded`): it would
see clouds where there's sunshine, and without the view, it would keep the
fallback sensors from deciding. The calibration leaves those hours out too. For
a sensor at a window, *Copy the view of a window* copies that window's view
(changing the window later doesn't change the copy). The map script below
(`tools/window_from_map.py`) can compute a view for a light sensor too, from
where it sits in front of a wall, and for a PV string from its modules. The view
covers fixed obstacles; trees that lose their leaves, or snow on the panels, still look like
clouds.

**What you get.** The detector's device has the **binary sensor** (named like
the detector, e.g. `binary_sensor.sunshine`): on while the sun shines, off
while it's cloudy, unknown while nobody can tell. Its attributes say who
decided (`decided_by`: sources, or a fallback's entity ID) and what each
source says (`sources`). Next to it, **Sunshine today** (e.g.
`sensor.sunshine_sunshine_today`, in hours) counts how long the sun has shone
so far today, at any time of day, and starts again at 0 at midnight. Each
source has a device of its own, linked to the detector's, with:

- a binary sensor with the source's own verdict, and why it can't tell
  (`limitation`, see below);
- **Clear-sky index** (%), and **Expected power** (W) or **Expected
  illuminance** (lx) under a clear sky;
- its calibration (see below), and a **Recalibrate** button;
- if it has a view (see above), a **View** image: its obstacles in the wide
  view, like a window's, with today's sun path, thick while the source sees
  the sun, and the year's.

The [overview dashboard](#overview-dashboard) has a page per detector with all
of this.

**How the sources are combined.** Sunshine as soon as one source that can tell
sees it, clouds if all that can tell see clouds. A source's own problems (a
chimney's shadow on a string, snow, a shaded light sensor) make it see clouds,
rarely sunshine, so one source seeing sunshine is the stronger evidence. If no
source can tell, the **fallback sensors** decide: binary sensors that the
detector asks in their order, the first one that is on or off decides; for
example a template on the weather integration's cloud cover. Otherwise the
sunshine is unknown.

**When a source can tell.** Only while the sun shines well onto it: when the
sun is low or behind it, a bright overcast sky gives about the same value as
sunshine. So it can't tell (`limitation`):

- `night`, `sun_low`: the sun is below the horizon, or below the minimum
  elevation (8° by default);
- `sun_not_on_plane`: the sun is behind the source, or so much at its side that
  direct light would make less than 60% of what it measures;
- `shaded`: the sun is behind an obstacle in the source's view (see above);
- `no_data`: the sensor is unavailable, or stuck: a power value that hasn't
  changed for 30 minutes, or a light sensor that hasn't reported for 30
  minutes (unless it's at its saturation);
- `no_output`: nothing at all in full daylight: the inverter is off, or snow
  covers the panels.

For a string facing south-east (150°) at 35° in Switzerland, that leaves about
07:00 to 18:00 in summer and 09:00 to 15:00 in winter. Strings or sensors
facing other directions cover other hours.

**Calibration.** Each source learns its **scale** from its sensor's history:
for a PV string the **performance ratio** (the share of its peak power it
really delivers, after heat, wiring and inverter losses and the bias of the
simple clear-sky model, typically 80 to 95%), for a light sensor the **lux
factor** (lx per W/m² of clear-sky light, around 110 in the open), and for a
light sensor also the **saturation**, if it has one. Over the past 30 days, in
hours with the sun well on the source, the high end of the ratio between what
it measured and the clear-sky light is the scale; clear hours make that high
end. It calibrates when Home Assistant starts, every night, and when you press
**Recalibrate**. It uses the sensor's long-term statistics (sensors with a
`state_class`, which most PV integrations set), else its recorded history (as
many days as the recorder keeps, 10 by default), and needs 40 such hours. Until
then it uses the defaults (90%, 110 lx per W/m²).

The calibration sensors (*Performance ratio*; *Lux factor* and *Saturation*)
always show what the calibration found (unknown until it has enough hours).
Their attributes show the value in use (`in_use`), your override
(`override`), how many hours the calibration is based on, and when it ran.

**Overriding the calibration.** Overrides belong to each source, not to the
detector. In the detector's settings (see above), choose **Edit a source** and
the source. The form shows what the calibration found, and has a field for
your own performance ratio (PV string), or lux factor and saturation (light
sensor). Enter a value and it's used; the calibration keeps running and
showing its results. Clear the field to go back to the calibration. (Adding a
source has no override fields: there's nothing calibrated yet.)

**Thresholds.** Each source has its own, under *Advanced: thresholds* when you
edit it; they aren't calibrated. A source switches on once its clear-sky index
has been at least 65% for 3 minutes, and off once it has been below 50% for 5
minutes. The delays keep a bright gap in thin cloud from closing the blinds,
and a passing cloud from opening them. Below a sun elevation of 8°, it can't
tell. Thresholds you change are kept for that source; the others follow the
defaults. Raising the thresholds to 70% and 55% gives fewer false alarms under
bright, thin cloud, but misses some sunshine in winter; without the on delay,
it's the other way round (see below).

**How well it works.** Tested with the two strings of a 14 kWp array (facing
south-east, 35°) against the sunshine duration that MeteoSwiss measured 7 km
away, minute by minute, over two and a half years (April 2024 to November
2026). The detector ran just as it does in Home Assistant, calibrating itself
from the past 30 days. Counting the periods in which the station saw the same
weather for 30 minutes, and in which the strings could tell:

| | Sunshine recognised | Clouds taken for sunshine |
|---|---|---|
| All year | 98% | 6% |
| Summer (May to August) | 98% | 9% |
| Winter (November to February) | 95% | 3% |

By the hour, 97% of the clearly sunny or clearly cloudy hours were recognised
correctly. Most false alarms are bright, thin cloud, with half the clear-sky
light and the sun's disc showing through; some of the rest are real
differences over those 7 km, for example at the edge of a fog bank.

One of the strings is shaded on winter mornings. On its own, it recognised only
89% of the sunny winter periods; together with the unshaded one, the detector
recognised 95%, as many as with the unshaded string alone: a shaded source
doesn't make the detector worse.

The on delay costs a little sunshine in winter. Without it, the unshaded string
recognised 97% of the sunny winter periods (95% with it), but took 14% of the
cloudy summer periods for sunshine (9% with it):

| Unshaded string, on delay | Winter: sunshine recognised | Summer: clouds taken for sunshine |
|---|---|---|
| none | 96.9% | 14.3% |
| 1 minute | 96.2% | 12.3% |
| 2 minutes | 95.5% | 10.5% |
| 3 minutes (default) | 95.2% | 9.2% |

So for a source that's never shaded, where winter sunshine matters more than
the odd false alarm in summer, set its on delay lower. Light sensors work the
same way, but haven't been tested as thoroughly.

## The math

For each opening, the sensor computes the elevation of the `above` and `below`
limits at the sun's current azimuth, and turns on if the sun is between them.
Below, **α** is the azimuth measured from straight out of the window
(azimuth − `orientation`), and **ε** is an elevation as `sun.sun` reports it.

### Profile angle

The **profile angle ε′** is the sun's elevation as it appears in a side view of
the window. Take the line from the window to the sun, project it onto the
vertical plane perpendicular to the window wall, and measure that line's angle
above the horizontal:

$$\tan\varepsilon' = \frac{\tan\varepsilon}{\cos\alpha}$$

Straight out of the window ($\alpha = 0$) it equals the elevation; towards the
sides it's larger. A horizontal edge parallel to the window, such as a balcony,
has the same profile angle in every direction, so the sun passes under it
exactly when the sun's profile angle is smaller. In building shading design, the
same angle is also called the vertical shadow angle.

### Horizon and horizontal line

- **Horizon** (one point without `azimuth`): the limit is the point's elevation,
  the same in every direction.
- **Horizontal line** (one point with `azimuth`): the limit keeps the point's
  profile angle $\varepsilon'$. At azimuth $\alpha$ its elevation is
  $\tan\varepsilon = \cos\alpha \cdot \tan\varepsilon'$.

### Inclined line

![3D construction: the window, a horizontal plane at window height, and a vertical plane parallel to the window wall at distance p. An inclined edge in that plane slopes at angle γ. Straight out, the edge is at height h₀ and elevation ε₀. At azimuth α, the point on the edge is a distance l along the plane, at height h′; seen from the window it has the true elevation ε over the horizontal distance r, and seen from the side the profile angle ε′ over the distance p.](docs/math.svg)

Assume the edge lies in a vertical plane parallel to the window wall, at
distance $p$. The edge slopes at angle $\gamma$ within that plane.

1. A point on the edge seen at azimuth $\alpha$ lies a distance
   $l = p \cdot \tan\alpha$ along the plane.
2. Over that distance, the edge drops by
   $h_\gamma = l \cdot \tan\gamma = p \cdot \tan\gamma \cdot \tan\alpha$.
3. Straight out, the edge is at height $h_0 = p \cdot \tan\varepsilon_0$. At the
   point, it is at height $h' = p \cdot \tan\varepsilon'$, because seen from the
   side its height is measured over the distance $p$. With
   $h_0 = h' + h_\gamma$, dividing by $p$ gives

   $$\tan\varepsilon' = \tan\varepsilon_0 - \tan\gamma \cdot \tan\alpha$$

   $p$ cancels out: you never need to know how far away the edge is.
4. Two points $(\alpha_1, \varepsilon_1')$ and $(\alpha_2, \varepsilon_2')$ on the
   edge must give the same $\varepsilon_0$, which gives the slope and the height
   straight out:

   $$\tan\gamma = \frac{\tan\varepsilon_1' - \tan\varepsilon_2'}{\tan\alpha_2 - \tan\alpha_1}
   \qquad
   \tan\varepsilon_0 = \tan\varepsilon_1' + \tan\gamma \cdot \tan\alpha_1$$

   With `angle`, $\gamma$ is given directly, and one point is enough.
5. The measured points are elevations, not profile angles. The point's true
   elevation is measured over the horizontal distance $r = p / \cos\alpha$, so
   $\tan\varepsilon = h' / r$ and $\tan\varepsilon' = h' / p$. That's the
   conversion from the profile angle section, used in both directions: measured
   points are converted to profile angles first, and the limit's profile angle
   is converted back to an elevation to compare with the sun.

A horizontal line is the special case $\gamma = 0$. The plane at distance
$p = 1$ is the [view out of the window](#3-the-view-out-of-the-window-edges-as-lines):
there, $x = \tan\alpha$ and $y = \tan\varepsilon'$, so step 3 is a straight line
with slope $-\tan\gamma$. An edge that isn't parallel to the wall also appears as a
straight line there, so two points still describe it exactly, but $\gamma$ is then
its slope as seen from the window, not its real pitch.

### How the code computes it: great circles

The derivation explains what you see through the window, but its formulas
contain $\tan\alpha$ and $1/\cos\alpha$, which break down at 90° from the
orientation, looking along the wall. The code uses an equivalent form without
them.

A straight edge and the window lie in one plane, and that plane cuts the sky in a
great circle. In window coordinates ($x$ along the wall towards larger azimuths,
$y$ straight out, $z$ up), the direction to azimuth $\alpha$ and elevation
$\varepsilon$ is the unit vector

$$\vec d(\alpha, \varepsilon) = (\cos\varepsilon \sin\alpha,\ \cos\varepsilon \cos\alpha,\ \sin\varepsilon)$$

The plane's normal is the cross product of two directions in it:

- two points: $\vec n = \vec d_1 \times \vec d_2$
- one point and an `angle`: $\vec n = \vec d_1 \times (1, 0, -\tan\gamma)$, the
  second vector being the edge's direction, parallel to the wall
- horizontal line: $\vec n = \vec d_1 \times (1, 0, 0)$, the same with $\gamma = 0$

![The window in its wall, with the axes x along the wall, y straight out and z up. An edge in front of the window slopes by the angle γ against a horizontal line along the wall. The vectors d₁ and d₂ point from the window to two points on the edge; together with the edge they span the plane through the window and the edge. The normal n = d₁ × d₂ stands at right angles to that plane.](docs/great-circle.svg)

A direction lies on the edge when $\vec d \cdot \vec n = 0$, which gives the
edge's elevation at any azimuth:

$$\tan\varepsilon = -\frac{n_x \sin\alpha + n_y \cos\alpha}{n_z}$$

**Why great circles?** From the window you never see distances, only
directions, and all directions together form a sphere around the window: the
sky. A straight edge, however far away and whichever way it runs, lies on a
great circle of that sphere. That has three consequences for the calculation:

- **Two points are enough.** A great circle is fully described by its plane, and
  a plane through the window by its normal $\vec n$. Two measured directions
  determine it, $\vec n = \vec d_1 \times \vec d_2$, with no distance anywhere.
  This is the vector form of "$p$ cancels out" in the derivation.
- **One formula for every azimuth.** The sensor needs the edge's elevation at the
  sun's azimuth, and on a great circle that's the single equation
  $\vec d \cdot \vec n = 0$ solved above. A great circle crosses every compass
  direction exactly once above the horizon, so there's always exactly one
  answer. (Its other half, on the far side of the sky, is below the horizon; the
  opening limits the edge to its own azimuths anyway.)
- **No reference plane needed.** The derivation projects the sky onto the window
  plane, where great circles become straight lines: that's why edges look
  straight in the window view. But that projection sends directions along the
  wall to infinity, which is where $\tan\alpha$ and $1/\cos\alpha$ break down. A
  great circle is a property of the sky itself, so this form works in every
  direction, gives the same edge as step 3 wherever both are defined, and doesn't
  depend on the orientation: turning the coordinates about the vertical axis
  doesn't change the plane.

Only $n_z = 0$ is impossible: a vertical plane, an edge that would look vertical
from the window, such as two points at the same azimuth. The configuration check
rejects it. And a horizon, at a constant elevation, is a small circle rather than
a great circle, which is why it isn't a straight edge and needs its own formula.

In `exposure.py`, `direction` and `cross` build the vectors, `HorizontalEdge`
and `InclinedEdge` set the normal, and `StraightEdge.elevation_at` applies the
last formula.

## Development

```bash
uv venv && uv pip install -r requirements_dev.txt   # done by link-integration.sh
.venv/bin/pytest
.venv/bin/ruff check .
```

The overview dashboard is generated in the browser by
`custom_components/sun_exposure/frontend/sun-exposure-strategy.js` (plain
JavaScript, no build step). The tests only check that it's served; check
changes to it in a browser.

The geometry lives in `custom_components/sun_exposure/exposure.py`, the preview
pictures in `preview.py`; neither has Home Assistant dependencies.

`docs/real-view.svg`, `docs/window-view.svg`, `docs/sky-chart.svg`,
`docs/preview.svg` and `docs/preview-summer.svg` are generated from the example window in
`tests/const.py` using that geometry (the real view is an illustration in the
projection of the preview's `WindowView`, the window view is `WindowView` with
labels added, the two previews the preview image itself); `docs/math.svg`,
`docs/azimuth-elevation.svg` and `docs/great-circle.svg` are fixed constructions.
After changing the example or the geometry, regenerate them:

```bash
.venv/bin/python docs/make_figures.py
```

The plan and side views are drawn by hand.

`tools/window_from_map.py` (windows from house plans and map data) is a standalone script
with its dependencies in its header, for `uv run`; it uses `exposure.py` and
`preview.py` directly. Its geometry is tested in
`tests/test_window_from_map.py` (without downloads).

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
