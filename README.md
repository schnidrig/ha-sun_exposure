# Sun Exposure for Home Assistant

Know when the sun shines through each of your windows, without a sensor at a
single one of them. `sun_exposure` describes what a window can see (the walls,
the balcony, the neighbour's roof, the forest on the horizon) and computes, to
the second, when the sun gets in: now, later today, and on any day ahead. It
works for a [plant in the garden](docs/describing-a-window.md#plants-and-gardens) too.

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
- **A [calendar](docs/using-it.md#calendar-when-the-sun-will-come)** of the clear-sky
  periods, so automations can act *before* the sun arrives.
- **[Clear-sky sensors](docs/using-it.md#clear-sky-sensors-when-until-when-and-how-long)**: when
  the sun comes next, until when it stays, and how many hours today and
  tomorrow; and **Sunshine today**, the hours it actually shone in so far.
- **Two [preview images](docs/using-it.md#preview-the-view-out-of-the-window)** of the view out
  of the window, like the one above, to check the description against reality
  and to show on a dashboard.

They're grouped in one device per window, named after it. Give the device an
area (its room) and it shows up there in Home Assistant, and in the overview
dashboard.

An [overview dashboard](docs/using-it.md#overview-dashboard) shows the images of all windows,
without any configuration.

### Clear-sky sun or sunshine?

Every entity's name starts with what it's based on:

- **Clear-sky sun …** is computed from the window's geometry, as if the sky
  were clear: *Clear-sky sun*, *Clear-sky sun next*, *Clear-sky sun until*,
  *Clear-sky sun today*, *Clear-sky sun tomorrow*, and the calendar. It
  knows the future, but not the clouds.
- **Sunshine …** is what actually happens: *Sunshine* and *Sunshine today*.
  Give the window a [sunshine sensor](docs/using-it.md#combining-with-real-sunshine) (such as
  a [sunshine detector](docs/sunshine-detector.md#sunshine-detector)) and they follow it. Without
  one, they assume a clear sky and are the same as their clear-sky
  counterparts, so automations can use them from the start and become
  accurate once you add a sunshine sensor.

*Clear-sky sun today* is the whole day's total, known in the morning;
*Sunshine today* is the time so far, and grows during the day.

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
[sunshine detector](docs/sunshine-detector.md#sunshine-detector) turns its strings, and any light
sensors, into one. See
[Combining with real sunshine](docs/using-it.md#combining-with-real-sunshine).

Documentation
  - [Describing a window](docs/describing-a-window.md): how it works, the format, measuring, plants
  - [Using it](docs/using-it.md): entities, calendar, sensors, preview images, dashboard, real sunshine
  - [Sunshine detector](docs/sunshine-detector.md): sunshine from PV strings and light sensors
  - [The math](docs/math.md)
  - [Development](docs/development.md)

## Installation

**With HACS:** add `https://github.com/schnidrig/ha-sun_exposure` as a custom
repository of type *Integration*, download *Sun Exposure*, and restart Home
Assistant.

**Manually:** copy `custom_components/sun_exposure` into the `custom_components`
folder of your Home Assistant configuration, and restart.

Requires Home Assistant 2026.10 or later.

## Quick start

1. [Install](#installation) the integration and restart Home Assistant.
2. Read how a window is described: [openings](docs/describing-a-window.md#1-openings-where-the-view-changes),
   [`above` and `below`](docs/describing-a-window.md#2-in-each-opening-above-and-below) and
   [edges as lines](docs/describing-a-window.md#3-the-view-out-of-the-window-edges-as-lines).
3. [Measure your window](docs/describing-a-window.md#measuring-your-window).
4. [Add it in the UI](docs/describing-a-window.md#in-the-ui), and compare its
   [preview image](docs/using-it.md#preview-the-view-out-of-the-window) with the real view.

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
