# Preview images

The preview images are mostly for setting up a window. They show what the
integration thinks the view out of the window looks like: which obstacles it
knows about and where, and when the sun gets past them. Put one next to the
real view, and you see at once whether the description is right, and which
edge to correct if it isn't. Once it matches, you can still show them on a
dashboard.

Each window has two images of its view as described in
[The view out of the window](how-it-works.md#3-the-view-out-of-the-window-edges-as-lines): the
obstacles you configured as seen through the glass, today's sun path (thick
while the sun shines in, with a dot and the time at each full hour) and where
the sun is right now, as in the picture [at the top of the README](../README.md#sun-exposure-for-home-assistant).
Behind today's path, thin lines show the sun's path around the 21st of each
month (January and November, February and October, and so on, share a path),
labelled at one end, and the open sky between the lowest and the highest of
them is pale yellow: where the sun passes at some time of year.

This is one on the [overview dashboard](dashboard.md#the-window-card), enlarged
with a tap:

![The enlarged view of the Living Room window, which faces S 200°, with the chip Sun in, the buttons View and Wide view at the top, View chosen, and a button to close it. The flat view out of the window has three openings, the balcony above in grey from 60° up and the hills and a neighbour below in green. Today's sun path runs low across the view with the hours on it, and the sun at 10:25; thin lines show the sun's path in the other months. Below: Clear-sky sun until 16:10.](dashboard-single-view.png)

The two images:

- `image.<name>_view`: the flat view, as in the picture at the top of the README, where straight
  edges stay straight and the dotted curves give the elevation. It reaches
  infinity at 90° to the side, so it's cropped at 75° to either side.
- `image.<name>_wide_view`: a wide-angle photo (a stereographic projection) of
  everything in front of the wall, up to 90° to either side. It's a half disc,
  with the horizon as its straight bottom edge and straight up at the top of
  the arc. Straight edges look slightly curved, as on any wide-angle photo.

Whatever lies outside the flat view is cut off. Openings that reach behind the
wall plane, such as a plant's all around, can't be shown in a view out of a
window at all: there, `image.<name>_wide_view` is a
[sky chart](how-it-works.md#4-the-result-over-the-year-the-sky-chart) instead, with today's
sun path and the year's, and the flat view shows what lies towards `orientation`.

```yaml
type: picture-entity
entity: image.living_room_view
show_state: false
show_name: false
```

Obstacles that block the sun from above are grey, those that block it from
below green; there's no telling a roof from a balcony in the configuration.
The pictures follow the browser's light or dark mode.

The sun moves in the pictures every 10 minutes, and each update is a new state
in the recorder. To keep that out of your history, exclude them from the
[recorder](https://www.home-assistant.io/integrations/recorder/), or disable
the ones you don't use:

```yaml
recorder:
  exclude:
    entity_globs:
      - image.*_view        # also matches *_wide_view
```

Have an awning? It and its areas get pictures too:
[Calendars and pictures](awnings.md#calendars-and-pictures).

## When it doesn't match

Put the preview next to the real view, ideally at a moment when the sun
starts or stops shining in. Then:

- **All windows are off by the same amount of time.** Check Home Assistant's
  home location (**Settings > System > General**) and that its clock is right:
  the sun's position is computed from them. If only the times shown are off, by
  a whole hour or more, check the time zone there, and which one your user
  profile shows times in.
- **One window is off all day, to the same side.** Its directions are off:
  usually magnetic north instead of true north, or a phone compass disturbed
  by the steel and electronics around a window. Measure the `orientation`
  again a few steps away from the window, or use
  [relative azimuths](describing-a-window.md#relative-azimuths) and measure
  only the `orientation`.
- **One edge is off.** The sun goes behind the balcony, the roof or the
  neighbour's house earlier or later than the preview shows. Note the sun's
  elevation and azimuth at that moment, from the top of the
  [overview dashboard](dashboard.md)'s *Today* page, and use them as a point on
  that edge: the sun itself has
  [measured it](measuring.md#let-the-sun-measure-it). Don't read them off the
  preview: its sun moves only every 10 minutes.
- **The sensor turns on while there's no sun on the glass.** Look at which
  corner: if the sun reaches any part of the glass, that's on purpose
  ([take the worst case](measuring.md#take-the-worst-case)). If no part of
  the glass gets sun, an edge is too low or too narrow.
- **It's on, but it's cloudy.** *Clear-sky sun* doesn't know about clouds;
  *Sunshine* does, once the window has a
  [sunshine sensor](sunshine-detector.md#combining-with-real-sunshine).
- **It's right in summer and wrong in winter, or the other way round.** Trees
  that lose their leaves let the winter sun through; describe them as you
  want the blinds to act. Or an inclined edge has only one point: add a
  second one, measured in the other season.
- **The open limit is wrong.** Check the window's
  [heights](describing-a-window.md#heights-optional) (measured at the glass,
  without the frame), the `distance` of the edge above it, and the window's
  [Depth and Measuring height](shading.md#depth-and-measuring-height).

After changing a window, the preview shows the new description at once:
compare again.
