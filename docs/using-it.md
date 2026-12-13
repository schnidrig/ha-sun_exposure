# Using it

## What you get

<img src="device.png" width="300" align="left" hspace="16" alt="The Living Room window's device page in Home Assistant, on a March morning while the sun shines in. Sensors: Clear-sky open limit 33 %, Clear-sky sun on, Clear-sky sun today 7 h 5 min, Profile angle 34.3°, Sunshine: light detected, Sunshine today 2 h 12 min, and the View and Wide view images; five more entities are disabled. Configuration: Depth 2 m, Measuring height 0 m.">

For each window (or plant), Home Assistant gets the entities below, on the
window's device (in the picture). Five of them are disabled by default and
don't show there until you enable them: the calendar, *Clear-sky sun next*,
*Clear-sky sun until*, *Clear-sky sun tomorrow* and *Clear-sky sun beyond
depth*.

- **Clear-sky sun**, a binary sensor that is **on while the sun would shine
  in under a clear sky**, and **Sunshine**, on while it actually does: close
  the blinds, or know when a room heats up.
- **A [clear-sky open limit](#clear-sky-open-limit-how-far-the-sun-reaches-in)**:
  how much of the glass may stay uncovered so that the sun reaches no further
  into the room than you allow (a setting of the device you can change any
  time), and the sun's [profile angle](#profile-angle-for-slatted-blinds), for
  slatted blinds.
- **[Clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long)**: when
  the sun comes next, until when it stays, and how many hours today and
  tomorrow; and **Sunshine today**, the hours it actually shone in so far.
- **Two [preview images](#preview-the-view-out-of-the-window)** of the view out
  of the window, like the ones in the [README](../README.md), to check the description against reality
  and to show on a dashboard.
- **A [calendar](#calendar-when-the-sun-will-come)** of the clear-sky
  periods, so automations can act *before* the sun arrives.

They're grouped in one device per window, named after it. Give the device an
area (its room) and it shows up there in Home Assistant, and in the overview
dashboard.

An [overview dashboard](#overview-dashboard) shows the images of all windows,
without any configuration.

<br clear="left">

### Clear-sky sun or sunshine?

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

## Combining with real sunshine

*Clear-sky sun* says when the sun *can* shine in. *Sunshine* and *Sunshine
today* say whether it actually does, and for how long.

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
sensors, into one.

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

## Clear-sky open limit: how far the sun reaches in

Closing a blind all the way whenever the sun shines in makes the room dark
for nothing. Usually it's enough to keep the sun from reaching too far in:
off the sofa, or off the desk. The **open limit** tells your blinds how far
they may stay open and still do that. You say how far direct sun may reach
into the room (the window's [Depth and Measuring height](#depth-and-measuring-height)),
and the open limit says how much of the glass, from the bottom, may stay
uncovered right now. An automation or a blind controller moves the blind
there; the integration only computes it.

The open limit is 100 % while the sun doesn't shine in, or while a balcony
or the roof already keeps it within the depth. It goes down as the sun gets
lower and reaches further in. It needs the window's
[heights](describing-a-window.md#heights-optional); without them it's 0 %
whenever the sun shines in.

**An example.** The Living Room window has a balcony 1.4 m deep above it,
and its *Depth* is 2 m: the sun may reach 2 m into the room.

![Side view straight out of the Living Room window, the sun 40° high, the balcony 1.4 m out above it. The ray over the balcony edge reaches the glass only 1.39 m above the floor and gets 1.66 m into the room, less than the Depth of 2 m. The blind is rolled up: the open limit is 100 %.](open-limit-balcony.svg)

With the sun 40° high, the balcony is enough on its own. The sun gets only
1.66 m into the room, less than 2 m. The open limit is 100 %: the blind can
stay up.

![The same side view with the sun 35° high. The balcony's shadow line, dashed, reaches the glass 1.59 m above the floor, so the balcony shades the glass above that. Inside, the blind comes down to 36 % of the glass, measured from the bottom. The sun's ray through the bottom of the blind reaches the floor 2 m from the glass, the Depth; the floor in front of it is sunlit. A dotted ray shows that without the blind the sun would reach 2.3 m into the room.](open-limit.svg)

Later, with the sun only 35° high, it reaches further in. The balcony still
shades the top of the glass, but the sun now gets 2.3 m into the room, so the
blind has to come down. The open limit is 36 %: with the blind's bottom edge
at 36 % of the glass, the sun reaches exactly 2 m.

**The entities.** The open limit is `sensor.<name>_clear_sky_open_limit`, in
percent. It's recomputed once a minute, and writes a new state only when it
changes by 1 % or more. If your blind controller only takes on and off, use
*Clear-sky sun beyond depth* (`binary_sensor.<name>_clear_sky_sun_beyond_depth`)
instead: it's on while the open limit is below 100 %, that is, while the
blind has to come down. It's disabled by default.

Like the other clear-sky entities, the open limit is pure geometry. It
doesn't know about clouds, so combine it with *Sunshine*: when the sun
isn't shining, the blind can stay up.

```yaml
{{ states('sensor.living_room_clear_sky_open_limit') | float(100) }}
```

### Depth and measuring height

You set how far the sun may reach in on the window's device, under
*Configuration*:

- **Depth** (`number.<name>_depth`): how far direct sun may reach into the
  room, in metres from the glass. The default, 0, means not at all.
- **Measuring height** (`number.<name>_measuring_height`): the height at
  which the depth counts, in metres. The default, 0, is the floor.

They're settings, not part of the window's description: change them
whenever you like, also from an automation with the `number.set_value`
action (deeper in winter than in summer, say). The open limit follows at
once. They keep their values when Home Assistant restarts and when you edit
the window.

![Side view with a desk 0.75 m high in front of the window, the sun 35° high. Depth 1 m is measured on the desk top. The blind comes down to 39 % of the glass; the ray through its bottom edge reaches the desk top 1 m from the glass. Without the blind the sun would reach 1.2 m across the desk.](open-limit-desk.svg)

**With a desk at the window**, set *Measuring height* to the desk's height,
about 0.75 m. Then only sun on the desk counts; sun on the floor under the
desk doesn't. In the picture, the sun may reach 1 m onto the desk, so the
blind may stay open up to 39 % of the glass.

## Profile angle: for slatted blinds

With a slatted blind there's more to gain. Once the blind has to come down,
you still want as much daylight as possible, just no sun. So don't close the
slats: tilt them only as far as it takes to keep the sun out. How far that
is depends on how high the sun appears, seen from the side of the window: its
**profile angle**.

![Two side views of a slatted blind, sun rays coming in from the upper right. Left: the sun at a profile angle of 30°, the slats tilted 17°. Right: the sun at 20°, the slats tilted 33°. In both, every ray ends on the top of a slat; a dashed ray passes the outer edge of one slat and just meets the inner edge of the slat below. The gaps between the slats stay open for daylight and the view.](slats.svg)

The lower the sun, the more the slats have to close. At a profile angle of
30°, slats tilted 17° keep the sun out; at 20°, they need 33°. The dashed ray
is the one that only just doesn't get through. Between the slats, daylight
and the view still do.

*Profile angle* (`sensor.<name>_profile_angle`, enabled by default) gives it,
in degrees. Straight out of the window it's the sun's elevation; towards the
side, the sun appears higher ([why](math.md#profile-angle)). It's
recomputed once a minute and writes a new state when it changes by 0.5° or
more. It's unavailable while the sun is behind the wall (90° or more to the
side).

The tilt depends on your blind: on its slats' width *w* and the spacing *s*
between them. The smallest tilt that keeps the sun out, in degrees from flat
with the outer edge down, is asin(*s* / *w* · cos *ε′*) − *ε′*, where *ε′*
is the profile angle (and 0 if that comes out negative). Many blind
controllers compute it themselves from the profile angle. In an automation,
as a template, for slats spaced at 0.85 of their width:

```yaml
{% set e = states('sensor.living_room_profile_angle') | float(0) %}
{% set ratio = 0.85 %}  {# slat spacing / slat width #}
{{ [0, asin(ratio * cos(e * pi / 180)) * 180 / pi - e] | max | round(0) }}
```

Like the open limit, the profile angle doesn't know about clouds: combine
it with *Sunshine*. The window's heights and its Depth don't change it.

## Clear-sky sensors: when, until when, and how long

Each window also has four sensors from its forecast of sunlit periods, all
under a clear sky. *Clear-sky sun today* is enabled by default; the other
three are **disabled by default**. To enable one, find it under **Settings >
Devices & Services > Entities**, open it, and turn on *Enabled* in its
settings.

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

## Preview: the view out of the window

The preview images are mostly for setting up a window. They show what the
integration thinks the view out of the window looks like: which obstacles it
knows about and where, and when the sun gets past them. Put one next to the
real view, and you see at once whether the description is right, and which
edge to correct if it isn't. Once it matches, you can still show them on a
dashboard.

Each window has two images of its view as described in
[The view out of the window](describing-a-window.md#3-the-view-out-of-the-window-edges-as-lines): the
obstacles you configured as seen through the glass, today's sun path (thick
while the sun shines in, with a dot and the time at each full hour) and where
the sun is right now, as in the picture [at the top of the README](../README.md#sun-exposure-for-home-assistant).
Behind today's path, thin lines show the sun's path around the 21st of each
month (January and November, February and October, and so on, share a path),
labelled at one end, and the open sky between the lowest and the highest of
them is pale yellow: where the sun passes at some time of year.

The two images:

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

## Overview dashboard

To see all windows at once, go to **Settings → Dashboards → Add dashboard**,
and pick **Sun Exposure** under *Community dashboards*. You don't need to write
YAML or install anything else. The dashboard has two pages for the windows,
and one per [sunshine detector](sunshine-detector.md#sunshine-detector):

- **Today** (the first page): at the top [the sun now, the house from above
  and the day at each window](#the-status-house-and-day-cards), then a
  [window card](#the-window-card) per window.
- **Views:** [the view out of every window](#the-views-card), flat or wide.
- **One page per sunshine detector**, named after it: a
  [detector card, and a card per source](#the-detector-and-source-cards).

The labels are in English or German, by your language in Home Assistant.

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

### The status, house and day cards

The top of the *Today* page:

- **Status:** where the sun is now (how high, in which direction), today's
  sunrise and sunset (after sunset, tomorrow's sunrise), what each
  [sunshine detector](sunshine-detector.md#sunshine-detector) says, and in how
  many windows the sun shines now.
- **Around the house:** the house seen from above, north up. The circle is
  the horizon; today's sun path (closer to the middle the higher the sun,
  solid where the sun has been, dashed ahead) and the sun now. Each window is a dot in the direction
  it faces: amber while the sun shines in, dashed while the clear sky would
  bring sun but clouds don't, grey otherwise. Windows that face the same way
  line up. The house is a square, turned so that its walls face the way the
  windows do. Tap a dot to jump to that window's card.
- **The day at each window:** a lane per window, in the order the sun goes
  round, from the hour before sunrise to the hour after sunset. A lane per
  detector first. Amber where the sun shone in, pale where clouds kept it
  out, hatched where the clear-sky sun is still ahead, and a line for now.
  ‹ and › go back to earlier days (as far as Home Assistant keeps the
  history) and forward to tomorrow. Tap a name for its details.

Sunrise, sunset and the sun's path are computed for the location set in
Home Assistant. All three cards work on your own dashboards too (**Add card →
Sun Exposure status**, **house** or **day**). By default they show all
windows; to show some, list them (any entity of each window):

```yaml
type: custom:sun-exposure-day-card   # or sun-exposure-house-card, sun-exposure-status-card
windows:
  - binary_sensor.living_room_sunshine
  - binary_sensor.kitchen_sunshine
```

If the windows don't show which way the house's walls face (say, all on one
wall), give the house card the direction of one wall in degrees:
`rotation: 61`.

### The window card

One window in one card, on the *Today* page:

- **The name**, the way the window faces (*SE 135°*) and whether the sun
  shines in now: *Sun in*; *Clouds* while the clear sky would bring sun but
  your [sunshine sensor](#combining-with-real-sunshine) says it doesn't; *No sun*.
- **The view out of the window**, the [preview image](#preview-the-view-out-of-the-window).
  Tap it to see it large, and to switch between the view and the wide view.
  On a phone (a screen narrower than 600 pixels) it folds away: tap *View
  out of the window* to show it.
- **Until when** the clear-sky sun shines in, or when it comes next (today or
  tomorrow).
- **A bar of today**, from sunrise to sunset: where the sun shone in (from the
  history of *Sunshine*), where clouds kept it out, the clear-sky sun still
  ahead (hatched), and a line for now.
- **Sunshine today** of the *Clear-sky sun today* possible, and the
  [open limit](#clear-sky-open-limit-how-far-the-sun-reaches-in), with a small
  drawing of the window and how far a blind must come down.

The times come from *Clear-sky sun*, so the *Clear-sky sun next* and *until*
sensors needn't be enabled. Tap the name or a figure for its details.

You can put the card on your own dashboards too: **Add card → Sun Exposure
window**, and pick any entity of the window. In YAML:

```yaml
type: custom:sun-exposure-window-card
window: binary_sensor.living_room_sunshine   # any entity of the window
name: Living room    # optional: instead of the window's name
picture: wide        # optional: view (the default), wide or none
```

### The views card

The *Views* page: the [preview image](#preview-the-view-out-of-the-window) of
every window and plant, larger than on the window cards, grouped like the
*Today* page. **View** and **Wide view** at the top switch all of them at
once (your browser remembers the choice). Each has the window's name, where
it faces, whether the sun shines in, and until when the clear-sky sun shines
in or when it comes next. Tap a picture to see it large.

![The Views page: View and Wide view at the top, View chosen. Under the heading Ground Floor, tiles three to a row: Kitchen facing NE 61°, Lounge Side and Study facing SE 151°, then Dining Room, Lounge Door and Lounge Front facing SW 241°; under 1st Floor, Bathroom, Bedroom 1 and Bedroom 2. Each has its name, the facing, a chip that says Sun in or No sun, the flat view out of the window with today's sun path and the sun on it, and when the clear-sky sun comes next or until when it stays.](dashboard-views.png)

On your own dashboards (**Add card → Sun Exposure views**):

```yaml
type: custom:sun-exposure-views-card
windows:                      # optional: by default all windows
  - binary_sensor.living_room_sunshine
picture: wide                 # optional: view (the default) or wide
group_by: none                # optional: floor, area or none
order: name                   # optional: sun (the default) or name
```

### The detector and source cards

The page of a [sunshine detector](sunshine-detector.md#sunshine-detector):

- **The detector:** whether it sees sunshine, and who decided: the source,
  with its clear-sky index and its thresholds ("clear-sky index 82 %
  (sunshine from 65 % after 3 min, clouds below 50 % after 5 min)"), or the
  fallback sensor; why no source can tell, if none can. A day, from the hour
  before sunrise to the hour after sunset: when the detector saw sunshine,
  hatched where it was unknown, and how long the sun shone, of how long it
  was above the horizon. **‹ ›** go back to earlier days, as far as the
  history goes; there is no tomorrow, these are measurements. The fallback
  sensors, in their order, and the windows that follow the detector, lit
  while the sun shines in. For administrators, **Sources and settings** opens the detector
  on the integration page (its sources, *Add PV string*, *Add light sensor*).
- **Each source**, PV strings first (they can tell for most of the day),
  then light sensors: its own verdict, what it is and where it faces ("PV · SE
  151° · 35°"), and why it can't tell, if it can't. Its clear-sky index on a
  bar, with the off and on thresholds. The day's measurements against what
  it would measure under a clear sky, from the hour before sunrise to the
  hour after sunset: grey where it couldn't tell, a strip along the bottom
  where it saw sunshine. It shows the day the detector card shows, and its
  own **‹ ›** move the detector card and the other sources along with it.
  What it measures now, its calibration (the value in use, *your own* if you
  overrode it), when it calibrated, and **Recalibrate**.
  At the bottom, the picture of its view, if it has one, with today's sun
  path (tap to enlarge; on a phone it folds away as on the window card).

![The page of the sunshine detector at noon. The detector card: Sunshine is sunny, decided by PV String 1 with its clear-sky index and thresholds; Today, with a lane that is hatched early in the morning and amber from just before ten until now; 2 h 30 min of sunshine of 8.5 h with the sun above the horizon. On the right, no fallback sensors, no window following it, and the link to its sources and settings. Below, the card of the source Balcony Light, a light sensor facing W 270°: it can't tell now because the sun is not on it; its clear-sky index on a bar with the off and on thresholds; today's measurements against a clear sky, greyed while it can't tell; what it measures now, its lux factor, when it calibrated, Recalibrate, and the top of its view.](dashboard-detector.png)

Both work on your own dashboards too (**Add card → Sun Exposure detector**
or **source**):

```yaml
type: custom:sun-exposure-detector-card
detector: binary_sensor.sunshine          # the detector's binary sensor
```

```yaml
type: custom:sun-exposure-source-card
source: binary_sensor.roof_sunshine       # any entity of the source
name: Roof                                # optional
```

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

Calendars are **disabled by default**. Enable the ones you want the same way
as the [clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long):
find `calendar.<name>_clear_sky_sun` under **Settings > Devices & Services >
Entities**. A disabled calendar computes nothing.

The calendar is pure geometry: it says when the sun *would* shine in, not whether
clouds will be in the way. Combine it with a weather forecast or a brightness
sensor where that matters.
