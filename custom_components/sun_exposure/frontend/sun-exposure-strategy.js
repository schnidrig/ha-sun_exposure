/**
 * Dashboard strategy: an overview of all windows.
 *
 * Generates three pages, with one card per window: the flat views, the wide
 * views, and today's sun (sunlit now, hours today, next and until when). It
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
  "Add a window under **Settings → Devices & services → Helpers → Create " +
  "helper → Sun Exposure**";

/**
 * The role of an entity in its window, from its unique ID (users may rename
 * entity IDs), or null for the ones no page shows.
 */
function role(entity) {
  const [domain] = entity.entity_id.split(".");
  const id = entity.unique_id;
  // The window's main sensor; not "Sun shining in" (sun_shining_in)
  if (domain === "binary_sensor")
    return entity.translation_key === "sun_shining_in" ? null : "sensor";
  if (domain === "image") return id.endsWith("_wide_view") ? "wide" : "view";
  if (domain === "sensor") {
    if (id.endsWith("_sunlit_today")) return "today";
    if (id.endsWith("_next_sunlit")) return "next";
    if (id.endsWith("_sunlit_until")) return "until";
  }
  return null;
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
 * The windows, in order: each with its name, area and floor (its device's,
 * as the user may have changed them), orientation, and the entity ID of each
 * role. Only entities that are enabled and not hidden.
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
    // The orientation is an attribute of the sensor, even if it's hidden
    const orientation =
      role(entity) === "sensor"
        ? hass.states?.[entity.entity_id]?.attributes?.orientation
        : undefined;
    if (orientation !== undefined) orientations.set(key, orientation);
    if (entity.disabled_by || entity.hidden_by) continue;
    if (!found.has(key)) {
      const device = hass.devices?.[entity.device_id];
      const area = hass.areas?.[device?.area_id || entity.area_id];
      const floor = area?.floor_id ? hass.floors?.[area.floor_id] : null;
      found.set(key, {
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
    .map(([, window]) => window);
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
 * Today's sun at a window, in one row: sunlit now (named after the window),
 * and those of the forecast sensors that are enabled (they're disabled by
 * default): how long today, and when the sun comes next or, while it shines
 * in, until when; never both.
 */
function sunToday(window) {
  const tile = (entity, name) => ({ type: "tile", entity, name });
  const when = (state, card) => ({
    type: "conditional",
    conditions: [{ condition: "state", entity: window.sensor, state }],
    card,
  });
  const cards = [tile(window.sensor, window.name)];
  if (window.today) cards.push(tile(window.today, "Sunlit today"));
  if (window.next) {
    const next = tile(window.next, "Next sunlit");
    // Without "Sunlit until", the next sun also while it shines in
    cards.push(window.until ? when("off", next) : next);
  }
  if (window.until) cards.push(when("on", tile(window.until, "Sunlit until")));
  return { type: "grid", columns: 3, square: false, cards };
}

const PAGES = [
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
  {
    title: "Today",
    path: "today",
    icon: "mdi:sun-clock",
    card: (window) => window.sensor && sunToday(window),
    rows: true,
    empty: `No windows to show. ${ADD_WINDOW}.`,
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

class SunExposureDashboardStrategy extends HTMLElement {
  static getCreateSuggestions() {
    return { title: "Sun Exposure", icon: "mdi:sun-angle" };
  }

  static async generate(config, hass) {
    const entities = await hass.callWS({ type: "config/entity_registry/list" });
    const order = ORDER.includes(config.order) ? config.order : "sun";
    const found = windows(entities, hass, order);
    const columns = config.columns || DEFAULT_COLUMNS;
    const by = groupBy(config, found);
    return {
      views: PAGES.map((page) => view(page, found, columns, by, order)),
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
  description: "All your windows: the views out of them, and today's sun.",
  documentationURL:
    "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
});
