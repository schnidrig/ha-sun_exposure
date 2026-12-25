/**
 * Dashboard strategy: an overview of all windows.
 *
 * Generates two pages for the windows: today's sun (the sun now, the house
 * from above and the day at each window at the top, then a window card
 * each: sun-exposure-*-card.js; with awnings, the areas get a window card
 * too, among the windows along the house), and a gallery of the views out
 * of them, flat or wide.
 * With awnings (the optional add-on), a page of awnings: a card each
 * (sun-exposure-awning-card.js), in the order of the windows along the
 * house.
 * Then one page per sunshine detector: its card, and a card for each of its
 * sources (PV strings, light sensors): sun-exposure-detector-card.js and
 * sun-exposure-source-card.js. It reads the entity and device registries,
 * so it follows windows being added, renamed or deleted, and entities being
 * enabled or disabled. Windows are grouped by the floor or the area of their
 * device, and ordered the way the sun goes round the house, by their
 * orientation. The integration loads
 * this file itself (dashboard.py).
 *
 *   strategy:
 *     type: custom:sun-exposure
 *     columns: 3        # optional: the most windows side by side
 *     group_by: floor   # optional: floor, area or none; by default floor if
 *                       # any window's area has one, else area if any has one
 *     order: sun        # optional: sun (by orientation, the default) or name
 *     awnings: false    # optional: leave out the Awnings page (shade_control's
 *                       # dashboard does: its own Awnings page shows the cards)
 */

// The shared part and the cards, with this file's version (?v=…), so that
// browsers fetch them again after an update
const VERSION = new URL(import.meta.url).search;
const { DOMAIN, addon, awningOf, detectors, settingsPath, texts, todayItems, windowOf, windows } =
  await import(
  `./sun-exposure-common.js${VERSION}`
);
await Promise.all(
  ["window", "status", "house", "day", "views", "awning", "detector", "source"].map((card) =>
    import(`./sun-exposure-${card}-card.js${VERSION}`)
  )
);

const DEFAULT_COLUMNS = 3;
const GROUP_BY = ["floor", "area", "none"];
const ORDER = ["sun", "name"];

// The labels of the page being made (set by generate)
let T = texts(null);

/** A window card (sun-exposure-window-card.js): the window (or area) by its Sunshine. */
function windowCard(window) {
  return {
    type: "custom:sun-exposure-window-card",
    window: window.sunshine || window.clearSky,
  };
}

/**
 * The top of the Today page: the sun now across the page, then the house
 * from above and the day at each window side by side.
 */
function overview(columns) {
  const full = (card) => ({ ...card, grid_options: { columns: "full" } });
  return [
    { type: "grid", column_span: columns, cards: [full({ type: "custom:sun-exposure-status-card" })] },
    { type: "grid", column_span: 1, cards: [full({ type: "custom:sun-exposure-house-card" })] },
    {
      type: "grid",
      column_span: Math.max(columns - 1, 1),
      cards: [full({ type: "custom:sun-exposure-day-card" })],
    },
  ];
}

const PAGES = [
  {
    get title() {
      return T.today;
    },
    path: "today",
    icon: "mdi:sun-clock",
    card: (window) => (window.clearSky || window.sunshine) && windowCard(window),
    top: overview,
    get empty() {
      return T.noWindows(T.addWindow);
    },
  },
  {
    get title() {
      return T.views;
    },
    path: "views",
    icon: "mdi:window-closed-variant",
    card: (window) => (window.view || window.wide) && {},
    // One gallery of all pictures, with the view or the wide view for all at once
    page: (columns, by, order) => [
      {
        type: "grid",
        column_span: columns,
        cards: [
          {
            type: "custom:sun-exposure-views-card",
            group_by: by,
            order,
            grid_options: { columns: "full" },
          },
        ],
      },
    ],
    get empty() {
      return T.noImages(T.addWindow);
    },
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
  a === T.other ? 1 : b === T.other ? -1 : a.localeCompare(b);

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
    const areas = collect(shown, ([window]) => window.area || T.other);
    return [...areas.keys()]
      .sort(byName)
      .map((area) => ({ heading: area, cards: cards(areas.get(area)) }));
  }
  const floors = collect(shown, ([window]) => window.floor?.name || T.other);
  const level = (name) => {
    const floor = floors.get(name)[0][0].floor;
    return name === T.other || floor.level === null ? Infinity : floor.level;
  };
  return [...floors.keys()]
    .sort((a, b) => level(a) - level(b) || byName(a, b))
    .map((floor) => {
      if (order !== "name") {
        return { heading: floor, cards: cards(floors.get(floor)) };
      }
      const areas = collect(floors.get(floor), ([w]) => w.area || T.other);
      return {
        heading: floor,
        cards: [...areas.keys()]
          .sort(byName)
          .flatMap((area) => cards(areas.get(area))),
      };
    });
}

/**
 * The sections of a page: one per group, with its heading, as wide as the
 * group's windows (up to the columns), so small groups sit side by side.
 * Without groups, one section per window, so they flow into as many
 * columns as fit.
 */
function sections(shown, columns, by, order) {
  const sized = (card) => ({ ...card, grid_options: { columns: 12 } });
  if (by === "none") {
    return shown.map(([, card]) => ({ type: "grid", cards: [sized(card)] }));
  }
  return groups(shown, by, order).map((group) => ({
    type: "grid",
    column_span: Math.min(group.cards.length, columns),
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
    sections: page.page
      ? page.page(columns, by, order)
      : [...(page.top?.(columns) ?? []), ...sections(shown, columns, by, order)],
  };
}

// --------------------------------------------------------------------------
// Awnings (optional add-on)

const AWNINGS_PATH = "awnings";

/** The awnings page, a card per awning, two columns wide; none without awnings. */
function awningsViews(found, columns) {
  const shown = found.filter((awning) => Object.keys(awning.entities).length);
  if (!shown.length) return [];
  return [
    {
      title: T.awnings,
      path: AWNINGS_PATH,
      icon: "mdi:awning-outline",
      type: "sections",
      max_columns: columns,
      sections: shown.map((awning) => ({
        type: "grid",
        column_span: Math.min(2, columns),
        cards: [
          {
            type: "custom:sun-exposure-awning-card",
            awning: awning.entities.extension || Object.values(awning.entities)[0],
            grid_options: { columns: "full" },
          },
        ],
      })),
    },
  ];
}

// --------------------------------------------------------------------------
// Sunshine detectors

const addSource = (entryId) => T.noSources(settingsPath(entryId));

/**
 * The detector's own section, across the page: its card (its verdict and
 * who decided, its sunshine today, its fallbacks, the windows that follow
 * it, the link to its sources and settings). The sources follow below.
 */
function detectorSection(detector, columns) {
  return {
    type: "grid",
    column_span: columns,
    cards: [
      {
        type: "custom:sun-exposure-detector-card",
        detector: detector.sensor,
        grid_options: { columns: "full" },
      },
    ],
  };
}

/**
 * A source's section: its card (its verdict, its view, the clear-sky index
 * with its thresholds, today's measurements against a clear sky, its
 * calibration, Recalibrate). Two columns wide where there are two.
 */
function sourceSection(source, columns) {
  const entity = source.entities.sunshine || Object.values(source.entities)[0];
  return {
    type: "grid",
    column_span: Math.min(2, columns),
    cards: [
      {
        type: "custom:sun-exposure-source-card",
        source: entity,
        grid_options: { columns: "full" },
      },
    ],
  };
}

const slug = (name) =>
  name
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "detector";

/** One page per detector; paths stay unique if names don't. */
function detectorViews(found, columns) {
  const used = new Set([...PAGES.map((page) => page.path), AWNINGS_PATH]);
  return found.map((detector) => {
    let path = `sunshine-${slug(detector.name)}`;
    for (let i = 2; used.has(path); i++) {
      path = `sunshine-${slug(detector.name)}-${i}`;
    }
    used.add(path);
    const base = { title: detector.name, path, icon: "mdi:weather-sunny" };
    const sources = detector.sources.map((source) => sourceSection(source, columns));
    return {
      ...base,
      type: "sections",
      max_columns: columns,
      sections: [
        detectorSection(detector, columns),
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
   * Result: { entryId, name, title (the device's own name), area,
   * floor: { name, level } | null, orientation (degrees from north, null if
   * unknown), along and facing (placed on a facade, for awnings: metres
   * along the house to the right looking out, and the facade's
   * orientation; else null), and the entity ID of each enabled, shown
   * entity by role:
   * sunshine, sunshineToday, clearSky, clearSkyToday, next, until,
   * openLimit, openLimitAwning (under an awning), view, wide }. Roles
   * without one are left out.
   */
  static windowEntities(entityId, entities, hass) {
    return windowOf(entityId, entities, hass);
  }

  /**
   * For other dashboards (shade_control's): the awning an entity belongs
   * to, or null. An interface between the two repositories, like
   * windowEntities.
   *
   *   entityId  any entity of an awning, e.g. its Clear-sky extension
   *   entities  the entity registry (config/entity_registry/list)
   *   hass      the frontend's hass object
   *
   * Result: { entryId, name, title (the device's own name), preview (its
   * image entity, or null), clearSky: the Clear-sky sun sensors of the
   * windows and areas it shades, each with periods_today and
   * periods_tomorrow; sunshine: its Sunshine, or null; facing and along:
   * where it is along the house, as windowEntities gives them for a window,
   * or null }.
   */
  static awningEntities(entityId, entities, hass) {
    return awningOf(entityId, entities, hass);
  }

  static getCreateSuggestions() {
    return { title: "Sun Exposure", icon: "mdi:sun-angle" };
  }

  /**
   * The pages. shade_control's dashboard appends them to its own (without
   * their icons, and with awnings: false, as it shows the awning cards
   * itself): an interface between the two repositories, like
   * windowEntities. So is the awning card's name and its option `awning`.
   */
  static async generate(config, hass) {
    T = texts(hass);
    const entities = await hass.callWS({ type: "config/entity_registry/list" });
    const order = ORDER.includes(config.order) ? config.order : "sun";
    const found = windows(entities, hass, order);
    // The Today page: the areas (awnings add-on) among the windows
    const today = todayItems(entities, hass, order);
    const columns = config.columns || DEFAULT_COLUMNS;
    const by = groupBy(config, found);
    return {
      views: [
        ...PAGES.map((page) =>
          view(page, page.path === "today" ? today : found, columns, by, order)
        ),
        ...(config.awnings === false
          ? []
          : awningsViews(addon(entities, hass).awnings, columns)),
        ...detectorViews(detectors(entities, hass), columns),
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
    "All your windows: today's sun, and the views out of them; your " +
    "awnings; and a page per sunshine detector.",
  documentationURL:
    "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
});
