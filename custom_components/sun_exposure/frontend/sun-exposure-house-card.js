/**
 * The house card: the sun around the house, seen from above.
 *
 *   type: custom:sun-exposure-house-card
 *   windows:                 # optional: the windows shown (any entity of
 *     - binary_sensor.living_room_sunshine   # each); by default all
 *
 * North is up. Rings for 0°, 30° and 60° elevation; today's sun path,
 * solid where the sun has been and dashed ahead; the sun now. Each window
 * is a dot in the direction it faces: amber while the sun shines in,
 * dashed while the clear sky would bring sun but clouds don't, grey
 * otherwise. Windows facing the same way line up outwards. A tap on a dot
 * scrolls to that window's card on the page, or opens its details.
 *
 * The path is computed for Home Assistant's location; the sun now comes
 * from sun.sun (sun-exposure-common.js).
 */

const VERSION = new URL(import.meta.url).search;
const {
  cardWindows,
  deepFind,
  escape,
  fire,
  formatTime,
  location,
  startOfDay,
  sunPosition,
  sunTimes,
  texts,
  windowsEditor,
} = await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-house-card";
const SUN = "#f59e0b";
const TICK = 60 * 1000;

// The drawing: 320 × 320, the horizon a circle of R round the centre
const C = 160;
const R = 128;
// The house in the middle, and the first window dot
const HOUSE = 26;
const FIRST = 46;
const STEP = 15;
// Windows this close (degrees) share a line
const SAME = 8;

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 10px; height: 100%;
    box-sizing: border-box; }
  h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
  svg { display: block; width: 100%; max-width: 380px; align-self: center; }
  .ground { fill: color-mix(in srgb, var(--secondary-text-color) 7%, transparent);
    stroke: var(--divider-color); }
  .ring { fill: none; stroke: var(--divider-color); stroke-dasharray: 3 4; }
  .compass { font-size: 12px; font-weight: 600; fill: var(--secondary-text-color); }
  .degrees { font-size: 9px; fill: var(--secondary-text-color); }
  .house { fill: var(--card-background-color, #fff); stroke: var(--secondary-text-color); stroke-width: 1.5; }
  .path { fill: none; stroke: ${SUN}; stroke-linecap: round; }
  .path.ahead { stroke-dasharray: 4 5; opacity: 0.75; }
  .sun { fill: ${SUN}; stroke: var(--card-background-color, #fff); stroke-width: 3; }
  .ray { stroke: var(--divider-color); stroke-width: 2; }
  .ray.sun { stroke: ${SUN}; }
  .window { cursor: pointer; }
  .window circle { stroke-width: 2; }
  .window.sun circle { fill: ${SUN}; stroke: #b45309; }
  .window.clouds circle { fill: var(--card-background-color, #fff); stroke: #d97706; stroke-dasharray: 3 2; }
  .window.none circle { fill: var(--card-background-color, #fff); stroke: var(--secondary-text-color); opacity: 0.8; }
  .window:focus-visible circle { stroke: var(--primary-color); stroke-width: 3; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 12px; color: var(--secondary-text-color); }
  .legend span { display: flex; align-items: center; gap: 6px; }
  .dot { width: 10px; height: 10px; border-radius: 50%; border: 2px solid; box-sizing: border-box; }
  .dot.sun { background: ${SUN}; border-color: #b45309; }
  .dot.clouds { border-style: dashed; border-color: #d97706; }
  .dot.none { border-color: var(--secondary-text-color); }
  .note { margin: 0; font-size: 12px; color: var(--secondary-text-color); }
`;

/** A point in the drawing: azimuth (clockwise from north) and radius. */
const point = (azimuth, radius) => [
  C + radius * Math.sin(azimuth * (Math.PI / 180)),
  C - radius * Math.cos(azimuth * (Math.PI / 180)),
];

/** The radius of an elevation: the horizon at R, overhead in the centre. */
const radius = (elevation) => R * (1 - Math.max(0, elevation) / 90);

class SunExposureHouseCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigElement() {
    return document.createElement(windowsEditor());
  }

  setConfig(config) {
    this._config = config || {};
    this._windows = undefined;
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._windows === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback() {
    this._tick = setInterval(() => {
      this._seen = null;
      this._render();
    }, TICK);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
  }

  async _find() {
    this._finding = true;
    try {
      this._windows = await cardWindows(this._hass, this._config.windows);
    } catch (err) {
      console.error(`${CARD}: finding the windows failed`, err);
      this._windows = [];
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  _states() {
    return [
      "sun.sun",
      ...(this._windows || []).flatMap((w) => [w.sunshine, w.clearSky]),
    ].map((entity) => (entity ? this._hass.states[entity] : null));
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._open(ev));
      this.shadowRoot.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          this._open(ev);
        }
      });
    }
    const states = this._states();
    if (
      this._seen &&
      this._seen.language === this._hass.language &&
      this._seen.windows === this._windows &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = { language: this._hass.language, windows: this._windows, states };
    const t = texts(this._hass);
    const h = t.houseCard;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <ha-card>
        <h2>${escape(h.title)}</h2>
        ${this._windows ? this._drawing(t) : ""}
        <div class="legend">
          <span><span class="dot sun"></span>${escape(h.sunIn)}</span>
          <span><span class="dot clouds"></span>${escape(h.clouds)}</span>
          <span><span class="dot none"></span>${escape(h.noSun)}</span>
        </div>
        <p class="note">${escape(h.note)}</p>
      </ha-card>`;
  }

  /** Sun, clouds or none, as on the window card. */
  _state(w) {
    const sunshine = w.sunshine ? this._hass.states[w.sunshine] : null;
    const clearSky = w.clearSky ? this._hass.states[w.clearSky] : null;
    const state = (sunshine ?? clearSky)?.state;
    if (state === "on") return "sun";
    return state === "off" && clearSky?.state === "on" ? "clouds" : "none";
  }

  _drawing(t) {
    const hass = this._hass;
    const now = Date.now();
    const [latitude, longitude] = location(hass);
    const parts = [];

    // The ground, the rings and the compass
    parts.push(`<circle class="ground" cx="${C}" cy="${C}" r="${R}"></circle>`);
    for (const elevation of [30, 60]) {
      const r = radius(elevation);
      parts.push(`<circle class="ring" cx="${C}" cy="${C}" r="${r}"></circle>
        <text class="degrees" x="${C + 3}" y="${C - r - 3}">${elevation}°</text>`);
    }
    t.card.compass.forEach((label, i) => {
      if (i % 2) return;
      const [x, y] = point(i * 45, R + 14);
      parts.push(`<text class="compass" x="${x}" y="${y + 4}" text-anchor="middle">${escape(label)}</text>`);
    });

    // Today's path: solid behind, dashed ahead
    const day = startOfDay(hass).getTime();
    const { rise, set } = sunTimes(hass, day);
    if (rise !== null && set !== null && set > rise) {
      const line = (from, to) => {
        const points = [];
        for (let at = from; at <= to; at += 5 * 60000) {
          const p = sunPosition(latitude, longitude, at);
          points.push(point(p.azimuth, radius(p.elevation)));
        }
        const last = sunPosition(latitude, longitude, to);
        points.push(point(last.azimuth, radius(last.elevation)));
        return points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");
      };
      const split = Math.min(Math.max(now, rise), set);
      if (split > rise) parts.push(`<path class="path" stroke-width="3" d="${line(rise, split)}"></path>`);
      if (split < set) parts.push(`<path class="path ahead" stroke-width="2" d="${line(split, set)}"></path>`);
    }

    // The house and the windows, those facing the same way in a line
    parts.push(`<rect class="house" x="${C - HOUSE}" y="${C - HOUSE}" width="${2 * HOUSE}"
      height="${2 * HOUSE}" rx="4"></rect>`);
    const facing = this._windows
      .filter((w) => typeof w.orientation === "number")
      .map((w) => ({ w, azimuth: ((w.orientation % 360) + 360) % 360 }))
      .sort((a, b) => a.azimuth - b.azimuth);
    const lines = [];
    for (const item of facing) {
      const last = lines[lines.length - 1];
      if (last && item.azimuth - last.azimuth <= SAME) last.items.push(item);
      else lines.push({ azimuth: item.azimuth, items: [item] });
    }
    // The first and last line may meet across north
    if (lines.length > 1 && lines[0].azimuth + 360 - lines[lines.length - 1].azimuth <= SAME) {
      lines[lines.length - 1].items.push(...lines.shift().items);
    }
    const dots = [];
    for (const line of lines) {
      const azimuth = line.items.reduce((sum, i) => sum + i.azimuth, 0) / line.items.length;
      const states = line.items.map((i) => this._state(i.w));
      const [x1, y1] = point(azimuth, HOUSE + 2);
      const [x2, y2] = point(azimuth, FIRST + STEP * (line.items.length - 1));
      parts.push(`<line class="ray ${states.includes("sun") ? "sun" : ""}"
        x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"></line>`);
      line.items.forEach((item, k) => {
        const [x, y] = point(azimuth, FIRST + STEP * k);
        const name = item.w.name;
        dots.push(`<g class="window ${states[k]}" tabindex="0" role="button" data-window="${escape(
          item.w.sunshine || item.w.clearSky
        )}" aria-label="${escape(name)}"><title>${escape(name)}</title>
          <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6.5"></circle></g>`);
      });
    }
    parts.push(...dots);

    // The sun now (from sun.sun)
    const sun = hass.states["sun.sun"]?.attributes;
    const position =
      typeof sun?.elevation === "number" && typeof sun?.azimuth === "number"
        ? { elevation: sun.elevation, azimuth: sun.azimuth }
        : sunPosition(latitude, longitude, now);
    let label = "";
    if (position.elevation > 0) {
      const [x, y] = point(position.azimuth, radius(position.elevation));
      parts.push(`<circle class="sun" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="11"></circle>`);
      label = `${formatTime(hass, new Date(now))}: ${Math.round(position.azimuth)}°, ${Math.round(
        position.elevation
      )}°`;
    }
    return `<svg viewBox="-12 -12 344 344" role="img" aria-label="${escape(`${t.houseCard.title}${
      label ? ` (${label})` : ""
    }`)}">${parts.join("")}</svg>`;
  }

  /** A window's dot: scroll to its card on the page, else open its details. */
  _open(ev) {
    const entity = ev.target.closest?.("[data-window]")?.dataset.window;
    if (!entity) return;
    const card = deepFind(
      document,
      (el) =>
        el.localName === "sun-exposure-window-card" &&
        el._window &&
        (el._window.sunshine || el._window.clearSky) === entity
    );
    if (card) {
      card.scrollIntoView({ behavior: "smooth", block: "center" });
      card.animate?.(
        [{ outline: `3px solid ${SUN}`, outlineOffset: "2px", borderRadius: "14px" }, { outline: "3px solid transparent" }],
        { duration: 1600 }
      );
    } else {
      fire(this, "hass-more-info", { entityId: entity });
    }
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureHouseCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.houseCard.pickerName,
    description: t.houseCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
