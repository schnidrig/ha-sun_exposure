# Awnings (optional)

Everything else in Sun Exposure works without this page. Start with your
windows and blinds; come back here once you have an awning and want Sun
Exposure to know about it.

An awning shades from outside, further out than a blind. Sun Exposure can
tell how far to extend it to keep the sun off the windows behind it, or off
the table on the terrace. And it tells the windows where the awning is right
now, so the blinds inside can stay up while the awning already shades.

## What you get

- **How far to extend the awning:** *Clear-sky extension*, the cover
  position that keeps the sun off everything the awning should shade.
- **Blinds that let the awning work first:** a window under an awning gets
  *Open limit with awning*, its open limit with the awning where it is now.
  Use it for the blind instead of the clear-sky open limit.
- **Areas on the terrace:** is the table in the sun, and how much of it is
  in shade right now.
- **Several awnings over one window or area:** they share the work.
- **Ahead of time, and a picture:** a calendar of when the awning will be
  needed, and a preview of the awning and its shadow.

Like the rest of Sun Exposure, it only computes. Moving the awning is up to
an automation or a blind controller such as
[Shade Control](https://github.com/schnidrig/ha-shade_control).

## Getting started

Each step works without the later ones.

1. **A facade.** Settings > Devices & services > Sun Exposure > Add entry >
   *Awnings* > *Facade*. A facade is one outer wall: its orientation, and a
   point on it you measure from, such as its middle. An awning hanging from
   posts in front of the wall gets a facade of its own, placed on the wall's
   ([two facades](awnings-measuring.md#two-facades)).
2. **Place the windows under the awning.** In each window's options, open
   *Position*: which facade, where the glass is along it, how deep it sits
   in the wall, and its width. The section appears once a facade exists.
   Placed windows also go along the house in the [dashboard](dashboard.md)'s
   lists, in the order they sit on the facade.
3. **The awning.** *Add entry* > *Awnings* > *Awning*: where it hangs, its
   width, and the lower edge of its valance measured at a few positions.
   Pick the windows it shades. Give it the *Sunshine sensor* your windows
   use, such as a [sunshine detector](sunshine-detector.md).
4. **Areas, if you like.** *Add entry* > *Awnings* > *Area*: the table, the
   seats. Then add them to the awning in its options.
5. **Use the entities**, below.

[Measuring for awnings](awnings-measuring.md) says what to measure, and
how.

## The awning's entities

| Entity | |
|---|---|
| *Clear-sky extension* | The cover position (%) that gives every window and area its shade under a clear sky. 0 while the sun reaches none of them (or the valance alone does it, see [below](#valance-strategy)). When no position is enough, 100, unless less extension clearly shades more. Its attributes say what each one needs, which one decides, which can't be shaded enough, how much of each one's sunlit part the awning could shade at its best (`gains`, %), the awning's cover, and where it is along the house (`facade`, `facade_orientation`, `along`, as a window's *Clear-sky sun*). |
| *Clear-sky awning needed* | On while the clear-sky extension (or valance) is above 0 and the awning helps: at its best, it would shade at least *Least shade worth extending* of the sunlit part of one of its windows or areas. Low winter sun from the side may reach under it, and it could shade only a few points; then it stays off, though the extension says 100. For a controller that only knows in and out. |
| *Sunshine* | On while the awning is needed (*Clear-sky awning needed*) and the sun actually shines, by its *Sunshine sensor*, as a window's [*Sunshine*](sunshine-detector.md#combining-with-real-sunshine). Off while it isn't needed, whatever the sky; unknown while it is, but the sunshine sensor doesn't know. Without a sunshine sensor, the same as *Clear-sky awning needed*. The sun sensor for a blind controller. |
| *Clear-sky extension for …* | One per window and area: how far out the awning should be for that one alone (%). Disabled by default; most setups don't need them, see [One window or area alone](#one-window-or-area-alone). |
| *Clear-sky valance* | With a motorised valance: how far down it should be (%): 0 up, 100 fully down, the position to give its cover. |
| *Least shade worth extending* | A setting (%, default 10, under Configuration): how much of a window's or area's sunlit part the awning must be able to shade, at its best, to count as needed. 0: needed whenever it extends. Raise it if the awning goes out for little; it changes only *Clear-sky awning needed* and its calendar, not the extension. |
| *Valance strategy* | With a motorised valance: which goes first, see below. |
| *Clear-sky awning needed* (calendar) | When the awning will be needed, today and ahead. Disabled by default; see [Calendars and pictures](#calendars-and-pictures). |
| *Preview* (image) | The awning from above and from the side, with its shadow. |

Like the windows' clear-sky entities, they're geometry: they don't know
about clouds. Combine them with *Sunshine*.

*Clear-sky extension* is where the awning should be, not where it is. The
two can differ even in full sun: a controller moves the awning in steps and
not every minute, and wind, rain, other rules or your hand may decide
otherwise. For Shade Control, see [Why the awning isn't where the sensor
says](https://github.com/schnidrig/ha-shade_control/blob/main/docs/awnings.md#why-the-awning-isnt-where-the-sensor-says).

The windows count as in the open limit does: only the part of the glass
that would let the sun in deeper than the window's *Depth* needs shade. A
window whose balcony or depth already keeps the sun out asks for nothing.

### One window or area alone

*Clear-sky extension* serves all of the awning's windows and areas at once,
so the one that needs the most usually decides. *Clear-sky extension for …*
is what a single one of them asks for, for example:

| Entity | |
|---|---|
| *Clear-sky extension for Table* | 80 % |
| *Clear-sky extension for Living room* | 35 % |
| *Clear-sky extension* | 80 % |

It is 0 while that window or area needs nothing from this awning. Where
several awnings share the work, it is this awning's part.

Enable one (on the awning's device) when an automation should follow it
alone, such as extending only as far as the living room needs while nobody
is outside, or to see in its history what each one asks for over the day.

Often there is a simpler way:

- **To see the values now,** look at the attributes of *Clear-sky
  extension*: `targets` has what each one needs, `deciding` which one
  decides.
- **To leave out an area for a while,** switch off its
  [*Active*](#an-areas-entities). *Clear-sky extension*, *Clear-sky awning
  needed* and *Sunshine* then all ignore it. With *Clear-sky extension for
  …*, the last two still count every window and area.

## A window under an awning

The window gets two entities, which follow the awning's cover (give it in
the awning's settings):

| Entity | |
|---|---|
| *Open limit with awning* | The open limit, with the awning where it is now. When the awning is in, the same as *Clear-sky open limit*. Its attributes name the window's awnings and their covers. |
| *Sun beyond depth with awning* | On while the awning, where it is now, isn't enough: the sun would still come in deeper than the window's *Depth* (*Open limit with awning* is below 100). For a blind that can only be fully up or fully down, see [below](#a-blind-without-in-between-positions). Disabled by default. |
| *Sun allowed on the glass* | How much of the glass width may get sun beyond the depth without asking for shade (%). Default 0. See below. |

An awning whose position isn't known counts as in: the blind then shades on
its own.

**Small patches of sun.** By default, any sun on the glass beyond the depth
counts, even a narrow strip: through the gap between two awnings, or past
the end of one. Then the blind comes down as if there were no awning, and
the awnings go fully out. *Sun allowed on the glass* lets such a strip be:
with 15 %, sun on up to 15 % of the glass width is ignored, both by *Open
limit with awning* and by the awnings' *Clear-sky extension*. A 10 cm gap
with sun from the side makes a strip of 15 to 30 cm on the glass, which is
10 to 15 % of a 2 m wide window. For an area, set its *Required shade*
below 100 % instead.

![The glass of a window 2 m wide behind two awnings with a 20 cm gap, both fully out, the sun high in the south. Most of the glass is grey, in the awnings' shade. A slanted amber strip a little left of the middle is lit from the top of the glass to the bottom: through the gap in the fabric at the top, and through the gap in the valances lower down. Twelve dotted lines across the glass mark the columns; the one in the strip is red, left out. A dashed line at the top of the glass is the top of the lit glass with 0 % allowed; a red dashed line lower down is the one with 10 % allowed, where the next column decides.](awning-gap.svg)

With 0 %, the column in the strip decides: lit to the top of the glass, the
blind comes down fully. With 10 %, that column is left out and the next one
decides. Sun Exposure looks at 12 columns across the glass, so 10 % leaves
out one of them.

### A blind without in-between positions

*Open limit with awning* says how far the blind has to come down. If yours
can only be fully up or fully down, or you only want to know whether the
awning is enough, use *Sun beyond depth with awning*:

| Now | Sensor | Blind |
|---|---|---|
| Awning in, the sun reaches deep into the room | on | down |
| Awning out, it shades the window | off | up |
| Awning out, low sun gets in under it | on | down |
| Wind brings the awning in | turns on | down |

It doesn't know about clouds, so combine it with the window's *Sunshine*:

```yaml
triggers:
  - trigger: template
    value_template: >
      {{ is_state('binary_sensor.living_room_sun_beyond_depth_with_awning', 'on')
         and is_state('binary_sensor.living_room_sunshine', 'on') }}
    for: "00:03:00"
actions:
  - action: cover.close_cover
    target:
      entity_id: cover.living_room_blind
```

The `for` lets the awning go out first; without it, the blind would come
down while the awning is still on its way. Opening the blind again takes a
second automation.

Shade Control doesn't need this sensor: it follows *Open limit with awning*
and waits for the awning by itself.

## An area's entities

| Entity | |
|---|---|
| *Clear-sky sun on area* | On while the sun reaches the area, no awning counted. Useful without an awning too: is the table in the sun? Attributes `periods_today` and `periods_tomorrow`: when the sun is on it, as for a window. |
| *Sunshine* | On while the sun reaches the area and actually shines, by the area's *Sunshine sensor*, as a window's *Sunshine*. Without a sunshine sensor, the same as *Clear-sky sun on area*. |
| *Shade on area* | How much of the area is in shade now (%), with its awnings where they are. |
| *Required shade* | How much of the area the awnings should shade (%). Default 100. |
| *Active* | Off, the area doesn't count for any awning, for example while nobody is outside. |
| *Clear-sky sun on area* (calendar) | When the sun will reach the area, no awning counted. Disabled by default. |
| *View* (image) | What the area sees of the sky, with today's sun, as a window's [wide view](previews.md). On the dashboard's [Views page](dashboard.md#the-views-card). |

An area has a card of its own on the dashboard's Today page, as a window
does, in the order of the windows along the house.

## Valance strategy

A motorised valance drops further below the awning's front bar. When the
sun is low, the awning has two ways to keep it off:

- **Arms first** (default): extend only as far as needed, and lower the
  valance only once the awning is fully out. More view.
- **Valance first:** lower the valance fully, then extend only as far as
  still needed. The awning sticks out less and catches less wind.

Switch it any time, from a dashboard or an automation. The sensors follow at
once. The attributes of *Clear-sky extension* also say what the other
strategy would give.

Further out isn't always more shade. With low sun from the side, the sun
gets past the valance's end once the awning is far out, while the valance
alone, hanging in front of the cassette, would keep it off. So when fully
out isn't enough, the awning comes back in with the valance down, under
either strategy: *Clear-sky extension* 0 (or a little out) and
*Clear-sky valance* 100. The valance is assumed to work with the awning
in.

## Calendars and pictures

**Calendars.** The awning's *Clear-sky awning needed* and the area's
*Clear-sky sun on area* work like a window's
[calendar](entities.md#calendar-when-the-sun-will-come): their events are
the periods ahead, under a clear sky, so an automation can act before
they start. Both are disabled by default; a disabled calendar computes
nothing.

The awning's calendar counts every area as active: who will sit on the
terrace tomorrow isn't known today. Its *Required shade* and the windows'
*Depth* count, as they're set now. It looks at the sun every 10 minutes and
finds each start and end to the second, so a need shorter than 10 minutes
can be missed.

**The awning's preview.** Two pictures in one:

- **From above:** the house wall at the bottom. The awning where it is now
  (filled), and how far the clear-sky extension would put it (dashed). The
  windows' glass in blue, the areas in green, with dots where the sun
  reaches them: orange while lit, grey in the awning's shade. In grey, the
  awning's shadow on the ground, and an arrow from the sun. With the sun
  low or from the side, the shadow falls beside the awning or far out; the
  picture widens on that side to show it, up to two awning widths beyond
  the end. A shadow that falls on the house wall isn't drawn.
- **From the side:** a cut through the awning's middle, with the windows
  and areas at their heights, the awning now and at the clear-sky
  extension, and its shadow. Sun from the side is drawn by its profile
  angle, as in [Shading](shading.md). When it's so far to the side that
  the shadow of the awning's middle falls beyond its end, the shade drawn
  here isn't on the cut: the title then says "the shadow falls beside it,
  see from above".

An awning that hangs in front of the house, on a facade of its own, is drawn
on a post, with the house wall behind it where its windows and areas are.

![The preview of the example awning Terrace on 21 June at 12:00, out 60 %, clear sky 86 %. From above: the wall at the bottom with the glass of the living room window and the kitchen door in blue, the awning 60 % out as a filled rectangle, a dashed outline further out where the clear-sky extension of 86 % would put it, the table in green with orange dots where the sun reaches it, on its far side beyond the awning, and an arrow from the sun, high in the south. From the side: a cut through the middle, the wall, the glass, the table top, the awning sloping down from the cassette to its valance, the dashed outline at 86 %, and its shadow in grey reaching down to the terrace in front of the table's near edge.](awning-preview.svg)

It shows this awning's shade only; a window or area under two awnings also
gets the other's. Like the windows' previews, it's drawn again every 10
minutes, and also when the awning moves. To keep it out of your history,
add `image.*_preview` to the recorder's exclusions
([Preview images](previews.md)).

## The awning card

The [overview dashboard](dashboard.md) gets a page *Awnings*, with a card
for each awning:

- **The name**, and whether the awning is needed under a clear sky
  (*Needed*, *Not needed*).
- **Its preview.** Tap it to see it large.
- **Until when it's needed**, or when next, if its calendar is enabled.
- **How far out:** the clear-sky extension and for which window or area,
  and where the awning is now. With a motorised valance, how far down it
  should be, and the valance strategy to switch.
- **Each window and area** it shades: what it needs from the awning. For a
  window, how far its blind may stay open with the awning where it is. For
  an area, how much of it is in shade now, its required shade if below
  100 %, and *Active* to switch it on or off.

<p align="center"><img src="awning-card.png" width="400" alt="The card of the Terrace Awning on 31 December at 13:45, marked Needed. Its preview: from above, the awning fully out over the table, which is dotted because the sun still reaches it; from the side, the awning, its shadow on the upper part of the glass and the table top below. Needed until 16:19. Clear-sky extension 100 %, for Living Room; out now 100 %. Then the windows Living Room and Terrace Door, each &quot;not enough, blind may stay open 0 %&quot;, and the Terrace Table, &quot;needs nothing, 0 % in shade&quot;, switched off."></p>

<p align="center"><em>Low winter sun: even fully out, the awning isn't enough for the windows,
so their blinds have to help. The table is switched off, so it doesn't
count.</em></p>

Tap a name or a figure for its details. On your own dashboards: **Add card
> Sun Exposure awning**, or in YAML:

```yaml
type: custom:sun-exposure-awning-card
awning: sensor.terrace_clear_sky_extension   # any entity of the awning
name: Terrace       # optional: instead of the awning's name
picture: none       # optional: preview (the default) or none
```

To leave the *Awnings* page out of the overview dashboard, add
`awnings: false` to its options (raw configuration editor, under
`strategy:`). Shade Control's dashboard does this: there, each awning's card
is on its own *Awnings* page, below the awning's controls.

## Several awnings

A window or an area under two awnings is shared: each part of it goes to the
awning that can shade it the most cheaply, and each awning extends just
enough for its parts. Neither extends further than it would alone. Just
add the window or area to both awnings.

Two awnings side by side leave a gap between them. To keep the strip of sun
through it from bringing the blind down, see
[small patches of sun](#a-window-under-an-awning).

## When something doesn't fit

If an awning lists a window without a position, an area or facade that
doesn't exist, or a window facing away from it, it goes on without that one,
and Home Assistant shows a repair saying what to fix.

## In YAML

What the forms store, as YAML: the lists (the edge, the corners, an area's
view) are entered this way in the forms, the rest are fields. A complete
example: an awning 5 m wide in the middle of a south wall, over the living
room window and the kitchen door, and the table on the terrace.

The facade:

```yaml
kind: facade
name: South
orientation: 180
description: Offsets from the middle of the wall.
```

The windows' positions (in each window's options, *Position*):

```yaml
position:
  facade: South
  offset: -1.2      # the middle of the glass, along the wall
  setback: 0.15     # the glass behind the wall's outer face
  level: 0          # its room's floor, above the ground floor's floor
glass_width: 1.6
```

The area:

```yaml
kind: area
name: Table
facade: South
level: -0.15        # the terrace, a step below the floor
height: 0.75        # the table top
corners:
  - { offset: -1.0, out: 1.2 }
  - { offset: 1.0, out: 1.2 }
  - { offset: 1.0, out: 2.2 }
  - { offset: -1.0, out: 2.2 }
```

The awning:

```yaml
kind: awning
name: Terrace
facade: South
offset: 0
level: -0.15
width: 5.0
mount_height: 2.7   # the cassette, above the terrace
valance_height: 0.25
edge:               # the valance's lower edge
  - { position: 50, out: 1.6, height: 2.3 }
  - { position: 100, out: 3.2, height: 2.05 }
cover: cover.terrace_awning
windows: [Living Room, Kitchen]
areas: [Table]
```

An area and an awning can also name a `sunshine:` sensor, as a window
does, for their *Sunshine*.
