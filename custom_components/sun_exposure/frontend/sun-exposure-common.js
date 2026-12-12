/**
 * What the dashboard strategy and the cards share: the texts in English and
 * German, finding the windows and their entities in the registries, and
 * times in the user's time zone.
 */

export const DOMAIN = "sun_exposure";

/** The labels, in English and German (by the user's language). */
export const TEXT = {
  en: {
    other: "Other",
    addWindow:
      "Add a window under **Settings → Devices & services → Add integration → " +
      "Sun Exposure**",
    noWindows: (add) => `No windows to show. ${add}.`,
    noImages: (add) => `No images to show. ${add}, or enable its preview images.`,
    today: "Today",
    views: "Views",
    wideViews: "Wide views",
    sunshine: "Sunshine",
    sunshineToday: "Sunshine today",
    clearSkyToday: "Clear-sky sun today",
    next: "Clear-sky sun next",
    until: "Clear-sky sun until",
    openLimit: "Clear-sky open limit",
    noSources: (link) =>
      `No sources yet. Add a PV string or a light sensor on the [detector's page](${link}).`,
    settings: "Sources and settings",
    last24: "Last 24 hours",
    windows: "Windows",
    clearSkyIndex: "Clear-sky index",
    performanceRatio: "Performance ratio",
    luxFactor: "Lux factor",
    saturation: "Saturation",
    recalibrate: "Recalibrate",
    measured: "Measured",
    underClearSky: "Under a clear sky",
    measuredAndClearSky: "Measured and clear sky",
    // The window card
    card: {
      compass: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
      sunIn: "Sun in",
      clouds: "Clouds",
      noSun: "No sun",
      unknown: "Unknown",
      until: (time) => `Clear-sky sun until ${time}`,
      next: (time) => `Next clear-sky sun ${time}`,
      tomorrow: "tomorrow",
      none: "No clear-sky sun today or tomorrow",
      sunshineToday: "Sunshine today",
      of: (value) => `of ${value}`,
      clearSkyToday: "Clear-sky sun today",
      openLimit: "May stay open",
      showView: "View out of the window",
      view: "View",
      wide: "Wide view",
      close: "Close",
      enlarge: "Enlarge the view",
      day: (periods) => `Clear-sky sun today: ${periods || "none"}`,
      notAWindow: "Not a Sun Exposure window. Pick one of its entities.",
      window: "Window (any of its entities)",
      name: "Name",
      picture: "Picture",
      pictures: { view: "View", wide: "Wide view", none: "None" },
      pickerName: "Sun Exposure window",
      pickerDescription:
        "One window: whether the sun shines in, until when or when next, " +
        "today's sunshine, the open limit and the view out of it.",
    },
  },
  de: {
    other: "Andere",
    addWindow:
      "Füge ein Fenster hinzu unter **Einstellungen → Geräte & Dienste → " +
      "Integration hinzufügen → Sun Exposure**",
    noWindows: (add) => `Keine Fenster. ${add}.`,
    noImages: (add) => `Keine Bilder. ${add}, oder aktiviere seine Vorschaubilder.`,
    today: "Heute",
    views: "Aussicht",
    wideViews: "Weite Aussicht",
    sunshine: "Sonnenschein",
    sunshineToday: "Sonnenschein heute",
    clearSkyToday: "Sonne möglich",
    next: "Nächste Sonne",
    until: "Sonne bis",
    openLimit: "Öffnungsgrenze",
    noSources: (link) =>
      `Noch keine Quellen. Füge einen PV-String oder einen Lichtsensor auf der [Seite des Detektors](${link}) hinzu.`,
    settings: "Quellen und Einstellungen",
    last24: "Letzte 24 Stunden",
    windows: "Fenster",
    clearSkyIndex: "Klarhimmel-Index",
    performanceRatio: "Performance Ratio",
    luxFactor: "Lux-Faktor",
    saturation: "Sättigung",
    recalibrate: "Neu kalibrieren",
    measured: "Gemessen",
    underClearSky: "Bei klarem Himmel",
    measuredAndClearSky: "Gemessen und bei klarem Himmel",
    // The window card
    card: {
      compass: ["N", "NO", "O", "SO", "S", "SW", "W", "NW"],
      sunIn: "Sonne",
      clouds: "Wolken",
      noSun: "Keine Sonne",
      unknown: "Unbekannt",
      until: (time) => `Sonne bis ${time}`,
      next: (time) => `Nächste Sonne ${time}`,
      tomorrow: "morgen",
      none: "Heute und morgen keine Sonne möglich",
      sunshineToday: "Sonnenschein heute",
      of: (value) => `von ${value}`,
      clearSkyToday: "Sonne möglich heute",
      openLimit: "Darf offen bleiben",
      showView: "Aussicht aus dem Fenster",
      view: "Aussicht",
      wide: "Weite Aussicht",
      close: "Schliessen",
      enlarge: "Aussicht vergrössern",
      day: (periods) => `Sonne möglich heute: ${periods || "keine"}`,
      notAWindow: "Kein Sun-Exposure-Fenster. Wähle eine seiner Entitäten.",
      window: "Fenster (eine seiner Entitäten)",
      name: "Name",
      picture: "Bild",
      pictures: { view: "Aussicht", wide: "Weite Aussicht", none: "Keines" },
      pickerName: "Sun-Exposure-Fenster",
      pickerDescription:
        "Ein Fenster: ob die Sonne hereinscheint, bis wann oder wann wieder, " +
        "der Sonnenschein heute, die Öffnungsgrenze und die Aussicht.",
    },
  },
};

/**
 * The role of an entity in its window, from its domain and translation key
 * (users may rename entity IDs), or null for the ones no page shows.
 */
export const ROLES = {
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

export function role(entity) {
  const [domain] = entity.entity_id.split(".");
  return ROLES[`${domain}.${entity.translation_key}`] ?? null;
}

/**
 * Where the sun is on its way round the house when it faces this azimuth:
 * 0 straight away from the sun at noon, then rising as the sun goes round.
 * In the northern hemisphere it goes north, east, south, west; in the
 * southern one south, east, north, west.
 */
export function sunOrder(orientation, latitude) {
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
export function windows(entities, hass, order) {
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
export function windowOf(entityId, entities, hass) {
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

/** The texts in the user's language: German or English. */
export function texts(hass) {
  return (hass?.language || "en").startsWith("de") ? TEXT.de : TEXT.en;
}

/**
 * The entity registry, fetched once and again when Home Assistant's own
 * copy changes (hass.entities is replaced on every registry change).
 * Every user may read it, not only admins.
 */
let registryCache = null;
export function registry(hass) {
  if (!registryCache || registryCache.entities !== hass.entities) {
    registryCache = {
      entities: hass.entities,
      list: hass.callWS({ type: "config/entity_registry/list" }),
    };
  }
  return registryCache.list;
}

/** The window of an entity (as windowOf gives it), or null. */
export async function findWindow(hass, entityId) {
  return windowOf(entityId, await registry(hass), hass);
}

/** The time zone for times: the server's if the user chose it, else the browser's. */
export function timeZone(hass) {
  return hass.locale?.time_zone === "server" ? hass.config?.time_zone : undefined;
}

/** A time as HH:MM in the user's time zone (or the server's). */
export function formatTime(hass, date) {
  return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: timeZone(hass),
  }).format(date);
}

/** The day of a date in the time zone formatTime uses, as YYYY-MM-DD. */
export function dayOf(hass, date) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: timeZone(hass) }).format(date);
}

/** Midnight today (or on the day of now) in the time zone formatTime uses. */
export function startOfDay(hass, now = new Date()) {
  const guess = Date.parse(`${dayOf(hass, now)}T00:00:00Z`);
  // The zone's time at UTC midnight is its offset (24-hour, whatever the language)
  const [hours, minutes] = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: timeZone(hass),
  })
    .format(new Date(guess))
    .split(":")
    .map(Number);
  let offset = hours * 60 + minutes;
  if (offset > 12 * 60) offset -= 24 * 60;
  return new Date(guess - offset * 60000);
}

/** Text for HTML, with &, <, >, " and ' escaped. */
export function escape(text) {
  return String(text ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );
}

/** An event for Home Assistant's frontend (hass-more-info, config-changed…). */
export function fire(node, type, detail) {
  node.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
}
