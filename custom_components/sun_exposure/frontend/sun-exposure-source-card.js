/**
 * Lovelace card: one source of a sunshine detector (a PV string or a light
 * sensor).
 *
 *   type: custom:sun-exposure-source-card
 *   source: binary_sensor.roof_sunshine   # any entity of the source
 *   name: Roof                            # optional, else the device's name
 *
 * Shows its verdict, where it faces; its clear-sky index on a bar with its
 * thresholds; a day's measurements against what it would measure under a
 * clear sky, with the hours it can't tell greyed and the ones it saw
 * sunshine marked (today, or an earlier day picked with ‹ ›, in step with
 * its detector's card and the cards of its other sources); what it measures now, its calibration, and a
 * Recalibrate button; and at the bottom the picture of its view, if it has
 * one (folded away on a phone, as on the window card). The thresholds and the facing are attributes
 * of its Sunshine binary sensor.
 */

const VERSION = new URL(import.meta.url).search;
const {
  DOMAIN,
  NAV_STYLE,
  compassIndex,
  dayNav,
  daylight,
  dayOf,
  escape,
  findSource,
  fire,
  formatTime,
  nextDay,
  onDayShown,
  onIntervals,
  shownDay,
  startOfDay,
  stepDay,
  texts,
  timeZone,
} = await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-source-card";
const PHONE = "(max-width: 600px)";
const TICK = 60 * 1000;
const REFRESH = 5 * 60 * 1000;
const THROTTLE = 20 * 1000;
const SUN = "#f59e0b";
// Units in which sensors report power, in W
const POWER = { W: 1, kW: 1000, MW: 1e6 };

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 14px; }
  ha-card > div { display: contents; }
  .head { display: flex; align-items: center; gap: 8px; min-width: 0; flex-wrap: wrap; }
  .name { min-width: 0; padding: 0; border: none; background: none; font: inherit;
    font-size: 16px; font-weight: 600; color: var(--primary-text-color); text-align: left;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; }
  .facing { flex: none; padding: 2px 7px; border-radius: 6px; font-size: 11px; font-weight: 600;
    color: var(--secondary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .chip { flex: none; margin-left: auto; padding: 4px 10px; border-radius: 999px; font-size: 12px;
    font-weight: 600; white-space: nowrap; color: var(--secondary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .chip.on { background: ${SUN}; color: #1f2328; }
  .line { margin: -6px 0 0; font-size: 13px; color: var(--secondary-text-color); }
  .picture { position: relative; display: block; width: 100%; padding: 0; border: none;
    border-radius: 10px; overflow: hidden; cursor: pointer;
    background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent); }
  /* Not taller than the rest of the card needs: the view is wide */
  .picture img { display: block; width: 100%; height: auto; max-height: 340px; object-fit: contain; }
  .picture .enlarge { position: absolute; right: 6px; bottom: 6px; display: flex; padding: 3px;
    border-radius: 6px; background: rgba(255, 255, 255, 0.9); color: #1f2328; }
  .picture .enlarge ha-icon { --mdc-icon-size: 16px; }
  .unfold { display: flex; align-items: center; gap: 8px; width: 100%; padding: 8px 10px;
    border: 1px solid var(--divider-color); border-radius: 8px; background: none; font: inherit;
    font-size: 13px; color: var(--primary-text-color); cursor: pointer; text-align: left; }
  .unfold ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .unfold .more { margin-left: auto; color: var(--secondary-text-color); }
  .note { margin: -8px 0 0; font-size: 12px; color: var(--secondary-text-color); }
  .part { display: flex; flex-direction: column; gap: 6px; }
  .row { display: flex; justify-content: space-between; align-items: center; gap: 8px;
    font-size: 13px; }
  .row .title { font-weight: 600; }
  .row .nav { margin: -6px -4px -6px 0; }
  .empty { padding: 8px 10px; border-radius: 8px; border: 1px dashed var(--divider-color);
    font-size: 13px; color: var(--secondary-text-color); }
  ${NAV_STYLE}
  .index { position: relative; height: 22px; border-radius: 6px; overflow: hidden; }
  .index .fill { position: absolute; top: 0; bottom: 0; left: 0;
    background: color-mix(in srgb, #d97706 55%, transparent); }
  .index .mark { position: absolute; top: 0; bottom: 0; width: 3px; margin-left: -1px;
    background: var(--primary-text-color); }
  .scale { position: relative; height: 14px; font-size: 11px; color: var(--secondary-text-color); }
  .scale span { position: absolute; white-space: nowrap; }
  .chart { position: relative; height: 140px; }
  .chart svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
  .chart .max { position: absolute; left: 4px; top: 0; font-size: 11px;
    color: var(--secondary-text-color); }
  .ticks { position: relative; height: 14px; font-size: 11px; color: var(--secondary-text-color); }
  .ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 12px;
    color: var(--secondary-text-color); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend i { display: inline-block; }
  .figures { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px; }
  .figure { display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 10px; border-radius: 8px; border: none; font: inherit; text-align: left;
    color: var(--primary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 7%, transparent); }
  button.figure { cursor: pointer; }
  .figure .label { font-size: 11px; color: var(--secondary-text-color); }
  .figure .value { font-size: 15px; font-weight: 600; }
  .figure .of { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); }
  .press { flex: none; padding: 6px 10px; border-radius: 6px; border: 1px solid var(--divider-color);
    background: var(--card-background-color, #fff); color: var(--primary-text-color);
    font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
  dialog { width: min(920px, 94vw); max-height: 92vh; box-sizing: border-box; padding: 18px;
    border: none; border-radius: 16px; background: var(--card-background-color, #fff);
    color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, inherit); }
  dialog::backdrop { background: rgba(0, 0, 0, 0.55); }
  dialog .body { display: flex; flex-direction: column; gap: 12px; }
  dialog .title { font-size: 18px; font-weight: 600; }
  dialog .chip { margin-left: 0; }
  dialog .spacer { flex: 1 1 0; }
  dialog img { display: block; width: 100%; height: auto; border-radius: 10px; }
  .close { width: 36px; height: 36px; display: flex; align-items: center; justify-content: center;
    padding: 0; border: 1px solid var(--divider-color); border-radius: 8px; background: none;
    color: var(--primary-text-color); cursor: pointer; }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

const usable = (state) => state && !["unknown", "unavailable"].includes(state.state);

/** A sensor's state in a common unit: W for power, else as it is; null if not a number. */
function base(value, unit) {
  const number = Number(value);
  if (value === null || value === "" || !Number.isFinite(number)) return null;
  return number * (POWER[unit] ?? 1);
}

/** The values of a history list (compressed states) as [{at, value}], in a common unit. */
function series(list, unit) {
  return (list ?? [])
    .map((e) => ({ at: (e.lu ?? e.lc ?? 0) * 1000, value: base(e.s, unit) }))
    .sort((a, b) => a.at - b.at);
}

class SunExposureSourceCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  /** The first source there is, for the card picker's preview. */
  static getStubConfig(hass) {
    const entity = Object.values(hass.entities || {}).find(
      (e) => e.platform === DOMAIN && e.translation_key === "source_sunshine"
    );
    return { source: entity?.entity_id ?? "" };
  }

  setConfig(config) {
    if (!config?.source) throw new Error("source: an entity of the source is required");
    this._config = config;
    this._source = undefined;
    this._history = null;
    this._loaded = 0;
    this._render();
  }

  set hass(hass) {
    const sunshine = this._source?.entities.sunshine;
    const changed = this._hass && sunshine && hass.states[sunshine] !== this._hass.states[sunshine];
    this._hass = hass;
    if (this._source === undefined && !this._finding) this._find();
    if (changed && this._isToday()) this._load();
    this._render();
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback() {
    this._tick = setInterval(() => {
      this._seen = null;
      this._render();
      if (this._isToday() && Date.now() - this._loaded >= REFRESH) this._load(true);
    }, TICK);
    this._listen();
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
    this._unlisten?.();
    this._unlisten = null;
  }

  /** The key of its detector: the cards of a detector show the same day. */
  _key() {
    return this._source?.detector?.entryId;
  }

  /** Follow the day its detector's cards pick. */
  _listen() {
    this._unlisten?.();
    this._unlisten = null;
    const key = this._key();
    if (!key || !this.isConnected) return;
    this._unlisten = onDayShown(key, () => {
      this._seen = null;
      this._render();
      this._load(true);
    });
  }

  /** The midnight of the day shown. */
  _day() {
    return shownDay(this._hass, this._key());
  }

  _isToday() {
    return this._hass && this._day() === startOfDay(this._hass).getTime();
  }

  async _find() {
    this._finding = true;
    try {
      this._source = await findSource(this._hass, this._config.source);
    } catch (err) {
      console.error(`${CARD}: finding ${this._config.source} failed`, err);
      this._source = null;
    }
    this._finding = false;
    this._seen = null;
    this._listen();
    this._render();
    this._load(true);
  }

  /** Its sensor, the entity of what it would measure under a clear sky, and its own verdict. */
  _entities() {
    const e = this._source?.entities ?? {};
    return {
      sunshine: e.sunshine,
      sensor: e.sunshine ? this._hass.states[e.sunshine]?.attributes.sensor : undefined,
      expected: e.expected_power || e.expected_illuminance,
    };
  }

  /** The day's measurements, clear-sky values and verdicts, from the history. */
  async _load(force = false) {
    const hass = this._hass;
    const { sunshine, sensor, expected } = this._entities();
    if (!hass || !sunshine) return;
    const now = Date.now();
    if (!force && now - this._loaded < THROTTLE) return;
    this._loaded = now;
    const day = this._day();
    const end = Math.min(nextDay(hass, day), now);
    const period = { start_time: new Date(day).toISOString(), end_time: new Date(end).toISOString() };
    try {
      const [values, verdicts] = await Promise.all([
        hass.callWS({
          type: "history/history_during_period",
          ...period,
          entity_ids: [sensor, expected].filter(Boolean),
          minimal_response: true,
          no_attributes: true,
          significant_changes_only: false,
        }),
        // With the attributes: why it couldn't tell
        hass.callWS({
          type: "history/history_during_period",
          ...period,
          entity_ids: [sunshine],
          significant_changes_only: false,
        }),
      ]);
      const unit = (entity) => hass.states[entity]?.attributes.unit_of_measurement;
      const list = verdicts?.[sunshine] ?? [];
      // Can't tell: while the verdict had a limitation (it keeps the last one between changes)
      const cantTell = [];
      let limited = null;
      for (const e of list) {
        const at = (e.lu ?? e.lc ?? 0) * 1000;
        const limitation = e.a?.limitation ?? (e.a ? null : limited?.limitation);
        if (limited && !limitation) {
          cantTell.push({ from: limited.at, to: at });
          limited = null;
        } else if (!limited && limitation) {
          limited = { at, limitation };
        }
      }
      if (limited) cantTell.push({ from: limited.at, to: end });
      // A later click may have picked another day meanwhile
      if (day !== this._day()) return;
      this._history = {
        day,
        end,
        measured: sensor ? series(values?.[sensor], unit(sensor)) : [],
        clearSky: expected ? series(values?.[expected], unit(expected)) : [],
        sun: onIntervals(list, end),
        cantTell,
      };
    } catch (err) {
      if (day !== this._day()) return;
      this._history = { day, end, measured: [], clearSky: [], sun: [], cantTell: [] };
    }
    this._seen = null;
    this._render();
  }

  /** The states this card shows: it renders again only when one changes. */
  _states() {
    const e = this._source?.entities;
    if (!e) return [];
    const { sensor } = this._entities();
    return [
      e.sunshine,
      e.clear_sky_index,
      e.expected_power,
      e.expected_illuminance,
      e.performance_ratio,
      e.lux_factor,
      e.saturation,
      e.view,
      sensor,
    ].map((entity) => (entity ? this._hass.states[entity] : null));
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>
        <ha-card><div class="top"></div><div class="rest"></div><div class="pic"></div></ha-card>
        <dialog></dialog>`;
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      this.shadowRoot.querySelector("dialog").addEventListener("close", () => {
        this._dialog = false;
      });
    }
    const states = this._states();
    const key = [
      this._hass.language,
      this._source,
      this._history,
      this._narrow,
      this._unfolded,
      this._dialog,
      this._source ? this._day() : null,
    ];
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
    if (this._source === undefined) {
      top.innerHTML = pic.innerHTML = rest.innerHTML = "";
      return;
    }
    if (!this._source) {
      top.innerHTML = `<div class="warning">${escape(t.sourceCard.notASource)}</div>`;
      pic.innerHTML = rest.innerHTML = "";
      return;
    }
    top.innerHTML = this._head(t, false) + this._line(t);
    this._setPicture(pic, t);
    rest.innerHTML = this._index(t) + this._chart(t) + this._figures(t);
    if (this._dialog) this._renderDialog(t);
  }

  _head(t, dialog) {
    const hass = this._hass;
    const e = this._source.entities;
    const state = e.sunshine ? hass.states[e.sunshine] : null;
    const a = state?.attributes ?? {};
    const c = t.detectorCard;
    const label = state?.state === "on" ? c.sunny : state?.state === "off" ? c.notSunny : c.unknown;
    const facing = [t.sourceCard[a.kind] ?? ""];
    if (typeof a.azimuth === "number") {
      const degrees = ((Math.round(a.azimuth) % 360) + 360) % 360;
      facing.push(`${t.card.compass[compassIndex(degrees)]} ${degrees}°`);
    }
    if (typeof a.tilt === "number") facing.push(`${Math.round(a.tilt)}°`);
    const name = this._config.name || this._source.name;
    const chip = `<span class="chip ${state?.state === "on" ? "on" : ""}">${escape(label)}</span>`;
    const facingChip = `<span class="facing">${escape(facing.filter(Boolean).join(" · "))}</span>`;
    if (dialog) return `<div class="head"><span class="title">${escape(name)}</span>${facingChip}${chip}`;
    return `<div class="head"><button class="name" data-action="more-info"
      data-entity="${escape(e.sunshine ?? "")}">${escape(name)}</button>${facingChip}${chip}</div>`;
  }

  /** Why it can't tell, if it can't. */
  _line(t) {
    const e = this._source.entities;
    const limitation = e.sunshine ? this._hass.states[e.sunshine]?.attributes.limitation : null;
    if (!limitation) return "";
    const why = t.sourceCard.limitations[limitation] ?? limitation;
    return `<p class="line">${escape(t.sourceCard.cantTell(why))}</p>`;
  }

  /** The picture of its view; it changes only when its URL does. */
  _setPicture(pic, t) {
    const entity = this._source.entities.view;
    const image = entity ? this._hass.states[entity] : null;
    let html = "";
    if (image && this._narrow && !this._unfolded) {
      html = `<button class="unfold" data-action="unfold" aria-expanded="false">
        <ha-icon icon="mdi:image-outline"></ha-icon><span>${escape(t.sourceCard.showView)}</span>
        <span class="more">›</span></button>`;
    } else if (image) {
      html = `<button class="picture" data-action="enlarge" aria-label="${escape(t.sourceCard.enlarge)}"
        title="${escape(t.sourceCard.enlarge)}">
        <img src="${escape(this._url(image))}" alt="${escape(image.attributes.friendly_name ?? "")}">
        <span class="enlarge"><ha-icon icon="mdi:arrow-expand"></ha-icon></span></button>
        <p class="note">${escape(t.sourceCard.viewNote)}</p>`;
    }
    if (pic.dataset.html !== html) {
      pic.dataset.html = html;
      pic.innerHTML = html;
    }
  }

  _url(image) {
    const url = image.attributes.entity_picture ?? "";
    return `${url}${url.includes("?") ? "&" : "?"}state=${encodeURIComponent(image.state)}`;
  }

  /** The clear-sky index on a bar, with the off and on thresholds. */
  _index(t) {
    const hass = this._hass;
    const e = this._source.entities;
    const state = e.clear_sky_index ? hass.states[e.clear_sky_index] : null;
    const a = e.sunshine ? hass.states[e.sunshine]?.attributes ?? {} : {};
    if (!state || typeof a.on_index !== "number" || typeof a.off_index !== "number") return "";
    const c = t.sourceCard;
    const index = usable(state) ? Number(state.state) : null;
    const top = Math.max(120, Math.ceil(((index ?? 0) + 10) / 20) * 20);
    const pct = (value) => (Math.min(Math.max(value, 0), top) / top) * 100;
    const off = pct(a.off_index);
    const on = pct(a.on_index);
    const grey = "color-mix(in srgb, var(--secondary-text-color) 14%, transparent)";
    const pale = `color-mix(in srgb, ${SUN} 22%, transparent)`;
    const warm = `color-mix(in srgb, ${SUN} 40%, transparent)`;
    const background = `linear-gradient(90deg, ${grey} 0 ${off}%, ${pale} ${off}% ${on}%, ${warm} ${on}% 100%)`;
    const value = index === null ? "–" : hass.formatEntityState(state);
    const label = c.indexLabel(value, `${a.off_index} %`, `${a.on_index} %`);
    return `<div class="part">
      <div class="row"><span>${escape(c.index)}</span><strong>${escape(value)}</strong></div>
      <div class="index" style="background: ${background}" role="img" aria-label="${escape(label)}"
        title="${escape(label)}">${
          index === null
            ? ""
            : `<div class="fill" style="width: ${pct(index)}%"></div>
               <div class="mark" style="left: ${pct(index)}%"></div>`
        }</div>
      <div class="scale"><span style="left: 0">0</span>
        <span style="left: ${off}%; transform: translateX(-100%)">${escape(c.off(`${a.off_index} %`))}&nbsp;</span>
        <span style="left: ${on}%">&nbsp;${escape(c.on(`${a.on_index} %`))}</span>
        <span style="right: 0">${top} %</span></div></div>`;
  }

  /**
   * The day shown, ‹ Today ›, from the hour before sunrise to the hour after
   * sunset: what it measured, what it would under a clear sky, the hours it
   * couldn't tell greyed, the ones it saw sunshine as a strip along the
   * bottom, and now.
   */
  _chart(t) {
    const hass = this._hass;
    const day = this._day();
    const h = this._history?.day === day ? this._history : null;
    const c = t.sourceCard;
    if (!this._entities().sunshine) return "";
    const row = `<div class="row"><span class="title">${escape(c.chart)}</span>${dayNav(hass, t, day)}</div>`;
    // Not loaded yet: keep the space, so the card doesn't jump
    if (!h) return `<div class="part">${row}<div class="chart"></div></div>`;
    if (!h.measured.length && !h.clearSky.length) {
      return `<div class="part">${row}<div class="empty">${escape(t.detectorCard.noHistory)}</div></div>`;
    }
    const today = day === startOfDay(hass).getTime();
    const now = today ? Date.now() : h.end;
    const [from, to] = daylight(hass, day);
    const W = 600;
    const H = 140;
    const BOTTOM = 8; // the strip for sunshine
    const x = (at) => ((Math.min(Math.max(at, from), to) - from) / (to - from)) * W;
    const values = [...h.measured, ...h.clearSky].map((p) => p.value).filter((v) => v !== null);
    const max = Math.max(...values, 1) * 1.08;
    const y = (value) => H - BOTTOM - (value / max) * (H - BOTTOM - 4);
    const path = (points) => {
      let d = "";
      let pen = false;
      points.forEach((p, i) => {
        if (p.value === null || p.at > to) {
          pen = false;
          return;
        }
        const end = i + 1 < points.length ? points[i + 1].at : now;
        // Steps: each value holds until the next one
        d += `${pen ? "L" : "M"}${x(p.at).toFixed(1)} ${y(p.value).toFixed(1)}`;
        d += `L${x(Math.min(end, now)).toFixed(1)} ${y(p.value).toFixed(1)}`;
        pen = true;
      });
      return d;
    };
    const band = (list, fill, top, height) =>
      list
        .filter((p) => p.to > from && p.from < to)
        .map(
          (p) => `<rect x="${x(p.from).toFixed(1)}" y="${top}" width="${(x(p.to) - x(p.from)).toFixed(1)}"
            height="${height}" fill="${fill}"></rect>`
        )
        .join("");
    const grey = "color-mix(in srgb, var(--secondary-text-color) 10%, transparent)";
    const muted = "var(--secondary-text-color)";
    const svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
      ${band(h.cantTell, grey, 0, H - BOTTOM)}
      ${band(h.sun, SUN, H - BOTTOM + 2, BOTTOM - 2)}
      <line x1="0" y1="${H - BOTTOM}" x2="${W}" y2="${H - BOTTOM}" stroke="var(--divider-color)"
        vector-effect="non-scaling-stroke"></line>
      <path d="${path(h.clearSky)}" fill="none" stroke="${muted}" stroke-width="2"
        stroke-dasharray="5 4" vector-effect="non-scaling-stroke"></path>
      <path d="${path(h.measured)}" fill="none" stroke="#d97706" stroke-width="2.5"
        vector-effect="non-scaling-stroke"></path>
      ${today && now > from && now < to
        ? `<line x1="${x(now)}" y1="0" x2="${x(now)}" y2="${H}" stroke="var(--primary-text-color)"
            stroke-width="2" vector-effect="non-scaling-stroke"></line>`
        : ""}
    </svg>`;
    // The top of the scale, in the clear-sky sensor's unit (kW for power from 1,000 W)
    const expected = this._entities().expected;
    const power = Boolean(this._source.entities.expected_power);
    const scale = power && max >= 1000 ? { value: max / 1000, unit: "kW" } : {
      value: max,
      unit: hass.states[expected]?.attributes.unit_of_measurement ?? "",
    };
    const top = `${scale.value.toLocaleString(hass.locale?.language || hass.language, {
      maximumFractionDigits: scale.value < 10 ? 1 : 0,
    })} ${scale.unit}`;
    const hours = (to - from) / 3600000;
    const step = hours > 12 ? 3 : 2;
    const ticks = [];
    for (let at = from; at <= to; at += step * 3600000) {
      const left = (x(at) / W) * 100;
      if (left > 3 && left < 97) {
        ticks.push(`<span style="left: ${left}%">${escape(formatTime(hass, new Date(at)))}</span>`);
      }
    }
    const legend = [
      `<span><i style="width: 18px; height: 3px; background: #d97706"></i>${escape(c.measured)}</span>`,
      `<span><i style="width: 18px; border-top: 2px dashed var(--secondary-text-color)"></i>${escape(c.clearSky)}</span>`,
      `<span><i style="width: 14px; height: 10px; background: ${grey}; border: 1px solid var(--divider-color)"></i>${escape(c.cantTellLegend)}</span>`,
      `<span><i style="width: 14px; height: 5px; background: ${SUN}"></i>${escape(c.sawSun)}</span>`,
    ];
    return `<div class="part">${row}
      <div class="chart" role="img" aria-label="${escape(c.chart)}"><span class="max">${escape(top)}</span>${svg}</div>
      <div class="ticks">${ticks.join("")}</div>
      <div class="legend">${legend.join("")}</div></div>`;
  }

  /** Now (of the clear sky), the calibration, and when it calibrated, with Recalibrate. */
  _figures(t) {
    const hass = this._hass;
    const e = this._source.entities;
    const c = t.sourceCard;
    const { sensor, expected } = this._entities();
    const figures = [];
    const measured = sensor ? hass.states[sensor] : null;
    const clear = expected ? hass.states[expected] : null;
    if (usable(measured)) {
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(sensor)}"><div>
        <div class="label">${escape(c.now)}</div>
        <div class="value">${escape(hass.formatEntityState(measured))}${
          usable(clear) ? ` <span class="of">${escape(c.of(hass.formatEntityState(clear)))}</span>` : ""
        }</div></div></button>`);
    }
    let calibrated = null;
    for (const [role, label] of [
      ["performance_ratio", c.performanceRatio],
      ["lux_factor", c.luxFactor],
      ["saturation", c.saturation],
    ]) {
      const state = e[role] ? hass.states[e[role]] : null;
      if (!state) continue;
      const a = state.attributes;
      if (a.in_use === null || a.in_use === undefined) continue;
      calibrated = calibrated ?? a.calibrated_at ?? null;
      const basis =
        a.override !== null && a.override !== undefined
          ? c.override
          : a.calibration_hours
            ? c.fromHours(a.calibration_hours)
            : "";
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(e[role])}"><div>
        <div class="label">${escape(label)}</div>
        <div class="value">${escape(hass.formatEntityState(state, String(a.in_use)))}${
          basis ? ` <span class="of">${escape(basis)}</span>` : ""
        }</div></div></button>`);
    }
    if (e.recalibrate || calibrated) {
      figures.push(`<div class="figure"><div>
        <div class="label">${escape(c.calibrated)}</div>
        <div class="value">${escape(calibrated ? this._when(calibrated) : c.notYet)}</div></div>
        ${e.recalibrate
          ? `<button class="press" data-action="recalibrate">${escape(c.recalibrate)}</button>`
          : ""}</div>`);
    }
    return figures.length ? `<div class="figures">${figures.join("")}</div>` : "";
  }

  /** A moment as a time today, else as a short date and time. */
  _when(iso) {
    const hass = this._hass;
    const at = new Date(iso);
    if (Number.isNaN(at.getTime())) return iso;
    if (dayOf(hass, at) === dayOf(hass, new Date())) return formatTime(hass, at);
    return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: timeZone(hass),
    }).format(at);
  }

  _renderDialog(t) {
    const dialog = this.shadowRoot.querySelector("dialog");
    const entity = this._source.entities.view;
    const image = entity ? this._hass.states[entity] : null;
    if (!image) {
      dialog.close();
      return;
    }
    const html = `<div class="body">
      ${this._head(t, true)}<span class="spacer"></span>
        <button class="close" data-action="close" aria-label="${escape(t.sourceCard.close)}"
          title="${escape(t.sourceCard.close)}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <img src="${escape(this._url(image))}" alt="${escape(image.attributes.friendly_name ?? "")}"></div>`;
    if (dialog.dataset.html !== html) {
      dialog.dataset.html = html;
      dialog.innerHTML = html;
    }
    if (!dialog.open) dialog.showModal();
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button || !this._source) return;
    switch (button.dataset.action) {
      case "previous":
      case "next":
        if (this._key()) stepDay(this._hass, this._key(), button.dataset.action);
        break;
      case "more-info":
        fire(this, "hass-more-info", { entityId: button.dataset.entity });
        break;
      case "unfold":
        this._unfolded = true;
        this._render();
        break;
      case "enlarge":
        this._dialog = true;
        this._render();
        break;
      case "close":
        this.shadowRoot.querySelector("dialog").close();
        break;
      case "recalibrate":
        this._hass.callService("button", "press", { entity_id: this._source.entities.recalibrate });
        break;
    }
  }
}

/** The card's settings: the source, and a name instead of the device's. */
class SunExposureSourceCardEditor extends HTMLElement {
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
        name: "source",
        required: true,
        selector: { entity: { filter: { integration: DOMAIN, domain: "binary_sensor" } } },
      },
      { name: "name", selector: { text: {} } },
    ];
    this._form.computeLabel = (schema) =>
      schema.name === "source" ? t.sourceCard.source : t.card.name;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureSourceCard);
  customElements.define(`${CARD}-editor`, SunExposureSourceCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.sourceCard.pickerName,
    description: t.sourceCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
