/**
 * The window card: one window of Sun Exposure in one card.
 *
 *   type: custom:sun-exposure-window-card
 *   window: binary_sensor.living_room_sunshine   # any entity of the window
 *   name: Living room       # optional: instead of the device's name
 *   picture: view           # optional: view (the default), wide or none
 *
 * It shows the name, the way the window faces and whether the sun shines in
 * (Sun in, Clouds while the clear sky would bring sun, No sun); the view
 * out of the window, which a tap enlarges (with view and wide view to
 * switch); until when the clear-sky sun shines in, or when it comes next;
 * a bar of today (where the sun shone in, where clouds kept it out, and the
 * clear-sky sun still ahead, with a line for now); today's sunshine of the
 * clear-sky sun possible; and the open limit, with a small drawing.
 *
 * On a phone (a screen narrower than 600 px) the picture folds away behind
 * a row that unfolds it. By the screen, not the card's width, so all cards
 * on a page do the same (a window alone on its floor has a narrower card).
 * The card finds the window's other entities itself, from the
 * registry, as the dashboard strategy does (sun-exposure-common.js). Times
 * come from Clear-sky sun's periods_today and periods_tomorrow, so the
 * Next and Until sensors needn't be enabled; the sunshine so far comes
 * from the recorder's history of the window's Sunshine.
 */

const VERSION = new URL(import.meta.url).search;
const { DOMAIN, dayOf, escape, findWindow, fire, formatTime, startOfDay, texts } =
  await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-window-card";
const PICTURES = ["view", "wide", "none"];
// On a screen this narrow (a phone), the picture folds away
const PHONE = "(max-width: 600px)";
// How often the now line and the times move on
const TICK = 60 * 1000;
// How often the sunshine so far is loaded again, at the latest; and at
// most, when Sunshine changes
const REFRESH = 5 * 60 * 1000;
const THROTTLE = 20 * 1000;

const SUN = "#f59e0b";

/** The periods of an attribute ([{start, end}], ISO), as [{from, to}] in ms. */
function periods(list) {
  return (Array.isArray(list) ? list : [])
    .map((p) => ({ from: Date.parse(p.start), to: Date.parse(p.end) }))
    .filter((p) => p.from < p.to);
}

/** The intervals in which a history list (compressed states) was on. */
function onIntervals(list, until) {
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

/** Today's daylight, from sun.sun's next rising and setting: [from, to] in ms, on the hour. */
function daylight(hass, now) {
  const day = startOfDay(hass, new Date(now)).getTime();
  const sun = hass.states["sun.sun"]?.attributes;
  const today = (iso, fallback) => {
    let at = Date.parse(iso);
    if (Number.isNaN(at)) return day + fallback * 3600 * 1000;
    // The next one is tomorrow's once today's is past
    while (at >= day + 24 * 3600 * 1000) at -= 24 * 3600 * 1000;
    return at;
  };
  const hour = 3600 * 1000;
  const from = day + Math.floor((today(sun?.next_rising, 6) - day) / hour) * hour;
  const to = day + Math.ceil((today(sun?.next_setting, 20) - day) / hour) * hour;
  return to > from ? [from, to] : [day + 6 * hour, day + 20 * hour];
}

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  /* The parts are rendered apart; the card's gap is between their contents */
  ha-card > div { display: contents; }
  .head { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .name { min-width: 0; padding: 0; border: none; background: none; font: inherit;
    font-size: 16px; font-weight: 600; color: var(--primary-text-color); text-align: left;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; }
  .facing { flex: none; padding: 2px 7px; border-radius: 6px; font-size: 11px; font-weight: 600;
    color: var(--secondary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .chip { flex: none; margin-left: auto; padding: 4px 10px; border-radius: 999px; font-size: 12px;
    font-weight: 600; white-space: nowrap; border: 1.5px solid transparent;
    color: var(--secondary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .chip.sun { background: ${SUN}; color: #1f2328; }
  .chip.clouds { background: none; border: 1.5px dashed #d97706;
    color: color-mix(in srgb, #b45309 80%, var(--primary-text-color)); }
  .picture { position: relative; display: block; width: 100%; padding: 0; border: none;
    border-radius: 10px; overflow: hidden; cursor: pointer;
    background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent); }
  .picture img { display: block; width: 100%; height: auto; }
  .picture .enlarge { position: absolute; right: 6px; bottom: 6px; display: flex; padding: 3px;
    border-radius: 6px; background: rgba(255, 255, 255, 0.9); color: #1f2328; }
  .picture .enlarge ha-icon { --mdc-icon-size: 16px; }
  .unfold { display: flex; align-items: center; gap: 8px; width: 100%; padding: 8px 10px;
    border: 1px solid var(--divider-color); border-radius: 8px; background: none; font: inherit;
    font-size: 13px; color: var(--primary-text-color); cursor: pointer; text-align: left; }
  .unfold ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .unfold .more { margin-left: auto; color: var(--secondary-text-color); }
  .when { display: flex; align-items: center; gap: 8px; font-size: 13px;
    color: var(--secondary-text-color); }
  .when ha-icon { --mdc-icon-size: 18px; }
  .when.on ha-icon { color: #d97706; }
  .bar { height: 18px; position: relative; border-radius: 5px; overflow: hidden;
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .seg { position: absolute; top: 0; bottom: 0; }
  .seg.shone { background: ${SUN}; }
  .seg.clouds { background: color-mix(in srgb, ${SUN} 35%, var(--card-background-color, #fff)); }
  .seg.ahead { background: repeating-linear-gradient(135deg,
    color-mix(in srgb, ${SUN} 55%, var(--card-background-color, #fff)) 0 5px,
    color-mix(in srgb, ${SUN} 22%, var(--card-background-color, #fff)) 5px 8px); }
  .now { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--primary-text-color); }
  .figures { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 8px; }
  .figure { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 8px;
    border: none; font: inherit; text-align: left; color: var(--primary-text-color); cursor: pointer;
    background: color-mix(in srgb, var(--secondary-text-color) 7%, transparent); }
  .figure .label { font-size: 11px; color: var(--secondary-text-color); }
  .figure .value { font-size: 15px; font-weight: 600; }
  .figure .of { display: block; font-size: 12px; font-weight: 400;
    color: var(--secondary-text-color); }
  .glass { width: 20px; height: 28px; flex: none; position: relative; overflow: hidden;
    border: 2px solid var(--secondary-text-color); border-radius: 2px;
    background: color-mix(in srgb, #60a5fa 25%, var(--card-background-color, #fff)); }
  .glass div { position: absolute; left: 0; right: 0; top: 0;
    background: repeating-linear-gradient(180deg, #7c6a4a 0 2px, #9c8762 2px 4px); }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
  dialog { width: min(920px, 94vw); max-height: 92vh; box-sizing: border-box; padding: 18px;
    border: none; border-radius: 16px; background: var(--card-background-color, #fff);
    color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, inherit); }
  dialog::backdrop { background: rgba(0, 0, 0, 0.55); }
  dialog .body { display: flex; flex-direction: column; gap: 12px; }
  dialog .head { flex-wrap: wrap; }
  dialog .title { font-size: 18px; font-weight: 600; }
  dialog .chip { margin-left: 0; }
  dialog .spacer { flex: 1 1 0; }
  dialog img { display: block; width: 100%; height: auto; border-radius: 10px; }
  .switch { display: flex; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; }
  .switch button { padding: 7px 12px; border: none; background: none; font: inherit; font-size: 13px;
    color: var(--primary-text-color); cursor: pointer; }
  .switch button + button { border-left: 1px solid var(--divider-color); }
  .switch button.on { background: var(--primary-text-color); color: var(--card-background-color, #fff);
    font-weight: 600; }
  .close { width: 36px; height: 36px; display: flex; align-items: center; justify-content: center;
    padding: 0; border: 1px solid var(--divider-color); border-radius: 8px; background: none;
    color: var(--primary-text-color); cursor: pointer; }
  .line { font-size: 13px; color: var(--secondary-text-color); }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

class SunExposureWindowCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  /** A window for the card picker's preview: the first one there is. */
  static getStubConfig(hass) {
    // Only windows have Clear-sky sun (a detector's Sunshine has the same key)
    const entity = Object.values(hass.entities || {}).find(
      (e) =>
        e.platform === DOMAIN &&
        e.entity_id.startsWith("binary_sensor.") &&
        e.translation_key === "clear_sky_sun"
    );
    return { window: entity?.entity_id ?? "" };
  }

  setConfig(config) {
    if (!config?.window) throw new Error("window: an entity of the window is required");
    if (config.picture !== undefined && !PICTURES.includes(config.picture)) {
      throw new Error(`picture: one of ${PICTURES.join(", ")}`);
    }
    this._config = config;
    this._window = undefined;
    this._history = null;
    this._loaded = 0;
    this._render();
    this._load(true);
  }

  set hass(hass) {
    const sunshine = this._window?.sunshine;
    const changed = this._hass && sunshine && hass.states[sunshine] !== this._hass.states[sunshine];
    this._hass = hass;
    if (this._window === undefined && !this._finding) this._find();
    if (changed) this._load();
    this._render();
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback() {
    this._tick = setInterval(() => {
      this._seen = null;
      this._render();
      if (Date.now() - this._loaded >= REFRESH) this._load(true);
    }, TICK);
    this._phone = window.matchMedia(PHONE);
    this._onPhone = () => {
      this._narrow = this._phone.matches;
      this._render();
    };
    this._phone.addEventListener("change", this._onPhone);
    this._onPhone();
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._phone?.removeEventListener("change", this._onPhone);
  }

  async _find() {
    this._finding = true;
    try {
      this._window = await findWindow(this._hass, this._config.window);
    } catch (err) {
      console.error(`${CARD}: finding ${this._config.window} failed`, err);
      this._window = null;
    }
    this._finding = false;
    this._seen = null;
    this._render();
    this._load(true);
  }

  /** Where the sun shone in today so far: the history of Sunshine. */
  async _load(force = false) {
    const hass = this._hass;
    const sunshine = this._window?.sunshine;
    if (!hass || !sunshine) return;
    const now = Date.now();
    if (!force && now - this._loaded < THROTTLE) return;
    this._loaded = now;
    const day = startOfDay(hass);
    try {
      const history = await hass.callWS({
        type: "history/history_during_period",
        start_time: day.toISOString(),
        end_time: new Date(now).toISOString(),
        entity_ids: [sunshine],
        minimal_response: true,
        no_attributes: true,
        significant_changes_only: false,
      });
      this._history = { day: day.getTime(), on: onIntervals(history?.[sunshine], now) };
    } catch (err) {
      // Without the recorder: the bar shows the clear-sky sun only
      this._history = null;
    }
    this._seen = null;
    this._render();
  }

  /** The states this card shows: it renders again only when one changes. */
  _states() {
    const w = this._window;
    if (!w) return [];
    return [w.sunshine, w.clearSky, w.sunshineToday, w.clearSkyToday, w.openLimit, w.view, w.wide]
      .map((entity) => (entity ? this._hass.states[entity] : null));
  }

  /** The picture shown: view or wide, as configured, else the one there is. */
  _picture(which = this._config.picture ?? "view") {
    const w = this._window;
    if (which === "none" || !w) return null;
    const entity = which === "wide" ? w.wide || w.view : w.view || w.wide;
    return entity ? this._hass.states[entity] : null;
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>
        <ha-card><div class="top"></div><div class="pic"></div><div class="rest"></div></ha-card>
        <dialog></dialog>`;
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      this.shadowRoot.querySelector("dialog").addEventListener("close", () => {
        this._dialog = null;
      });
    }
    const states = this._states();
    const key = [this._hass.language, this._window, this._narrow, this._unfolded, this._dialog];
    if (
      this._seen &&
      this._seen.key.every((k, i) => k === key[i]) &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = { key, states };
    const t = texts(this._hass);
    const root = this.shadowRoot;
    const top = root.querySelector(".top");
    const pic = root.querySelector(".pic");
    const rest = root.querySelector(".rest");
    if (this._window === undefined) {
      top.innerHTML = rest.innerHTML = pic.innerHTML = "";
      return;
    }
    if (!this._window) {
      top.innerHTML = `<div class="warning">${escape(t.card.notAWindow)}</div>`;
      rest.innerHTML = pic.innerHTML = "";
      return;
    }
    top.innerHTML = this._head(t, false);
    this._setPicture(pic, t);
    rest.innerHTML = this._when(t) + this._bar(t) + this._figures(t);
    if (this._dialog) this._renderDialog(t);
  }

  /** The picture changes only when its URL does, so it isn't loaded again every minute. */
  _setPicture(pic, t) {
    const image = this._picture();
    let html = "";
    if (image && this._narrow && !this._unfolded) {
      html = `<button class="unfold" data-action="unfold" aria-expanded="false">
        <ha-icon icon="mdi:image-outline"></ha-icon><span>${escape(t.card.showView)}</span>
        <span class="more">›</span></button>`;
    } else if (image) {
      html = `<button class="picture" data-action="enlarge" aria-label="${escape(t.card.enlarge)}"
        title="${escape(t.card.enlarge)}">
        <img src="${escape(this._url(image))}" alt="${escape(image.attributes.friendly_name ?? "")}">
        <span class="enlarge"><ha-icon icon="mdi:arrow-expand"></ha-icon></span></button>`;
    }
    if (pic.dataset.html !== html) {
      pic.dataset.html = html;
      pic.innerHTML = html;
    }
  }

  /** An image entity's picture; its state (when it last changed) makes the browser fetch it again. */
  _url(image) {
    const url = image.attributes.entity_picture ?? "";
    return `${url}${url.includes("?") ? "&" : "?"}state=${encodeURIComponent(image.state)}`;
  }

  /** Whether the sun shines in: sun, clouds, none or unknown. */
  _now() {
    const w = this._window;
    const sunshine = w.sunshine ? this._hass.states[w.sunshine] : null;
    const clearSky = w.clearSky ? this._hass.states[w.clearSky] : null;
    const state = (sunshine ?? clearSky)?.state;
    if (state === "on") return "sun";
    if (state !== "off") return "unknown";
    return clearSky?.state === "on" ? "clouds" : "none";
  }

  _head(t, dialog) {
    const w = this._window;
    const name = this._config.name || w.name;
    const now = this._now();
    const label = { sun: t.card.sunIn, clouds: t.card.clouds, none: t.card.noSun, unknown: t.card.unknown }[now];
    let facing = "";
    if (typeof w.orientation === "number") {
      const degrees = ((Math.round(w.orientation) % 360) + 360) % 360;
      facing = `<span class="facing">${t.card.compass[Math.round(degrees / 45) % 8]} ${degrees}°</span>`;
    }
    const chip = `<span class="chip ${now}">${escape(label)}</span>`;
    if (dialog) return `<div class="head"><span class="title">${escape(name)}</span>${facing}${chip}`;
    return `<div class="head"><button class="name" data-action="more-info">${escape(name)}</button>
      ${facing}${chip}</div>`;
  }

  /** Today's and tomorrow's clear-sky periods. */
  _periods() {
    const attributes = this._hass.states[this._window.clearSky]?.attributes ?? {};
    return {
      today: periods(attributes.periods_today),
      tomorrow: periods(attributes.periods_tomorrow),
      known: Array.isArray(attributes.periods_today),
    };
  }

  /** A time, with "tomorrow" in front if it isn't today. */
  _time(at, t) {
    const time = formatTime(this._hass, new Date(at));
    return dayOf(this._hass, new Date(at)) === dayOf(this._hass, new Date())
      ? time
      : `${t.card.tomorrow} ${time}`;
  }

  /** Until when the clear-sky sun shines in, or when it comes next. */
  _when(t) {
    const hass = this._hass;
    const w = this._window;
    const now = Date.now();
    const { today, tomorrow, known } = this._periods();
    let text;
    if (known) {
      const all = [...today, ...tomorrow];
      const current = all.find((p) => p.from <= now && now < p.to);
      const next = all.find((p) => p.from > now);
      if (current) text = t.card.until(this._time(current.to, t));
      else if (next) text = t.card.next(this._time(next.from, t));
      else text = t.card.none;
    } else {
      // Without the periods (a window from before they existed): the sensors
      const until = Date.parse(hass.states[w.until]?.state);
      const next = Date.parse(hass.states[w.next]?.state);
      if (!Number.isNaN(until)) text = t.card.until(this._time(until, t));
      else if (!Number.isNaN(next)) text = t.card.next(this._time(next, t));
      else return "";
    }
    const on = this._now() === "sun";
    return `<div class="when ${on ? "on" : ""}">
      <ha-icon icon="${on ? "mdi:white-balance-sunny" : "mdi:weather-sunny-off"}"></ha-icon>
      <span>${escape(text)}</span></div>`;
  }

  /**
   * Today from sunrise to sunset: in each clear-sky period, where the sun
   * shone in so far (Sunshine on), where clouds kept it out, and the rest
   * still ahead; a line for now.
   */
  _bar(t) {
    const hass = this._hass;
    const { today, known } = this._periods();
    if (!known) return "";
    const now = Date.now();
    const [from, to] = daylight(hass, now);
    const pct = (at) => ((Math.min(Math.max(at, from), to) - from) / (to - from)) * 100;
    const seg = (a, b, kind) =>
      b > a
        ? `<div class="seg ${kind}" style="left: ${pct(a)}%; width: ${pct(b) - pct(a)}%"></div>`
        : "";
    const history = this._history?.day === startOfDay(hass).getTime() ? this._history.on : null;
    // Without a sunshine sensor of its own, Sunshine is the clear sky
    const shone = history ?? (this._window.sunshine ? [] : today);
    const parts = [];
    for (const p of today) {
      const past = Math.min(p.to, now);
      if (p.from < past) {
        parts.push(seg(p.from, past, "clouds"));
        for (const s of shone) {
          parts.push(seg(Math.max(s.from, p.from), Math.min(s.to, past), "shone"));
        }
      }
      parts.push(seg(Math.max(p.from, now), p.to, "ahead"));
    }
    if (now > from && now < to) parts.push(`<div class="now" style="left: ${pct(now)}%"></div>`);
    const label = today
      .map((p) => `${formatTime(hass, new Date(p.from))}–${formatTime(hass, new Date(p.to))}`)
      .join(", ");
    return `<div class="bar" role="img" aria-label="${escape(t.card.day(label))}"
      title="${escape(t.card.day(label))}">${parts.join("")}</div>`;
  }

  /** Sunshine today of the clear-sky sun possible, and the open limit. */
  _figures(t) {
    const hass = this._hass;
    const w = this._window;
    const value = (entity) => {
      const state = entity ? hass.states[entity] : null;
      return state && !["unknown", "unavailable"].includes(state.state)
        ? hass.formatEntityState(state)
        : null;
    };
    const figures = [];
    const shone = value(w.sunshineToday);
    const possible = value(w.clearSkyToday);
    if (shone !== null) {
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(w.sunshineToday)}">
        <div><div class="label">${escape(t.card.sunshineToday)}</div>
        <div class="value">${escape(shone)}${
          possible !== null ? ` <span class="of">${escape(t.card.of(possible))}</span>` : ""
        }</div></div></button>`);
    } else if (possible !== null) {
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(w.clearSkyToday)}">
        <div><div class="label">${escape(t.card.clearSkyToday)}</div>
        <div class="value">${escape(possible)}</div></div></button>`);
    }
    const limit = value(w.openLimit);
    if (limit !== null) {
      const open = Math.min(Math.max(Number(hass.states[w.openLimit].state) || 0, 0), 100);
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(w.openLimit)}">
        <div class="glass" aria-hidden="true"><div style="height: ${100 - open}%"></div></div>
        <div><div class="label">${escape(t.card.openLimit)}</div>
        <div class="value">${escape(limit)}</div></div></button>`);
    }
    return figures.length ? `<div class="figures">${figures.join("")}</div>` : "";
  }

  /** The enlarged picture, with view and wide view to switch between. */
  _renderDialog(t) {
    const dialog = this.shadowRoot.querySelector("dialog");
    const w = this._window;
    const image = this._picture(this._dialog);
    if (!image) {
      dialog.close();
      return;
    }
    const both = w.view && w.wide;
    const shown = image.entity_id === w.wide ? "wide" : "view";
    const switcher = both
      ? `<div class="switch" role="group">${["view", "wide"]
          .map(
            (which) => `<button class="${which === shown ? "on" : ""}" aria-pressed="${which === shown}"
              data-action="show" data-which="${which}">${escape(t.card[which])}</button>`
          )
          .join("")}</div>`
      : "";
    const shone = w.sunshineToday ? this._hass.states[w.sunshineToday] : null;
    const line = [
      this._when(t).replace(/<[^>]+>/g, "").trim(),
      shone && !["unknown", "unavailable"].includes(shone.state)
        ? `${t.card.sunshineToday} ${this._hass.formatEntityState(shone)}`
        : "",
    ]
      .filter(Boolean)
      .join(" · ");
    const html = `<div class="body">
      ${this._head(t, true)}<span class="spacer"></span>${switcher}
        <button class="close" data-action="close" aria-label="${escape(t.card.close)}"
          title="${escape(t.card.close)}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <img src="${escape(this._url(image))}" alt="${escape(image.attributes.friendly_name ?? "")}">
      ${line ? `<div class="line">${escape(line)}</div>` : ""}</div>`;
    if (dialog.dataset.html !== html) {
      dialog.dataset.html = html;
      dialog.innerHTML = html;
    }
    if (!dialog.open) dialog.showModal();
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button || !this._window) return;
    const w = this._window;
    switch (button.dataset.action) {
      case "more-info":
        fire(this, "hass-more-info", {
          entityId: button.dataset.entity || w.sunshine || w.clearSky,
        });
        break;
      case "unfold":
        this._unfolded = true;
        this._render();
        break;
      case "enlarge":
        this._dialog = this._picture() === this._picture("wide") && w.wide ? "wide" : "view";
        this._render();
        break;
      case "show":
        this._dialog = button.dataset.which;
        this._render();
        break;
      case "close":
        this.shadowRoot.querySelector("dialog").close();
        break;
    }
  }
}

/** The card's settings: the window, a name instead of the device's, the picture. */
class SunExposureWindowCardEditor extends HTMLElement {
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
        name: "window",
        required: true,
        selector: { entity: { filter: { integration: DOMAIN, domain: "binary_sensor" } } },
      },
      { name: "name", selector: { text: {} } },
      {
        name: "picture",
        selector: {
          select: {
            mode: "dropdown",
            options: PICTURES.map((value) => ({ value, label: t.card.pictures[value] })),
          },
        },
      },
    ];
    this._form.computeLabel = (schema) => t.card[schema.name] ?? schema.name;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureWindowCard);
  customElements.define(`${CARD}-editor`, SunExposureWindowCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.pickerName,
    description: t.card.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
