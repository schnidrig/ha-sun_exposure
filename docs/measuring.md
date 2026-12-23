# Measuring your window

You need the azimuth of every opening boundary, and one or two points on the edge
of every obstacle, but only [where the sun passes](#only-where-the-sun-passes).
There are three ways to get them: [at the window](#measure-at-the-window),
[from the sun](#let-the-sun-measure-it) or
[from plans and map data](#generate-it-from-your-plans-and-map-data).

## Only where the sun passes

Before you measure, add the window with
[*Quick start*](describing-a-window.md#in-the-ui): its name and the direction it
faces are enough. Its [preview image](previews.md) then shows where the sun can
be in front of this window, here for a kitchen that faces east:

![The preview image of a Kitchen window right after the quick start, facing 90°, on 21 September at 09:00. There is one opening and no obstacles, except a green strip along the bottom up to an elevation of 10°. Thin lines show the sun's path in each month, all rising from the bottom of the picture to the right: the June path furthest left, the December path furthest right. The open sky between them is pale yellow, and today's path runs through its middle. The whole left half of the view, left of the June path, and a wedge at the lower right, below the December path, are blue: the sun is never there.](quick-start.svg)

The thin lines are the sun's paths over the year, month by month. It never
leaves the band between the paths of June and December, pale yellow where the
view is open. The green strip along the bottom is only the quick start's
placeholder, everything below 10°: the paths go on behind it.

Only the edges that cut into this band matter: they decide when the sun shines in.
Measure those with care, and at points inside the band or close to it. The rest
of the view, blue in the picture, can be rough or left out. This kitchen could
have a tall house on the left, at azimuth 30°: the sun never gets there, so
the house makes no difference to the sensors, only to how the picture looks.

## Measure at the window

With a compass and an inclinometer (a phone app can do
both, a theodolite app or a clinometer is more precise), stand at the window's
point and sight along each edge:

- the azimuth of each opening boundary: the wall, where the balcony ends, where
  the neighbour's house starts
- for each edge, the azimuth and elevation of one point on it, or of two points
  if it's inclined

If it's easier to measure from the window than with a compass, measure the angle
from straight out and write it as a
[`relative_azimuth`](describing-a-window.md#relative-azimuths): then only the `orientation` needs the
compass.

Use true north, not magnetic north: correct the compass reading by the magnetic
declination for your location, or use a phone app that does it for you. For the
gable edge of your own roof, the roof pitch gives you the `angle` directly.

The website [Shadowmap](https://shadowmap.org/) can help with the azimuths as
well: it shows your house and the buildings around it on a map, with the
sun's direction, and a map knows nothing of magnetic north.

## Let the sun measure it

Over the year, note the sun's position whenever it
starts or stops shining in. Each reading is a point on the edge that blocked it:
read it from the top of the [overview dashboard](dashboard.md)'s *Today* page,
such as *Sun 18.6° high in the south (172.4°)*: first the elevation, then the
azimuth. (The attributes of `sun.sun` have them too, but are up to 4 minutes old
by day, when the sun has moved a degree or more.) No history of them is kept, so
note them at the moment. To look them up afterwards instead, enable the Sun integration's
*Solar azimuth* and *Solar elevation* sensors (Settings > Devices & services > Sun;
they're disabled by default): their values are recorded and appear in the history.
They're up to 4 minutes old by day too, so take the values just before and just
after the moment and estimate in between. Sun Exposure itself doesn't need
them. Readings in different seasons give you
different points on the same edge, which is what an inclined line needs.
This needs no equipment and measures exactly what the sensor needs, but it takes
a year to cover every edge.

You can combine both: measure at the window to start, and correct points from the
sun's readings later.

## Take the worst case

A real window isn't a point: the first rays of the sun
come in at a different corner of the window than the one where the last rays
leave. Experience shows it's best to always take the worst case: the position
where the sun first reaches any part of the window, and the one where it leaves
the last part. Measuring at the window, sight from the corner that sees the most
sky past each edge.

## Example: measuring the Living Room

The Living Room from [How it works](how-it-works.md), measured at the window
with a phone. You need an app that shows the azimuth and elevation of what the
camera points at. On Android, the free
[AngleCam Lite](https://play.google.com/store/apps/details?id=com.derekr.AngleCam)
does it, and writes both angles into the photo (it calls the elevation *pitch*),
so you can note them down later. Check whether your app shows true or magnetic
north, and correct the azimuths if it's magnetic
([Measure at the window](#measure-at-the-window)). Allow half an hour.

![The view out of the Living Room window, between the plastered walls left and right, with the readings of this example drawn on it. Dashed vertical lines, labelled below the picture, mark where the view changes: 120° at the left wall, 190° where the balcony ends, 205° where the neighbour's house begins, and 240° at the right wall. Orange dots mark the measured points with azimuth and elevation: the forest at 3°, the balcony edge at 180° · 50°, the own roof's edge at 190° · 62° and 235° · 40°, and the neighbour's roof at 235° · 20°. A phone held up in front of the view has its crosshair on the left end of the neighbour's roof and shows 205° · 12°.](measuring.svg)

**1. The direction the window faces.** Lay the phone flat on the sill, its
top edge pointing straight out, square to the glass. If the reading jumps,
radiators or steel in the frame disturb the compass: measure again on a table
a few steps back, the phone pointing the same way. The compass shows 180°:
that's the `orientation`.

**2. Sweep from left to right.** Point the camera at each place where the view
changes, and note its azimuth. Sight past each side wall from the opposite
side of the glass, where you see the furthest past it:

- 120°: the left wall; the view starts here.
- 190°: the balcony above ends.
- 205°: the neighbour's house begins.
- 240°: the right wall; the view ends here.

That's four entries, so three openings.

**3. The edges, in each opening.** Sight what blocks the sun from above from the bottom of the glass, and what
blocks it from below from the top of the glass: that's where each lets the sun in
longest (the [worst case](#take-the-worst-case)). Note azimuth and elevation:

| Edge | What it is | Points |
|---|---|---|
| Forest | far away, along the whole bottom | elevation 3° (no azimuth) |
| Balcony | horizontal, parallel to the wall | one point straight out: 180°, 50° |
| Own roof | inclined, falls to the right | two points far apart: 190°, 62° and 235°, 40° |
| Neighbour's roof | inclined, rises to the right | two points: 205°, 12° and 235°, 20° |

Not sure whether an edge is horizontal? Measure two points far apart: two
points describe any straight edge, horizontal or inclined (see the
[view out of the window](how-it-works.md#3-the-view-out-of-the-window-edges-as-lines)).

**4. Write the openings.** One entry per azimuth from step 2, with what's
below the sun as `above` and what's above it as `below`:

```yaml
- azimuth: 120              # left wall
  above: [{ elevation: 3 }]                     # forest
  below: [{ azimuth: 180, elevation: 50 }]      # balcony
- azimuth: 190              # the balcony ends
  above: [{ elevation: 3 }]                     # forest
  below:                                        # own roof
    - { azimuth: 190, elevation: 62 }
    - { azimuth: 235, elevation: 40 }
- azimuth: 205              # the neighbour's house begins
  above:                                        # neighbour's roof
    - { azimuth: 205, elevation: 12 }
    - { azimuth: 235, elevation: 20 }
  below:                                        # own roof, still
    - { azimuth: 190, elevation: 62 }
    - { azimuth: 235, elevation: 40 }
- azimuth: 240              # right wall: the view ends
```

The own roof covers two openings, so it's in both. Its points don't have to
lie inside the opening: they only define the line.

**5. Enter it.** Under **Settings > Devices & services > Sun Exposure**,
**Configure** on the window: 180 as the orientation, the YAML above as the
openings. For the [open limit](shading.md), also measure the glass and the
sill with a tape, and how far the balcony sticks out, and add them as its
[heights](describing-a-window.md#heights-optional).

**6. Check it.** Compare the [preview](previews.md) with the real view, and
if something is off, go through
[When it doesn't match](previews.md#when-it-doesnt-match).

## Generate it from your plans and map data

Your own house comes from your
plans: the wall sizes, balconies and windows, written into a small house file.
A script turns it into all your windows at once. Writing the house file is the
tedious part: an AI assistant can do it for you, and run the script too.
[Windows with Claude Code](windows-with-claude-code.md) has instructions to
paste into Claude Code, in and outside Switzerland. To do it yourself, read on.

What blocks the sun from below depends on where you live:

- **In Switzerland**, open data of swisstopo describes every house and tree (a
  lidar surface model) and the terrain. The script downloads it, and the roof's
  direction, pitch and height can come from the lidar too.
- **Elsewhere, with open lidar data** (many countries and regions publish a
  surface and terrain model), download the tiles around your house and name the
  files in the house file. The hills further away come from the
  [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/en/) terrain horizon.
- **Without lidar data**, the script uses the PVGIS horizon for the hills; add
  what's closer (neighbours, trees) as measured horizon points, for the whole
  house or for one window.

The script in `tools/` turns the house file into one window definition per
window, ready for *Enter as YAML*, with both preview images. Where the sun never
gets (such as due north), the obstacles are fitted less closely: they don't change
when the window is sunlit, only how the previews look.

The script isn't part of the installed integration. Download the
[repository](https://github.com/schnidrig/ha-sun_exposure) to your computer,
install [uv](https://docs.astral.sh/uv/), and run it in the repository's folder:

```bash
git clone https://github.com/schnidrig/ha-sun_exposure.git
cd ha-sun_exposure
uv run tools/window_from_map.py tools/house_example.yaml --out my-windows
```

[`tools/house_example.yaml`](../tools/house_example.yaml) explains the
format. For windows in a wall the script also writes the
[heights](describing-a-window.md#heights-optional): the glass and sill height from the
plans, and the distance of each edge from above that the own building makes
(balconies, the roof's edge). Add `room_floor` for windows upstairs. For
[awnings](awnings-measuring.md) it also writes where each window is (its
`position` and `glass_width`), and `facades.yaml` with a facade per wall. The windows take the worst case over the whole glass. As with any
measurement, compare their previews with the real view: trees grow, and the
lidar doesn't know what's under a roof.
