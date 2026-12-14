# How it works

If you let an AI assistant describe your windows from your house plans
([Windows with Claude Code](windows-with-claude-code.md)), you don't need to read and understand all the details on this page. A basic understanding of azimuth and elevation will do.

The integration computes the sun's position (azimuth and elevation) for your home
location, the same values Home Assistant's `sun.sun` shows, and checks it against
a description of what the window can see: in which directions it looks out, and
which obstacles (forest, roofs, balconies, other houses) block the sun in each
direction.

## Azimuth and elevation

Two angles describe where the sun is in the sky, and every number in this
integration is one of them:

![A house with a gable roof and a window in its south wall, the sun in the south-west sky and a sunray from the sun to the window. At the window, a compass circle at window height marks north 0°, east 90°, south 180° and west 270°. A green arc runs clockwise from north to the sun's direction: the azimuth, 225°. A purple arc rises from the horizontal up to the sunray: the elevation, 38°.](azimuth-elevation.svg)

- **Azimuth** is the compass direction of the sun. Stand at the window, face
  north, and turn clockwise until you face the sun: the angle you turned is the
  azimuth. 0° is north, 90° east, 180° south, 270° west. In the picture the sun
  is in the south-west, at 225°.
- **Elevation** is how high the sun stands above the horizon: 0° on the horizon,
  90° straight overhead. In the picture it's 38°.

Over a day the azimuth moves from east to west (in the northern hemisphere, through
the south), and the elevation rises until midday and falls again. Home
Assistant's `sun.sun` entity has both as attributes, `azimuth` and `elevation`.

Everything else in this documentation uses the same two angles, as seen from the window:
the direction the window faces, the directions where the view changes, and the
points on the edges of obstacles.

The pictures below describe one made-up window, "Living Room", facing south.

## 1. Openings: where the view changes

![Plan view of a south-facing window. Walls left and right of the window limit the view to 120° to 240°. Three wedges fan out: opening 1 from 120° to 190° under a balcony, opening 2 from 190° to 205° where the balcony has ended, opening 3 from 205° to 240° where a neighbour's house stands. A forest lies far away to the south, and the house's own roof edge runs above the window.](plan-view.svg)

`orientation` is the direction the window faces, the azimuth perpendicular to the
glass. Here: 180°, south.

`openings` divide the view into sections by azimuth. A new opening starts wherever
the obstacles change:

- **Opening 1 starts** at the first azimuth where the sun could get in at all.
  Before it, something blocks every elevation: here a wall at 120°; it could also
  be a tall building or the window reveal. In this opening the forest blocks the
  sun from below and the balcony from above.
- **Opening 2 starts** at 190°, where the balcony ends. Above, the view now opens
  up to the house's own roof edge. Below, it's still the forest.
- **Opening 3 starts** at 205°, where the neighbour's house begins to block the
  sun from below. The roof edge still limits it from above.
- **The last entry** (240°) only marks where the view ends, at another wall.

Before the first and after the last azimuth the sensor is always off.

**Across north.** The azimuths keep increasing from left to right, even where the
view crosses north: they go on past 360° (or start below 0°). A window facing
north, with walls at 270° and 90°, has its openings from 270° to 450° (or from −90°
to 90°): 270, 330, 380 means 270°, 330° and 20°. The view can't be more than 360°
wide, from the first azimuth to the last.

## 2. In each opening: `above` and `below`

![Side view through the window wall. The sun gets in between two dashed lines from the window: one at 3° grazing the distant forest, one at 50° grazing the balcony edge above the window. A sun at 30° shines in; a high sun is blocked by the balcony; a sun at 2° is hidden by the forest.](side-view.svg)

Within an opening, the sun has to be:

- **`above`** what blocks it from below (forest, hills, other houses), and
- **`below`** what blocks it from above (a balcony, the roof, the top of the window frame).

Both are optional. Without `above`, only the horizon limits the sun from below;
without `below`, nothing limits it from above.

## 3. The view out of the window: edges as lines

This is what the obstacles look like through the glass, as on a photo taken
straight out of the window. Edges that are straight in reality are straight
lines here too, which is how you describe them:

![View out of the window. Walls block the left and right edges. In opening 1 the underside of the balcony covers the top, its edge a horizontal line at 50°. In openings 2 and 3 the own roof covers the top, its edge a straight line falling to the right. A thin band of forest runs along the bottom of openings 1 and 2, and in opening 3 the neighbour's house rises from the horizon, its roof edge a straight line rising to the right. Dotted curves of constant elevation bend upwards towards the sides; dots mark the configured points on the edges.](window-view.svg)

The scale on the left is the elevation straight out of the window (the dotted
vertical line). Towards the sides, the same elevation appears higher, as on any
photo: the dotted blue curves are lines of constant elevation, labelled at their
right end. Read a point's elevation from them, not from the scale on the left:
the dots are the configured points, e.g. the roof's `{ azimuth: 235, elevation: 40 }`
lies on the 40° curve. That's also why the forest, at a constant 3°, curves up at the edges: think of a ring
of trees at the same distance all around, which at the sides is much closer to
the plane of the window. A forest edge that runs in a straight line parallel to
the wall would look straight instead; describe that as a horizontal line. Far
away, the difference is small, so a horizon is usually good enough.

| | What you see | How to describe it | Limit |
|---|---|---|---|
| ① | something far away (forest, hills) | one point **without** `azimuth`: its elevation | horizon |
| ② | a horizontal edge parallel to the window, e.g. a balcony or a straight forest edge | one point **with** `azimuth` anywhere on the edge | horizontal line |
| ③ ④ | an inclined edge, e.g. a roof | **two points** on the edge, or **one point with an `angle`** | inclined line |

Roofs, your own or the neighbours', are rarely horizontal from where you stand,
so they're usually inclined lines.

`angle` is the slope of the line in this view, in degrees. Positive means it falls
towards larger azimuths (to the right, for a window facing south), negative means
it rises. Here the own roof is `{ azimuth: 190, elevation: 62, angle: 19.6 }` and
the neighbour's roof `{ azimuth: 205, elevation: 12, angle: -22.6 }`, the same
lines as their two points.

An edge parallel to the window wall appears at its true slope. So for the gable
edge of your own pitched roof above a window in the gable wall,
`angle` is simply the roof pitch, and one point on the edge is enough.

## 4. The result over the year: the sky chart

The same limits on a chart of azimuth and elevation, the numbers `sun.sun`
reports. The blue open sky is where the sensor turns on; the orange lines are the sun's
path on three days (at 47° N), thick while the window is lit:

![Sky chart with azimuth across and elevation up. Blue areas of open sky: opening 1 between the 3° forest line and the curved balcony line peaking at 50°; opening 2 between the forest and the falling roof line; opening 3 between the rising neighbour's roof line and the roof line. The June sun path runs above all blue areas; the March path runs through all of them; the December path is inside from about 130° to 210°.](sky-chart.svg)

The straight edges look curved here, like straight lines in a panorama photo: the
chart spreads azimuth and elevation evenly, while the view out of the window keeps
straight edges straight. The balcony edge, for example, is at 50° straight out but
further away, and so lower, towards the sides. It works the other way round for
the forest: at a constant 3°, it's straight here and curved in the window view.

- **June:** the sun is higher than the balcony and the roof all day, so the window
  stays in the shade.
- **March/September:** the sun stays between the limits from 120° to 240°.
- **December:** the window is lit from about 130°, when the sun clears the forest,
  until about 210°, when it goes behind the neighbour's roof.

To enter a window, see [Describing a window](describing-a-window.md); to get
its numbers, [Measuring your window](measuring.md).
