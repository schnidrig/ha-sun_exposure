# Using it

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
- **A [clear-sky open limit](#clear-sky-open-limit-how-far-the-sun-reaches-in)**:
  how much of the glass may stay uncovered so that the sun reaches no further
  into the room than you allow, and the sun's profile angle.
- **Two [preview images](#preview-the-view-out-of-the-window)** of the view out
  of the window, like the ones in the [README](../README.md), to check the description against reality
  and to show on a dashboard.

They're grouped in one device per window, named after it. Give the device an
area (its room) and it shows up there in Home Assistant, and in the overview
dashboard.

An [overview dashboard](#overview-dashboard) shows the images of all windows,
without any configuration.

#### Clear-sky sun or sunshine?

Every entity's name starts with what it's based on:

- **Clear-sky sun …** is computed from the window's geometry, as if the sky
  were clear: *Clear-sky sun*, *Clear-sky sun next*, *Clear-sky sun until*,
  *Clear-sky sun today*, *Clear-sky sun tomorrow*, *Clear-sky open limit*,
  *Clear-sky sun beyond depth*, and the calendar. It knows the future, but
  not the clouds. (*Profile angle* is geometry too: where the sun is.)
- **Sunshine …** is what actually happens: *Sunshine* and *Sunshine today*.
  Give the window a [sunshine sensor](#combining-with-real-sunshine) (such as
  a [sunshine detector](sunshine-detector.md#sunshine-detector)) and they follow it. Without
  one, they assume a clear sky and are the same as their clear-sky
  counterparts, so automations can use them from the start and become
  accurate once you add a sunshine sensor.

*Clear-sky sun today* is the whole day's total, known in the morning;
*Sunshine today* is the time so far, and grows during the day.

*Clear-sky sun* works on its own; everything below builds on it.

## Calendar: when the sun will come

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
Devices & Services > Entities**: find `calendar.<name>_clear_sky_sun`, open it, and turn on
*Enabled* in its settings. A disabled calendar computes nothing.

The calendar is pure geometry: it says when the sun *would* shine in, not whether
clouds will be in the way. Combine it with a weather forecast or a brightness
sensor where that matters.

## Clear-sky sensors: when, until when, and how long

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

## Clear-sky open limit: how far the sun reaches in

Three entities follow the sun continuously, recomputed once a minute:

| Entity | Value | Enabled |
|---|---|---|
| `sensor.<name>_clear_sky_open_limit` | % of the glass, from the bottom, that may stay uncovered | yes |
| `binary_sensor.<name>_clear_sky_sun_beyond_depth` | on while the open limit is below 100 % | no |
| `sensor.<name>_profile_angle` | the sun's [profile angle](math.md#profile-angle), in degrees | yes |

The **open limit** is 100 % while the sun doesn't shine in, or stays within
the window's `depth`. Otherwise it's how far a blind may stay open, measured
from the bottom of the glass, so that direct sun reaches at most `depth`
into the room (at `measuring_height`). It needs the window's
[heights](describing-a-window.md#heights-and-depth-optional); without them
it's 0 % whenever the sun shines in. It writes a new state only when the
value changes by at least 1 %.

The **profile angle** is the sun's elevation seen from the side of the
window, the angle blind slats have to block. It's unavailable while the sun
is behind the wall (90° or more to the side), and writes a new state when it
changes by at least 0.5°.

Like the other clear-sky entities, these are pure geometry: under clouds the
sun reaches nowhere, so combine them with *Sunshine*. The integration only
computes them; moving a blind is up to an automation or a blind controller.

```yaml
{{ states('sensor.living_room_clear_sky_open_limit') | float(100) }}
```

## Overview dashboard

To see all windows at once, go to **Settings → Dashboards → Add dashboard**,
and pick **Sun Exposure** under *Community dashboards*. You don't need to write
YAML or install custom cards. The dashboard has three pages for the windows,
and one per [sunshine detector](sunshine-detector.md#sunshine-detector):

- **Today** (the first page): one row per window: whether the sun shines in
  now (*Sunshine*) and how long it has today (*Sunshine today*), from the
  [clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long) how long
  it would today and when the sun comes next, or, while it shines in, until
  when, and the [clear-sky open limit](#clear-sky-open-limit-how-far-the-sun-reaches-in).
  Of the clear-sky sensors, only *Clear-sky sun today* is enabled by
  default: enable the others you want to see, and the page shows them.
- **Views:** the [flat view](#preview-the-view-out-of-the-window) of every
  window and plant, sorted by name.
- **Wide views:** their wide-angle views, and the sky charts.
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

## Preview: the view out of the window

Each window also has two images of its view as described in
[The view out of the window](describing-a-window.md#3-the-view-out-of-the-window-edges-as-lines): the
obstacles you configured as seen through the glass, today's sun path (thick
while the sun shines in, with a dot and the time at each full hour) and where
the sun is right now, as in the picture [at the top of the README](../README.md#sun-exposure-for-home-assistant).
Behind today's path, thin lines show the sun's path around the 21st of each
month (January and November, February and October, and so on, share a path),
labelled at one end, and the open sky between the lowest and the highest of
them is pale yellow: where the sun passes at some time of year.
Use them to check a new window against what you actually see, or show them on a
dashboard:

- `image.<name>_view`: the flat view, as in the picture at the top of the README, where straight
  edges stay straight and the dotted curves give the elevation. It reaches
  infinity at 90° to the side, so it's cropped at 75° to either side.
- `image.<name>_wide_view`: a wide-angle photo (a stereographic projection) of
  everything in front of the wall, up to 90° to either side. It's a half disc,
  with the horizon as its straight bottom edge and straight up at the top of
  the arc. Straight edges look slightly curved, as on any wide-angle photo.

Whatever lies outside the flat view is cut off. Openings that reach behind the
wall plane, such as a plant's all around, can't be shown in a view out of a
window at all: there, `image.<name>_wide_view` is a
[sky chart](describing-a-window.md#4-the-result-over-the-year-the-sky-chart) instead, with today's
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

## Combining with real sunshine

*Clear-sky sun* says when the sun *can* shine in. Whether it actually does
depends on the clouds, which are the same for the whole house.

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
[sunshine detector](sunshine-detector.md#sunshine-detector) turns its strings, and any light
sensors, into one. See below.

**With a sunshine sensor in the window's options.** Choose any binary sensor
that is on while the sun shines, such as a
[sunshine detector](sunshine-detector.md#sunshine-detector), as the window's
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

