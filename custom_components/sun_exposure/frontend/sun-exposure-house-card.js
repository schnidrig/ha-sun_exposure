/**
 * The house card: the sun around the house, seen from above.
 *
 *   type: custom:sun-exposure-house-card
 *   windows:                 # optional: the windows shown (any entity of
 *     - binary_sensor.living_room_sunshine   # each); by default all
 *   rotation: 61             # optional: where one wall faces (degrees);
 *                            # by default from the windows' facings
 *
 * North is up. The house is a square, turned so that its walls face the
 * way the windows do. The circle is the horizon; today's sun path (closer
 * to the middle the higher the sun), solid where the sun has been and
 * dashed ahead; the sun now. Each window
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
// At most this many windows side by side in a row
const ROW = 6;

/**
 * Where the house's walls face, 0 to 90°: as configured, else the mean of
 * the windows' facings on a quarter turn (a window facing 61° and one
 * facing 151° agree on 61°), else 0.
 */
function houseRotation(config, windows) {
  if (typeof config.rotation === "number") return ((config.rotation % 90) + 90) % 90;
  let x = 0;
  let y = 0;
  for (const w of windows) {
    if (typeof w.orientation !== "number") continue;
    const angle = (w.orientation * 4 * Math.PI) / 180;
    x += Math.cos(angle);
    y += Math.sin(angle);
  }
  if (Math.hypot(x, y) < 1e-6) return 0;
  const mean = (Math.atan2(y, x) * 180) / Math.PI / 4;
  return ((mean % 90) + 90) % 90;
}

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 10px; height: 100%;
    box-sizing: border-box; }
  h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
  svg { display: block; width: 100%; max-width: 380px; align-self: center; }
  .ground { fill: color-mix(in srgb, var(--secondary-text-color) 7%, transparent);
    stroke: var(--divider-color); }
  .compass { font-size: 12px; font-weight: 600; fill: var(--secondary-text-color); }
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
  .label { font-size: 12px; font-weight: 600; fill: var(--primary-text-color); pointer-events: none;
    stroke: var(--card-background-color, #fff); stroke-width: 4px; stroke-linejoin: round; paint-order: stroke; }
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
      // A window's name next to its dot, while pointed at or focused
      const show = (ev) => this._label(ev.target.closest?.(".window"));
      this.shadowRoot.addEventListener("pointerover", show);
      this.shadowRoot.addEventListener("focusin", show);
      this.shadowRoot.addEventListener("pointerout", () => this._label(null));
      this.shadowRoot.addEventListener("focusout", () => this._label(null));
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
        <p class="note">${escape(
          this._windows?.some((w) => w.floor) ? h.noteFloors : h.note
        )}</p>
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

    // The ground (to the horizon) and the compass
    parts.push(`<circle class="ground" cx="${C}" cy="${C}" r="${R}"></circle>`);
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
    const turn = houseRotation(this._config, this._windows);
    parts.push(`<rect class="house" x="${C - HOUSE}" y="${C - HOUSE}" width="${2 * HOUSE}"
      height="${2 * HOUSE}" rx="4" transform="rotate(${turn.toFixed(1)} ${C} ${C})"></rect>`);
    // From the centre to the house's wall, in a direction
    const wall = (azimuth) => {
      const a = ((azimuth - turn) * Math.PI) / 180;
      return HOUSE / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a)));
    };
    // Sorted by the way they face; on a line, in the windows' order (along
    // the house, for windows placed on a facade)
    const facing = this._windows
      .map((w, index) => ({ w, index }))
      .filter(({ w }) => typeof w.orientation === "number")
      .map(({ w, index }) => ({ w, index, azimuth: ((w.orientation % 360) + 360) % 360 }))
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
    // A row per floor, the lowest nearest the house, the same all round;
    // windows without a floor after them
    const floors = [
      ...new Map(
        this._windows.filter((w) => w.floor).map((w) => [w.floor.name, w.floor])
      ).values(),
    ].sort(
      (a, b) =>
        (a.level ?? Infinity) - (b.level ?? Infinity) || a.name.localeCompare(b.name)
    );
    const floorRow = (w) => {
      const index = floors.findIndex((f) => f.name === w.floor?.name);
      return index < 0 ? floors.length : index;
    };
    const dots = [];
    for (const [n, line] of lines.entries()) {
      // The mean way they face, round north too (355° and 3° make 359°)
      const first = line.items[0].azimuth;
      const azimuth =
        (first +
          line.items.reduce((sum, i) => sum + (((i.azimuth - first + 540) % 360) - 180), 0) /
            line.items.length +
          360) %
        360;
      // Side by side in front of the wall, left to right looking out: the
      // windows placed on a facade by where they are along it, then the
      // others in the windows' order. A row takes as many as fit before
      // the next line's; the rest go in rows further out.
      const items = [...line.items].sort((a, b) => {
        const placedA = typeof a.w.along === "number";
        const placedB = typeof b.w.along === "number";
        if (placedA !== placedB) return placedA ? -1 : 1;
        return (placedA ? a.w.along - b.w.along : 0) || a.index - b.index;
      });
      let gap = 360;
      for (const [m, other] of lines.entries()) {
        if (m === n) continue;
        const d = Math.abs(((other.azimuth - azimuth + 540) % 360) - 180);
        gap = Math.min(gap, d);
      }
      // Each floor in its row; one with more than fit takes more rows, and
      // the floors above it move out
      const rows = [];
      let pushed = 0;
      const byFloor = new Map();
      for (const item of items) {
        const row = floorRow(item.w);
        if (!byFloor.has(row)) byFloor.set(row, []);
        byFloor.get(row).push(item);
      }
      for (const row of [...byFloor.keys()].sort((a, b) => a - b)) {
        const group = byFloor.get(row);
        for (let k = 0, at = row + pushed; k < group.length; at++) {
          const r = FIRST + STEP * at;
          const fits = Math.floor((gap * Math.PI * r) / 180 / STEP);
          const count = Math.max(1, Math.min(ROW, fits));
          rows[at] = group.slice(k, k + count);
          k += count;
          if (k < group.length) pushed++;
        }
      }
      const states = items.map((i) => this._state(i.w));
      const [x1, y1] = point(azimuth, wall(azimuth) + 2);
      const [x2, y2] = point(azimuth, FIRST + STEP * (rows.length - 1));
      parts.push(`<line class="ray ${states.includes("sun") ? "sun" : ""}"
        x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"></line>`);
      // To the right looking out
      const [rx, ry] = [Math.cos((azimuth * Math.PI) / 180), Math.sin((azimuth * Math.PI) / 180)];
      rows.forEach((row = [], r) => {
        const [cx, cy] = point(azimuth, FIRST + STEP * r);
        row.forEach((item, j) => {
          const shift = (j - (row.length - 1) / 2) * STEP;
          const x = cx + shift * rx;
          const y = cy + shift * ry;
          const name = item.w.name;
          dots.push(`<g class="window ${this._state(item.w)}" tabindex="0" role="button" data-window="${escape(
            item.w.sunshine || item.w.clearSky
          )}" data-name="${escape(name)}" data-x="${x.toFixed(1)}" data-y="${y.toFixed(1)}"
            aria-label="${escape(name)}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6.5"></circle></g>`);
        });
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
    parts.push(`<text class="label" display="none"></text>`);
    return `<svg viewBox="-12 -12 344 344" role="img" aria-label="${escape(`${t.houseCard.title}${
      label ? ` (${label})` : ""
    }`)}">${parts.join("")}</svg>`;
  }

  /** Show a window's name above its dot (dot: its .window group), or hide it. */
  _label(dot) {
    const label = this.shadowRoot?.querySelector(".label");
    if (!label) return;
    if (!dot?.dataset?.name) {
      label.setAttribute("display", "none");
      return;
    }
    const x = Number(dot.dataset.x);
    const y = Number(dot.dataset.y);
    label.textContent = dot.dataset.name;
    // Kept inside the drawing: from the left or right edge near them
    const anchor = x < 70 ? "start" : x > 250 ? "end" : "middle";
    label.setAttribute("text-anchor", anchor);
    label.setAttribute("x", (anchor === "start" ? x - 6 : anchor === "end" ? x + 6 : x).toFixed(1));
    label.setAttribute("y", (y - 11).toFixed(1));
    label.removeAttribute("display");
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
