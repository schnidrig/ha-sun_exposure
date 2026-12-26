# Measuring for awnings

Only needed for [awnings](awnings.md). An awning shades from further out
than a blind, so Sun Exposure has to know where the awning, the windows and
the areas are relative to each other. You measure each of them once, against
the house.

## Facades and the height zero

**A facade** is one outer wall. Give its orientation, as for a window: the
compass direction straight out of it. Then choose one point on its outer
face to measure from, such as the middle of the wall, or a corner. Write in
its description which one: every `offset` on this facade starts there,
positive to the right as you look out.

**Heights** all start from one zero for the whole house: the floor of the
ground floor, ±0.00 on building plans. Each thing has a `level` above it:

- a window: the floor of its room (0 downstairs, about 2.8 upstairs). Its
  sill height stays above that floor, as before.
- an awning or an area: the ground below it. A terrace one step down is
  −0.15. The awning's own heights are then measured from that ground, as
  you would with a tape outside.

![From above, the example: the south wall at the bottom, its outer face with the reference point in its middle, and two arrows from it: offset to the right along the wall, out away from it. In the wall, set back a little, the glass of the living room window (offset −1.2, glass 1.6) and of the kitchen door (offset 1.4, glass 1), and a dimension from the reference point to the middle of the living room glass, offset −1.2. In front, the awning Terrace, offset 0, 5 m wide, 3.2 m out at 100 %, and under it the table with its corners at (−1, 1.2), (1, 1.2), (1, 2.2) and (−1, 2.2), its near side 1.2 m out.](awning-plan.svg)

What the figure shows, in YAML. The heights are in the side view
[below](#the-lower-edge-of-the-valance).

The facade, the wall at the bottom:

```yaml
kind: facade
name: South
orientation: 180  # straight out of the wall: up the page
description: Offsets from the middle of the wall.  # the reference point, the orange dot
```

The windows' *Position*, the blue glass in the wall:

```yaml
# Living Room, on the left
position:
  facade: South
  offset: -1.2     # the middle of the glass, 1.2 m to the left of the dot
  setback: 0.15    # the glass, behind the wall's outer face
  level: 0         # its room's floor
glass_width: 1.6   # the glass, without the frame
```

```yaml
# Kitchen, on the right
position:
  facade: South
  offset: 1.4
  setback: 0.15
  level: 0
glass_width: 1.0
```

The awning, from above (its other measurements are in the side view):

```yaml
kind: awning
name: Terrace
facade: South
offset: 0     # its middle, at the dot
width: 5.0    # the orange rectangle, along the wall
edge:
  - { position: 100, out: 3.2, height: 2.05 }  # out: the rectangle's depth, fully out
```

The table, the green area:

```yaml
kind: area
name: Table
facade: South
level: -0.15   # the terrace, a step below the floor
height: 0.75   # the table top
corners:       # (offset, out) at each corner
  - { offset: -1.0, out: 1.2 }   # 1.2: the near side, out from the wall
  - { offset: 1.0, out: 1.2 }
  - { offset: 1.0, out: 2.2 }
  - { offset: -1.0, out: 2.2 }
```

## Where a window is

In the window's options, *Position*:

- **facade** and **offset**: the middle of the glass, along the facade.
- **setback**: how far the glass sits behind the wall's outer face. Often
  0.1 to 0.3 m.
- **level**: the floor of its room.
- **glass width**: the glass, without the frame.

From building plans this is quick: the plans give the walls, the windows'
positions and their heights above ±0.00. `tools/window_from_map.py` writes
them for you if you describe your house for it
([measuring](measuring.md#generate-it-from-your-plans-and-map-data)): each
window's `position` and `glass_width`, and `facades.yaml` with one facade per
wall. Its reference point is the wall's centre; the first wall's facade
stands on its own, every other one is placed on it
([two facades](#two-facades)), so windows on different walls can share an
awning. Add those facades first, in that order (*Awnings* → *Facade*, with
the values from `facades.yaml`), then the windows with *Enter as YAML*.

With a tape: measure along the outside of the wall from your reference
point to the middle of the glass.

## The awning

- **facade** and **offset**: the middle of the awning, along the facade.
- **level**: the ground below it.
- **width**.
- **mount height**: the cassette, above the ground. A rough value is
  enough: it only matters for sun from the side.
- **valance height**: the fixed valance, from the front bar down to its
  lower edge.

The cassette is on its facade's outer face. An awning that hangs in front of
the house, from a balcony's posts or under a patio roof, gets a facade of its
own along its cassette, parallel to the wall, placed on the wall's facade
([Two facades](#two-facades)). The edge's `out` is then measured from the
cassette.

### The lower edge of the valance

The arms and the fabric sag under their own weight, more the further the
awning extends. So instead of a pitch and a length, measure where the lower
edge of the valance is:

![From the side, the example awning: the room on the left with the floor at ±0.00, the wall with the living room glass, the terrace outside at −0.15. The cassette on the wall, 2.7 above the terrace (mount_height). The fabric slopes down to the front bar, with the valance hanging from it, 0.25 high (valance_height). The valance's lower edge is marked fully out, 3.2 out from the wall and 2.05 above the terrace, and dashed at 50 %, 1.6 out and 2.3 high: it drops more than a straight line would.](awning-edge.svg)

1. Extend the awning fully, on a calm day.
2. Measure how far out the lower edge is from the wall's outer face, and how
   high it is above the ground.
3. Repeat at a few more positions, such as 25, 50 and 75 %, if your
   awning's cover can stop there.

The whole awning of the figure, in YAML (`offset` and `width` are from the
view from above):

```yaml
kind: awning
name: Terrace
facade: South
offset: 0
level: -0.15         # the terrace, 0.15 below the room's floor (±0.00)
width: 5.0
mount_height: 2.7    # the cassette, above the terrace
valance_height: 0.25 # the fixed valance, from the front bar down to its lower edge
edge:                # the valance's lower edge: out from the wall, height above the terrace
  - { position: 50, out: 1.6, height: 2.3 }    # dashed, half out
  - { position: 100, out: 3.2, height: 2.05 }  # fully out
cover: cover.terrace_awning
windows: [Living Room, Kitchen]
areas: [Table]
```

The fully extended position (100) is required; more positions make it
better. Between them, Sun Exposure goes in a straight line. Position 0 is
the cassette. The edge must go further out and never higher as the awning
extends.

They also take care of covers that estimate the position from the running
time: whatever position the cover shows, measure there.

### A motorised valance

Some awnings have a valance with a motor of its own, which drops further
below the front bar. Give its cover and how far its lower edge goes below
the fixed one when fully down (*Motorised valance*). It's assumed to work
with the awning in too: then it hangs in front of the cassette, from the
cassette's height down by the fixed valance and its drop.

Its cover counts like an awning's: 0 % (closed, in) is up, 100 % is fully
down. If yours works the other way round, put a template cover in front of
it that turns the position round.

## An area

An area lies in front of a facade. Its corners are given along the facade
(`offset`) and out from it (`out`), in metres. For a rectangle, the form
takes its middle, how far out its near side is, its width and its depth.

Its **height** is what should be in shade: 0 for the ground, about 0.75 for
a table top. Its **level** is the ground it stands on, as for an awning.

![The example's table. From above: the wall at the bottom, the reference point in the middle of its outer face, with arrows for offset and out. The table, a green rectangle, its middle at offset 0, its near side 1.2 out, 2 wide and 1 deep, and its corners labelled (−1, 1.2), (1, 1.2), (1, 2.2) and (−1, 2.2). From the side: the room with its floor at ±0.00, the wall, the terrace 0.15 lower (level −0.15), and the table top 0.75 above the terrace (height 0.75).](awning-area.svg)

In the form, this table's *Rectangle* is: *Offset of its middle* 0, *Out
from the wall* 1.2 (its near side), *Width* 2, *Depth* 1. It stores the
four corners, as in YAML:

```yaml
kind: area
name: Table
facade: South
level: -0.15   # the ground it stands on: the terrace, 0.15 below the floor (±0.00)
height: 0.75   # what should be in shade: the table top, above the terrace
corners:       # along the facade (offset) and out from it, from the reference point
  - { offset: -1.0, out: 1.2 }   # the near side: 1.2 out, from 1 m left
  - { offset: 1.0, out: 1.2 }    # to 1 m right of the middle (width 2)
  - { offset: 1.0, out: 2.2 }    # the far side: 1.2 + the depth 1
  - { offset: -1.0, out: 2.2 }
```

Any other shape takes its corners in order around it, at least three.

What blocks the sun from the area, such as a hedge, can be given as its
view, in the format of a window's openings, measured from the facade's
orientation. Without it, the area sees the whole sky in front of the
facade.

## Two facades

Usually an awning and everything under it are on one facade, and nothing
here is needed. Two facades come in when something on one facade is under
an awning on another:

- an awning hanging in front of the house, from a patio roof's or a
  balcony's posts: its cassette isn't on the wall, so it gets a facade of
  its own, along the cassette, and the windows behind it stay on the wall's
  facade;
- a terrace in a corner between two walls, with an awning on each and the
  table under both ([below](#a-terrace-in-a-corner)).

**Place one facade on the other.** In the second facade, open *Placed on
another facade*: choose the first one, and give where the second one's
reference point is, measured from the first one's reference point, as you
would with a tape: **offset** along the first facade (positive to the right
as you look out of it) and **out** from it (negative behind it). This works
whichever way the walls face. Offsets and `out` on each facade stay
measured from its own reference point.

A facade can be placed on one that is itself placed on another; all of
them can then share awnings. Facades that aren't placed on each other
can't: an awning on one leaves out the windows and areas on the other, with
a repair.

![From above: the house wall facing south, its reference point in the middle, with its own offset arrow (to the right looking out, here west) and out arrow; a window in the wall at offset −0.5. In front, a patio roof on three posts. Along the posts the facade Patio roof, facing 180°, measured from the middle post, with its own offset and out arrows. The middle post is offset −1 and out 2.5 from the wall's reference point, shown as dimensions. The awning hangs from the patio roof: offset 0.5, 4 m wide, 3 m out.](awning-facades.svg)

The patio roof in YAML:

```yaml
kind: facade
name: Patio roof
orientation: 180
description: Along the posts, offsets from the middle post.
placed:
  facade: South
  offset: -1
  out: 2.5
```

The window is on `South` (offset −0.5), the awning on `Patio roof`
(offset 0.5, its edge's `out` measured from the cassette).

### A terrace in a corner

An L-shaped house, the terrace in its inner corner: a wall facing south on
the terrace's north side, and one facing east on its west side. Each wall
has a window and an awning, and the table in the corner is under both
awnings.

Measure both facades from the corner where the walls meet. Then East is
placed on South at offset 0, out 0: nothing to measure.

![From above: the inner corner C of an L-shaped house, the house to the north and to the west of the terrace. The wall facing south runs east from C, with the Living Room window 4.5 m along it (offset −4.5); the wall facing east runs south from C, with the Kitchen window 2 m along it (offset 2). The South Awning on South, offset −5, 5 m wide, 3 m out; the East Awning on East, offset 2.25, 3.5 m wide, 2.5 m out, along the east wall up to where the South Awning starts. The table, 1 to 3 m east of C and 1 to 2.5 m out from the south wall, partly under each awning.](awning-corner.svg)

The facades:

```yaml
kind: facade
name: South
orientation: 180
description: Offsets from the inner corner, where it meets East.
```

```yaml
kind: facade
name: East
orientation: 90
description: Offsets from the inner corner, where it meets South.
placed:
  facade: South
  offset: 0
  out: 0
```

Offsets count to the right as you look out. Looking out of South, right is
west, and the wall runs east from the corner: everything on South has a
negative offset. Looking out of East, right is south, and the wall runs
south from the corner: offsets on East are positive.

The windows (in each window's options, *Position*):

```yaml
# Living Room, 4.5 m east of the corner
position:
  facade: South
  offset: -4.5
  setback: 0.15
  level: 0
glass_width: 1.6
```

```yaml
# Kitchen, 2 m south of the corner
position:
  facade: East
  offset: 2
  setback: 0.15
  level: 0
glass_width: 1.0
```

The awnings, each on its own wall. The East Awning runs along the east wall
from 0.5 to 4 m south of the corner and 2.5 m out, so it ends where the
South Awning, 2.5 to 7.5 m east of the corner, begins:

```yaml
kind: awning
name: South Awning
facade: South
offset: -5
width: 5
level: -0.15
mount_height: 2.7
valance_height: 0.25
edge:
  - {position: 100, out: 3.0, height: 2.05}
windows: [Living Room]
areas: [Table]
```

```yaml
kind: awning
name: East Awning
facade: East
offset: 2.25
width: 3.5
level: -0.15
mount_height: 2.7
valance_height: 0.25
edge:
  - {position: 100, out: 2.5, height: 2.1}
windows: [Kitchen]
areas: [Table]
```

The table is described on one facade, here South, and both awnings list
it:

```yaml
kind: area
name: Table
facade: South
level: -0.15
height: 0.75
corners:
  - {offset: -1, out: 1}
  - {offset: -3, out: 1}
  - {offset: -3, out: 2.5}
  - {offset: -1, out: 2.5}
```

Each point of the table goes to the awning that shades it with less
extension ([several awnings](awnings.md#several-awnings)). The Kitchen
can't be listed under the South Awning: it is turned 90° from it, so it
can't be in front of it, and is left out with a repair. A window turned 90°
or more from its awning (on the side wall round a corner) always is.

Choosing the corner as both reference points makes the placement 0, 0, at
the cost of negative offsets along South. With South measured from its
middle instead, East is placed at the corner's offset on South, out 0.
