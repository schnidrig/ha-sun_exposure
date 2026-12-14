# Describing a window

If you let an AI assistant describe your windows from your house plans
([Windows with Claude Code](windows-with-claude-code.md)), you don't need to read and understand all the details on this page: you check the preview images it gives you
against the real view and, if you feel the need, you may
[measure](measuring.md) a few obstacles yourself.

What the description means, with pictures, is in [How it works](how-it-works.md);
how to get its numbers in [Measuring your window](measuring.md). This page is
about entering it.

**Contents**

- [In the UI](#in-the-ui)
- [The format of a window](#the-format-of-a-window)
  - [Relative azimuths](#relative-azimuths)
- [Heights (optional)](#heights-optional)
- [Plants and gardens](#plants-and-gardens)

## In the UI

Go to **Settings > Devices & Services > Add integration > Sun Exposure**,
and choose **Quick start**, **Step by step** or **Enter as YAML**. (The fourth
choice adds a [sunshine detector](sunshine-detector.md#sunshine-detector) instead
of a window.)

*Quick start* asks only for the name and orientation, and creates a crude window
that sees everything except 10° at each edge (left and right, bottom and top), to
improve later under **Configure**.

*Enter as YAML* takes the whole window at once, in the [format below](#the-format-of-a-window),
for example copied from an existing configuration. *Step by step* walks through
the view from left to right, as described in
[How it works](how-it-works.md):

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

Each window becomes its own entry with a sensor, and a [calendar](entities.md#calendar-when-the-sun-will-come) 
(disabled by default), [clear-sky sensors](entities.md#clear-sky-sensors-when-until-when-and-how-long) 
(only *Clear-sky sun today* enabled by default), a [clear-sky open limit](shading.md#clear-sky-open-limit-how-far-the-sun-reaches-in)
two [preview images](previews.md), and two
settings, [Depth and Measuring height](shading.md#depth-and-measuring-height).

To change a window later, open **Settings > Devices & services > Sun Exposure**
and click **Configure** on the window's entry.
There you can edit the description, the orientation, and the openings in the
[format below](#the-format-of-a-window), choose a sunshine sensor (see
[Combining with real sunshine](sunshine-detector.md#combining-with-real-sunshine)), and
enter the window's [heights](#heights-optional) (a collapsed section).

## The format of a window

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

### Relative azimuths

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

## Heights (optional)

The openings say *whether* the sun shines in. With a few heights, the window
also knows *how far* into the room it reaches, and how much of the glass,
from the bottom, may stay uncovered: the
[clear-sky open limit](shading.md#clear-sky-open-limit-how-far-the-sun-reaches-in).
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
[Depth and Measuring height](shading.md#depth-and-measuring-height).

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

## Plants and gardens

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
