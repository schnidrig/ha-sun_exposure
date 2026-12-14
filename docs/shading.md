# Shade just enough

## Clear-sky open limit: how far the sun reaches in

Closing a blind all the way whenever the sun shines in makes the room dark
for nothing. Usually it's enough to keep the sun from reaching too far in:
off the sofa, or off the desk. The **open limit** tells your blinds how far
they may stay open and still do that. You say how far direct sun may reach
into the room (the window's [Depth and Measuring height](#depth-and-measuring-height)),
and the open limit says how much of the glass, from the bottom, may stay
uncovered right now. An automation or a blind controller moves the blind
there; the integration only computes it.

The open limit is 100 % while the sun doesn't shine in, or while a balcony
or the roof already keeps it within the depth. It goes down as the sun gets
lower and reaches further in. It needs the window's
[heights](describing-a-window.md#heights-optional); without them it's 0 %
whenever the sun shines in.

**An example.** The Living Room window has a balcony 1.4 m deep above it,
and its *Depth* is 2 m: the sun may reach 2 m into the room.

![Side view straight out of the Living Room window, the sun 40° high, the balcony 1.4 m out above it. The ray over the balcony edge reaches the glass only 1.39 m above the floor and gets 1.66 m into the room, less than the Depth of 2 m. The blind is rolled up: the open limit is 100 %.](open-limit-balcony.svg)

With the sun 40° high, the balcony is enough on its own. The sun gets only
1.66 m into the room, less than 2 m. The open limit is 100 %: the blind can
stay up.

![The same side view with the sun 35° high. The balcony's shadow line, dashed, reaches the glass 1.59 m above the floor, so the balcony shades the glass above that. Inside, the blind comes down to 36 % of the glass, measured from the bottom. The sun's ray through the bottom of the blind reaches the floor 2 m from the glass, the Depth; the floor in front of it is sunlit. A dotted ray shows that without the blind the sun would reach 2.3 m into the room.](open-limit.svg)

Later, with the sun only 35° high, it reaches further in. The balcony still
shades the top of the glass, but the sun now gets 2.3 m into the room, so the
blind has to come down. The open limit is 36 %: with the blind's bottom edge
at 36 % of the glass, the sun reaches exactly 2 m.

**The entities.** The open limit is `sensor.<name>_clear_sky_open_limit`, in
percent. It's recomputed once a minute, and writes a new state only when it
changes by 1 % or more. If your blind controller only takes on and off, use
*Clear-sky sun beyond depth* (`binary_sensor.<name>_clear_sky_sun_beyond_depth`)
instead: it's on while the open limit is below 100 %, that is, while the
blind has to come down. It's disabled by default.

Like the other clear-sky entities, the open limit is pure geometry. It
doesn't know about clouds, so combine it with *Sunshine*: when the sun
isn't shining, the blind can stay up.

```yaml
{{ states('sensor.living_room_clear_sky_open_limit') | float(100) }}
```

### Depth and measuring height

You set how far the sun may reach in on the window's device, under
*Configuration*:

- **Depth** (`number.<name>_depth`): how far direct sun may reach into the
  room, in metres from the glass. The default, 0, means not at all.
- **Measuring height** (`number.<name>_measuring_height`): the height at
  which the depth counts, in metres. The default, 0, is the floor.

They're settings, not part of the window's description: change them
whenever you like, also from an automation with the `number.set_value`
action (deeper in winter than in summer, say). The open limit follows at
once. They keep their values when Home Assistant restarts and when you edit
the window.

![Side view with a desk 0.75 m high in front of the window, the sun 35° high. Depth 1 m is measured on the desk top. The blind comes down to 39 % of the glass; the ray through its bottom edge reaches the desk top 1 m from the glass. Without the blind the sun would reach 1.2 m across the desk.](open-limit-desk.svg)

**With a desk at the window**, set *Measuring height* to the desk's height,
about 0.75 m. Then only sun on the desk counts; sun on the floor under the
desk doesn't. In the picture, the sun may reach 1 m onto the desk, so the
blind may stay open up to 39 % of the glass.

## Profile angle: for slatted blinds

With a slatted blind there's more to gain. Once the blind has to come down,
you still want as much daylight as possible, just no sun. So don't close the
slats: tilt them only as far as it takes to keep the sun out. How far that
is depends on how high the sun appears, seen from the side of the window: its
**profile angle**.

![Two side views of a slatted blind, sun rays coming in from the upper right. Left: the sun at a profile angle of 30°, the slats tilted 17°. Right: the sun at 20°, the slats tilted 33°. In both, every ray ends on the top of a slat; a dashed ray passes the outer edge of one slat and just meets the inner edge of the slat below. The gaps between the slats stay open for daylight and the view.](slats.svg)

The lower the sun, the more the slats have to close. At a profile angle of
30°, slats tilted 17° keep the sun out; at 20°, they need 33°. The dashed ray
is the one that only just doesn't get through. Between the slats, daylight
and the view still do.

*Profile angle* (`sensor.<name>_profile_angle`, enabled by default) gives it,
in degrees. Straight out of the window it's the sun's elevation; towards the
side, the sun appears higher ([why](math.md#profile-angle)). It's
recomputed once a minute and writes a new state when it changes by 0.5° or
more. It's unavailable while the sun is behind the wall (90° or more to the
side).

The tilt depends on your blind: on its slats' width *w* and the spacing *s*
between them. The smallest tilt that keeps the sun out, in degrees from flat
with the outer edge down, is asin(*s* / *w* · cos *ε′*) − *ε′*, where *ε′*
is the profile angle (and 0 if that comes out negative). Many blind
controllers compute it themselves from the profile angle. In an automation,
as a template, for slats spaced at 0.85 of their width:

```yaml
{% set e = states('sensor.living_room_profile_angle') | float(0) %}
{% set ratio = 0.85 %}  {# slat spacing / slat width #}
{{ [0, asin(ratio * cos(e * pi / 180)) * 180 / pi - e] | max | round(0) }}
```

Like the open limit, the profile angle doesn't know about clouds: combine
it with *Sunshine*. The window's heights and its Depth don't change it.
