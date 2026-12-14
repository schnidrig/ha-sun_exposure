# Describing a window

If you let an AI assistant describe your windows from your house plans
([Windows with Claude Code](windows-with-claude-code.md)), you don't need to read and understand all the details on this page: you check the preview images it gives you
against the real view and, if you feel the need, you may
[measure](#measuring-your-window) a few obstacles yourself.

**Contents**

- [How it works](#how-it-works)
  - [Azimuth and elevation](#azimuth-and-elevation)
  - [1. Openings: where the view changes](#1-openings-where-the-view-changes)
  - [2. In each opening: `above` and `below`](#2-in-each-opening-above-and-below)
  - [3. The view out of the window: edges as lines](#3-the-view-out-of-the-window-edges-as-lines)
  - [4. The result over the year: the sky chart](#4-the-result-over-the-year-the-sky-chart)
- [Configuration](#configuration)
  - [In the UI](#in-the-ui)
  - [The format of a window](#the-format-of-a-window)
    - [Relative azimuths](#relative-azimuths)
  - [Heights (optional)](#heights-optional)
  - [Measuring your window](#measuring-your-window)
  - [Plants and gardens](#plants-and-gardens)

## How it works

The integration computes the sun's position (azimuth and elevation) for your home
location, the same values Home Assistant's `sun.sun` shows, and checks it against
a description of what the window can see: in which directions it looks out, and
which obstacles (forest, roofs, balconies, other houses) block the sun in each
direction.

### Azimuth and elevation

Two angles describe where the sun is in the sky, and every number in this
integration is one of them:

![A house with a gable roof and a window in its south wall, the sun in the south-west sky and a sunray from the sun to the window. At the window, a compass circle at window height marks north 0°, east 90°, south 180° and west 270°. A green arc runs clockwise from north to the sun's direction: the azimuth, 225°. A purple arc rises from the horizontal up to the sunray: the elevation, 38°.](azimuth-elevation.svg)

- **Azimuth** is the compass direction of the sun. Stand at the window, face
  north, and turn clockwise until you face the sun: the angle you turned is the
  azimuth. 0° is north, 90° east, 180° south, 270° west. In the picture the sun
  is in the south-west, at 225°.
- **Elevation** is how high the sun stands above the horizon: 0° on the horizon,
  90° straight overhead. In the picture it's 38°.

Over a day the azimuth moves from east to west (in the northern hemisphere, through
the south), and the elevation rises until midday and falls again. Home
Assistant's `sun.sun` entity has both as attributes, `azimuth` and `elevation`.

Everything else in this documentation uses the same two angles, as seen from the window:
the direction the window faces, the directions where the view changes, and the
points on the edges of obstacles.

The pictures below describe one made-up window, "Living Room", facing south.

### 1. Openings: where the view changes

![Plan view of a south-facing window. Walls left and right of the window limit the view to 120° to 240°. Three wedges fan out: opening 1 from 120° to 190° under a balcony, opening 2 from 190° to 205° where the balcony has ended, opening 3 from 205° to 240° where a neighbour's house stands. A forest lies far away to the south, and the house's own roof edge runs above the window.](plan-view.svg)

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

![Side view through the window wall. The sun gets in between two dashed lines from the window: one at 3° grazing the distant forest, one at 50° grazing the balcony edge above the window. A sun at 30° shines in; a high sun is blocked by the balcony; a sun at 2° is hidden by the forest.](side-view.svg)

Within an opening, the sun has to be:

- **`above`** what blocks it from below (forest, hills, other houses), and
- **`below`** what blocks it from above (a balcony, the roof, the top of the window frame).

Both are optional. Without `above`, only the horizon limits the sun from below;
without `below`, nothing limits it from above.

### 3. The view out of the window: edges as lines

This is what the obstacles look like through the glass, as on a photo taken
straight out of the window. Edges that are straight in reality are straight
lines here too, which is how you describe them:

![View out of the window. Walls block the left and right edges. In opening 1 the underside of the balcony covers the top, its edge a horizontal line at 50°. In openings 2 and 3 the own roof covers the top, its edge a straight line falling to the right. A thin band of forest runs along the bottom of openings 1 and 2, and in opening 3 the neighbour's house rises from the horizon, its roof edge a straight line rising to the right. Dotted curves of constant elevation bend upwards towards the sides; dots mark the configured points on the edges.](window-view.svg)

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

![Sky chart with azimuth across and elevation up. Blue areas of open sky: opening 1 between the 3° forest line and the curved balcony line peaking at 50°; opening 2 between the forest and the falling roof line; opening 3 between the rising neighbour's roof line and the roof line. The June sun path runs above all blue areas; the March path runs through all of them; the December path is inside from about 130° to 210°.](sky-chart.svg)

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

Go to **Settings > Devices & Services > Add integration > Sun Exposure**,
and choose **Quick start**, **Step by step** or **Enter as YAML**. (The fourth
choice adds a [sunshine detector](sunshine-detector.md#sunshine-detector) instead
of a window.)

*Quick start* asks only for the name and orientation, and creates a crude window
that sees everything except 10° at each edge (left and right, bottom and top), to
improve later under **Configure**.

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

*Step by step* takes compass directions only. For
[relative azimuths](#relative-azimuths), use *Enter as YAML* or edit the openings
under **Configure**.

Along the way you can add an optional description of the window and a note on
each opening and point, e.g. where or when you measured it; all of them can have
several lines.

Each window becomes its own entry with a sensor, and a [calendar](using-it.md#calendar-when-the-sun-will-come) 
(disabled by default), [clear-sky sensors](using-it.md#clear-sky-sensors-when-until-when-and-how-long) 
(only *Clear-sky sun today* enabled by default), a [clear-sky open limit](using-it.md#clear-sky-open-limit-how-far-the-sun-reaches-in)
two [preview images](using-it.md#preview-the-view-out-of-the-window), and two
settings, [Depth and Measuring height](using-it.md#depth-and-measuring-height).

To change a window later, open **Settings > Devices & services > Sun Exposure**
and click **Configure** on the window's entry.
There you can edit the description, the orientation, and the openings in the
[format below](#the-format-of-a-window), choose a sunshine sensor (see
[Combining with real sunshine](using-it.md#combining-with-real-sunshine)), and
enter the window's [heights](#heights-optional) (a collapsed section).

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
| `openings[].azimuth` | Where this opening starts. Or give `relative_azimuth` instead, see [Relative azimuths](#relative-azimuths). |
| `openings[].above` | Optional. What blocks the sun from below: one or two points. |
| `openings[].below` | Optional. What blocks the sun from above: one or two points. |
| point `elevation` | Elevation of a point on the obstacle's edge. |
| point `azimuth` | Azimuth of that point, or `relative_azimuth` instead. Leave both out for something far away (a horizon at a fixed elevation). |
| point `angle` | Slope of an inclined edge in the window view, instead of a second point. |
| `note` | Optional, on an opening or a point. Free text, e.g. where or when it was measured; may be multi-line. |
| `glass_height` | Optional, metres. Height of the glass, from its bottom to its top. See [Heights](#heights-optional). |
| `sill_height` | Optional, metres. Height of the bottom of the glass above the floor. |
| point `distance` | Optional, metres, only on the first point of a `below`. Horizontal distance from the glass to that edge. |


The sensor computes the sun's position itself, from Home Assistant's home location
(Settings > System > General), and switches exactly when the sun starts or stops
shining in. It doesn't need the `sun` integration.

#### Relative azimuths

Instead of `azimuth`, an opening or a point can have `relative_azimuth`: degrees
from straight out of the window, from −180 to 180. Positive is to the right as you
look out, negative to the left. The azimuth is then `orientation` +
`relative_azimuth`. This is handy when you measure from the window frame, not with
a compass. The Living Room window, facing 180°, starts like this:

```yaml
openings:
  - relative_azimuth: -60                 # 180 − 60 = 120°: the wall
    above:
      - { elevation: 3 }
    below:
      - { relative_azimuth: 0, elevation: 50 }   # balcony edge, straight out
  - relative_azimuth: 10                  # 190°: the balcony ends
    ...
```

- Give either `azimuth` or `relative_azimuth`, not both. You can mix them in one
  window, and in one edge.
- Relative azimuths aren't brought into 0 to 360. A window facing north (0) with
  walls at −90 and 90 gives openings from −90° to 90°, so the view crosses north
  as it should. With absolute azimuths in the same window, follow the rule above
  (370, not 10).
- The window keeps what you wrote. If you change `orientation` later, the openings
  and points given as relative turn with it; those given as `azimuth` stay where
  they are.

### Heights (optional)

The openings say *whether* the sun shines in. With a few heights, the window
also knows *how far* into the room it reaches, and how much of the glass,
from the bottom, may stay uncovered: the
[clear-sky open limit](using-it.md#clear-sky-open-limit-how-far-the-sun-reaches-in).
For the Living Room:

```yaml
glass_height: 1.4                         # the glass, bottom to top
sill_height: 0.9                          # bottom of the glass above the floor
openings:
  - azimuth: 120
    above:
      - { elevation: 3 }
    below:                                # the balcony is 1.4 m deep
      - { azimuth: 180, elevation: 50, distance: 1.4 }
  ...
```

![Side view of the Living Room window: the room on the left, the wall with the glass, the balcony slab sticking out on the right above the window. sill_height 0.9 m runs from the floor to the bottom of the glass, glass_height 1.4 m from the bottom of the glass to its top. distance 1.4 m runs horizontally from the glass to the outer edge of the balcony. A dashed line from the bottom of the glass to that edge rises at 50°: the edge's elevation, measured from the bottom of the glass.](heights.svg)

Measure the heights at the glass, without the frame.

How far the sun may reach into the room isn't part of the window: it's a
choice, and you may want to change it often (further in winter than in
summer, say). It's set on the window's device, with its
[Depth and Measuring height](using-it.md#depth-and-measuring-height).

An edge from above (`below`) with a `distance` also shades the upper part of
the glass: the balcony keeps the sun off the top of the window long before it
blocks it altogether. Give the distance on its first point, measured
horizontally from the glass to the edge. Elevations stay measured from the
bottom of the glass, as always: then the edge must lie above the glass
(`distance` × tan of its profile angle at least `glass_height`), otherwise
the window is rejected with a message saying which edge to check. An edge
without a `distance` doesn't shade the glass: the whole glass counts as lit.

The top of the window frame is such an edge too: for a window set deep into
a thick wall, add it as a horizontal edge with the reveal depth as its
`distance`. The side walls of the reveal are ignored.

Without `glass_height` and `sill_height` the open limit is 0 % whenever the
sun shines in, and 100 % otherwise.

### Measuring your window

You need the azimuth of every opening boundary, and one or two points on the edge
of every obstacle. There are three ways to get them.

**Measure at the window.** With a compass and an inclinometer (a phone app can do
both, a theodolite app or a clinometer is more precise), stand at the window's
point and sight along each edge:

- the azimuth of each opening boundary: the wall, where the balcony ends, where
  the neighbour's house starts
- for each edge, the azimuth and elevation of one point on it, or of two points
  if it's inclined

If it's easier to measure from the window than with a compass, measure the angle
from straight out and write it as a
[`relative_azimuth`](#relative-azimuths): then only the `orientation` needs the
compass.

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
A script turns it into all your windows at once. Writing the house file is the
tedious part: an AI assistant can do it for you, and run the script too.
[Windows with Claude Code](windows-with-claude-code.md) has instructions to
paste into Claude Code, in and outside Switzerland. To do it yourself, read on.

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

[`tools/house_example.yaml`](../tools/house_example.yaml) explains the
format. For windows in a wall the script also writes the
[heights](#heights-optional): the glass and sill height from the
plans, and the distance of each edge from above that the own building makes
(balconies, the roof's edge). Add `room_floor` for windows upstairs. The windows take the worst case over the whole glass. As with any
measurement, compare their previews with the real view: trees grow, and the
lidar doesn't know what's under a roof.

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
actually got so far today, with a [sunshine sensor](sunshine-detector.md#sunshine-detector) in
the plant's options. Both add up every sunny period of the day: 2 h in the
morning and 3 h in the afternoon count as 5 h, even if a tree shades the rose
in between.
