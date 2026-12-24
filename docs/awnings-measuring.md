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
wall. Its reference point is the wall's centre, and it has an origin, so
windows on different walls can share an awning. Add those facades first
(*Awnings* → *Facade*, with the values from `facades.yaml`), then the windows
with *Enter as YAML*.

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
own along its cassette, parallel to the wall, and both facades an origin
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

```yaml
edge:
  - { position: 50, out: 1.6, height: 2.3 }
  - { position: 100, out: 3.2, height: 2.05 }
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

Its cover counts like a blind's: 100 % (open) is up, 0 % (closed) is fully
down. If yours works the other way round, put a template cover in front of
it that turns the position round.

## An area

An area lies in front of a facade. Its corners are given along the facade
(`offset`) and out from it (`out`), in metres. For a rectangle, the form
takes its middle, how far out its near side is, its width and its depth.

Its **height** is what should be in shade: 0 for the ground, about 0.75 for
a table top.

What blocks the sun from the area, such as a hedge, can be given as its
view, in the format of a window's openings, measured from the facade's
orientation. Without it, the area sees the whole sky in front of the
facade.

## Two facades

Things on two facades, such as a corner window under a wide awning, need
both facades placed on a ground plan: give each facade an **origin**, where
its reference point lies in metres east and north of one point you choose
for the whole house. Without origins, an awning only works with windows and
areas on its own facade.
