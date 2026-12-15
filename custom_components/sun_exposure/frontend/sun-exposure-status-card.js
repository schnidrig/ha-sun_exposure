/**
 * The status card: the sun now, in one row of chips.
 *
 *   type: custom:sun-exposure-status-card
 *   windows:                 # optional: the windows counted (any entity of
 *     - binary_sensor.living_room_sunshine   # each); by default all
 *
 * Where the sun is (how high, in which direction), today's sunrise and
 * sunset (after sunset, tomorrow's sunrise), each sunshine detector's
 * verdict, and in how many of the windows the sun shines now. A tap on a
 * detector opens its details. The sun's position, sunrise and sunset are
 * computed for Home Assistant's location (sun-exposure-common.js): sun.sun is
 * minutes old, and the position is there to be read off when measuring.
 */

const VERSION = new URL(import.meta.url).search;
const {
  cardWindows,
  compassIndex,
  detectorSensors,
  escape,
  fire,
  formatTime,
  location,
  nextDay,
  refraction,
  startOfDay,
  sunPosition,
  sunTimes,
  texts,
  windowsEditor,
} = await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-status-card";
const SUN = "#f59e0b";
// How often the sun is looked at again: it moves a tenth of a degree in 10 to
// 30 seconds
const TICK = 10 * 1000;

const STYLE = `
  :host { display: block; }
  ha-card { padding: 12px 16px; }
  .bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .chip { display: flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px;
    border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color);
    font: inherit; font-size: 13px; }
  .chip ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .chip.sun { background: ${SUN}; border-color: ${SUN}; color: #1f2328; font-weight: 600; }
  .chip.sun ha-icon { color: #1f2328; }
  .chip.muted { color: var(--secondary-text-color); }
  button.chip { cursor: pointer; }
  button.chip:active { filter: brightness(0.92); }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

class SunExposureStatusCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigElement() {
    return document.createElement(windowsEditor());
  }

  setConfig(config) {
    this._config = config || {};
    this._found = undefined;
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._found === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 1;
  }

  getGridOptions() {
    return { columns: "full" };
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
      const [windows, detectors] = await Promise.all([
        cardWindows(this._hass, this._config.windows),
        detectorSensors(this._hass),
      ]);
      this._found = { windows, detectors };
    } catch (err) {
      console.error(`${CARD}: finding the windows failed`, err);
      this._found = { windows: [], detectors: [] };
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  _states() {
    const f = this._found;
    if (!f) return [];
    return [
      ...f.detectors.map((d) => d.entity),
      ...f.windows.map((w) => w.sunshine || w.clearSky),
    ].map((entity) => this._hass.states[entity]);
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => {
        const entity = ev.target.closest?.("[data-entity]")?.dataset.entity;
        if (entity) fire(this, "hass-more-info", { entityId: entity });
      });
    }
    const states = this._states();
    if (
      this._seen &&
      this._seen.language === this._hass.language &&
      this._seen.found === this._found &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = { language: this._hass.language, found: this._found, states };
    const t = texts(this._hass);
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <ha-card><div class="bar">${this._found ? this._chips(t) : ""}</div></ha-card>`;
  }

  _chips(t) {
    const hass = this._hass;
    const s = t.statusCard;
    const chips = [];

    // The sun now
    const now = Date.now();
    const { azimuth, elevation: geometric } = sunPosition(...location(hass), now);
    const elevation = geometric + refraction(geometric);
    if (elevation > 0) {
      const degrees = (value) =>
        value.toLocaleString(hass.locale?.language || hass.language, {
          minimumFractionDigits: 1,
          maximumFractionDigits: 1,
        });
      const text = s.sunHigh(
        degrees(elevation),
        s.directions[compassIndex(azimuth)],
        degrees(azimuth)
      );
      chips.push(`<span class="chip"><ha-icon icon="mdi:weather-sunny"></ha-icon>${escape(text)}</span>`);
    } else {
      chips.push(`<span class="chip muted"><ha-icon icon="mdi:weather-night"></ha-icon>${escape(s.sunDown)}</span>`);
    }

    // Sunrise and sunset: today's, or after sunset tomorrow's sunrise
    const today = startOfDay(hass).getTime();
    const times = sunTimes(hass, today);
    const time = (at) => formatTime(hass, new Date(at));
    if (times.set !== null && now > times.set) {
      const tomorrow = sunTimes(hass, nextDay(hass, today));
      if (tomorrow.rise !== null) {
        chips.push(`<span class="chip muted"><ha-icon icon="mdi:weather-sunset-up"></ha-icon>${escape(
          s.riseTomorrow(time(tomorrow.rise))
        )}</span>`);
      }
    } else if (times.rise !== null && times.set !== null) {
      chips.push(`<span class="chip muted"><ha-icon icon="mdi:weather-sunset"></ha-icon>${escape(
        s.riseSet(time(times.rise), time(times.set))
      )}</span>`);
    }

    // The detectors
    for (const detector of this._found.detectors) {
      const state = hass.states[detector.entity]?.state;
      const verdict = state === "on" ? s.sunny : state === "off" ? s.notSunny : s.unknown;
      chips.push(`<button class="chip ${state === "on" ? "sun" : ""}" data-entity="${escape(detector.entity)}">
        <ha-icon icon="${state === "on" ? "mdi:white-balance-sunny" : "mdi:weather-cloudy"}"></ha-icon>
        ${escape(`${detector.name}: ${verdict}`)}</button>`);
    }

    // In how many windows the sun shines
    const windows = this._found.windows;
    if (windows.length) {
      const count = windows.filter((w) => hass.states[w.sunshine || w.clearSky]?.state === "on").length;
      chips.push(`<span class="chip ${count ? "sun" : ""}"><ha-icon icon="mdi:window-open-variant"></ha-icon>${escape(
        s.shining(count, windows.length)
      )}</span>`);
    }
    return chips.join("");
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureStatusCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.statusCard.pickerName,
    description: t.statusCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
