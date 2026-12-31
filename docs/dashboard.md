# Overview dashboard

To see all windows at once, go to **Settings > Dashboards > Add dashboard**,
and pick **Sun Exposure** under *Community dashboards*. You don't need to write
YAML or install anything else. The dashboard has two pages for the windows,
and one per [sunshine detector](sunshine-detector.md#sunshine-detector):

- **Today** (the first page): at the top [the sun now, the house from above
  and the day at each window](#the-status-house-and-day-cards), then a
  [window card](#the-window-card) per window, and with
  [awnings](awnings.md) per [area](awnings.md#an-areas-entities).
- **Views:** [the view out of every window](#the-views-card), flat or wide.
- **Awnings**, only if you have [awnings](awnings.md): an
  [awning card](awnings.md#the-awning-card) each, in the order of the
  windows along the house.
- **One page per sunshine detector**, named after it: a
  [detector card, and a card per source](sunshine-detector.md#the-detector-and-source-cards).

The labels are in English or German, by your language in Home Assistant.

The pages group the windows by where they are. Give each window's device an
area (its room), and the areas a floor, under **Settings > Areas, labels &
zones**. A floor doesn't have to be a storey: a *Garden* floor works too.

- **By floor**, if any window's area has a floor: one group per floor, lowest
  first.
- **By area**, if the areas have no floors: one group per area.
- Not grouped, if no window has an area.

Windows without an area or floor come last, under *Other*.

Within each group, the windows follow the sun round the house, by their
`orientation`: north, east, south, then west (in the southern hemisphere
south, east, north, then west). Windows placed on a facade (for
[awnings](awnings.md)) go by their facade's orientation, and those facing
the same way along the house, the way the sun goes: from left to right
looking out (right to left in the southern hemisphere). Other windows
facing the same way come after them, sorted by name. Areas and awnings
go along the house the same way, by their facade and where they are on it
(an area by its middle). After changing a window's orientation, reload the dashboard.

The dashboard is generated from your windows: when you add, rename or delete one, change its area or floor,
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

## The status, house and day cards

The top of the *Today* page:

- **Status:** where the sun is now (elevation and azimuth to a tenth of a
  degree, to read off when [measuring](measuring.md#let-the-sun-measure-it)), today's
  sunrise and sunset (after sunset, tomorrow's sunrise), what each
  [sunshine detector](sunshine-detector.md#sunshine-detector) says, and in how
  many windows the sun shines now.
- **Around the house:** the house seen from above, north up. The circle is
  the horizon; today's sun path (closer to the middle the higher the sun,
  solid where the sun has been, dashed ahead) and the sun now. Each window is a dot in the direction
  it faces: amber while the sun shines in, dashed while the clear sky would
  bring sun but clouds don't, grey otherwise. Windows that face the same way
  sit side by side in front of their wall, from left to right looking out
  (those placed on a facade where they are along it). Each floor has its
  row, the lowest nearest the house, by the floors' levels; windows without
  a floor go in the row after them. A floor with more windows than fit
  takes another row, and the floors above it move out. Point at a dot to
  see its name. The house is a square, turned so that its walls face the way the
  windows do. Tap a dot to jump to that window's card.
- **The day at each window:** a lane per window, in the order the sun goes
  round, from the hour before sunrise to the hour after sunset, and with
  awnings a lane per area among them. A lane per
  detector first. Amber where the sun shone in, pale where clouds kept it
  out, hatched where the clear-sky sun is still ahead, and a line for now.
  ‹ and › go back to earlier days (as far as Home Assistant keeps the
  history) and forward to tomorrow. Tap a name for its details.

![The Today page of the dashboard late in the morning. At the top: the sun 18° high in the south, sunrise at 08:15 and sunset at 16:46, the sunshine detector sunny, the sun shining in 6 of 9 windows. Below on the left, the house from above with north up, turned to its walls, today's sun path low in the south with the sun on it, and a dot for each window in the direction it faces, filled where the sun shines in. On the right, the day at each window: a lane for the detector, then one per window and per table outside in the order the sun goes round, pale where clouds kept the sun out, amber where it shone in between them, and hatched where the clear-sky sun is still ahead. Then the cards of the ground floor along the house: the windows Kitchen, Office, Living Room, Terrace Door and Dining Room, and between them the Terrace Table, in the sun, and the Patio Table. Each has its view, until when the clear-sky sun stays or when it comes next, and a bar of today; a window also the sunshine today and how far the blind may stay open.](dashboard-today.png)

Sunrise, sunset and the sun's path are computed for the location set in
Home Assistant. All three cards work on your own dashboards too (**Add card >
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

## The window card

One window in one card, on the *Today* page:

- **The name**, the way the window faces (*S 200°*) and whether the sun
  shines in now: *Sun in*; *Clouds* while the clear sky would bring sun but
  your [sunshine sensor](sunshine-detector.md#combining-with-real-sunshine) says it doesn't; *No sun*.
- **The view out of the window**, the [preview image](previews.md).
  Tap it to see it large, and to switch between the view and the wide view.
  On a phone (a screen narrower than 600 pixels) it folds away: tap *View
  out of the window* to show it.
- **Until when** the clear-sky sun shines in, or when it comes next (today or
  tomorrow).
- **A bar of today**, from sunrise to sunset: where the sun shone in (from the
  history of *Sunshine*), where clouds kept it out, the clear-sky sun still
  ahead (hatched), and a line for now.
- **Sunshine today** of the *Clear-sky sun today* possible, and the
  [open limit](shading.md#clear-sky-open-limit-how-far-the-sun-reaches-in), with a small
  drawing of the window and how far a blind must come down.

The times come from *Clear-sky sun*, so the *Clear-sky sun next* and *until*
sensors needn't be enabled. Tap the name or a figure for its details.

An [area](awnings.md#an-areas-entities) has the same card, with its
*Sunshine*, its *Clear-sky sun on area* and its view: *In the sun* instead
of *Sun in*, and no open limit.

You can put the card on your own dashboards too: **Add card > Sun Exposure
window**, and pick any entity of the window (or area). In YAML:

```yaml
type: custom:sun-exposure-window-card
window: binary_sensor.living_room_sunshine   # any entity of the window
name: Living room    # optional: instead of the window's name
picture: wide        # optional: view (the default), wide or none
```

## The views card

The *Views* page: the [preview image](previews.md) of
every window and plant, larger than on the window cards, grouped like the
*Today* page. **View** and **Wide view** at the top switch all of them at
once (your browser remembers the choice). Each has the window's name, where
it faces, whether the sun shines in, and until when the clear-sky sun shines
in or when it comes next. Tap a picture to see it large.

With [awnings](awnings.md), an [area](awnings.md#an-areas-entities) that has a
**View** image gets a tile too, in its area's group: its name, a chip
that says *In the sun* or *No sun*, its view, and until when the clear-sky
sun stays on it or when it comes next (without any awning).

![The Views page: View and Wide view at the top, View chosen. Under the heading Ground floor, tiles two to a row: Kitchen and Office facing E 110°, Living Room and Terrace Door facing S 200°, and Dining Room facing W 290°. Each has its name, the facing, a chip that says Sun in or No sun, the flat view out of the window with today's sun path and the sun on it, and until when the clear-sky sun stays or when it comes next.](dashboard-views.png)

On your own dashboards (**Add card > Sun Exposure views**):

```yaml
type: custom:sun-exposure-views-card
windows:                      # optional: by default all windows
  - binary_sensor.living_room_sunshine
picture: wide                 # optional: view (the default) or wide
group_by: none                # optional: floor, area or none
order: name                   # optional: sun (the default) or name
areas: false                  # optional: leave out the areas (with awnings)
```
