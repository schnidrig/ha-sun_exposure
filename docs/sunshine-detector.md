# Sunshine detector

A sunshine detector tells whether the sun is actually shining on the house,
from things that measure light anyway: the strings of a PV system, and light
sensors. Each of them (a **source**) compares what it measures with what it
would measure under a clear sky right now, from the sun's position and where
the source faces. The ratio is the **clear-sky index**: around 80 to 110% in
sunshine, 10 to 30% under clouds, where only diffuse light reaches it.

**Adding one.** Under **Settings > Devices & Services > Add integration
> Sun Exposure > Sunshine detector**, give it a name and, optionally, fallback
sensors (see below), then its first source: a PV string or a light sensor.

**The detector's settings.** Open **Settings > Devices & Services > Sun
Exposure** and click **Configure** on the detector's entry. A menu offers:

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
(changing the window later doesn't change the copy). The map script in [Describing a window](describing-a-window.md#measuring-your-window)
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
  (`limitation`, see below). Its attributes also say where it faces
  (`azimuth`, `tilt`) and its thresholds (`on_index`, `off_index` in %,
  `on_delay`, `off_delay` in minutes; see below);
- **Clear-sky index** (%), and **Expected power** (W) or **Expected
  illuminance** (lx) under a clear sky;
- its calibration (see below), and a **Recalibrate** button;
- if it has a view (see above), a **View** image: its obstacles in the wide
  view, like a window's, with today's sun path, thick while the source sees
  the sun, and the year's.

The [overview dashboard](using-it.md#the-detector-and-source-cards) has a page per detector with all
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
- `sun_not_on_plane`: the sun is behind the source, or so much at its side
  that a clear sky would put less than 250 W/m² of direct light on it (by
  default), or direct light would make less than 60% of what it measures
  (by default);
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
and a passing cloud from opening them. Below a sun elevation of 8°, or with
less than 250 W/m² of direct clear-sky light on its planes, or when direct
light would make less than 60% of what it measures, it can't tell; lowering
the last two lets a source tell earlier and later in the day, at the cost of
more false alarms. Thresholds you change are kept for that source; the others follow the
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
