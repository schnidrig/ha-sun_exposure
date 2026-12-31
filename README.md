# Sun Exposure for Home Assistant

Know when the sun shines through each of your windows, without a sensor at a
single one of them. Describe what a window can see (the walls, the balcony, the
neighbour's roof, the forest on the horizon), and `sun_exposure` computes, to
the second, when the sun gets in: now, later today, and on any day of the year.
It works for a [plant in the garden](docs/describing-a-window.md#plants-and-gardens) too.

You don't have to describe it all at once: start with just the direction each
window faces, a minute per window, and make it exact later, by measuring or
from your house plans ([Getting started](#getting-started)).

![Illustration of the view out of the example window on 21 December at 11:00: a snowy winter scene between two plastered walls. A concrete balcony hangs over the left part, the wooden overhang of the own roof slopes down across the top right. A neighbour's house stands on the right, its right end closer than its left, and a forest lies far away along the horizon. The low sun shines in a clear sky below the balcony.](docs/real-view.svg)

*The view out of an example window on 21 December at 11:00. The next picture
shows how the integration sees it.*

![Preview image of the example window "Living Room" at 11:00 on 21 December: the flat view out of the window with the balcony and the own roof in grey at the top, the forest and the neighbour's house in green at the bottom, and walls at both sides. Today's sun path crosses from left to right low over the forest, with a dot and the time at each full hour from 08:00 to 16:00. It's thick from about 08:10 to 14:08, while the sun shines in under the balcony, and dashed before, and after it goes behind the neighbour's roof. A big dot marks the sun now, at azimuth 166° and elevation 18°. Behind it, thin lines show the sun's path in each month of the year, labelled at their right end, from December low over the forest up to May and July above the balcony; the open sky between the December and the June path, where the sun passes at some time of year, is pale yellow instead of blue.](docs/preview.svg)

*The window's preview image in Home Assistant: today's sun path is thick while
the sun shines in, from 08:10 under the balcony until it goes behind the
neighbour's roof at 14:08. The thin lines are the sun's path in other months.*

![Preview image of the same window at 13:00 on 15 August. The sun path now runs high, above the balcony, from 09:00 on the left to 15:00 on the right. It's dashed nearly all day, and thick only from about 12:30 to 13:50, where it passes through the gap between the end of the balcony and the own roof. A big dot marks the sun now in that gap, at azimuth 204° and elevation 55°. The thin lines of the sun's path in each month are the same as in December.](docs/preview-summer.svg)

*The same window on 15 August: the high sun gets in only through the gap
between the balcony and the roof, for an hour and a half around noon. The
integration knows the sunny hours for every day of the year.*

## Shade just enough

Knowing when the sun comes in is half of it. The other half is how far to
close the blind. Closing it all the way whenever the sun shines in makes the
room dark for nothing; usually it's enough to keep the sun off the floor
further in, or off the desk.

![Side view with a desk 0.75 m high in front of the window, the sun 35° high. Depth 1 m is measured on the desk top. The blind comes down to 39 % of the glass; the ray through its bottom edge reaches the desk top 1 m from the glass. Without the blind the sun would reach 1.2 m across the desk.](docs/open-limit-desk.svg)

You say how far the sun may reach into the room, and the **clear-sky open
limit** says how far the blind may stay open right now, if the sky is clear:
here 39 % of the glass, so the sun reaches 1 m onto the desk and no further.
When the balcony or the roof already keeps the sun out far enough, as with a
high sun, the open limit is 100 %: the blind can stay all the way up, even
while the sun shines in.

With slatted blinds, the **profile angle**, how high the sun appears seen from
the side of the window, tells how far to tilt the slats to keep the sun out
and let the daylight in:

![Two side views of a slatted blind, sun rays coming in from the upper right. Left: the sun at a profile angle of 30°, the slats tilted 17°. Right: the sun at 20°, the slats tilted 33°. In both, every ray ends on the top of a slat; a dashed ray passes the outer edge of one slat and just meets the inner edge of the slat below. The gaps between the slats stay open for daylight and the view.](docs/slats.svg)

It's all geometry: the window, what's in front of it and where the sun is, so
the integration can help you shade just enough, all year round. More in
[Shade just enough](docs/shading.md).

## Is the sun actually shining?

Whether the sun can reach a window is geometry. Whether it's shining or hiding
behind clouds is the same for the whole house, so a single sensor on the roof
answers it for every window: a brightness sensor, or a
[weather integration](docs/sunshine-detector.md#no-pv-no-light-sensor-from-the-weather).

If you have a PV system or light sensors, you already have that sensor: the built-in
[sunshine detector](docs/sunshine-detector.md) turns PV strings and light
sensors into one. Tested against the sunshine measured by MeteoSwiss over two
and a half years, it recognised 98% of the sunny periods, and took 6% of the
cloudy ones for sunshine.

## What you get

For each window (or plant), one device with:

- **Clear-sky sun** binary sensor: on while the sun would shine in under a clear sky.
- **Sunshine** binary sensor: on while the sun actually does shine in
  ([see above](#is-the-sun-actually-shining)).
- **A calendar** of the clear-sky periods, so automations can act *before* the sun
  arrives.
- **Sensors** for when the sun comes next, until when it stays, and how many
  hours it shines in today and tomorrow.
- **Clear-sky open limit**: how far a blind may stay open so that the sun
  reaches no further into the room than you allow.
- **Profile angle**: the sun's elevation seen from the side of the window, to
  tilt slatted blinds just enough
  ([more](docs/shading.md#profile-angle-for-slatted-blinds)).
- **Two preview images** of the view out of the window, like the ones above,
  to check the description against reality.

Details in [Window entities](docs/entities.md).

## Overview dashboard

A ready-made dashboard shows what the sun does at each window today, the views
out of all windows, and a page per sunshine detector. Its cards also work on
your own dashboards.
[More about the dashboard](docs/dashboard.md).

![The Today page of the dashboard late in the morning. At the top: the sun 18° high in the south, sunrise at 08:15 and sunset at 16:46, the sunshine detector sunny, the sun shining in 6 of 9 windows. Below on the left, the house from above with north up, turned to its walls, today's sun path low in the south with the sun on it, and a dot for each window in the direction it faces, filled where the sun shines in. On the right, the day at each window: a lane for the detector, then one per window and per table outside in the order the sun goes round, pale where clouds kept the sun out, amber where it shone in between them, and hatched where the clear-sky sun is still ahead. Then the cards of the ground floor along the house: the windows Kitchen, Office, Living Room, Terrace Door and Dining Room, and between them the Terrace Table, in the sun, and the Patio Table. Each has its view, until when the clear-sky sun stays or when it comes next, and a bar of today; a window also the sunshine today and how far the blind may stay open.](docs/dashboard-today.png)

## One job, done well

Sun Exposure does one thing: it tells you when the sun shines in at each of
your windows, how far the blind may stay open, and how far to tilt the slats.
It doesn't move your blinds.

Many shading integrations try to do everything: sun detection, presence
detection, calendars, automation, watering the flowers. Tons of features, and
still they rarely meet the needs of a particular house and the people in it.
Sun Exposure is one module of your shading solution.

Sun Exposure's sensors know the real obstacles in front of every window, so
they're right all year. A simple rule on the sun's angles, as many automations
use, is right in one season and wrong in the next.

Use Sun Exposure if you want really great window sensors. Then automate your
blinds with whatever you like best, from a plain automation to a blueprint or
Node-RED, with input you can rely on. If you already have a shading
automation or blueprint, you may be able to keep it, and just give it Sun
Exposure's sensors in place of its own sun rules.
[shade_control](https://github.com/schnidrig/ha-shade_control) is a shade
controller that takes full advantage of Sun Exposure's features.

The code at its core has been working well in one house for more than ten
years.

## Installation

**From the Marketplace:** go to **Settings > Marketplace**, search for *Sun
Exposure*, install it, and restart Home Assistant. In Home Assistant 2026.10,
which has no Marketplace yet, do the same in
[HACS](https://www.hacs.xyz/). This button opens it in either:

[![Open Sun Exposure in the Marketplace or HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=schnidrig&repository=ha-sun_exposure&category=integration)

**Manually:** copy `custom_components/sun_exposure` into the `custom_components`
folder of your Home Assistant configuration, and restart.

Requires Home Assistant 2026.10 or later.

## Getting started

1. [Install](#installation) the integration and restart Home Assistant.
2. Add each window under **Settings > Devices & services > Add integration >
   Sun Exposure > [Quick start](docs/describing-a-window.md#in-the-ui)**:
   just its name and the direction it faces. That gives a crude window that
   sees everything except 10° at each edge, so its sensors already say when
   the sun is in front of it.
3. Improve the windows when you like:
   - read [how a window is described](docs/how-it-works.md): the
     directions it looks out in, and what blocks the sun from below and above
     in each of them;
   - [measure it](docs/measuring.md), in one
     of three ways:
     - with a phone app at the window
       ([an example](docs/measuring.md#example-measuring-the-living-room)),
     - from the sun's position over the year, or
     - from your house plans and open map data, which
       [Claude Code can do for you](docs/windows-with-claude-code.md)
   - enter the result under the window's **Configure**.
4. Compare each window's
   [preview image](docs/previews.md) with
   the real view ([when it doesn't match](docs/previews.md#when-it-doesnt-match)).
5. Add a [sunshine detector](docs/sunshine-detector.md) (**Add integration >
   Sun Exposure > Sunshine detector**) with your PV strings or an outdoor
   light sensor, and choose it as each window's *Sunshine sensor* under
   **Configure**: then *Sunshine* follows the real sky instead of assuming a
   clear one ([more](#is-the-sun-actually-shining)).
6. Let your blinds follow: set each window's *Depth*, how far the sun may
   reach into the room, and start from the
   [example automation](docs/shading.md#example-a-blind-that-follows-the-sun).

## Documentation

### Describing your windows

- **[How it works](docs/how-it-works.md)**:
  [azimuth and elevation](docs/how-it-works.md#azimuth-and-elevation),
  [openings](docs/how-it-works.md#1-openings-where-the-view-changes),
  [`above` and `below`](docs/how-it-works.md#2-in-each-opening-above-and-below),
  [edges as lines](docs/how-it-works.md#3-the-view-out-of-the-window-edges-as-lines),
  [the sky chart](docs/how-it-works.md#4-the-result-over-the-year-the-sky-chart)
- **[Describing a window](docs/describing-a-window.md)**:
  [in the UI](docs/describing-a-window.md#in-the-ui),
  [the format](docs/describing-a-window.md#the-format-of-a-window),
  [relative azimuths](docs/describing-a-window.md#relative-azimuths),
  [heights](docs/describing-a-window.md#heights-optional),
  [plants and gardens](docs/describing-a-window.md#plants-and-gardens)
- **[Measuring your window](docs/measuring.md)**:
  [only where the sun passes](docs/measuring.md#only-where-the-sun-passes),
  [at the window](docs/measuring.md#measure-at-the-window),
  [by the sun](docs/measuring.md#let-the-sun-measure-it),
  [the worst case](docs/measuring.md#take-the-worst-case),
  [an example](docs/measuring.md#example-measuring-the-living-room),
  [from plans and map data](docs/measuring.md#generate-it-from-your-plans-and-map-data)
- **[Windows with Claude Code](docs/windows-with-claude-code.md)**: window
  definitions from your house plans, with an AI assistant,
  [in Switzerland](docs/windows-with-claude-code.md#in-switzerland) and
  [elsewhere](docs/windows-with-claude-code.md#outside-switzerland)

### Using it

- **[Window entities](docs/entities.md)**: what you get,
  [clear-sky sun or sunshine](docs/entities.md#clear-sky-sun-or-sunshine),
  [when, until when, how long](docs/entities.md#clear-sky-sensors-when-until-when-and-how-long),
  [the calendar](docs/entities.md#calendar-when-the-sun-will-come)
- **[Shade just enough](docs/shading.md)**:
  [the clear-sky open limit](docs/shading.md#clear-sky-open-limit-how-far-the-sun-reaches-in),
  [depth and measuring height](docs/shading.md#depth-and-measuring-height),
  [the profile angle for slatted blinds](docs/shading.md#profile-angle-for-slatted-blinds),
  [an example automation](docs/shading.md#example-a-blind-that-follows-the-sun)
- **[Preview images](docs/previews.md)**: the view out of the window, flat and
  wide, keeping them out of the recorder,
  [when it doesn't match](docs/previews.md#when-it-doesnt-match)
- **[Overview dashboard](docs/dashboard.md)**:
  [status, house and day](docs/dashboard.md#the-status-house-and-day-cards),
  [the window card](docs/dashboard.md#the-window-card),
  [the views card](docs/dashboard.md#the-views-card)

### Awnings (add-on)

- **[Awnings](docs/awnings.md)**: what you get,
  [getting started](docs/awnings.md#getting-started),
  [the awning's entities](docs/awnings.md#the-awnings-entities),
  [a window under an awning](docs/awnings.md#a-window-under-an-awning),
  [areas](docs/awnings.md#an-areas-entities),
  [valance strategy](docs/awnings.md#valance-strategy),
  [calendars and pictures](docs/awnings.md#calendars-and-pictures),
  [the awning card](docs/awnings.md#the-awning-card),
  [several awnings](docs/awnings.md#several-awnings),
  [in YAML](docs/awnings.md#in-yaml)
- **[Measuring for awnings](docs/awnings-measuring.md)**:
  [facades and the height zero](docs/awnings-measuring.md#facades-and-the-height-zero),
  [where a window is](docs/awnings-measuring.md#where-a-window-is),
  [the awning](docs/awnings-measuring.md#the-awning),
  [the valance's lower edge](docs/awnings-measuring.md#the-lower-edge-of-the-valance),
  [an area](docs/awnings-measuring.md#an-area),
  [two facades](docs/awnings-measuring.md#two-facades),
  [a terrace in a corner](docs/awnings-measuring.md#a-terrace-in-a-corner)

### Real sunshine

- **[Sunshine detector](docs/sunshine-detector.md)**:
  [combining with real sunshine](docs/sunshine-detector.md#combining-with-real-sunshine),
  [from the weather](docs/sunshine-detector.md#no-pv-no-light-sensor-from-the-weather),
  [the detector and its sources](docs/sunshine-detector.md#the-detector),
  [its dashboard page](docs/sunshine-detector.md#the-detector-and-source-cards)
- **[How the detector decides](docs/how-the-detector-decides.md)**:
  [combining the sources](docs/how-the-detector-decides.md#how-the-sources-are-combined),
  [when a source can tell](docs/how-the-detector-decides.md#when-a-source-can-tell),
  [calibration](docs/how-the-detector-decides.md#calibration),
  [thresholds](docs/how-the-detector-decides.md#thresholds),
  [test results](docs/how-the-detector-decides.md#how-well-it-works)

### Background

- **[The math](docs/math.md)**: profile angle, inclined edges, great circles,
  [awnings](docs/math.md#awnings):
  how it works inside, not needed to use it
- **[Development](docs/development.md)**: tests, figures, the map script

## Awnings, an add-on

Many houses have no awnings, and many people with one would rather not
automate it. So Sun Exposure works fully without them: nothing about
awnings, facades or areas is asked or shown until you add one, and the
rest of these pages never needs it. That's why everything awnings need is
described as an add-on, on pages of its own, even though it is built in
and there is nothing extra to install.

Once you set an awning up, it is part of the whole: Sun Exposure tells how
far to extend it to keep the sun off the windows behind it, or off the
table on the terrace, and those windows' open limit counts the awning
where it is right now. See [Awnings](docs/awnings.md).

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
