/**
 * Dashboard strategy: an overview of all windows.
 *
 * Generates three pages, with one card per window: today's sun (sunshine
 * now and today, the clear-sky sun today, next and until when, and the
 * clear-sky open limit), the flat views, and the wide views.
 * Then one page per sunshine detector: its verdict, its sunshine today, its
 * fallback sensors and
 * the last 24 hours, and for each of its sources (PV strings, light sensors)
 * its verdict, clear-sky index, calibration, what it measured against what
 * it would have under a clear sky, and the picture of its view, if it has
 * one. It
 * reads the entity and device registries, so it follows windows being added,
 * renamed or deleted, and entities being enabled or disabled. Windows are
 * grouped by the floor or the area of their device, and ordered the way the
 * sun goes round the house, by their orientation. The integration loads
 * this file itself (dashboard.py).
 *
 *   strategy:
 *     type: custom:sun-exposure
 *     columns: 3        # optional: the most windows side by side
 *     group_by: floor   # optional: floor, area or none; by default floor if
 *                       # any window's area has one, else area if any has one
 *     order: sun        # optional: sun (by orientation, the default) or name
 */

const DOMAIN = "sun_exposure";
const DEFAULT_COLUMNS = 3;
const GROUP_BY = ["floor", "area", "none"];
const ORDER = ["sun", "name"];
const OTHER = "Other";
const ADD_WINDOW =
  "Add a window under **Settings → Devices & services → Add integration → " +
  "Sun Exposure**";

/**
 * The role of an entity in its window, from its domain and translation key
 * (users may rename entity IDs), or null for the ones no page shows.
 */
const ROLES = {
  "binary_sensor.clear_sky_sun": "clearSky",
  "binary_sensor.sunshine": "sunshine",
  "image.view": "view",
  "image.wide_view": "wide",
  "sensor.clear_sky_sun_today": "clearSkyToday",
  "sensor.clear_sky_sun_next": "next",
  "sensor.clear_sky_sun_until": "until",
  "sensor.clear_sky_open_limit": "openLimit",
  "sensor.sunshine_today": "sunshineToday",
};

function role(entity) {
  const [domain] = entity.entity_id.split(".");
  return ROLES[`${domain}.${entity.translation_key}`] ?? null;
}

/**
 * Where the sun is on its way round the house when it faces this azimuth:
 * 0 straight away from the sun at noon, then rising as the sun goes round.
 * In the northern hemisphere it goes north, east, south, west; in the
 * southern one south, east, north, west.
 */
function sunOrder(orientation, latitude) {
  const azimuth = latitude < 0 ? 180 - orientation : orientation;
  return ((azimuth % 360) + 360) % 360;
}

/**
 * The windows, in order: each with its config entry, name, area and floor
 * (its device's, as the user may have changed them), orientation (null if
 * unknown), and the entity ID of each role. Only entities that are enabled
 * and not hidden.
 *
 * - sun: by orientation, the way the sun goes round (see sunOrder); windows
 *   without one (their sensor disabled) last
 * - name: by name
 */
function windows(entities, hass, order) {
  const found = new Map();
  const orientations = new Map();
  for (const entity of entities) {
    if (entity.platform !== DOMAIN) continue;
    // Sunshine detectors aren't windows (their unique IDs start "sunshine_")
    if (entity.unique_id.startsWith("sunshine_")) continue;
    const key = entity.config_entry_id;
    // The orientation is an attribute of Clear-sky sun, even if it's hidden
    const orientation =
      role(entity) === "clearSky"
        ? hass.states?.[entity.entity_id]?.attributes?.orientation
        : undefined;
    if (orientation !== undefined) orientations.set(key, orientation);
    if (entity.disabled_by || entity.hidden_by) continue;
    if (!found.has(key)) {
      const device = hass.devices?.[entity.device_id];
      const area = hass.areas?.[device?.area_id || entity.area_id];
      const floor = area?.floor_id ? hass.floors?.[area.floor_id] : null;
      found.set(key, {
        entryId: key,
        name:
          device?.name_by_user || device?.name || entity.original_name || "",
        area: area?.name || null,
        floor: floor ? { name: floor.name, level: floor.level ?? null } : null,
      });
    }
    const which = role(entity);
    if (which) found.get(key)[which] = entity.entity_id;
  }
  const latitude = hass.config?.latitude ?? 0;
  const position = (key) =>
    orientations.has(key)
      ? sunOrder(orientations.get(key), latitude)
      : Infinity;
  const byName = (a, b) => a.name.localeCompare(b.name);
  return [...found.entries()]
    .sort(([keyA, a], [keyB, b]) =>
      order === "name"
        ? byName(a, b)
        : position(keyA) - position(keyB) || byName(a, b)
    )
    .map(([key, window]) => ({
      ...window,
      orientation: orientations.get(key) ?? null,
    }));
}

/**
 * The window an entity belongs to (any of its entities, enabled or not), as
 * windows() gives it; null for an entity that isn't a window's (another
 * integration's, a sunshine detector's, or not in the registry).
 */
function windowOf(entityId, entities, hass) {
  const entity = entities.find((e) => e.entity_id === entityId);
  if (!entity || entity.platform !== DOMAIN) return null;
  if (entity.unique_id.startsWith("sunshine_")) return null;
  const key = entity.config_entry_id;
  return (
    windows(
      entities.filter((e) => e.config_entry_id === key),
      hass,
      "name"
    )[0] ?? null
  );
}

function picture(entity) {
  return {
    type: "picture-entity",
    entity,
    // The picture has the window's name and the time in it
    show_name: false,
    show_state: false,
  };
}

/**
 * Today's sun at a window, in one row: Sunshine now (named after the
 * window) and today so far, then those of the clear-sky sensors that are
 * enabled (all but "today" are disabled by default): the clear-sky sun
 * today, and when it comes next or, while it shines in, until when; never
 * both; and the clear-sky open limit. Without Clear-sky sun, Sunshine
 * stands in for it.
 */
function sunToday(window) {
  const tile = (entity, name) => ({ type: "tile", entity, name });
  const now = window.clearSky || window.sunshine;
  const when = (state, card) => ({
    type: "conditional",
    conditions: [{ condition: "state", entity: now, state }],
    card,
  });
  const cards = [];
  if (window.sunshine) cards.push(tile(window.sunshine, window.name));
  else if (window.clearSky) cards.push(tile(window.clearSky, window.name));
  if (window.sunshineToday)
    cards.push(tile(window.sunshineToday, "Sunshine today"));
  if (window.clearSkyToday)
    cards.push(tile(window.clearSkyToday, "Clear-sky sun today"));
  if (window.next) {
    const next = tile(window.next, "Clear-sky sun next");
    // Without "until", the next sun also while it shines in
    cards.push(window.until ? when("off", next) : next);
  }
  if (window.until)
    cards.push(when("on", tile(window.until, "Clear-sky sun until")));
  if (window.openLimit)
    cards.push(tile(window.openLimit, "Clear-sky open limit"));
  return { type: "grid", columns: 5, square: false, cards };
}

const PAGES = [
  {
    title: "Today",
    path: "today",
    icon: "mdi:sun-clock",
    card: (window) => (window.clearSky || window.sunshine) && sunToday(window),
    rows: true,
    empty: `No windows to show. ${ADD_WINDOW}.`,
  },
  {
    title: "Views",
    path: "views",
    icon: "mdi:window-closed-variant",
    card: (window) => window.view && picture(window.view),
    empty: `No images to show. ${ADD_WINDOW}, or enable its preview images.`,
  },
  {
    title: "Wide views",
    path: "wide-views",
    icon: "mdi:panorama-wide-angle",
    card: (window) => window.wide && picture(window.wide),
    empty: `No images to show. ${ADD_WINDOW}, or enable its preview images.`,
  },
];

/** How to group the windows: as configured, or what they have. */
function groupBy(config, found) {
  if (GROUP_BY.includes(config.group_by)) return config.group_by;
  if (found.some((window) => window.floor)) return "floor";
  if (found.some((window) => window.area)) return "area";
  return "none";
}

/** Sort by name, with "Other" last. */
const byName = (a, b) =>
  a === OTHER ? 1 : b === OTHER ? -1 : a.localeCompare(b);

/** Group the items by key into a map, in the order of the items. */
function collect(items, key) {
  const groups = new Map();
  for (const item of items) {
    const k = key(item);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(item);
  }
  return groups;
}

/**
 * The groups of a page, from (window, card) pairs: each with a heading (or
 * none) and its cards.
 *
 * - none: one group of everything
 * - area: one group per area
 * - floor: one group per floor, by level. By name, the windows sorted by
 *   area, so each room's windows are together; by the sun, in that order.
 *
 * Windows without an area or floor come last, under "Other".
 */
function groups(shown, by, order) {
  const cards = (pairs) => pairs.map(([, card]) => card);
  if (by === "none") return [{ heading: null, cards: cards(shown) }];
  if (by === "area") {
    const areas = collect(shown, ([window]) => window.area || OTHER);
    return [...areas.keys()]
      .sort(byName)
      .map((area) => ({ heading: area, cards: cards(areas.get(area)) }));
  }
  const floors = collect(shown, ([window]) => window.floor?.name || OTHER);
  const level = (name) => {
    const floor = floors.get(name)[0][0].floor;
    return name === OTHER || floor.level === null ? Infinity : floor.level;
  };
  return [...floors.keys()]
    .sort((a, b) => level(a) - level(b) || byName(a, b))
    .map((floor) => {
      if (order !== "name") {
        return { heading: floor, cards: cards(floors.get(floor)) };
      }
      const areas = collect(floors.get(floor), ([w]) => w.area || OTHER);
      return {
        heading: floor,
        cards: [...areas.keys()]
          .sort(byName)
          .flatMap((area) => cards(areas.get(area))),
      };
    });
}

/**
 * The sections of a page: one per group, with its heading.
 *
 * - Cards: as wide as the group's windows (up to the columns), so small
 *   groups sit side by side. Without groups, one section per window, so
 *   they flow into as many columns as fit.
 * - Rows: as wide as the page, one window per row.
 */
function sections(shown, columns, rows, by, order) {
  const width = rows ? "full" : 12;
  const sized = (card) => ({ ...card, grid_options: { columns: width } });
  if (by === "none" && !rows) {
    return shown.map(([, card]) => ({ type: "grid", cards: [sized(card)] }));
  }
  return groups(shown, by, order).map((group) => ({
    type: "grid",
    column_span: rows ? columns : Math.min(group.cards.length, columns),
    cards: [
      ...(group.heading ? [{ type: "heading", heading: group.heading }] : []),
      ...group.cards.map(sized),
    ],
  }));
}

function view(page, found, columns, by, order) {
  const base = { title: page.title, path: page.path, icon: page.icon };
  const shown = found
    .map((window) => [window, page.card(window)])
    .filter(([, card]) => card);
  if (shown.length === 0) {
    return { ...base, cards: [{ type: "markdown", content: page.empty }] };
  }
  return {
    ...base,
    type: "sections",
    max_columns: columns,
    sections: sections(shown, columns, page.rows, by, order),
  };
}

// --------------------------------------------------------------------------
// Sunshine detectors

/**
 * The integration page with the detector highlighted: where its sources are
 * listed, with "Add PV string" and "Add light sensor" (the same link Home
 * Assistant uses after setting up an integration).
 */
const settingsPath = (entryId) =>
  `/config/integrations/integration/${DOMAIN}#config_entry=${entryId}`;

const addSource = (entryId) =>
  "No sources yet. Add a PV string or a light sensor on the " +
  `[detector's page](${settingsPath(entryId)}).`;

const deviceName = (hass, entity) => {
  const device = hass.devices?.[entity.device_id];
  return device?.name_by_user || device?.name || entity.original_name || "";
};

/**
 * The sunshine detectors, by name: each with its name, binary sensor, and
 * its sources by name, each with its name and its entities by role (the end
 * of their unique IDs, "sunshine_<entry>_<source>_<role>"; the detector's
 * own binary sensor is "sunshine_<entry>", its Sunshine today
 * "sunshine_<entry>_sunshine_today"). Only entities that are enabled
 * and not hidden.
 */
function detectors(entities, hass) {
  const found = new Map();
  for (const entity of entities) {
    if (entity.platform !== DOMAIN) continue;
    if (!entity.unique_id.startsWith("sunshine_")) continue;
    if (entity.disabled_by || entity.hidden_by) continue;
    // Entry and subentry IDs are ULIDs, without underscores
    const [, entryId, sourceId, ...role] = entity.unique_id.split("_");
    if (!found.has(entryId)) {
      found.set(entryId, {
        entryId: entity.config_entry_id,
        name: "",
        sensor: null,
        today: null,
        sources: new Map(),
      });
    }
    const detector = found.get(entryId);
    if (sourceId === undefined) {
      detector.sensor = entity.entity_id;
      detector.name = deviceName(hass, entity);
      continue;
    }
    // Subentry IDs are ULIDs: never "sunshine"
    if (sourceId === "sunshine") {
      detector.today = entity.entity_id;
      continue;
    }
    if (!detector.sources.has(sourceId)) {
      detector.sources.set(sourceId, { name: "", entities: {} });
    }
    const source = detector.sources.get(sourceId);
    source.entities[role.join("_")] = entity.entity_id;
    source.name = source.name || deviceName(hass, entity);
  }
  const byOwnName = (a, b) => a.name.localeCompare(b.name);
  return [...found.values()]
    .filter((detector) => detector.sensor)
    .map((detector) => ({
      ...detector,
      sources: [...detector.sources.values()].sort(byOwnName),
    }))
    .sort(byOwnName);
}

const attribute = (hass, entity, name) =>
  entity ? hass.states?.[entity]?.attributes?.[name] : undefined;

const tile = (entity, name) => ({ type: "tile", entity, ...(name && { name }) });

const history = (title, entities) => ({
  type: "history-graph",
  title,
  hours_to_show: 24,
  entities,
});

/**
 * A tile that opens the detector's page in the settings. A tile needs an
 * entity: the detector's binary sensor, without its state.
 */
function settingsTile(detector) {
  const open = { action: "navigate", navigation_path: settingsPath(detector.entryId) };
  return {
    ...tile(detector.sensor, "Sources and settings"),
    icon: "mdi:cog",
    hide_state: true,
    tap_action: open,
    icon_tap_action: open,
  };
}

/**
 * The detector's own section: its verdict, how long it has seen sunshine
 * today, a link to its page in the
 * settings (sources, Add PV string, Add light sensor), the fallback sensors,
 * the last 24 hours of the detector, its sources and its fallbacks, and the
 * windows whose Sunshine follows it.
 */
function detectorSection(detector, hass, windowsFound) {
  const fallback = attribute(hass, detector.sensor, "fallback") || [];
  // The windows whose Sunshine follows this detector
  const shining = windowsFound.filter(
    (window) =>
      window.sunshine &&
      attribute(hass, window.sunshine, "sunshine") === detector.sensor
  );
  const verdicts = detector.sources
    .filter((source) => source.entities.sunshine)
    .map((source) => ({ entity: source.entities.sunshine, name: source.name }));
  return {
    type: "grid",
    cards: [
      { type: "heading", heading: detector.name },
      tile(detector.sensor, "Sunshine"),
      ...(detector.today ? [tile(detector.today, "Sunshine today")] : []),
      settingsTile(detector),
      ...fallback.map((entity) => tile(entity)),
      history("Last 24 hours", [
        { entity: detector.sensor, name: detector.name },
        ...verdicts,
        ...fallback.map((entity) => ({ entity })),
      ]),
      ...(shining.length
        ? [
            { type: "heading", heading: "Windows", heading_style: "subtitle" },
            ...shining.map((window) => tile(window.sunshine, window.name)),
          ]
        : []),
    ],
  };
}

/**
 * A source's section: its verdict, clear-sky index and calibration, the
 * Recalibrate button, what it measured against what it would have under a
 * clear sky, its clear-sky index over the day, and its view, if it has one.
 */
function sourceSection(source, hass) {
  const e = source.entities;
  const sensor = attribute(hass, e.sunshine, "sensor");
  const expected = e.expected_power || e.expected_illuminance;
  const cards = [{ type: "heading", heading: source.name }];
  if (e.sunshine) cards.push(tile(e.sunshine, "Sunshine"));
  if (e.clear_sky_index) cards.push(tile(e.clear_sky_index, "Clear-sky index"));
  for (const [role, name] of [
    ["performance_ratio", "Performance ratio"],
    ["lux_factor", "Lux factor"],
    ["saturation", "Saturation"],
  ]) {
    if (e[role]) cards.push(tile(e[role], name));
  }
  if (e.recalibrate) {
    // A tile like the others (a button card would be much bigger); tapping
    // it presses the button
    const press = {
      action: "perform-action",
      perform_action: "button.press",
      target: { entity_id: e.recalibrate },
    };
    cards.push({
      ...tile(e.recalibrate, "Recalibrate"),
      hide_state: true,
      tap_action: press,
      icon_tap_action: press,
    });
  }
  const measured = [
    ...(sensor ? [{ entity: sensor, name: "Measured" }] : []),
    ...(expected ? [{ entity: expected, name: "Under a clear sky" }] : []),
  ];
  if (measured.length) cards.push(history("Measured and clear sky", measured));
  if (e.clear_sky_index) {
    cards.push(history("Clear-sky index", [{ entity: e.clear_sky_index }]));
  }
  if (e.view) cards.push(picture(e.view));
  return { type: "grid", cards };
}

const slug = (name) =>
  name
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "detector";

/** One page per detector; paths stay unique if names don't. */
function detectorViews(found, hass, columns, windowsFound) {
  const used = new Set(PAGES.map((page) => page.path));
  return found.map((detector) => {
    let path = `sunshine-${slug(detector.name)}`;
    for (let i = 2; used.has(path); i++) {
      path = `sunshine-${slug(detector.name)}-${i}`;
    }
    used.add(path);
    const base = { title: detector.name, path, icon: "mdi:weather-sunny" };
    const sources = detector.sources.map((source) => sourceSection(source, hass));
    return {
      ...base,
      type: "sections",
      max_columns: columns,
      sections: [
        detectorSection(detector, hass, windowsFound),
        ...(sources.length
          ? sources
          : [
              {
                type: "grid",
                cards: [{ type: "markdown", content: addSource(detector.entryId) }],
              },
            ]),
      ],
    };
  });
}

class SunExposureDashboardStrategy extends HTMLElement {
  /**
   * For other dashboards (shade_control's): the window an entity belongs
   * to, or null. An interface between the two repositories: keep its
   * arguments and result, or change both together.
   *
   *   entityId  any entity of a window, e.g. its Sunshine sensor
   *   entities  the entity registry (config/entity_registry/list)
   *   hass      the frontend's hass object
   *
   * Result: { entryId, name, area, floor: { name, level } | null,
   * orientation (degrees from north, null if unknown), and the entity ID of
   * each enabled, shown entity by role: sunshine, sunshineToday, clearSky,
   * clearSkyToday, next, until, openLimit, view, wide }. Roles without one
   * are left out.
   */
  static windowEntities(entityId, entities, hass) {
    return windowOf(entityId, entities, hass);
  }

  static getCreateSuggestions() {
    return { title: "Sun Exposure", icon: "mdi:sun-angle" };
  }

  /**
   * The pages. shade_control's dashboard appends them to its own (without
   * their icons): an interface between the two repositories, like
   * windowEntities.
   */
  static async generate(config, hass) {
    const entities = await hass.callWS({ type: "config/entity_registry/list" });
    const order = ORDER.includes(config.order) ? config.order : "sun";
    const found = windows(entities, hass, order);
    const columns = config.columns || DEFAULT_COLUMNS;
    const by = groupBy(config, found);
    return {
      views: [
        ...PAGES.map((page) => view(page, found, columns, by, order)),
        ...detectorViews(detectors(entities, hass), hass, columns, found),
      ],
    };
  }
}

customElements.define(
  "ll-strategy-dashboard-sun-exposure",
  SunExposureDashboardStrategy
);

window.customStrategies = window.customStrategies || [];
window.customStrategies.push({
  type: "sun-exposure",
  strategyType: "dashboard",
  name: "Sun Exposure",
  description:
    "All your windows: today's sun, and the views out of them; and a page " +
    "per sunshine detector.",
  documentationURL:
    "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
});
