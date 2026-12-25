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
    noSources: (link) =>
      `No sources yet. Add a PV string or a light sensor on the [detector's page](${link}).`,
    windows: "Windows",
    awnings: "Awnings",
    // The awning card (awnings add-on)
    awningCard: {
      needed: "Needed",
      notNeeded: "Not needed",
      unknown: "Unknown",
      neededUntil: (time) => `Needed until ${time}`,
      neededNext: (time) => `Needed next ${time}`,
      neededNone: "Not needed today or tomorrow",
      extension: "Clear-sky extension",
      forTarget: (name) => `for ${name}`,
      now: "Out now",
      valance: "Valance down",
      strategy: { arms_first: "Arms first", valance_first: "Valance first" },
      needs: (value) => `needs ${value}`,
      nothing: "needs nothing",
      notEnough: "not enough",
      mayStayOpen: (value) => `blind may stay open ${value}`,
      inShade: (value) => `${value} in shade`,
      active: "Active",
      inactive: "Off",
      required: (value) => `required ${value}`,
      preview: "Preview",
      enlarge: "Enlarge the preview",
      close: "Close",
      notAnAwning: "Not a Sun Exposure awning. Pick one of its entities.",
      awning: "Awning (any of its entities)",
      name: "Name",
      picture: "Picture",
      pictures: { preview: "Preview", none: "None" },
      pickerName: "Sun Exposure awning",
      pickerDescription:
        "One awning: whether it's needed, how far out under a clear sky and " +
        "now, what each window and area needs, and its preview.",
    },
    // The day card
    dayCard: {
      title: "The day at each window",
      today: "Today",
      yesterday: "Yesterday",
      tomorrow: "Tomorrow",
      previous: "Previous day",
      next: "Next day",
      shone: "Sun shone in",
      clouds: "Clear sky would have, clouds didn't",
      ahead: "Clear-sky sun ahead",
      detector: "Sunshine",
      order: "in the order the sun goes round",
      noWindows: "No windows.",
      pickerName: "Sun Exposure day",
      pickerDescription:
        "A lane per window: when the sun shone in, when clouds kept it out, " +
        "and when the clear-sky sun comes; earlier days and tomorrow too.",
    },
    // The house card
    houseCard: {
      title: "Around the house",
      sunIn: "Sun shining in",
      clouds: "Clear sky would, clouds now",
      noSun: "No sun",
      note: "The line is the sun's path today. Each window is a dot in the way it faces.",
      noteFloors:
        "The line is the sun's path today. Each window is a dot in the way it faces, " +
        "a row per floor, the lowest nearest the house.",
      pickerName: "Sun Exposure house",
      pickerDescription:
        "The sun's path today and where it is now, with each window as a dot " +
        "in the way it faces, lit while the sun shines in.",
    },
    // The status card
    statusCard: {
      directions: ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"],
      sunHigh: (elevation, direction, azimuth) =>
        `Sun ${elevation}° high in the ${direction} (${azimuth}°)`,
      sunDown: "Sun below the horizon",
      riseSet: (rise, set) => `Sunrise ${rise} · Sunset ${set}`,
      riseTomorrow: (rise) => `Sunrise tomorrow ${rise}`,
      sunny: "sunny",
      notSunny: "no sunshine",
      unknown: "unknown",
      shining: (count, total) => `Shining in: ${count} of ${total} windows`,
      pickerName: "Sun Exposure status",
      pickerDescription:
        "Where the sun is, sunrise and sunset, the sunshine detectors, and in " +
        "how many windows the sun shines.",
    },
    // The views card
    viewsCard: {
      pictures: "Pictures",
      noImages: "No pictures: enable a window's preview images.",
      groupBy: "Group by",
      groups: { floor: "Floor", area: "Area", none: "None" },
      sunOn: "In the sun",
      pickerName: "Sun Exposure views",
      pickerDescription:
        "The view out of every window, larger, with the view or the wide view " +
        "for all at once, whether the sun shines in and until when.",
    },
    // The detector card
    detectorCard: {
      sunny: "Sunny",
      notSunny: "No sunshine",
      unknown: "Unknown",
      decidedBy: "Decided by",
      rule: (index, on, onDelay, off, offDelay) =>
        `clear-sky index ${index} (sunshine from ${on} after ${onDelay} min, ` +
        `clouds below ${off} after ${offDelay} min)`,
      byFallback: (name) => `No source can tell; the fallback ${name} decides.`,
      noneCanTell: "No source can tell now",
      sunshine: "Sunshine",
      unknownLegend: "Unknown",
      noHistory: "No history for this day.",
      daylight: "Sun above the horizon",
      fallback: "When no source can tell",
      noFallback: "No fallback sensors: the detector is unknown then.",
      fallbackOrder: "The first of these that is on or off decides:",
      windows: "Windows that follow it",
      noWindows: "No window follows it yet.",
      settings: "Sources and settings",
      notADetector: "Not a sunshine detector. Pick its binary sensor.",
      detector: "Sunshine detector",
      pickerName: "Sun Exposure detector",
      pickerDescription:
        "A sunshine detector: its verdict and who decided, its sunshine by day, " +
        "its fallbacks and the windows that follow it.",
    },
    // The source card
    sourceCard: {
      pv: "PV",
      lux: "Light sensor",
      limitations: {
        night: "night",
        sun_low: "sun too low",
        sun_not_on_plane: "sun not on it",
        shaded: "sun behind something in its view",
        no_data: "no data",
        no_output: "no output",
      },
      cantTell: (why) => `Can't tell: ${why}`,
      index: "Clear-sky index",
      off: (value) => `off below ${value}`,
      on: (value) => `on from ${value}`,
      indexLabel: (index, off, on) =>
        `Clear-sky index ${index}: off below ${off}, on from ${on}`,
      chart: "Measured and under a clear sky",
      measured: "Measured",
      clearSky: "Under a clear sky",
      cantTellLegend: "Can't tell (sun too low, shaded)",
      sawSun: "Saw sunshine",
      now: "Now",
      of: (value) => `of ${value}`,
      performanceRatio: "Performance ratio",
      luxFactor: "Lux factor",
      saturation: "Saturation",
      fromHours: (hours) => `from ${hours} h`,
      override: "your own",
      notYet: "not yet",
      calibrated: "Calibrated",
      recalibrate: "Recalibrate",
      viewNote:
        "Its view, with today's sun path: thick while it can see the sun.",
      showView: "What it sees",
      enlarge: "Enlarge the view",
      close: "Close",
      notASource: "Not a source of a sunshine detector. Pick one of its entities.",
      source: "Source (any of its entities)",
      pickerName: "Sun Exposure source",
      pickerDescription:
        "A PV string or light sensor of a sunshine detector: its verdict, the " +
        "clear-sky index with its thresholds, a day's measurements against a " +
        "clear sky, its calibration and its view.",
    },
    // The window card
    card: {
      compass: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
      sunIn: "Sun in",
      // An area's chip, for Sun in
      sunOn: "In the sun",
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
      showAreaView: "View from the area",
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
    noSources: (link) =>
      `Noch keine Quellen. Füge einen PV-String oder einen Lichtsensor auf der [Seite des Detektors](${link}) hinzu.`,
    windows: "Fenster",
    awnings: "Markisen",
    // The awning card (awnings add-on)
    awningCard: {
      needed: "Nötig",
      notNeeded: "Nicht nötig",
      unknown: "Unbekannt",
      neededUntil: (time) => `Nötig bis ${time}`,
      neededNext: (time) => `Wieder nötig ${time}`,
      neededNone: "Heute und morgen nicht nötig",
      extension: "Ausfahren bei Sonne",
      forTarget: (name) => `für ${name}`,
      now: "Jetzt draussen",
      valance: "Volant unten",
      strategy: { arms_first: "Arme zuerst", valance_first: "Volant zuerst" },
      needs: (value) => `braucht ${value}`,
      nothing: "braucht nichts",
      notEnough: "reicht nicht",
      mayStayOpen: (value) => `Store darf offen bleiben ${value}`,
      inShade: (value) => `${value} im Schatten`,
      active: "Aktiv",
      inactive: "Aus",
      required: (value) => `verlangt ${value}`,
      preview: "Vorschau",
      enlarge: "Vorschau vergrössern",
      close: "Schliessen",
      notAnAwning: "Keine Sun-Exposure-Markise. Wähle eine ihrer Entitäten.",
      awning: "Markise (eine ihrer Entitäten)",
      name: "Name",
      picture: "Bild",
      pictures: { preview: "Vorschau", none: "Keines" },
      pickerName: "Sun-Exposure-Markise",
      pickerDescription:
        "Eine Markise: ob sie nötig ist, wie weit bei Sonne und jetzt, was " +
        "jedes Fenster und jeder Bereich braucht, und ihre Vorschau.",
    },
    // The day card
    dayCard: {
      title: "Der Tag an jedem Fenster",
      today: "Heute",
      yesterday: "Gestern",
      tomorrow: "Morgen",
      previous: "Vorheriger Tag",
      next: "Nächster Tag",
      shone: "Sonne schien herein",
      clouds: "Bei klarem Himmel möglich, Wolken davor",
      ahead: "Sonne möglich (noch vor uns)",
      detector: "Sonnenschein",
      order: "in der Reihenfolge, in der die Sonne ums Haus geht",
      noWindows: "Keine Fenster.",
      pickerName: "Sun-Exposure-Tag",
      pickerDescription:
        "Eine Zeile pro Fenster: wann die Sonne hereinschien, wann Wolken " +
        "davor waren und wann sie bei klarem Himmel kommt; auch frühere Tage und morgen.",
    },
    // The house card
    houseCard: {
      title: "Rund ums Haus",
      sunIn: "Sonne scheint herein",
      clouds: "Bei klarem Himmel ja, jetzt Wolken",
      noSun: "Keine Sonne",
      note: "Die Linie ist der Weg der Sonne heute. Jedes Fenster ist ein Punkt in seiner Blickrichtung.",
      noteFloors:
        "Die Linie ist der Weg der Sonne heute. Jedes Fenster ist ein Punkt in seiner Blickrichtung, " +
        "eine Reihe pro Geschoss, das unterste am nächsten beim Haus.",
      pickerName: "Sun-Exposure-Haus",
      pickerDescription:
        "Der Weg der Sonne heute und wo sie jetzt steht, mit jedem Fenster als " +
        "Punkt in seiner Blickrichtung, hell solange die Sonne hereinscheint.",
    },
    // The status card
    statusCard: {
      directions: ["Norden", "Nordosten", "Osten", "Südosten", "Süden", "Südwesten", "Westen", "Nordwesten"],
      sunHigh: (elevation, direction, azimuth) =>
        `Sonne ${elevation}° hoch im ${direction} (${azimuth}°)`,
      sunDown: "Sonne unter dem Horizont",
      riseSet: (rise, set) => `Aufgang ${rise} · Untergang ${set}`,
      riseTomorrow: (rise) => `Aufgang morgen ${rise}`,
      sunny: "sonnig",
      notSunny: "kein Sonnenschein",
      unknown: "unbekannt",
      shining: (count, total) => `Scheint herein: ${count} von ${total} Fenstern`,
      pickerName: "Sun-Exposure-Status",
      pickerDescription:
        "Wo die Sonne steht, Auf- und Untergang, die Sonnenschein-Detektoren und " +
        "in wie viele Fenster die Sonne scheint.",
    },
    // The views card
    viewsCard: {
      pictures: "Bilder",
      noImages: "Keine Bilder: aktiviere die Vorschaubilder eines Fensters.",
      groupBy: "Gruppieren nach",
      groups: { floor: "Etage", area: "Bereich", none: "Keine" },
      sunOn: "In der Sonne",
      pickerName: "Sun-Exposure-Aussicht",
      pickerDescription:
        "Die Aussicht aus jedem Fenster, grösser, mit Aussicht oder weiter " +
        "Aussicht für alle auf einmal, ob die Sonne hereinscheint und bis wann.",
    },
    // The detector card
    detectorCard: {
      sunny: "Sonnig",
      notSunny: "Kein Sonnenschein",
      unknown: "Unbekannt",
      decidedBy: "Entschieden von",
      rule: (index, on, onDelay, off, offDelay) =>
        `Klarhimmel-Index ${index} (Sonnenschein ab ${on} nach ${onDelay} min, ` +
        `Wolken unter ${off} nach ${offDelay} min)`,
      byFallback: (name) => `Keine Quelle kann es sagen; es entscheidet ${name}.`,
      noneCanTell: "Jetzt kann keine Quelle es sagen",
      sunshine: "Sonnenschein",
      unknownLegend: "Unbekannt",
      noHistory: "Für diesen Tag gibt es keinen Verlauf.",
      daylight: "Sonne über dem Horizont",
      fallback: "Wenn keine Quelle es sagen kann",
      noFallback: "Keine Ersatzsensoren: der Detektor ist dann unbekannt.",
      fallbackOrder: "Der erste davon, der an oder aus ist, entscheidet:",
      windows: "Fenster, die ihm folgen",
      noWindows: "Noch folgt ihm kein Fenster.",
      settings: "Quellen und Einstellungen",
      notADetector: "Kein Sonnenschein-Detektor. Wähle seinen Binärsensor.",
      detector: "Sonnenschein-Detektor",
      pickerName: "Sun-Exposure-Detektor",
      pickerDescription:
        "Ein Sonnenschein-Detektor: was er sagt und wer entschied, sein " +
        "Sonnenschein Tag für Tag, seine Ersatzsensoren und die Fenster, die ihm folgen.",
    },
    // The source card
    sourceCard: {
      pv: "PV",
      lux: "Lichtsensor",
      limitations: {
        night: "Nacht",
        sun_low: "Sonne zu tief",
        sun_not_on_plane: "Sonne nicht darauf",
        shaded: "Sonne hinter etwas in seiner Sicht",
        no_data: "keine Daten",
        no_output: "keine Leistung",
      },
      cantTell: (why) => `Kann es nicht sagen: ${why}`,
      index: "Klarhimmel-Index",
      off: (value) => `aus unter ${value}`,
      on: (value) => `an ab ${value}`,
      indexLabel: (index, off, on) =>
        `Klarhimmel-Index ${index}: aus unter ${off}, an ab ${on}`,
      chart: "Gemessen und bei klarem Himmel",
      measured: "Gemessen",
      clearSky: "Bei klarem Himmel",
      cantTellLegend: "Kann es nicht sagen (Sonne zu tief, verdeckt)",
      sawSun: "Sah Sonnenschein",
      now: "Jetzt",
      of: (value) => `von ${value}`,
      performanceRatio: "Performance Ratio",
      luxFactor: "Lux-Faktor",
      saturation: "Sättigung",
      fromHours: (hours) => `aus ${hours} h`,
      override: "eigener Wert",
      notYet: "noch nicht",
      calibrated: "Kalibriert",
      recalibrate: "Neu kalibrieren",
      viewNote:
        "Seine Sicht, mit dem Weg der Sonne heute: dick, solange es die Sonne sieht.",
      showView: "Was es sieht",
      enlarge: "Sicht vergrössern",
      close: "Schliessen",
      notASource: "Keine Quelle eines Sonnenschein-Detektors. Wähle eine ihrer Entitäten.",
      source: "Quelle (eine ihrer Entitäten)",
      pickerName: "Sun-Exposure-Quelle",
      pickerDescription:
        "Ein PV-String oder Lichtsensor eines Sonnenschein-Detektors: was er sagt, " +
        "der Klarhimmel-Index mit den Schwellen, die Messung eines Tages gegen klaren " +
        "Himmel, die Kalibrierung und seine Sicht.",
    },
    // The window card
    card: {
      compass: ["N", "NO", "O", "SO", "S", "SW", "W", "NW"],
      sunIn: "Sonne",
      sunOn: "Sonne",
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
      showAreaView: "Aussicht vom Bereich",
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
  "sensor.open_limit_with_awning": "openLimitAwning",
};

/**
 * Whether an entity belongs to something other than a window: a sunshine
 * detector, or an area or awning of the awnings add-on (by the start of
 * its unique ID).
 */
export function notWindow(entity) {
  return ["sunshine_", "area_", "awning_"].some((prefix) =>
    entity.unique_id.startsWith(prefix)
  );
}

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
 *   placed on a facade (for awnings) by the facade's orientation, and those
 *   facing the same way along the house in the same direction (left to
 *   right looking out, in the southern hemisphere right to left), before
 *   those not placed; windows without an orientation (their sensor
 *   disabled) last
 * - name: by name
 */
export function windows(entities, hass, order) {
  const found = new Map();
  const orientations = new Map();
  const places = new Map();
  for (const entity of entities) {
    if (entity.platform !== DOMAIN) continue;
    // Sunshine detectors, areas and awnings aren't windows
    if (notWindow(entity)) continue;
    const key = entity.config_entry_id;
    // The orientation is an attribute of Clear-sky sun, even if it's hidden
    const orientation =
      role(entity) === "clearSky"
        ? hass.states?.[entity.entity_id]?.attributes?.orientation
        : undefined;
    if (orientation !== undefined) orientations.set(key, orientation);
    // With a position on a facade: the facade's orientation, and how far
    // along it
    const attributes =
      role(entity) === "clearSky" ? hass.states?.[entity.entity_id]?.attributes : undefined;
    if (
      typeof attributes?.facade_orientation === "number" &&
      typeof attributes?.along === "number"
    ) {
      places.set(key, { facing: attributes.facade_orientation, along: attributes.along });
    }
    if (entity.disabled_by || entity.hidden_by) continue;
    if (!found.has(key)) {
      const device = hass.devices?.[entity.device_id];
      const area = hass.areas?.[device?.area_id || entity.area_id];
      const floor = area?.floor_id ? hass.floors?.[area.floor_id] : null;
      found.set(key, {
        entryId: key,
        name:
          device?.name_by_user || device?.name || entity.original_name || "",
        // Its own name, as the awnings' attributes use it
        title: device?.name || entity.original_name || "",
        area: area?.name || null,
        floor: floor ? { name: floor.name, level: floor.level ?? null } : null,
      });
    }
    const which = role(entity);
    if (which) found.get(key)[which] = entity.entity_id;
  }
  const list = [...found.entries()].map(([key, window]) => ({
    ...window,
    orientation: orientations.get(key) ?? null,
    // Placed on a facade: how far along the house (metres to the right
    // looking out) and the facade's orientation, else null
    along: places.get(key)?.along ?? null,
    facing: places.get(key)?.facing ?? null,
  }));
  return sortAround(list, hass, order);
}

/**
 * Sort windows, areas and awnings ({ name, orientation, facing, along }) the
 * way the sun goes round the house (see windows()), or by name.
 */
export function sortAround(list, hass, order) {
  const latitude = hass.config?.latitude ?? 0;
  const placed = (x) => typeof x.facing === "number" && typeof x.along === "number";
  const position = (x) =>
    placed(x)
      ? sunOrder(x.facing, latitude)
      : typeof x.orientation === "number"
        ? sunOrder(x.orientation, latitude)
        : Infinity;
  // Facing the same way: those placed on a facade first, along the house the
  // way the sun goes (to the right looking out), then the others
  const along = (a, b) => {
    if (placed(a) !== placed(b)) return placed(a) ? -1 : 1;
    if (!placed(a)) return 0;
    return (a.along - b.along) * (latitude < 0 ? -1 : 1);
  };
  const byName = (a, b) => a.name.localeCompare(b.name);
  return [...list].sort((a, b) =>
    order === "name"
      ? byName(a, b)
      : position(a) - position(b) || along(a, b) || byName(a, b)
  );
}

/**
 * The window an entity belongs to (any of its entities, enabled or not), as
 * windows() gives it; null for an entity that isn't a window's (another
 * integration's, a sunshine detector's, or not in the registry).
 */
export function windowOf(entityId, entities, hass) {
  const entity = entities.find((e) => e.entity_id === entityId);
  if (!entity || entity.platform !== DOMAIN) return null;
  if (notWindow(entity)) return null;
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

/** All windows, in the order the sun goes round (as windows gives them). */
let windowsCache = null;
/**
 * The areas of the awnings add-on that have a view, as the window tiles of
 * the Views page take them: name, area, floor, the view (as `view`), and
 * Clear-sky sun on area (as `clearSky`, for the chip and until when).
 * Marked `kind: "area"`; by name.
 */
export async function viewAreas(hass) {
  const entities = await registry(hass);
  return addon(entities, hass)
    .areas.filter((a) => a.entities.view)
    .map((a) => ({
      kind: "area",
      entryId: a.entryId,
      name: a.name,
      title: a.title,
      area: a.area,
      floor: a.floor,
      orientation: null,
      view: a.entities.view,
      clearSky: a.entities.sun,
    }));
}

export async function allWindows(hass) {
  const list = registry(hass);
  if (!windowsCache || windowsCache.list !== list) {
    windowsCache = { list, found: list.then((entities) => windows(entities, hass, "sun")) };
  }
  return windowsCache.found;
}

/**
 * The windows of a card: those of the listed entities (any entity of each
 * window), in that order, or all windows.
 */
export async function cardWindows(hass, entityIds) {
  if (!Array.isArray(entityIds) || !entityIds.length) return allWindows(hass);
  const entities = await registry(hass);
  return entityIds.map((id) => windowOf(id, entities, hass)).filter(Boolean);
}

/**
 * The windows and the areas of the Today page (areas as areaWindow gives
 * them, those with Clear-sky sun on area), in one order: the way the sun
 * goes round the house, or by name.
 */
export function todayItems(entities, hass, order) {
  const areas = addon(entities, hass)
    .areas.filter((a) => a.entities.sun)
    .map(areaWindow);
  return sortAround([...windows(entities, hass, order), ...areas], hass, order);
}

/**
 * The windows and areas of the day card: those of the listed entities (any
 * entity of each window or area), in that order, or all of them.
 */
export async function cardItems(hass, entityIds) {
  const entities = await registry(hass);
  if (!Array.isArray(entityIds) || !entityIds.length) return todayItems(entities, hass, "sun");
  return entityIds
    .map((id) => windowOf(id, entities, hass) ?? areaWindowOf(id, entities, hass))
    .filter(Boolean);
}

/**
 * The sunshine detectors' binary sensors (unique ID "sunshine_<entry>"),
 * enabled and not hidden, each with its device's name.
 */
export async function detectorSensors(hass) {
  const entities = await registry(hass);
  return entities
    .filter(
      (e) =>
        e.platform === DOMAIN &&
        /^sunshine_[^_]+$/.test(e.unique_id) &&
        !e.disabled_by &&
        !e.hidden_by
    )
    .map((e) => {
      const device = hass.devices?.[e.device_id];
      return {
        entity: e.entity_id,
        name: device?.name_by_user || device?.name || e.original_name || "",
      };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
}

const deviceName = (hass, entity) => {
  const device = hass.devices?.[entity.device_id];
  return device?.name_by_user || device?.name || entity.original_name || "";
};

/**
 * The sunshine detectors, by name: each with its config entry, name, binary
 * sensor, Sunshine today, and its sources by name, each with its ID, name
 * and its entities by role (the end of their unique IDs,
 * "sunshine_<entry>_<source>_<role>": sunshine, clear_sky_index,
 * expected_power or expected_illuminance, performance_ratio or lux_factor
 * and saturation, recalibrate, view; the detector's own binary sensor is
 * "sunshine_<entry>", its Sunshine today "sunshine_<entry>_sunshine_today").
 * A source's title is the name the detector's attributes use for it; its
 * name is its device's, which the user may have changed. Only entities that are enabled and not hidden.
 */
export function detectors(entities, hass) {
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
      detector.sources.set(sourceId, { id: sourceId, name: "", title: "", entities: {} });
    }
    const source = detector.sources.get(sourceId);
    source.entities[role.join("_")] = entity.entity_id;
    source.name = source.name || deviceName(hass, entity);
    // The name the detector's attributes use (decided_by, sources): the
    // source's own, which its device has unless the user renamed it
    source.title = source.title || hass.devices?.[entity.device_id]?.name || source.name;
  }
  const byOwnName = (a, b) => a.name.localeCompare(b.name);
  // PV strings first: they can tell for most of the day; then light sensors
  const pv = (source) => (source.entities.expected_power ? 0 : 1);
  const bySource = (a, b) => pv(a) - pv(b) || byOwnName(a, b);
  return [...found.values()]
    .filter((detector) => detector.sensor)
    .map((detector) => ({
      ...detector,
      sources: [...detector.sources.values()].sort(bySource),
    }))
    .sort(byOwnName);
}

// --------------------------------------------------------------------------
// Awnings add-on

/** The roles of an awning's and an area's entities, by domain and translation key. */
const ADDON_ROLES = {
  "sensor.clear_sky_extension": "extension",
  "binary_sensor.clear_sky_awning_needed": "needed",
  "calendar.clear_sky_awning_needed": "calendar",
  "sensor.clear_sky_valance": "valance",
  "select.valance_strategy": "strategy",
  "image.awning_preview": "preview",
  "binary_sensor.clear_sky_sun_on_area": "sun",
  "binary_sensor.sunshine": "sunshine",
  "calendar.clear_sky_sun_on_area": "calendar",
  "sensor.shade_on_area": "shade",
  "number.required_shade": "required",
  "switch.active": "active",
  "image.view": "view",
};

/**
 * The awnings and the areas (unique IDs "awning_<entry>_<key>" and
 * "area_<entry>_<key>"), each with its config entry, its name as its
 * entities' attributes use it (the device's own name), the name to show
 * (the user's, if renamed), its device's area and floor, its entities
 * by role, and where it is along the house (facing, along: from Clear-sky
 * extension's or Clear-sky sun on area's attributes, else null). Only
 * enabled, shown entities. Both in the order of the windows: the way the
 * sun goes round the house, those not placed after the placed ones of their
 * orientation, by name.
 */
export function addon(entities, hass) {
  const found = { awning: new Map(), area: new Map() };
  for (const entity of entities) {
    if (entity.platform !== DOMAIN) continue;
    const kind = ["awning", "area"].find((k) => entity.unique_id.startsWith(`${k}_`));
    if (!kind) continue;
    const key = entity.config_entry_id;
    const device = hass.devices?.[entity.device_id];
    if (!found[kind].has(key)) {
      const area = hass.areas?.[device?.area_id || entity.area_id];
      const floor = area?.floor_id ? hass.floors?.[area.floor_id] : null;
      found[kind].set(key, {
        entryId: key,
        title: device?.name || entity.original_name || "",
        name: device?.name_by_user || device?.name || entity.original_name || "",
        // Its device's area and floor in Home Assistant
        area: area?.name || null,
        floor: floor ? { name: floor.name, level: floor.level ?? null } : null,
        entities: {},
      });
    }
    if (entity.disabled_by || entity.hidden_by) continue;
    const [domain] = entity.entity_id.split(".");
    const which = ADDON_ROLES[`${domain}.${entity.translation_key}`];
    if (which) found[kind].get(key).entities[which] = entity.entity_id;
  }
  // Where it is: the attributes of Clear-sky extension or Clear-sky sun on area
  const placed = (item) => {
    const where = item.entities.extension ?? item.entities.sun;
    const attributes = where ? hass.states?.[where]?.attributes : undefined;
    const known =
      typeof attributes?.facade_orientation === "number" &&
      typeof attributes?.along === "number";
    return {
      ...item,
      facing: known ? attributes.facade_orientation : null,
      along: known ? attributes.along : null,
      orientation: known ? attributes.facade_orientation : null,
    };
  };
  return {
    awnings: sortAround([...found.awning.values()].map(placed), hass, "sun"),
    areas: sortAround([...found.area.values()].map(placed), hass, "sun"),
  };
}

/**
 * An area (as addon() gives it) as a window, for the window and day cards:
 * its Clear-sky sun on area as clearSky, its Sunshine, its view, and its
 * facade's orientation as its orientation. Marked kind: "area".
 */
export function areaWindow(area) {
  return {
    kind: "area",
    entryId: area.entryId,
    name: area.name,
    title: area.title,
    area: area.area,
    floor: area.floor,
    orientation: area.orientation,
    facing: area.facing,
    along: area.along,
    clearSky: area.entities.sun ?? null,
    sunshine: area.entities.sunshine ?? null,
    view: area.entities.view ?? null,
  };
}

/** The area an entity belongs to (any of its own), as areaWindow gives it, or null. */
export function areaWindowOf(entityId, entities, hass) {
  const entity = entities.find((e) => e.entity_id === entityId);
  if (!entity || entity.platform !== DOMAIN || !entity.unique_id?.startsWith("area_")) {
    return null;
  }
  const area = addon(entities, hass).areas.find((a) => a.entryId === entity.config_entry_id);
  return area ? areaWindow(area) : null;
}

/**
 * The awning of an entity (any of its own), with its targets: each window
 * and area it lists (from Clear-sky extension's attributes), as
 * { name, title, kind: "window" | "area", entities } with the window's
 * roles (windows()) or the area's (addon()). null if it isn't an awning's.
 */
export async function findAwning(hass, entityId) {
  const entities = await registry(hass);
  const { awnings, areas } = addon(entities, hass);
  const awning = awnings.find((a) =>
    Object.values(a.entities).includes(entityId) ||
    entities.some(
      (e) => e.entity_id === entityId && e.config_entry_id === a.entryId
    )
  );
  if (!awning) return null;
  return { ...awning, windows: windows(entities, hass, "name"), areas };
}

/**
 * The awning an entity belongs to (any of its own), with the clear-sky sun
 * sensors of its targets: of each window and area its Clear-sky extension
 * lists. { entryId, name, title, preview, clearSky: [entity IDs], sunshine,
 * facing, along }, or null if the entity isn't an awning's: sunshine is its
 * Sunshine (or null), facing and along where it is along the house (as
 * windows() gives them, null if not known). Synchronous, for other
 * dashboards (awningEntities in the strategy).
 */
export function awningOf(entityId, entities, hass) {
  const entity = entities.find((e) => e.entity_id === entityId);
  if (!entity || entity.platform !== DOMAIN || !entity.unique_id?.startsWith("awning_")) {
    return null;
  }
  const key = entity.config_entry_id;
  const { awnings, areas } = addon(entities, hass);
  const awning = awnings.find((a) => a.entryId === key);
  if (!awning) return null;
  const extension = awning.entities.extension
    ? hass.states?.[awning.entities.extension]
    : null;
  const titles = Object.keys(extension?.attributes?.targets ?? {});
  const all = windows(entities, hass, "name");
  const clearSky = titles
    .map(
      (title) =>
        all.find((w) => w.title === title)?.clearSky ??
        areas.find((a) => a.title === title)?.entities.sun
    )
    .filter(Boolean);
  return {
    entryId: awning.entryId,
    name: awning.name,
    title: awning.title,
    preview: awning.entities.preview ?? null,
    clearSky,
    sunshine: awning.entities.sunshine ?? null,
    facing: awning.facing,
    along: awning.along,
  };
}

/** The detector of an entity (its binary sensor, or any other of its own), or null. */
export async function findDetector(hass, entityId) {
  const found = detectors(await registry(hass), hass);
  return (
    found.find(
      (d) =>
        d.sensor === entityId ||
        d.today === entityId ||
        d.sources.some((s) => Object.values(s.entities).includes(entityId))
    ) ?? null
  );
}

/** The source of an entity (any of its own), with its detector, or null. */
export async function findSource(hass, entityId) {
  for (const detector of detectors(await registry(hass), hass)) {
    const source = detector.sources.find((s) =>
      Object.values(s.entities).includes(entityId)
    );
    if (source) return { ...source, detector };
  }
  return null;
}

/** Whether the sun shines into a window: sun, clouds, none or unknown. */
export function sunNow(hass, w) {
  const sunshine = w.sunshine ? hass.states[w.sunshine] : null;
  const clearSky = w.clearSky ? hass.states[w.clearSky] : null;
  const state = (sunshine ?? clearSky)?.state;
  if (state === "on") return "sun";
  if (state !== "off") return "unknown";
  return clearSky?.state === "on" ? "clouds" : "none";
}

/** A window's facing, as "SW 241°", or "" if unknown. */
export function facing(t, orientation) {
  if (typeof orientation !== "number") return "";
  const degrees = ((Math.round(orientation) % 360) + 360) % 360;
  return `${t.card.compass[compassIndex(degrees)]} ${degrees}°`;
}

/** Today's and tomorrow's clear-sky periods of a window. */
export function windowPeriods(hass, w) {
  const attributes = (w.clearSky && hass.states[w.clearSky]?.attributes) || {};
  return {
    today: periods(attributes.periods_today),
    tomorrow: periods(attributes.periods_tomorrow),
    known: Array.isArray(attributes.periods_today),
  };
}

/**
 * Until when the clear-sky sun shines into a window, or when it comes next
 * (with "tomorrow" if it isn't today); "" if that isn't known.
 */
export function whenText(hass, w, t) {
  const time = (at) => {
    const text = formatTime(hass, new Date(at));
    return dayOf(hass, new Date(at)) === dayOf(hass, new Date())
      ? text
      : `${t.card.tomorrow} ${text}`;
  };
  const now = Date.now();
  const { today, tomorrow, known } = windowPeriods(hass, w);
  if (known) {
    const all = [...today, ...tomorrow];
    const current = all.find((p) => p.from <= now && now < p.to);
    const next = all.find((p) => p.from > now);
    if (current) return t.card.until(time(current.to));
    if (next) return t.card.next(time(next.from));
    return t.card.none;
  }
  // Without the periods (a window from before they existed): the sensors
  const until = Date.parse(hass.states[w.until]?.state);
  const next = Date.parse(hass.states[w.next]?.state);
  if (!Number.isNaN(until)) return t.card.until(time(until));
  if (!Number.isNaN(next)) return t.card.next(time(next));
  return "";
}

/** An image entity's picture; its state (when it last changed) makes the browser fetch it again. */
export function imageUrl(image) {
  const url = image.attributes.entity_picture ?? "";
  return `${url}${url.includes("?") ? "&" : "?"}state=${encodeURIComponent(image.state)}`;
}

/** Opens a page of Home Assistant's frontend, as its own links do. */
export function navigate(path) {
  history.pushState(null, "", path);
  fire(window, "location-changed", { replace: false });
}

/**
 * The integration page with the detector highlighted: where its sources are
 * listed, with "Add PV string" and "Add light sensor" (the same link Home
 * Assistant uses after setting up an integration).
 */
export const settingsPath = (entryId) =>
  `/config/integrations/integration/${DOMAIN}#config_entry=${entryId}`;

/**
 * The window of an entity (as windowOf gives it), or the area it belongs to
 * as a window (areaWindow), or null.
 */
export async function findWindow(hass, entityId) {
  const entities = await registry(hass);
  return windowOf(entityId, entities, hass) ?? areaWindowOf(entityId, entities, hass);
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
/**
 * Put new HTML into `node` by changing only what differs from what it
 * shows, so elements that stay (icons, buttons, pictures) aren't made
 * again: while an awning moves, its states and pictures change every
 * second or so, and building the card anew each time makes it flicker.
 * A picture with a new address is loaded aside and takes the old one's
 * place once it's ready, so the card never shows an empty frame.
 */
export function patch(node, html) {
  const fresh = document.createElement("template");
  fresh.innerHTML = html;
  patchChildren(node, fresh.content);
}

function patchChildren(old, fresh) {
  const wanted = [...fresh.childNodes];
  wanted.forEach((want, i) => {
    const have = old.childNodes[i];
    if (!have) old.appendChild(want);
    else if (have.nodeType !== want.nodeType || have.nodeName !== want.nodeName) old.replaceChild(want, have);
    else if (have.nodeType !== Node.ELEMENT_NODE) {
      if (have.nodeValue !== want.nodeValue) have.nodeValue = want.nodeValue;
    } else if (have instanceof HTMLImageElement) {
      patchImage(have, want);
    } else {
      patchAttributes(have, want);
      // A slider's value is a property once it has been moved
      if (have instanceof HTMLInputElement && have.value !== want.value) have.value = want.value;
      // Home Assistant's own elements (ha-icon) fill themselves: only their
      // attributes, unless the new HTML puts something in them (ha-card)
      if (!have.localName.includes("-") || want.hasChildNodes()) patchChildren(have, want);
    }
  });
  while (old.childNodes.length > wanted.length) old.lastChild.remove();
}

function patchAttributes(have, want, skip = "") {
  for (const { name } of [...have.attributes]) {
    if (name !== skip && !want.hasAttribute(name)) have.removeAttribute(name);
  }
  for (const { name, value } of [...want.attributes]) {
    if (name !== skip && have.getAttribute(name) !== value) have.setAttribute(name, value);
  }
}

/** The old picture stays until the new one has loaded; the latest wins. */
function patchImage(have, want) {
  patchAttributes(have, want, "src");
  const src = want.getAttribute("src");
  if (have.getAttribute("src") === src || have._loading === src) return;
  have._loading = src;
  const next = new Image();
  next.onload = next.onerror = () => {
    if (have._loading !== src) return; // a newer one is on its way
    have._loading = null;
    have.setAttribute("src", src);
  };
  next.src = src;
}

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

/** The periods of an attribute ([{start, end}], ISO), as [{from, to}] in ms. */
export function periods(list) {
  return (Array.isArray(list) ? list : [])
    .map((p) => ({ from: Date.parse(p.start), to: Date.parse(p.end) }))
    .filter((p) => p.from < p.to);
}

/** The intervals in which a history list (compressed states) was on, until then. */
export function onIntervals(list, until) {
  const out = [];
  const entries = (list ?? [])
    .map((e) => ({ state: e.s, at: (e.lu ?? e.lc ?? 0) * 1000 }))
    .sort((a, b) => a.at - b.at);
  entries.forEach((e, i) => {
    if (e.state !== "on") return;
    const end = i + 1 < entries.length ? entries[i + 1].at : until;
    if (end > e.at) out.push({ from: e.at, to: end });
  });
  return out;
}

const RAD = Math.PI / 180;

/**
 * Where the sun is at a time (ms), seen from latitude and longitude:
 * { azimuth (degrees from north, clockwise), elevation (degrees) }.
 * NOAA's approximation: good to a fraction of a degree, enough to draw.
 */
export function sunPosition(latitude, longitude, at) {
  const days = at / 86400000 + 2440587.5 - 2451545.0;
  const t = days / 36525;
  const meanLong = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360;
  const meanAnomaly = 357.52911 + t * (35999.05029 - 0.0001537 * t);
  const eccentricity = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);
  const centre =
    Math.sin(meanAnomaly * RAD) * (1.914602 - t * (0.004817 + 0.000014 * t)) +
    Math.sin(2 * meanAnomaly * RAD) * (0.019993 - 0.000101 * t) +
    Math.sin(3 * meanAnomaly * RAD) * 0.000289;
  const omega = 125.04 - 1934.136 * t;
  const apparent = meanLong + centre - 0.00569 - 0.00478 * Math.sin(omega * RAD);
  const obliquity =
    23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60 +
    0.00256 * Math.cos(omega * RAD);
  const declination = Math.asin(Math.sin(obliquity * RAD) * Math.sin(apparent * RAD));
  const y = Math.tan((obliquity / 2) * RAD) ** 2;
  const equation =
    4 / RAD *
    (y * Math.sin(2 * meanLong * RAD) -
      2 * eccentricity * Math.sin(meanAnomaly * RAD) +
      4 * eccentricity * y * Math.sin(meanAnomaly * RAD) * Math.cos(2 * meanLong * RAD) -
      0.5 * y * y * Math.sin(4 * meanLong * RAD) -
      1.25 * eccentricity * eccentricity * Math.sin(2 * meanAnomaly * RAD));
  const minutes = ((at / 60000) % 1440 + 1440) % 1440;
  const solarTime = (((minutes + equation + 4 * longitude) % 1440) + 1440) % 1440;
  const hourAngle = (solarTime / 4 - 180) * RAD;
  const lat = latitude * RAD;
  const cosZenith =
    Math.sin(lat) * Math.sin(declination) +
    Math.cos(lat) * Math.cos(declination) * Math.cos(hourAngle);
  const zenith = Math.acos(Math.min(1, Math.max(-1, cosZenith)));
  const azimuth =
    (Math.atan2(
      Math.sin(hourAngle),
      Math.cos(hourAngle) * Math.sin(lat) - Math.tan(declination) * Math.cos(lat)
    ) / RAD + 180) % 360;
  return { azimuth, elevation: 90 - zenith / RAD };
}

/**
 * How much the air lifts the sun at this true elevation (degrees): half a
 * degree at the horizon, next to nothing high up. NOAA's approximation, as in
 * astral, so that the sum is the elevation the sensors use.
 */
export function refraction(elevation) {
  if (elevation > 85) return 0;
  const tan = Math.tan(elevation * RAD);
  let seconds;
  if (elevation > 5) {
    seconds = 58.1 / tan - 0.07 / tan ** 3 + 0.000086 / tan ** 5;
  } else if (elevation > -0.575) {
    seconds =
      1735 +
      elevation * (-518.2 + elevation * (103.4 + elevation * (-12.79 + elevation * 0.711)));
  } else {
    seconds = -20.774 / tan;
  }
  return seconds / 3600;
}

/** The location of Home Assistant: [latitude, longitude]. */
export function location(hass) {
  return [hass.config?.latitude ?? 0, hass.config?.longitude ?? 0];
}

/**
 * Sunrise and sunset on the day starting at midnight day (ms): { rise, set }
 * in ms, null where the sun doesn't rise or set that day. To the minute.
 */
export function sunTimes(hass, day) {
  const [latitude, longitude] = location(hass);
  const above = (at) => sunPosition(latitude, longitude, at).elevation > -0.833;
  const step = 10 * 60000;
  let rise = null;
  let set = null;
  let was = above(day);
  for (let at = day + step; at <= day + 86400000; at += step) {
    const is = above(at);
    if (is !== was) {
      // To the minute, between the two samples
      let lo = at - step;
      let hi = at;
      while (hi - lo > 60000) {
        const mid = (lo + hi) / 2;
        if (above(mid) === was) lo = mid;
        else hi = mid;
      }
      if (is) rise = rise ?? hi;
      else set = hi;
    }
    was = is;
  }
  return { rise, set };
}

/**
 * The hours a day's bars show: from the full hour before sunrise to the
 * full hour after sunset, or 06:00 to 20:00 if the sun doesn't set or rise.
 * [from, to] in ms.
 */
export function daylight(hass, day) {
  const hour = 3600000;
  const { rise, set } = sunTimes(hass, day);
  if (rise === null || set === null || set <= rise) return [day + 6 * hour, day + 20 * hour];
  return [day + Math.floor((rise - day) / hour) * hour, day + Math.ceil((set - day) / hour) * hour];
}

/** Midnight of the day after midnight day (whatever the clocks do). */
export function nextDay(hass, day) {
  return startOfDay(hass, new Date(day + 36 * 3600000)).getTime();
}

/** Midnight of the day before midnight day. */
export function previousDay(hass, day) {
  return startOfDay(hass, new Date(day - 12 * 3600000)).getTime();
}

/** A day as Today, Yesterday, Tomorrow or a short date ("Mon 8.12."). */
export function dayLabel(hass, t, day) {
  const today = startOfDay(hass).getTime();
  if (day === today) return t.dayCard.today;
  if (day === previousDay(hass, today)) return t.dayCard.yesterday;
  if (day === nextDay(hass, today)) return t.dayCard.tomorrow;
  return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
    weekday: "short",
    day: "numeric",
    month: "numeric",
    timeZone: timeZone(hass),
  }).format(new Date(day + 12 * 3600000));
}

/*
 * The day the cards of a detector show (the detector card and its sources'
 * cards), so they stay in step: midnight in ms, or none for today. Kept for
 * the page's life; each card listens for DAY_EVENT.
 */
const DAY_EVENT = "sun-exposure-detector-day";
const shownDays = new Map();

/** The midnight of the day the cards of a detector show; today unless picked. */
export function shownDay(hass, key) {
  const today = startOfDay(hass).getTime();
  const day = shownDays.get(key);
  return day !== undefined && day < today ? day : today;
}

/** Show another day on the cards of a detector: after a click on dayNav's buttons. */
export function stepDay(hass, key, action) {
  const today = startOfDay(hass).getTime();
  const day = shownDay(hass, key);
  const next = action === "previous" ? previousDay(hass, day) : nextDay(hass, day);
  if (next >= today) shownDays.delete(key);
  else shownDays.set(key, next);
  window.dispatchEvent(new CustomEvent(DAY_EVENT, { detail: { key } }));
}

/** Call handler when the cards of a detector are to show another day; returns the unsubscribe. */
export function onDayShown(key, handler) {
  const listener = (ev) => {
    if (ev.detail?.key === key) handler();
  };
  window.addEventListener(DAY_EVENT, listener);
  return () => window.removeEventListener(DAY_EVENT, listener);
}

/** ‹ Today ›: no day after today, these cards show what was measured. */
export function dayNav(hass, t, day) {
  const d = t.dayCard;
  const today = startOfDay(hass).getTime();
  return `<span class="nav">
    <button data-action="previous" aria-label="${escape(d.previous)}" title="${escape(d.previous)}">
      <ha-icon icon="mdi:chevron-left"></ha-icon></button>
    <span class="day">${escape(dayLabel(hass, t, day))}</span>
    <button data-action="next" aria-label="${escape(d.next)}" title="${escape(d.next)}"
      ${day >= today ? "disabled" : ""}><ha-icon icon="mdi:chevron-right"></ha-icon></button></span>`;
}

/** The style of dayNav. */
export const NAV_STYLE = `
  .nav { display: inline-flex; align-items: center; gap: 2px; }
  .nav button { display: flex; align-items: center; justify-content: center; min-width: 28px;
    height: 28px; padding: 0 4px; border: none; border-radius: 8px; background: none;
    color: var(--primary-text-color); font: inherit; cursor: pointer; }
  .nav button:hover:not(:disabled) {
    background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
  .nav button:disabled { opacity: 0.3; cursor: default; }
  .nav ha-icon { --mdc-icon-size: 20px; }
  .nav .day { font-size: 13px; font-weight: 600; padding: 0 2px; min-width: 4.5em; text-align: center; }
`;

/** The times a history list (compressed states) was unknown or unavailable, as [{from, to}]. */
export function unknownIntervals(list, until) {
  const out = [];
  const entries = (list ?? [])
    .map((e) => ({ state: e.s, at: (e.lu ?? e.lc ?? 0) * 1000 }))
    .sort((a, b) => a.at - b.at);
  entries.forEach((e, i) => {
    if (e.state !== "unknown" && e.state !== "unavailable") return;
    const end = i + 1 < entries.length ? entries[i + 1].at : until;
    if (end > e.at) out.push({ from: e.at, to: end });
  });
  return out;
}

/** One of the eight compass directions, as an index 0 (north) to 7. */
export function compassIndex(degrees) {
  return Math.round((((degrees % 360) + 360) % 360) / 45) % 8;
}

/**
 * The element in the page (through shadow roots) that matches, or null:
 * for the house card, to scroll to a window's card.
 */
export function deepFind(root, match) {
  for (const el of root.querySelectorAll("*")) {
    if (match(el)) return el;
    if (el.shadowRoot) {
      const found = deepFind(el.shadowRoot, match);
      if (found) return found;
    }
  }
  return null;
}

/**
 * The settings of the cards that show several windows: which ones (by
 * default all). Defined once; returns its tag.
 */
export function windowsEditor() {
  const tag = "sun-exposure-windows-editor";
  if (customElements.get(tag)) return tag;
  customElements.define(
    tag,
    class extends HTMLElement {
      setConfig(config) {
        this._config = config;
        this._render();
      }

      set hass(hass) {
        this._hass = hass;
        this._render();
      }

      _render() {
        if (!this._hass || !this._config) return;
        if (!this._form) {
          this._form = document.createElement("ha-form");
          this._form.addEventListener("value-changed", (ev) =>
            fire(this, "config-changed", { config: ev.detail.value })
          );
          this.appendChild(this._form);
        }
        this._form.hass = this._hass;
        this._form.data = this._config;
        this._form.schema = [
          {
            name: "windows",
            selector: {
              entity: { multiple: true, filter: { integration: DOMAIN, domain: "binary_sensor" } },
            },
          },
        ];
        this._form.computeLabel = () => texts(this._hass).windows;
      }
    }
  );
  return tag;
}
