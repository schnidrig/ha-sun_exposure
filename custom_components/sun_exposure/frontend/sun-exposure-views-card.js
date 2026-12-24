/**
 * Lovelace card: the view out of every window, as a gallery.
 *
 *   type: custom:sun-exposure-views-card
 *   windows:                       # optional: any entity of each window;
 *     - binary_sensor.living_room_sunshine   # by default all of them
 *   picture: view                  # optional: view (the default) or wide
 *   group_by: floor                # optional: floor, area or none; by default
 *                                  # floor if any window's area has one, else
 *                                  # area if any has one
 *   order: sun                     # optional: sun (the way the sun goes round,
 *                                  # the default) or name
 *   areas: true                    # optional: false leaves out the areas
 *
 * Each window has a tile: its name, where it faces, whether the sun shines
 * in, its picture, and until when the clear-sky sun shines in or when it
 * comes next. A switch at the top shows the view or the wide view of all
 * windows at once (remembered in this browser). Tap a picture to enlarge it.
 *
 * With the awnings add-on, each area with a view gets a tile too, after the
 * windows of its group (unless windows are listed, or areas: false): its
 * view (an area has only the one), whether the sun is on it, and until
 * when. Areas have no sunshine sensor: clear-sky only.
 */

const VERSION = new URL(import.meta.url).search;
const {
  DOMAIN,
  cardWindows,
  escape,
  facing,
  fire,
  imageUrl,
  sunNow,
  texts,
  viewAreas,
  whenText,
} = await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-views-card";
const PICTURES = ["view", "wide"];
const GROUP_BY = ["floor", "area", "none"];
const ORDER = ["sun", "name"];
// Where the switch's choice is kept, for all views cards in this browser
const STORED = "sun-exposure-views-picture";
const TICK = 60 * 1000;
const SUN = "#f59e0b";

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 14px; }
  .bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .bar .label { font-size: 13px; color: var(--secondary-text-color); }
  .switch { display: flex; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; }
  .switch button { padding: 7px 12px; border: none; background: none; font: inherit; font-size: 13px;
    color: var(--primary-text-color); cursor: pointer; }
  .switch button + button { border-left: 1px solid var(--divider-color); }
  .switch button.on { background: var(--primary-text-color); color: var(--card-background-color, #fff);
    font-weight: 600; }
  h3 { margin: 6px 0 -4px; font-size: 15px; font-weight: 600; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
    gap: 14px; }
  .tile { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .head { display: flex; align-items: center; gap: 8px; min-width: 0; flex-wrap: wrap; }
  .name { min-width: 0; padding: 0; border: none; background: none; font: inherit;
    font-size: 15px; font-weight: 600; color: var(--primary-text-color); text-align: left;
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
  .when { display: flex; align-items: center; gap: 8px; font-size: 13px;
    color: var(--secondary-text-color); }
  .when ha-icon { --mdc-icon-size: 18px; }
  .when.on ha-icon { color: #d97706; }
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

/** The picture a window shows for a choice: that one, else the other one. */
function pictureOf(w, which) {
  return which === "wide" ? w.wide || w.view : w.view || w.wide;
}

class SunExposureViewsCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    if (config?.picture !== undefined && !PICTURES.includes(config.picture)) {
      throw new Error(`picture: one of ${PICTURES.join(", ")}`);
    }
    if (config?.group_by !== undefined && !GROUP_BY.includes(config.group_by)) {
      throw new Error(`group_by: one of ${GROUP_BY.join(", ")}`);
    }
    if (config?.order !== undefined && !ORDER.includes(config.order)) {
      throw new Error(`order: one of ${ORDER.join(", ")}`);
    }
    this._config = config ?? {};
    this._windows = undefined;
    this._areas = [];
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._windows === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 12;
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
      this._windows = await cardWindows(this._hass, this._config.windows);
      const listed = Array.isArray(this._config.windows) && this._config.windows.length;
      this._areas =
        listed || this._config.areas === false ? [] : await viewAreas(this._hass);
    } catch (err) {
      console.error(`${CARD}: finding the windows failed`, err);
      this._windows = this._windows ?? [];
      this._areas = [];
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  /** The switch's choice: this browser's last one, else the card's setting, else view. */
  get _which() {
    let stored = null;
    try {
      stored = localStorage.getItem(STORED);
    } catch (err) {
      // Storage may be off
    }
    return PICTURES.includes(stored) ? stored : this._config.picture ?? "view";
  }

  /** The windows and the areas, as the tiles take them. */
  _all() {
    return [...(this._windows ?? []), ...(this._areas ?? [])];
  }

  /** The windows with a picture, then the areas, grouped by floor or area (or not), each group with its heading. */
  _groups(t) {
    const shown = this._all().filter((w) => w.view || w.wide);
    if (this._config.order === "name") shown.sort((a, b) => a.name.localeCompare(b.name));
    let by = this._config.group_by;
    if (!by) {
      by = shown.some((w) => w.floor) ? "floor" : shown.some((w) => w.area) ? "area" : "none";
    }
    if (by === "none") return [{ heading: null, windows: shown }];
    const groups = new Map();
    for (const w of shown) {
      const key = (by === "floor" ? w.floor?.name : w.area) || t.other;
      if (!groups.has(key)) groups.set(key, { heading: key, level: w.floor?.level, windows: [] });
      groups.get(key).windows.push(w);
    }
    const rank = (g) => (g.heading === t.other ? Infinity : by === "floor" ? g.level ?? Infinity : 0);
    return [...groups.values()].sort(
      (a, b) =>
        rank(a) - rank(b) ||
        (a.heading === t.other) - (b.heading === t.other) ||
        a.heading.localeCompare(b.heading)
    );
  }

  /** The states this card shows: it renders again only when one changes. */
  _states() {
    return this._all().flatMap((w) =>
      [w.sunshine, w.clearSky, w.view, w.wide].map((e) => (e ? this._hass.states[e] : null))
    );
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card></ha-card><dialog></dialog>`;
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      this.shadowRoot.querySelector("dialog").addEventListener("close", () => {
        this._dialog = null;
      });
    }
    const states = this._states();
    const key = [this._hass.language, this._windows, this._areas, this._which, this._dialog?.window, this._dialog?.which];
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
    if (this._windows === undefined) {
      card.innerHTML = "";
      return;
    }
    const groups = this._groups(t);
    if (!groups.some((g) => g.windows.length)) {
      card.innerHTML = `<div class="warning">${escape(t.viewsCard.noImages)}</div>`;
      return;
    }
    const which = this._which;
    const html =
      `<div class="bar"><span class="label">${escape(t.viewsCard.pictures)}</span>${this._switch(t, which, "pick")}</div>` +
      groups
        .map(
          (g) =>
            (g.heading ? `<h3>${escape(g.heading)}</h3>` : "") +
            `<div class="grid">${g.windows.map((w) => this._tile(t, w, which)).join("")}</div>`
        )
        .join("");
    // Pictures load again only when one of them changes
    if (card.dataset.html !== html) {
      card.dataset.html = html;
      card.innerHTML = html;
    }
    if (this._dialog) this._renderDialog(t);
  }

  _switch(t, which, action) {
    return `<div class="switch" role="group">${PICTURES.map(
      (p) => `<button class="${p === which ? "on" : ""}" aria-pressed="${p === which}"
        data-action="${action}" data-which="${p}">${escape(t.card[p])}</button>`
    ).join("")}</div>`;
  }

  _head(t, w, title) {
    const now = sunNow(this._hass, w);
    const label = {
      sun: w.kind === "area" ? t.viewsCard.sunOn : t.card.sunIn,
      clouds: t.card.clouds,
      none: t.card.noSun,
      unknown: t.card.unknown,
    }[now];
    const faces = facing(t, w.orientation);
    const name = title
      ? `<span class="title">${escape(w.name)}</span>`
      : `<button class="name" data-action="more-info" data-entity="${escape(w.sunshine || w.clearSky || "")}">${escape(w.name)}</button>`;
    return `<div class="head">${name}${faces ? `<span class="facing">${escape(faces)}</span>` : ""}
      <span class="chip ${now}">${escape(label)}</span>`;
  }

  _when(t, w) {
    const text = whenText(this._hass, w, t);
    if (!text) return "";
    const on = sunNow(this._hass, w) === "sun";
    return `<div class="when ${on ? "on" : ""}">
      <ha-icon icon="${on ? "mdi:white-balance-sunny" : "mdi:weather-sunny-off"}"></ha-icon>
      <span>${escape(text)}</span></div>`;
  }

  _tile(t, w, which) {
    const entity = pictureOf(w, which);
    const image = entity ? this._hass.states[entity] : null;
    const picture = image
      ? `<button class="picture" data-action="enlarge" data-window="${escape(w.entryId)}"
          aria-label="${escape(t.card.enlarge)}" title="${escape(t.card.enlarge)}">
          <img loading="lazy" src="${escape(imageUrl(image))}" alt="${escape(image.attributes.friendly_name ?? "")}">
          <span class="enlarge"><ha-icon icon="mdi:arrow-expand"></ha-icon></span></button>`
      : "";
    return `<div class="tile">${this._head(t, w, false)}</div>${picture}${this._when(t, w)}</div>`;
  }

  _renderDialog(t) {
    const dialog = this.shadowRoot.querySelector("dialog");
    const w = this._all().find((x) => x.entryId === this._dialog.window);
    const entity = w && pictureOf(w, this._dialog.which);
    const image = entity ? this._hass.states[entity] : null;
    if (!image) {
      dialog.close();
      return;
    }
    const shown = entity === w.wide ? "wide" : "view";
    const html = `<div class="body">
      ${this._head(t, w, true)}<span class="spacer"></span>
        ${w.view && w.wide ? this._switch(t, shown, "show") : ""}
        <button class="close" data-action="close" aria-label="${escape(t.card.close)}"
          title="${escape(t.card.close)}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <img src="${escape(imageUrl(image))}" alt="${escape(image.attributes.friendly_name ?? "")}">
      ${this._when(t, w)}</div>`;
    if (dialog.dataset.html !== html) {
      dialog.dataset.html = html;
      dialog.innerHTML = html;
    }
    if (!dialog.open) dialog.showModal();
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button) return;
    switch (button.dataset.action) {
      case "pick":
        try {
          localStorage.setItem(STORED, button.dataset.which);
        } catch (err) {
          // Storage may be off: the choice lasts until the page reloads
          this._config = { ...this._config, picture: button.dataset.which };
        }
        this._render();
        break;
      case "more-info":
        if (button.dataset.entity) fire(this, "hass-more-info", { entityId: button.dataset.entity });
        break;
      case "enlarge":
        this._dialog = { window: button.dataset.window, which: this._which };
        this._render();
        break;
      case "show":
        this._dialog = { ...this._dialog, which: button.dataset.which };
        this._render();
        break;
      case "close":
        this.shadowRoot.querySelector("dialog").close();
        break;
    }
  }
}

/** The card's settings: which windows, the picture, the grouping. */
class SunExposureViewsCardEditor extends HTMLElement {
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
        name: "windows",
        selector: {
          entity: { multiple: true, filter: { integration: DOMAIN, domain: "binary_sensor" } },
        },
      },
      {
        name: "picture",
        selector: {
          select: {
            mode: "dropdown",
            options: PICTURES.map((value) => ({ value, label: t.card[value] })),
          },
        },
      },
      {
        name: "group_by",
        selector: {
          select: {
            mode: "dropdown",
            options: GROUP_BY.map((value) => ({ value, label: t.viewsCard.groups[value] })),
          },
        },
      },
    ];
    this._form.computeLabel = (schema) =>
      ({ windows: t.windows, picture: t.card.picture, group_by: t.viewsCard.groupBy })[schema.name];
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureViewsCard);
  customElements.define(`${CARD}-editor`, SunExposureViewsCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.viewsCard.pickerName,
    description: t.viewsCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
