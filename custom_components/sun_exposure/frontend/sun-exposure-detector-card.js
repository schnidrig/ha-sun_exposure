/**
 * Lovelace card: one sunshine detector.
 *
 *   type: custom:sun-exposure-detector-card
 *   detector: binary_sensor.sunshine   # the detector's binary sensor
 *
 * Shows whether the detector sees sunshine and who decided: the source and
 * its clear-sky index against its threshold, or the fallback sensor; a day,
 * today or an earlier one picked with ‹ ›: when it saw sunshine, and how long
 * of how long the sun was above the horizon; the fallback sensors; the windows whose Sunshine follows it (lit while the
 * sun shines in); and, for administrators, a link to its sources and
 * settings. The sources have cards of their own
 * (sun-exposure-source-card.js); they show the day this card shows.
 */

const VERSION = new URL(import.meta.url).search;
const {
  DOMAIN,
  NAV_STYLE,
  allWindows,
  dayNav,
  daylight,
  escape,
  findDetector,
  fire,
  formatTime,
  navigate,
  nextDay,
  onDayShown,
  onIntervals,
  settingsPath,
  shownDay,
  startOfDay,
  stepDay,
  sunTimes,
  texts,
  unknownIntervals,
} = await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-detector-card";
const SUN = "#f59e0b";
const TICK = 60 * 1000;
const REFRESH = 5 * 60 * 1000;
const THROTTLE = 20 * 1000;

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; container-type: inline-size; }
  .body { display: flex; flex-direction: column; gap: 14px; }
  .side { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  /* Across a wide page: the verdict on the left, fallbacks and windows on the right */
  @container (min-width: 720px) {
    .body { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 32px; align-items: start; }
  }
  .head { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .name { min-width: 0; padding: 0; border: none; background: none; font: inherit;
    font-size: 16px; font-weight: 600; color: var(--primary-text-color); text-align: left;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; }
  .chip { flex: none; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600;
    white-space: nowrap; border: none; font-family: inherit; cursor: pointer;
    color: var(--secondary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .head .chip { margin-left: auto; }
  .chip.on { background: ${SUN}; color: #1f2328; }
  .why { margin: -6px 0 0; font-size: 13px; color: var(--secondary-text-color); }
  .why strong { color: var(--primary-text-color); font-weight: 600; }
  .figures { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; }
  .figure { padding: 8px 10px; border-radius: 8px; border: none; font: inherit; text-align: left;
    color: var(--primary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 7%, transparent); }
  button.figure { cursor: pointer; }
  .figure .label { font-size: 11px; color: var(--secondary-text-color); }
  .figure .value { font-size: 15px; font-weight: 600; }
  .part { display: flex; flex-direction: column; gap: 6px; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 8px;
    flex-wrap: wrap; margin-left: -4px; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px;
    color: var(--secondary-text-color); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend .seg { position: static; width: 18px; height: 10px; border-radius: 3px; }
  .bar { height: 22px; position: relative; border-radius: 6px; overflow: hidden;
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .seg { position: absolute; top: 0; bottom: 0; }
  .seg.sun { background: ${SUN}; }
  .seg.unknown { background: repeating-linear-gradient(135deg,
    color-mix(in srgb, var(--secondary-text-color) 30%, transparent) 0 4px, transparent 4px 7px); }
  .now { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--primary-text-color); }
  .ticks { position: relative; height: 14px; font-size: 11px; color: var(--secondary-text-color); }
  .ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  ${NAV_STYLE}
  .title { font-size: 13px; font-weight: 600; }
  .note { padding: 8px 10px; border-radius: 8px; border: 1px dashed var(--divider-color);
    font-size: 13px; color: var(--secondary-text-color); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .link { align-self: flex-start; padding: 0; border: none; background: none; font: inherit;
    font-size: 13px; color: var(--primary-color); cursor: pointer; }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

const usable = (state) => state && !["unknown", "unavailable"].includes(state.state);

class SunExposureDetectorCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  /** The first detector there is, for the card picker's preview. */
  static getStubConfig(hass) {
    const entity = Object.values(hass.entities || {}).find(
      (e) =>
        e.platform === DOMAIN &&
        e.entity_id.startsWith("binary_sensor.") &&
        e.translation_key === "sunshine" &&
        !Object.values(hass.entities).some(
          (other) => other.device_id === e.device_id && other.translation_key === "clear_sky_sun"
        )
    );
    return { detector: entity?.entity_id ?? "" };
  }

  setConfig(config) {
    if (!config?.detector) throw new Error("detector: the detector's binary sensor is required");
    this._config = config;
    this._detector = undefined;
    this._render();
  }

  set hass(hass) {
    const sensor = this._detector?.sensor;
    const changed = this._hass && sensor && hass.states[sensor] !== this._hass.states[sensor];
    this._hass = hass;
    if (this._detector === undefined && !this._finding) this._find();
    if (changed && this._isToday()) this._load();
    this._render();
  }

  connectedCallback() {
    this._tick = setInterval(() => {
      this._seen = null;
      this._render();
      if (this._isToday() && Date.now() - (this._loaded ?? 0) >= REFRESH) this._load(true);
    }, TICK);
    this._listen();
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._unlisten?.();
    this._unlisten = null;
  }

  /** Follow the day its source cards pick. */
  _listen() {
    this._unlisten?.();
    this._unlisten = null;
    const key = this._detector?.entryId;
    if (!key || !this.isConnected) return;
    this._unlisten = onDayShown(key, () => {
      this._seen = null;
      this._render();
      this._load(true);
    });
  }

  /** The midnight of the day shown. */
  _day() {
    return shownDay(this._hass, this._detector?.entryId);
  }

  _isToday() {
    return this._hass && this._day() === startOfDay(this._hass).getTime();
  }

  /** When the detector saw sunshine on the day shown, and when it was unknown. */
  async _load(force = false) {
    const hass = this._hass;
    const d = this._detector;
    if (!hass || !d) return;
    const now = Date.now();
    if (!force && now - (this._loaded ?? 0) < THROTTLE) return;
    this._loaded = now;
    const day = this._day();
    const end = Math.min(nextDay(hass, day), now);
    let history = null;
    try {
      const result = await hass.callWS({
        type: "history/history_during_period",
        start_time: new Date(day).toISOString(),
        end_time: new Date(end).toISOString(),
        entity_ids: [d.sensor],
        minimal_response: true,
        no_attributes: true,
        significant_changes_only: false,
      });
      const list = result?.[d.sensor] ?? [];
      history = list.length
        ? { day, end, sun: onIntervals(list, end), unknown: unknownIntervals(list, end) }
        : { day, end, empty: true };
    } catch (err) {
      console.error(`${CARD}: the history of ${d.sensor} failed`, err);
    }
    // A later click may have picked another day meanwhile
    if (day !== this._day()) return;
    this._history = history;
    this._seen = null;
    this._render();
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  async _find() {
    this._finding = true;
    try {
      this._detector = await findDetector(this._hass, this._config.detector);
      this._windows = await allWindows(this._hass);
    } catch (err) {
      console.error(`${CARD}: finding ${this._config.detector} failed`, err);
      this._detector = null;
    }
    this._finding = false;
    this._seen = null;
    this._listen();
    this._render();
    this._load(true);
  }

  /** The states this card shows: it renders again only when one changes. */
  _states() {
    const d = this._detector;
    if (!d) return [];
    const states = this._hass.states;
    return [
      d.sensor,
      d.today,
      ...d.sources.map((s) => s.entities.clear_sky_index),
      ...d.sources.map((s) => s.entities.sunshine),
      ...(states[d.sensor]?.attributes.fallback ?? []),
      ...this._following().map((w) => w.sunshine),
    ].map((entity) => (entity ? states[entity] : null));
  }

  /** The windows whose Sunshine follows this detector. */
  _following() {
    const sensor = this._detector?.sensor;
    return (this._windows ?? []).filter(
      (w) => w.sunshine && this._hass.states[w.sunshine]?.attributes.sunshine === sensor
    );
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card></ha-card>`;
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    }
    const states = this._states();
    const key = [
      this._hass.language,
      this._detector,
      this._windows,
      this._hass.user?.is_admin,
      this._history,
      this._detector ? this._day() : null,
    ];
    if (
      this._seen &&
      this._seen.key.every((k, i) => k === key[i]) &&
      this._seen.states.length === states.length &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = { key, states };
    const t = texts(this._hass);
    const card = this.shadowRoot.querySelector("ha-card");
    if (this._detector === undefined) {
      card.innerHTML = "";
      return;
    }
    if (!this._detector) {
      card.innerHTML = `<div class="warning">${escape(t.detectorCard.notADetector)}</div>`;
      return;
    }
    const link = this._hass.user?.is_admin
      ? `<button class="link" data-action="settings">${escape(t.detectorCard.settings)} ›</button>`
      : "";
    card.innerHTML = `<div class="body">
      <div class="side">${this._head(t) + this._why(t) + this._dayPart(t)}</div>
      <div class="side">${this._fallback(t) + this._windowsPart(t) + link}</div></div>`;
  }

  _head(t) {
    const d = this._detector;
    const state = this._hass.states[d.sensor]?.state;
    const c = t.detectorCard;
    const label = state === "on" ? c.sunny : state === "off" ? c.notSunny : c.unknown;
    return `<div class="head"><button class="name" data-action="more-info"
      data-entity="${escape(d.sensor)}">${escape(this._config.name || d.name)}</button>
      <button class="chip ${state === "on" ? "on" : ""}" data-action="more-info"
        data-entity="${escape(d.sensor)}">${escape(label)}</button></div>`;
  }

  /** Who decided: the sources, with their index against the threshold; or the fallback. */
  _why(t) {
    const hass = this._hass;
    const d = this._detector;
    const attributes = hass.states[d.sensor]?.attributes ?? {};
    const c = t.detectorCard;
    const decided = Array.isArray(attributes.decided_by) ? attributes.decided_by : [];
    const fallback = attributes.fallback ?? [];
    if (decided.length && fallback.includes(decided[0])) {
      const state = hass.states[decided[0]];
      return `<p class="why">${escape(c.byFallback(state?.attributes.friendly_name ?? decided[0]))}</p>`;
    }
    if (decided.length) {
      const parts = decided.map((name) => {
        const source = d.sources.find((s) => s.title === name);
        const shown = source?.name || name;
        const index = source && hass.states[source.entities.clear_sky_index];
        const own = source && hass.states[source.entities.sunshine]?.attributes;
        if (!usable(index) || !own || own.on_index === undefined) {
          return `<strong>${escape(shown)}</strong>`;
        }
        const rule = c.rule(
          hass.formatEntityState(index),
          `${own.on_index} %`,
          own.on_delay,
          `${own.off_index} %`,
          own.off_delay
        );
        return `<strong>${escape(shown)}</strong>: ${escape(rule)}`;
      });
      return `<p class="why">${escape(c.decidedBy)} ${parts.join("; ")}.</p>`;
    }
    // Nobody could tell: why not, per source
    const sources = attributes.sources ?? {};
    const why = Object.entries(sources)
      .filter(([, s]) => s?.limitation)
      .map(([name, s]) => `${escape(d.sources.find((x) => x.title === name)?.name || name)} (${escape(t.sourceCard.limitations[s.limitation] ?? s.limitation)})`);
    return `<p class="why">${escape(c.noneCanTell)}${why.length ? `: ${why.join(", ")}` : ""}.</p>`;
  }

  /**
   * The day shown, ‹ Today ›: a lane from the hour before sunrise to the hour
   * after sunset, lit while the detector saw sunshine; then how long that
   * was, of how long the sun was above the horizon.
   */
  _dayPart(t) {
    const hass = this._hass;
    const c = t.detectorCard;
    const day = this._day();
    const today = startOfDay(hass).getTime();
    const h = this._history?.day === day ? this._history : null;
    const head = `<div class="row">${dayNav(hass, t, day)}<div class="legend">
      <span><span class="seg sun"></span>${escape(c.sunshine)}</span>
      <span><span class="seg unknown"></span>${escape(c.unknownLegend)}</span></div></div>`;
    if (h?.empty) return `<div class="part">${head}<div class="note">${escape(c.noHistory)}</div></div>`;
    const now = Date.now();
    const [from, to] = daylight(hass, day);
    const pct = (at) => ((Math.min(Math.max(at, from), to) - from) / (to - from)) * 100;
    const segs = (list, kind) =>
      (list ?? [])
        .filter((p) => p.to > from && p.from < to)
        .map((p) => `<div class="seg ${kind}" style="left: ${pct(p.from)}%; width: ${pct(p.to) - pct(p.from)}%"></div>`)
        .join("");
    const nowLine =
      day === today && now > from && now < to ? `<div class="now" style="left: ${pct(now)}%"></div>` : "";
    const step = (to - from) / 3600000 > 12 ? 3 : 2;
    const ticks = [];
    for (let at = from; at <= to; at += step * 3600000) {
      const left = pct(at);
      if (left > 3 && left < 97) {
        ticks.push(`<span style="left: ${left}%">${escape(formatTime(hass, new Date(at)))}</span>`);
      }
    }
    const lane = `<div class="bar" role="img" aria-label="${escape(c.sunshine)}">${
      h ? segs(h.unknown, "unknown") + segs(h.sun, "sun") : ""
    }${nowLine}</div><div class="ticks">${ticks.join("")}</div>`;
    return `<div class="part">${head}${lane}${this._figures(t, day, h)}</div>`;
  }

  /** How long the detector saw sunshine on the day, and how long the sun was above the horizon. */
  _figures(t, day, h) {
    const hass = this._hass;
    const d = this._detector;
    const c = t.detectorCard;
    const language = hass.locale?.language || hass.language;
    const hours = (ms) =>
      `${(ms / 3600000).toLocaleString(language, { maximumFractionDigits: 1 })} h`;
    const figures = [];
    // Today the detector's own sensor says; an earlier day, its history
    const today = d.today ? hass.states[d.today] : null;
    if (day === startOfDay(hass).getTime() && usable(today)) {
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(d.today)}">
        <div class="label">${escape(c.sunshine)}</div>
        <div class="value">${escape(hass.formatEntityState(today))}</div></button>`);
    } else if (h) {
      const shone = h.sun.reduce((sum, p) => sum + (p.to - p.from), 0);
      figures.push(`<div class="figure"><div class="label">${escape(c.sunshine)}</div>
        <div class="value">${escape(hours(shone))}</div></div>`);
    }
    const { rise, set } = sunTimes(hass, day);
    if (rise && set && set > rise) {
      figures.push(`<div class="figure"><div class="label">${escape(c.daylight)}</div>
        <div class="value">${escape(hours(Math.round((set - rise) / 60000) * 60000))}</div></div>`);
    }
    return figures.length ? `<div class="figures">${figures.join("")}</div>` : "";
  }

  /** The fallback sensors, in their order, with their state. */
  _fallback(t) {
    const hass = this._hass;
    const c = t.detectorCard;
    const fallback = hass.states[this._detector.sensor]?.attributes.fallback ?? [];
    const body = fallback.length
      ? `<div class="warning">${escape(c.fallbackOrder)}</div><div class="chips">${fallback
          .map((entity) => {
            const state = hass.states[entity];
            const name = state?.attributes.friendly_name ?? entity;
            const value = state ? hass.formatEntityState(state) : "";
            return `<button class="chip ${state?.state === "on" ? "on" : ""}" data-action="more-info"
              data-entity="${escape(entity)}">${escape(name)}${value ? `: ${escape(value)}` : ""}</button>`;
          })
          .join("")}</div>`
      : `<div class="note">${escape(c.noFallback)}</div>`;
    return `<div class="part"><div class="title">${escape(c.fallback)}</div>${body}</div>`;
  }

  /** The windows that follow it, lit while the sun shines in. */
  _windowsPart(t) {
    const c = t.detectorCard;
    const following = this._following();
    const body = following.length
      ? `<div class="chips">${following
          .map((w) => {
            const on = this._hass.states[w.sunshine]?.state === "on";
            return `<button class="chip ${on ? "on" : ""}" data-action="more-info"
              data-entity="${escape(w.sunshine)}">${escape(w.name)}</button>`;
          })
          .join("")}</div>`
      : `<div class="warning">${escape(c.noWindows)}</div>`;
    return `<div class="part"><div class="title">${escape(c.windows)}</div>${body}</div>`;
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button || !this._detector) return;
    if (button.dataset.action === "previous" || button.dataset.action === "next") {
      stepDay(this._hass, this._detector.entryId, button.dataset.action);
    } else if (button.dataset.action === "more-info") {
      fire(this, "hass-more-info", { entityId: button.dataset.entity });
    } else if (button.dataset.action === "settings") {
      navigate(settingsPath(this._detector.entryId));
    }
  }
}

/** The card's settings: the detector. */
class SunExposureDetectorCardEditor extends HTMLElement {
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
    const t = texts(this._hass);
    this._form.hass = this._hass;
    this._form.data = this._config;
    this._form.schema = [
      {
        name: "detector",
        required: true,
        selector: {
          entity: {
            filter: { integration: DOMAIN, domain: "binary_sensor", device_class: "light" },
          },
        },
      },
    ];
    this._form.computeLabel = () => t.detectorCard.detector;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureDetectorCard);
  customElements.define(`${CARD}-editor`, SunExposureDetectorCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.detectorCard.pickerName,
    description: t.detectorCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
