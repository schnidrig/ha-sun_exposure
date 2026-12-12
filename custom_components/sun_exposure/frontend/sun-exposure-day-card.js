/**
 * The day card: a day at all windows, one lane each.
 *
 *   type: custom:sun-exposure-day-card
 *   windows:                 # optional: the windows shown (any entity of
 *     - binary_sensor.living_room_sunshine   # each), in this order; by
 *                            # default all, the way the sun goes round
 *
 * From the hour before sunrise to the hour after sunset. A lane per
 * sunshine detector first, amber while it saw sunshine. Then a lane per
 * window: amber where the sun shone in (its Sunshine), pale where the
 * clear sky would have brought sun but clouds didn't, hatched where the
 * clear-sky sun is still ahead; a line for now.
 *
 * ‹ day › goes back to earlier days (from the recorder's history: Clear-sky
 * sun and Sunshine) and forward to tomorrow (Clear-sky sun's
 * periods_tomorrow, all ahead). Today's clear-sky sun comes from
 * periods_today. The history is loaded again when a Sunshine changes (at
 * most every 20 s) and every 5 minutes.
 */

const VERSION = new URL(import.meta.url).search;
const {
  cardWindows,
  daylight,
  detectorSensors,
  escape,
  fire,
  formatTime,
  nextDay,
  onIntervals,
  periods,
  previousDay,
  startOfDay,
  texts,
  timeZone,
  windowsEditor,
} = await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-day-card";
const SUN = "#f59e0b";
const TICK = 60 * 1000;
const REFRESH = 5 * 60 * 1000;
const THROTTLE = 20 * 1000;

const STYLE = `
  :host { display: block; }
  ha-card { padding: 14px 18px 16px; display: flex; flex-direction: column; gap: 9px; height: 100%;
    box-sizing: border-box; }
  .head { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; margin: -4px 0 2px -8px; }
  .head button { display: flex; align-items: center; justify-content: center; min-width: 32px; height: 32px;
    padding: 0 6px; border: none; border-radius: 8px; background: none; color: var(--primary-text-color);
    font: inherit; cursor: pointer; }
  .head button:hover:not(:disabled) { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
  .head button:disabled { opacity: 0.3; cursor: default; }
  .head ha-icon { --mdc-icon-size: 20px; }
  .head .day { font-size: 16px; font-weight: 600; padding: 0 4px; }
  .head .order { margin-left: auto; font-size: 12px; color: var(--secondary-text-color); }
  .lane { display: flex; align-items: center; gap: 12px; }
  .label { width: var(--label-width, 130px); flex: none; padding: 0; border: none; background: none;
    font: inherit; font-size: 13px; color: var(--primary-text-color); text-align: left; cursor: pointer;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .label.detector { font-weight: 600; }
  .bar { flex: 1 1 0; height: 22px; position: relative; border-radius: 6px; overflow: hidden;
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .seg { position: absolute; top: 0; bottom: 0; }
  .seg.shone { background: ${SUN}; }
  .seg.clouds { background: color-mix(in srgb, ${SUN} 35%, var(--card-background-color, #fff)); }
  .seg.ahead { background: repeating-linear-gradient(135deg,
    color-mix(in srgb, ${SUN} 55%, var(--card-background-color, #fff)) 0 5px,
    color-mix(in srgb, ${SUN} 22%, var(--card-background-color, #fff)) 5px 8px); }
  .now { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--primary-text-color); }
  .ticks { position: relative; height: 14px; margin-left: calc(var(--label-width, 130px) + 12px);
    font-size: 11px; color: var(--secondary-text-color); }
  .ticks span { position: absolute; transform: translateX(-50%); }
  .ticks span:first-child { transform: none; }
  .ticks span:last-child { transform: translateX(-100%); }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 12px; color: var(--secondary-text-color); }
  .legend span { display: flex; align-items: center; gap: 6px; }
  .legend .seg { position: static; width: 18px; height: 10px; border-radius: 3px; }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

class SunExposureDayCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigElement() {
    return document.createElement(windowsEditor());
  }

  setConfig(config) {
    this._config = config || {};
    this._found = undefined;
    this._data = null;
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (this._found === undefined && !this._finding) this._find();
    // Load again when a Sunshine changes (only today's can)
    if (old && this._found && this._day === undefined) {
      const changed = this._watched().some((e) => hass.states[e] !== old.states[e]);
      if (changed) this._load();
    }
    this._render();
  }

  getCardSize() {
    return 2 + (this._found?.windows.length ?? 6);
  }

  getGridOptions() {
    return { columns: "full" };
  }

  connectedCallback() {
    this._tick = setInterval(() => {
      this._seen = null;
      if (Date.now() - (this._loaded ?? 0) >= REFRESH) this._load(true);
      else this._render();
    }, TICK);
    this._resize = new ResizeObserver(() => {
      const narrow = this.clientWidth > 0 && this.clientWidth < 520;
      if (narrow !== this._narrow) {
        this._narrow = narrow;
        this.style.setProperty("--label-width", narrow ? "92px" : "130px");
        this._seen = null;
        this._render();
      }
    });
    this._resize.observe(this);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._resize?.disconnect();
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
    this._load(true);
  }

  /** The Sunshine entities (the detectors' and the windows'). */
  _watched() {
    const f = this._found;
    return [...f.detectors.map((d) => d.entity), ...f.windows.map((w) => w.sunshine).filter(Boolean)];
  }

  /** The midnight of the day shown (this._day: undefined for today). */
  _dayShown() {
    return this._day ?? startOfDay(this._hass).getTime();
  }

  /** The history of the day shown, then render. */
  async _load(force = false) {
    const hass = this._hass;
    if (!hass || !this._found) return;
    const now = Date.now();
    if (!force && now - (this._loaded ?? 0) < THROTTLE) return;
    this._loaded = now;
    const day = this._dayShown();
    const today = startOfDay(hass).getTime();
    const key = day;
    if (day > today) {
      // Tomorrow: no history, the periods are all ahead
      this._data = { day, history: {} };
    } else {
      const end = day === today ? now : nextDay(hass, day);
      // Today's clear-sky sun comes from its periods; an earlier day's from
      // the history of Clear-sky sun
      const entities = [
        ...this._watched(),
        ...(day < today ? this._found.windows.map((w) => w.clearSky).filter(Boolean) : []),
      ];
      let history = {};
      if (entities.length) {
        try {
          history = await hass.callWS({
            type: "history/history_during_period",
            start_time: new Date(day).toISOString(),
            end_time: new Date(end).toISOString(),
            entity_ids: entities,
            minimal_response: true,
            no_attributes: true,
            significant_changes_only: false,
          });
        } catch (err) {
          console.error(`${CARD}: loading the history failed`, err);
        }
      }
      // Another day was picked meanwhile
      if (this._dayShown() !== key) return;
      this._data = { day, history, end };
    }
    this._seen = null;
    this._render();
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    }
    const states = this._found
      ? this._found.windows.map((w) => this._hass.states[w.clearSky])
      : [];
    if (
      this._seen &&
      this._seen.language === this._hass.language &&
      this._seen.data === this._data &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = { language: this._hass.language, data: this._data, states };
    const t = texts(this._hass);
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${this._body(t)}</ha-card>`;
  }

  _dayLabel(t, day) {
    const hass = this._hass;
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

  _body(t) {
    const d = t.dayCard;
    const hass = this._hass;
    const today = startOfDay(hass).getTime();
    const day = this._dayShown();
    const head = `<div class="head">
      <button data-action="previous" aria-label="${escape(d.previous)}" title="${escape(d.previous)}">
        <ha-icon icon="mdi:chevron-left"></ha-icon></button>
      <span class="day">${escape(this._dayLabel(t, day))}</span>
      <button data-action="next" aria-label="${escape(d.next)}" title="${escape(d.next)}"
        ${day > today ? "disabled" : ""}><ha-icon icon="mdi:chevron-right"></ha-icon></button>
      ${this._narrow ? "" : `<span class="order">${escape(d.order)}</span>`}</div>`;
    if (!this._found) return head;
    if (!this._found.windows.length) return `${head}<div class="warning">${escape(d.noWindows)}</div>`;
    const data = this._data?.day === day ? this._data : null;
    const now = Date.now();
    const [from, to] = daylight(hass, day);
    const pct = (at) => ((Math.min(Math.max(at, from), to) - from) / (to - from)) * 100;
    const seg = (a, b, kind) =>
      b > a ? `<div class="seg ${kind}" style="left: ${pct(a)}%; width: ${pct(b) - pct(a)}%"></div>` : "";
    const nowLine = day === today && now > from && now < to ? `<div class="now" style="left: ${pct(now)}%"></div>` : "";
    const history = data?.history ?? {};
    const until = data?.end ?? now;
    const lanes = [];

    // The detectors
    for (const detector of this._found.detectors) {
      const on = onIntervals(history[detector.entity], until);
      lanes.push(`<div class="lane">
        <button class="label detector" data-entity="${escape(detector.entity)}" title="${escape(detector.name)}">${escape(
          detector.name || d.detector
        )}</button>
        <div class="bar">${on.map((p) => seg(p.from, p.to, "shone")).join("")}${nowLine}</div></div>`);
    }

    // The windows
    for (const w of this._found.windows) {
      const attributes = hass.states[w.clearSky]?.attributes ?? {};
      let clear;
      if (day === today) clear = periods(attributes.periods_today);
      else if (day > today) clear = periods(attributes.periods_tomorrow);
      else clear = onIntervals(history[w.clearSky], until);
      // Without a sunshine sensor of its own, Sunshine is the clear sky
      const shone = w.sunshine ? onIntervals(history[w.sunshine], until) : clear;
      const parts = [];
      for (const p of clear) {
        const past = day > today ? p.from : Math.min(p.to, day === today ? now : p.to);
        if (p.from < past) {
          parts.push(seg(p.from, past, "clouds"));
          for (const s of shone) parts.push(seg(Math.max(s.from, p.from), Math.min(s.to, past), "shone"));
        }
        if (past < p.to) parts.push(seg(Math.max(p.from, past), p.to, "ahead"));
      }
      const times = clear
        .map((p) => `${formatTime(hass, new Date(p.from))}–${formatTime(hass, new Date(p.to))}`)
        .join(", ");
      lanes.push(`<div class="lane">
        <button class="label" data-entity="${escape(w.sunshine || w.clearSky)}" title="${escape(w.name)}">${escape(
          w.name
        )}</button>
        <div class="bar" role="img" aria-label="${escape(`${w.name}: ${times || "–"}`)}" title="${escape(times)}">${parts.join(
          ""
        )}${nowLine}</div></div>`);
    }

    // The hours: every two or three, whole
    const hours = (to - from) / 3600000;
    const every = this._narrow ? (hours > 10 ? 4 : 3) : hours > 12 ? 3 : 2;
    const ticks = [];
    for (let at = from; at <= to; at += every * 3600000) {
      ticks.push(`<span style="left: ${pct(at)}%">${escape(formatTime(hass, new Date(at)))}</span>`);
    }
    const legend = `<div class="legend">
      <span><span class="seg shone"></span>${escape(d.shone)}</span>
      <span><span class="seg clouds"></span>${escape(d.clouds)}</span>
      <span><span class="seg ahead"></span>${escape(d.ahead)}</span></div>`;
    return `${head}${lanes.join("")}<div class="ticks">${ticks.join("")}</div>${legend}`;
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action], [data-entity]");
    if (!button || !this._hass) return;
    const hass = this._hass;
    const today = startOfDay(hass).getTime();
    const day = this._dayShown();
    if (button.dataset.entity) {
      fire(this, "hass-more-info", { entityId: button.dataset.entity });
      return;
    }
    if (button.dataset.action === "previous") this._day = previousDay(hass, day);
    else if (button.dataset.action === "next") {
      if (day > today) return;
      const next = nextDay(hass, day);
      this._day = next === today ? undefined : next;
    }
    this._data = null;
    this._seen = null;
    this._render();
    this._load(true);
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureDayCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.dayCard.pickerName,
    description: t.dayCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
