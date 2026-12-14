# Sunshine detector

*Clear-sky sun* says when the sun *can* shine in. *Sunshine* and *Sunshine
today* say whether it actually does, and for how long.

## Combining with real sunshine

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
[sunshine detector](#the-detector) turns its strings, and any light
sensors, into one.

**With a sunshine sensor in the window's options.** Choose any binary sensor
that is on while the sun shines, such as a
[sunshine detector](#the-detector), as the window's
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

### No PV, no light sensor: from the weather

A weather integration knows the cloud cover in your area. Turn it into a
binary sensor with a template, and choose that as the windows' *Sunshine
sensor*. In `configuration.yaml`, for the met.no integration that comes with
Home Assistant (`weather.home`):

```yaml
template:
  - binary_sensor:
      - name: Sunshine from the weather
        unique_id: sunshine_from_the_weather
        # on below 40 % cloud cover, off again above 60 %
        state: >
          {% set clouds = state_attr('weather.home', 'cloud_coverage') | float(100) %}
          {{ clouds < 40 or (clouds < 60 and this.state == 'on') }}
        availability: >
          {{ is_number(state_attr('weather.home', 'cloud_coverage')) }}
```

Or without YAML: **Settings > Devices & Services > Helpers > Create helper >
Template > Binary sensor**, with the two lines under `state:` as its state
template.

The two thresholds keep it from switching back and forth when the cloud cover
hovers around one value. If your weather entity has no `cloud_coverage`
attribute (look under **Developer tools > States**), use its condition
instead: `{{ is_state('weather.home', 'sunny') }}`. Some integrations also
have a sensor for the minutes of sunshine, which is better still.

It's a value for your area, not your roof, and many weather integrations
update it only every half hour or so: it won't see a single cloud pass by.
Good enough for the blinds on most days; a
[sunshine detector](#the-detector) with PV or a light sensor is quicker and
more exact. If you have one, the weather sensor can still serve as its
[fallback](how-the-detector-decides.md#how-the-sources-are-combined), for the
hours in which no source can tell.

## The detector

A sunshine detector tells whether the sun is actually shining on the house,
from things that measure light anyway: the strings of a PV system, and light
sensors. Each of them (a **source**) compares what it measures with what it
would measure under a clear sky right now, from the sun's position and where
the source faces. The ratio is the **clear-sky index**: around 80 to 110% in
sunshine, 10 to 30% under clouds, where only diffuse light reaches it.

### Adding one

Under **Settings > Devices & Services > Add integration > Sun Exposure >
Sunshine detector**, give it a name and, optionally,
[fallback sensors](how-the-detector-decides.md#how-the-sources-are-combined),
then its first source: a PV string or a light sensor.

### The detector's settings

Open **Settings > Devices & Services > Sun Exposure** and click **Configure** on the detector's entry. A menu offers:

- **Detector settings**: the fallback sensors;
- **Add a PV string**, **Add a light sensor**: as many as you like;
- **Edit a source**: its sensor, where it faces, its calibration and
  overrides, and its [thresholds](how-the-detector-decides.md#thresholds);
- **Remove a source**.

### The sources

There are two kinds:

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

### A source's view

If something hides the sun from a source at times (a
building in front of a light sensor, a chimney next to a string, a hill), give
the source a **view**: what it sees, in the same format as a
[window](describing-a-window.md#the-format-of-a-window), with an `orientation` (which horizontal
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
(changing the window later doesn't change the copy). The map script in [Measuring your window](measuring.md#generate-it-from-your-plans-and-map-data)
(`tools/window_from_map.py`) can compute a view for a light sensor too, from
where it sits in front of a wall, and for a PV string from its modules. The view
covers fixed obstacles; trees that lose their leaves, or snow on the panels, still look like
clouds.

### What you get

The detector's device has the **binary sensor** (named like
the detector, e.g. `binary_sensor.sunshine`): on while the sun shines, off
while it's cloudy, unknown while nobody can tell. Its attributes say who
decided (`decided_by`: sources, or a fallback's entity ID) and what each
source says (`sources`). Next to it, **Sunshine today** (e.g.
`sensor.sunshine_sunshine_today`, in hours) counts how long the sun has shone
so far today, at any time of day, and starts again at 0 at midnight. Each
source has a device of its own, linked to the detector's, with:

- a binary sensor with the source's own verdict, and why it can't tell
  (`limitation`, see [When a source can tell](how-the-detector-decides.md#when-a-source-can-tell)). Its attributes also say where it faces
  (`azimuth`, `tilt`) and its thresholds (`on_index`, `off_index` in %,
  `on_delay`, `off_delay` in minutes; see [Thresholds](how-the-detector-decides.md#thresholds));
- **Clear-sky index** (%), and **Expected power** (W) or **Expected
  illuminance** (lx) under a clear sky;
- its [calibration](how-the-detector-decides.md#calibration), and a **Recalibrate** button;
- if it has a [view](#a-sources-view), a **View** image: its obstacles in the wide
  view, like a window's, with today's sun path, thick while the source sees
  the sun, and the year's.

The [overview dashboard](#the-detector-and-source-cards) has a page per detector with all
of this.

## The detector and source cards

The detector's page on the [overview dashboard](dashboard.md):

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

How the detector decides, its calibration and thresholds, and how well it
works: [How the detector decides](how-the-detector-decides.md).
