# Window entities

<img src="device.png" width="300" align="left" hspace="16" alt="The Living Room window's device page in Home Assistant, on a March morning while the sun shines in. Sensors: Clear-sky open limit 33 %, Clear-sky sun on, Clear-sky sun today 7 h 5 min, Profile angle 34.3°, Sunshine: light detected, Sunshine today 2 h 12 min, and the View and Wide view images; five more entities are disabled. Configuration: Depth 2 m, Measuring height 0 m.">

For each window (or plant), Home Assistant gets the entities below, on the
window's device (in the picture). Five of them are disabled by default and
don't show there until you enable them: the calendar, *Clear-sky sun next*,
*Clear-sky sun until*, *Clear-sky sun tomorrow* and *Clear-sky sun beyond
depth*.

- **Clear-sky sun**, a binary sensor that is **on while the sun would shine
  in under a clear sky**, and **Sunshine**, on while it actually does: close
  the blinds, or know when a room heats up.
- **A [clear-sky open limit](shading.md#clear-sky-open-limit-how-far-the-sun-reaches-in)**:
  how much of the glass may stay uncovered so that the sun reaches no further
  into the room than you allow (a setting of the device you can change any
  time), and the sun's [profile angle](shading.md#profile-angle-for-slatted-blinds), for
  slatted blinds.
- **[Clear-sky sensors](#clear-sky-sensors-when-until-when-and-how-long)**: when
  the sun comes next, until when it stays, and how many hours today and
  tomorrow; and **Sunshine today**, the hours it actually shone in so far.
- **Two [preview images](previews.md)** of the view out
  of the window, like the ones in the [README](../README.md), to check the description against reality
  and to show on a dashboard.
- **A [calendar](#calendar-when-the-sun-will-come)** of the clear-sky
  periods, so automations can act *before* the sun arrives.

They're grouped in one device per window, named after it. Give the device an
area (its room) and it shows up there in Home Assistant, and in the overview
dashboard.

An [overview dashboard](dashboard.md) shows the images of all windows,
without any configuration.

<br clear="left">

## Clear-sky sun or sunshine?

Every entity's name starts with what it's based on:

- **Clear-sky sun …** is computed from the window's geometry, as if the sky
  were clear: *Clear-sky sun*, *Clear-sky sun next*, *Clear-sky sun until*,
  *Clear-sky sun today*, *Clear-sky sun tomorrow*, *Clear-sky open limit*,
  *Clear-sky sun beyond depth*, and the calendar. It knows the future, but
  not the clouds. (*Profile angle* is geometry too: where the sun is.)
- **Sunshine …** is what actually happens: *Sunshine* and *Sunshine today*.
  Give the window a [sunshine sensor](sunshine-detector.md#combining-with-real-sunshine) (such as
  a [sunshine detector](sunshine-detector.md#sunshine-detector)) and they follow it. Without
  one, they assume a clear sky and are the same as their clear-sky
  counterparts, so automations can use them from the start and become
  accurate once you add a sunshine sensor.

*Clear-sky sun today* is the whole day's total, known in the morning;
*Sunshine today* is the time so far, and grows during the day.

## Clear-sky sensors: when, until when, and how long

Each window also has four sensors from its forecast of sunlit periods, all
under a clear sky. *Clear-sky sun today* is enabled by default; the other
three are **disabled by default**. To enable one, find it under **Settings >
Devices & services > Entities**, open it, and turn on *Enabled* in its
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
`orientation` as an attribute (for a window placed on a facade, for
[awnings](awnings.md), also `facade`, `facade_orientation` and `along`: how
far along the house it is, in metres to the right looking out), and lists today's and tomorrow's
periods in its attributes `periods_today` and `periods_tomorrow`, as a list of
`start` and `end` times, for templates:

```yaml
{{ state_attr('binary_sensor.living_room_clear_sky_sun', 'periods_tomorrow') | count }} sunny periods tomorrow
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
find `calendar.<name>_clear_sky_sun` under **Settings > Devices & services >
Entities**. A disabled calendar computes nothing.

The calendar is pure geometry: it says when the sun *would* shine in, not whether
clouds will be in the way. Combine it with a weather forecast or a brightness
sensor where that matters.
