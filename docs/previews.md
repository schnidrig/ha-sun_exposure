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
of the image (its update time) in the recorder. To keep that out of your
history, exclude them in the [recorder](https://www.home-assistant.io/integrations/recorder/)
configuration in `configuration.yaml`, or disable the ones you don't use:

```yaml
recorder:
  exclude:
    entity_globs:
      - image.*_view        # also matches *_wide_view
```

The pattern matches every image entity whose ID ends in `_view`, including
other integrations' images named that way. To exclude only some windows, list
them instead:

```yaml
recorder:
  exclude:
    entities:
      - image.living_room_view
      - image.living_room_wide_view
```

If `recorder:` is already in your configuration, add `exclude:` to it rather
than adding a second `recorder:`. Restart Home Assistant afterwards. Excluded
entities also disappear from the history and logbook; the images themselves
keep working.
