/**
 * Dashboard strategy: an overview of the preview images of all windows.
 *
 * Generates two pages, the flat views and the wide views, with one card per
 * window, from the entity registry. So it follows windows being added,
 * renamed or deleted. Windows whose device has an area are grouped by area. The integration loads this file itself (dashboard.py).
 *
 *   strategy:
 *     type: custom:sun-exposure
 *     columns: 3   # optional: the most windows side by side
 */

const DOMAIN = "sun_exposure";
const DEFAULT_COLUMNS = 3;

const PAGES = [
  { title: "Views", path: "views", icon: "mdi:window-closed-variant", wide: false },
  { title: "Wide views", path: "wide-views", icon: "mdi:panorama-wide-angle", wide: true },
];

/** The window's name: its device's, as the user may have renamed it. */
function windowName(entity, hass) {
  const device = hass.devices?.[entity.device_id];
  return device?.name_by_user || device?.name || entity.name || entity.original_name || "";
}

/** The window's area: the entity's own, or else its device's. */
function windowArea(entity, hass) {
  const id = entity.area_id || hass.devices?.[entity.device_id]?.area_id;
  return id ? hass.areas?.[id]?.name || null : null;
}

/** The images to show, flat or wide, sorted by window name. */
function images(entities, hass, wide) {
  return entities
    .filter(
      (entity) =>
        entity.platform === DOMAIN &&
        entity.entity_id.startsWith("image.") &&
        !entity.disabled_by &&
        !entity.hidden_by &&
        // By unique ID: users may rename entity IDs
        entity.unique_id.endsWith("_wide_view") === wide
    )
    .map((entity) => ({
      entity_id: entity.entity_id,
      name: windowName(entity, hass),
      area: windowArea(entity, hass),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function picture(image) {
  return {
    type: "picture-entity",
    entity: image.entity_id,
    // The picture has the window's name and the time in it
    show_name: false,
    show_state: false,
    grid_options: { columns: 12 },
  };
}

/**
 * The sections of a page. Without areas, one section per window, so they
 * flow into as many columns as fit. With areas, one section per area, with
 * its name as a heading, as wide as its windows (up to the columns); windows
 * without an area come last.
 */
function sections(found, columns) {
  if (!found.some((image) => image.area)) {
    return found.map((image) => ({ type: "grid", cards: [picture(image)] }));
  }
  const areas = new Map();
  for (const image of found) {
    const area = image.area || "Other";
    if (!areas.has(area)) areas.set(area, []);
    areas.get(area).push(image);
  }
  const names = [...areas.keys()].sort((a, b) =>
    a === "Other" ? 1 : b === "Other" ? -1 : a.localeCompare(b)
  );
  return names.map((area) => {
    const group = areas.get(area);
    return {
      type: "grid",
      column_span: Math.min(group.length, columns),
      cards: [{ type: "heading", heading: area }, ...group.map(picture)],
    };
  });
}

function view(page, entities, hass, columns) {
  const base = { title: page.title, path: page.path, icon: page.icon };
  const found = images(entities, hass, page.wide);
  if (found.length === 0) {
    return {
      ...base,
      cards: [
        {
          type: "markdown",
          content:
            "No images to show. Add a window under **Settings → Devices & " +
            "services → Helpers → Create helper → Sun Exposure**, or enable " +
            "its preview images.",
        },
      ],
    };
  }
  return {
    ...base,
    type: "sections",
    max_columns: columns,
    sections: sections(found, columns),
  };
}

class SunExposureDashboardStrategy extends HTMLElement {
  static getCreateSuggestions() {
    return { title: "Sun Exposure", icon: "mdi:sun-angle" };
  }

  static async generate(config, hass) {
    const entities = await hass.callWS({ type: "config/entity_registry/list" });
    const columns = config.columns || DEFAULT_COLUMNS;
    return { views: PAGES.map((page) => view(page, entities, hass, columns)) };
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
  description: "The views out of all your windows, with the sun in them.",
  documentationURL:
    "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
});
