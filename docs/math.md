# The math

This page is for those who want to know how it all works inside. You don't
need any of it to use the integration.

For each opening, the sensor computes the elevation of the `above` and `below`
limits at the sun's current azimuth, and turns on if the sun is between them.
Below, **α** is the azimuth measured from straight out of the window
(azimuth − `orientation`), and **ε** is an elevation as `sun.sun` reports it.

## Profile angle

The **profile angle ε′** is the sun's elevation as it appears in a side view of
the window. Take the line from the window to the sun, project it onto the
vertical plane perpendicular to the window wall, and measure that line's angle
above the horizontal:

$$\tan\varepsilon' = \frac{\tan\varepsilon}{\cos\alpha}$$

![The sun is 30° high (ε) and 45° to the side (α). In a side view of the window the sun appears 39.2° high: that is the profile angle ε′.](profile-angle.svg)

When the sun is straight out of the window ($\alpha = 0$), the profile angle
equals the sun's elevation; the further the sun is to the side, the larger the
profile angle. A horizontal edge parallel to the window, such as a balcony,
has the same profile angle in every direction, so the sun passes under it
exactly when the sun's profile angle is smaller. In building shading design, the
same angle is also called the vertical shadow angle.

## Horizon and horizontal line

- **Horizon** (one point without `azimuth`): the limit is the point's elevation,
  the same in every direction.
- **Horizontal line** (one point with `azimuth`): the limit keeps the point's
  profile angle $\varepsilon'$. At azimuth $\alpha$ its elevation is
  $\tan\varepsilon = \cos\alpha \cdot \tan\varepsilon'$.

## Inclined line

![3D construction: the window, a horizontal plane at window height, and a vertical plane parallel to the window wall at distance p. An inclined edge in that plane slopes at angle γ. Straight out, the edge is at height h₀ and elevation ε₀. At azimuth α, the point on the edge is a distance l along the plane, at height h′; seen from the window it has the true elevation ε over the horizontal distance r, and seen from the side the profile angle ε′ over the distance p.](math.svg)

Assume the edge lies in a vertical plane parallel to the window wall, at
distance $p$. The edge slopes at angle $\gamma$ within that plane.

1. A point on the edge seen at azimuth $\alpha$ lies a distance
   $l = p \cdot \tan\alpha$ along the plane.
2. Over that distance, the edge drops by
   $h_\gamma = l \cdot \tan\gamma = p \cdot \tan\gamma \cdot \tan\alpha$.
3. Straight out, the edge is at height $h_0 = p \cdot \tan\varepsilon_0$. At the
   point, it is at height $h' = p \cdot \tan\varepsilon'$, because seen from the
   side its height is measured over the distance $p$. With
   $h_0 = h' + h_\gamma$, dividing by $p$ gives

   $$\tan\varepsilon' = \tan\varepsilon_0 - \tan\gamma \cdot \tan\alpha$$

   $p$ cancels out: you never need to know how far away the edge is.
4. Two points $(\alpha_1, \varepsilon_1')$ and $(\alpha_2, \varepsilon_2')$ on the
   edge must give the same $\varepsilon_0$, which gives the slope and the height
   straight out:

   $$\tan\gamma = \frac{\tan\varepsilon_1' - \tan\varepsilon_2'}{\tan\alpha_2 - \tan\alpha_1}
   \qquad
   \tan\varepsilon_0 = \tan\varepsilon_1' + \tan\gamma \cdot \tan\alpha_1$$

   With `angle`, $\gamma$ is given directly, and one point is enough.
5. The measured points are elevations, not profile angles. The point's true
   elevation is measured over the horizontal distance $r = p / \cos\alpha$, so
   $\tan\varepsilon = h' / r$ and $\tan\varepsilon' = h' / p$. That's the
   conversion from the profile angle section, used in both directions: measured
   points are converted to profile angles first, and the limit's profile angle
   is converted back to an elevation to compare with the sun.

A horizontal line is the special case $\gamma = 0$. The plane at distance
$p = 1$ is the [view out of the window](how-it-works.md#3-the-view-out-of-the-window-edges-as-lines):
there, $x = \tan\alpha$ and $y = \tan\varepsilon'$, so step 3 is a straight line
with slope $-\tan\gamma$. An edge that isn't parallel to the wall also appears as a
straight line there, so two points still describe it exactly, but $\gamma$ is then
its slope as seen from the window, not its real pitch.

## How the code computes it: great circles

The derivation explains what you see through the window, but its formulas
contain $\tan\alpha$ and $1/\cos\alpha$, which break down at 90° from the
orientation, looking along the wall. The code uses an equivalent form without
them.

A straight edge and the window lie in one plane, and that plane cuts the sky in a
great circle. In window coordinates ($x$ along the wall towards larger azimuths,
$y$ straight out, $z$ up), the direction to azimuth $\alpha$ and elevation
$\varepsilon$ is the unit vector

$$\vec d(\alpha, \varepsilon) = (\cos\varepsilon \sin\alpha,\ \cos\varepsilon \cos\alpha,\ \sin\varepsilon)$$

The plane's normal is the cross product of two directions in it:

- two points: $\vec n = \vec d_1 \times \vec d_2$
- one point and an `angle`: $\vec n = \vec d_1 \times (1, 0, -\tan\gamma)$, the
  second vector being the edge's direction, parallel to the wall
- horizontal line: $\vec n = \vec d_1 \times (1, 0, 0)$, the same with $\gamma = 0$

![The window in its wall, with the axes x along the wall, y straight out and z up. An edge in front of the window slopes by the angle γ against a horizontal line along the wall. The vectors d₁ and d₂ point from the window to two points on the edge; together with the edge they span the plane through the window and the edge. The normal n = d₁ × d₂ stands at right angles to that plane.](great-circle.svg)

A direction lies on the edge when $\vec d \cdot \vec n = 0$, which gives the
edge's elevation at any azimuth:

$$\tan\varepsilon = -\frac{n_x \sin\alpha + n_y \cos\alpha}{n_z}$$

**Why great circles?** From the window you never see distances, only
directions, and all directions together form a sphere around the window: the
sky. A straight edge, however far away and whichever way it runs, lies on a
great circle of that sphere. That has three consequences for the calculation:

- **Two points are enough.** A great circle is fully described by its plane, and
  a plane through the window by its normal $\vec n$. Two measured directions
  determine it, $\vec n = \vec d_1 \times \vec d_2$, with no distance anywhere.
  This is the vector form of "$p$ cancels out" in the derivation.
- **One formula for every azimuth.** The sensor needs the edge's elevation at the
  sun's azimuth, and on a great circle that's the single equation
  $\vec d \cdot \vec n = 0$ solved above. A great circle crosses every compass
  direction exactly once, so there's always exactly one answer. (Half of the
  circle is below the horizon, on the far side of the sky; the opening limits
  the edge to its own azimuths anyway.)
- **No reference plane needed.** The derivation projects the sky onto the window
  plane, where great circles become straight lines: that's why edges look
  straight in the window view. But that projection sends directions along the
  wall to infinity, which is where $\tan\alpha$ and $1/\cos\alpha$ break down. A
  great circle is a property of the sky itself, so this form works in every
  direction, gives the same edge as step 3 wherever both are defined, and doesn't
  depend on the orientation: turning the coordinates about the vertical axis
  doesn't change the plane.

Only $n_z = 0$ is impossible: a vertical plane, an edge that would look vertical
from the window, such as two points at the same azimuth. The configuration check
rejects it. And a horizon, at a constant elevation, is a small circle rather than
a great circle, which is why it isn't a straight edge and needs its own formula.

In `exposure.py`, `direction` and `cross` build the vectors, `HorizontalEdge`
and `InclinedEdge` set the normal, and `StraightEdge.elevation_at` applies the
last formula.

## Clear-sky open limit

With the window's [heights](describing-a-window.md#heights-optional),
the sensor also says how much of the glass, from the bottom, may stay
uncovered. All heights are measured from the bottom of the glass unless
said otherwise, and $\varepsilon'$ is the sun's profile angle.

**The shadow line.** An edge from above at the horizontal distance $p$ with
profile angle $\varepsilon'_\text{edge}$ (seen from the bottom of the glass)
is $p \cdot \tan\varepsilon'_\text{edge}$ above it. Its shadow on the glass
lies $p \cdot \tan\varepsilon'$ lower, so the glass is lit up to

$$h_\text{lit} = p \cdot (\tan\varepsilon'_\text{edge} - \tan\varepsilon')$$

at most the whole glass, at least nothing. Without a `distance`, the whole
glass counts as lit.

**How far the sun reaches.** Sun that enters at a height $h$ above the floor
comes down to the measuring height $m$ at a depth of
$(h - m) / \tan\varepsilon'$ into the room. For that to be at most the depth
$D$, $h$ may be at most

$$h_\text{allowed} = m + D \cdot \tan\varepsilon'$$

above the floor. If the highest lit point, sill + $h_\text{lit}$, is no
higher, the limit is 100 %. Otherwise the blind has to come down to
$h_\text{allowed}$:

$$\text{open limit} = \frac{h_\text{allowed} - \text{sill}}{\text{glass}} \cdot 100\,\%$$

clamped to 0–100 %. Seen from the side, this is all in the vertical plane
perpendicular to the wall, which is why the profile angle and not the
elevation counts.

**An example.** A south window under a balcony 2 m deep whose edge is at
50°: it is $2 \cdot \tan 50° = 2.38$ m above the bottom of the glass. The
glass is 2 m high, 0.5 m above the floor, and the sun may reach 1 m into the
room, measured on the floor. With the sun straight out:

| Sun | Lit up to | Allowed up to | Open limit |
|---|---|---|---|
| 20° | 1.66 m | 0.36 m | 0 % (below the sill) |
| 30° | 1.23 m | 0.58 m | 3.9 % |
| 40° | 0.71 m | 0.84 m | 17 % |
| 45° | 0.38 m | 1.00 m | 100 % (0.88 m ≤ 1.00 m) |
| 55° | | | 100 % (above the balcony: no sun) |

`SunExposure.open_limit` in `exposure.py` computes it, and
`_check_edges_above_glass` rejects an edge with a distance that would lie
below the top of the glass.

## Awnings

Only for [awnings](awnings.md); `awning.py` computes it, without Home
Assistant.

**One frame.** Everything is placed in metres: x east, y north, z up from the
ground floor's floor (±0.00). A facade with orientation θ has its *right*
direction $(\cos\theta, -\sin\theta)$ and its *out* direction
$(\sin\theta, \cos\theta)$; a point at `offset`, `out` and height z is its
reference point plus offset · right + out · out. The reference point is
(0, 0), or, for a facade placed on another one, that facade's point at the
given offset and out (on that one's ground plan).
The sun's direction is $(\sin a \cos\varepsilon, \cos a \cos\varepsilon,
\sin\varepsilon)$ for azimuth a and elevation ε.

**The awning at a position p** is two flat rectangles across its width: the
valance, from its lower edge (the measured table, linear between the points,
plus the motorised valance's drop) up by `valance_height` to the top of the
bar; and the fabric, from the cassette at `mount_height` on the wall to the top
of the bar. The fabric's sag between them is ignored. A point is in its shade
if the ray from the point towards the sun crosses one of them.

**Which points count.** A window is sampled on a grid of 12 × 12 points on
the glass, edges included; an area on about 200 points inside its polygon. A
window's point counts only if the sun reaches it past the window's own view
(its openings) and it lies in the band of the glass its open limit would have
to cover: from the higher of the sill and $h_\text{allowed}$ up to the top of
the lit glass ([above](#clear-sky-open-limit)). So a window that its balcony
already keeps within its depth asks nothing of the awning. An area's point
counts if the sun is in the area's openings.

**The settings tried.** Further out doesn't always shade more: with low sun
from the side, the sun gets past the end of a valance far out that the same
valance in front of the cassette would have caught. So each point is tried
against a list of settings (position p, valance drop d), cheapest first,
every 5 % of p:

- without a motorised valance: p = 5, 10, …, 100;
- *Arms first*: p = 5 … 100 with the valance up, then 100 with it down,
  then p = 0 … 95 with it down (for sun that gets past the valance further
  out);
- *Valance first*: p = 0 … 100 with the valance down.

At p = 0 a lowered valance hangs in front of the cassette, from
`mount_height` down; with it up, the awning in shades nothing.

**The cheapest setting for a point** is the first in the list that shades
it, refined towards the one before by bisection, 6 steps, rounded to 0.1 %
(on p, or on d between fully out with the valance up and down). The last
group of *Arms first* stays on the 5 % grid: a few % less out isn't worth
a move. None if no setting shades it.

**Shared targets.** Each point goes to the awning for which its cheapest
setting comes first in the list (none: the point can't be shaded). Of a
target's n points, the $\lceil \text{required} \cdot n \rceil$ cheapest
are chosen (for an area its *Required shade*, for a window 100 % less its
*Sun allowed on the glass*; points no awning can shade come last). Each
awning takes the first setting in its list that shades all its chosen
points at once (over all its targets), refined as for a point.

**Not enough.** If a chosen point can't be shaded at all, or no setting
shades all of an awning's points at once, the target is marked as not
enough, and each of its awnings does the most it can for it: of its points
the awning can shade, the setting that shades the most. Fully out stays
unless another setting shades at least 5 % of the points more (a point or
two either way is the sampling's); otherwise the first in the list that
does.

**The open limit with an awning.** At 12 columns across the glass, each
standing for a twelfth of its width, bisection on the height finds the
highest point the awnings at their current positions leave lit. The columns
are sorted from the highest down; the first $\lfloor a \cdot 12 \rfloor$
are left out, for *Sun allowed on the glass* a, and the next (with a = 0
the highest, the worst case) replaces the top of the lit glass. The open
limit is computed as before. A strip narrower than a column may fall
between two and not be seen at all.

**Needed.** *Clear-sky awning needed* holds while the clear-sky extension
or valance is above 0 and the awning helps: of some target's points that
need shade, at least *Least shade worth extending* (default 10 %) are ones
it can shade at once, at the setting of its list that shades the most. Counted for the awning alone, also for
points another awning shades more cheaply.

**The calendar.** It holds while *Clear-sky awning needed* would, with
every area active. It's sampled every 10
minutes from sunrise to sunset, and each change found to the second by
bisection on the time, as for a window's calendar. While none of the
awning's targets has a point that needs shade, the extensions aren't
computed at all.

**The shadow in the preview.** Each corner c of the two rectangles is moved
along the sun's direction s onto the ground at height $z_0$:
$c - s\,(c_z - z_0)/s_z$. The shadow is the two four-sided shapes these
corners make, one per rectangle.
In the side view, the rays past the cassette and the valance's lower edge
are drawn at the profile angle, $\tan\varphi = s_z / s_\text{out}$.

**A check by hand.** Sun straight out, a point on the wall at height h, an
edge that starts at 2.4 m and goes down 0.4 m over 3 m out at full extension:
at position p it's $0.03p$ m out and $2.4 - 0.004p$ m high. Seen from the
point it is $0.03p \tan\varepsilon$ above it, so the point is in the shade
from

$$p = \frac{2.4 - h}{0.004 + 0.03 \tan\varepsilon}$$

on; the tests compare the bisection against it.
