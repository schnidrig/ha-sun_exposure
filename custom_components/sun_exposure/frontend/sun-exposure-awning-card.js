/**
 * The awning card (awnings add-on): one awning of Sun Exposure in one card.
 *
 *   type: custom:sun-exposure-awning-card
 *   awning: sensor.terrace_clear_sky_extension   # any entity of the awning
 *   name: Terrace           # optional: instead of the device's name
 *   picture: preview        # optional: preview (the default) or none
 *
 * It shows the name and whether the awning is needed under a clear sky
 * (Needed, Not needed); its preview, which a tap enlarges; until when it's
 * needed or when next (only with its calendar enabled); its clear-sky
 * extension and for which target, where its cover is now, and with a
 * motorised valance how far down it should be and the valance strategy to
 * switch; then each window and area it shades: what it needs, for a window
 * how far its blind may stay open with the awning where it is, for an area
 * how much of it is in shade now, its required shade, and Active to switch.
 *
 * The card finds the awning's other entities, its windows and its areas
 * itself, from the registry (sun-exposure-common.js).
 */

const VERSION = new URL(import.meta.url).search;
const { DOMAIN, escape, findAwning, fire, formatTime, dayOf, imageUrl, texts } =
  await import(`./sun-exposure-common.js${VERSION}`);

const CARD = "sun-exposure-awning-card";
const PICTURES = ["preview", "none"];
// How often the times move on
const TICK = 60 * 1000;

const SUN = "#f59e0b";

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  ha-card > div { display: contents; }
  .head { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .name { min-width: 0; padding: 0; border: none; background: none; font: inherit;
    font-size: 16px; font-weight: 600; color: var(--primary-text-color); text-align: left;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; }
  .chip { flex: none; margin-left: auto; padding: 4px 10px; border-radius: 999px; font-size: 12px;
    font-weight: 600; white-space: nowrap; color: var(--secondary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .chip.on { background: ${SUN}; color: #1f2328; }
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
  .figures { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 8px; }
  .figure { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 8px;
    border: none; font: inherit; text-align: left; color: var(--primary-text-color); cursor: pointer;
    background: color-mix(in srgb, var(--secondary-text-color) 7%, transparent); }
  .figure .label { font-size: 11px; color: var(--secondary-text-color); }
  .figure .value { font-size: 15px; font-weight: 600; }
  .figure .of { display: block; font-size: 12px; font-weight: 400;
    color: var(--secondary-text-color); }
  .bar { width: 8px; height: 28px; flex: none; position: relative; border-radius: 2px;
    background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); }
  .bar div { position: absolute; left: 0; right: 0; bottom: 0; border-radius: 2px;
    background: #d9a441; }
  .switch { display: flex; border: 1px solid var(--divider-color); border-radius: 8px;
    overflow: hidden; align-self: flex-start; }
  .switch button { padding: 7px 12px; border: none; background: none; font: inherit; font-size: 13px;
    color: var(--primary-text-color); cursor: pointer; }
  .switch button + button { border-left: 1px solid var(--divider-color); }
  .switch button.on { background: var(--primary-text-color); color: var(--card-background-color, #fff);
    font-weight: 600; }
  .targets { display: flex; flex-direction: column; gap: 4px; }
  .target { display: flex; align-items: center; gap: 10px; padding: 6px 0;
    border-top: 1px solid var(--divider-color); font-size: 13px; }
  .target ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); flex: none; }
  .target .what { flex: 1 1 auto; min-width: 0; }
  .target .tname { padding: 0; border: none; background: none; font: inherit; font-weight: 600;
    color: var(--primary-text-color); cursor: pointer; text-align: left; }
  .target .detail { display: block; color: var(--secondary-text-color); }
  .target .short { color: #b45309; }
  .toggle { flex: none; padding: 4px 10px; border-radius: 999px; font: inherit; font-size: 12px;
    font-weight: 600; cursor: pointer; border: 1.5px solid var(--divider-color); background: none;
    color: var(--secondary-text-color); }
  .toggle.on { border-color: transparent; color: var(--card-background-color, #fff);
    background: var(--primary-color); }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
  dialog { width: min(760px, 94vw); max-height: 92vh; box-sizing: border-box; padding: 18px;
    border: none; border-radius: 16px; background: var(--card-background-color, #fff);
    color: var(--primary-text-color); }
  dialog::backdrop { background: rgba(0, 0, 0, 0.55); }
  dialog .body { display: flex; flex-direction: column; gap: 12px; }
  dialog .title { font-size: 18px; font-weight: 600; flex: 1 1 auto; }
  dialog img { display: block; width: 100%; height: auto; border-radius: 10px; }
  .close { width: 36px; height: 36px; display: flex; align-items: center; justify-content: center;
    padding: 0; border: 1px solid var(--divider-color); border-radius: 8px; background: none;
    color: var(--primary-text-color); cursor: pointer; }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

const known = (state) => state && !["unknown", "unavailable"].includes(state.state);

class SunExposureAwningCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  /** An awning for the card picker's preview: the first one there is. */
  static getStubConfig(hass) {
    const entity = Object.values(hass.entities || {}).find(
      (e) =>
        e.platform === DOMAIN &&
        e.entity_id.startsWith("sensor.") &&
        e.translation_key === "clear_sky_extension"
    );
    return { awning: entity?.entity_id ?? "" };
  }

  setConfig(config) {
    if (!config?.awning) throw new Error("awning: an entity of the awning is required");
    if (config.picture !== undefined && !PICTURES.includes(config.picture)) {
      throw new Error(`picture: one of ${PICTURES.join(", ")}`);
    }
    this._config = config;
    this._awning = undefined;
    this._render();
  }

  set hass(hass) {
    const entities = this._hass?.entities;
    this._hass = hass;
    // Found again when the registry changes (an entity enabled, a rename)
    if (entities && hass.entities !== entities) this._awning = undefined;
    if (this._awning === undefined && !this._finding) this._find();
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
    }, TICK);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
  }

  async _find() {
    this._finding = true;
    try {
      this._awning = await findAwning(this._hass, this._config.awning);
    } catch (err) {
      console.error(`${CARD}: finding ${this._config.awning} failed`, err);
      this._awning = null;
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  /** The awning's targets, by the names its Clear-sky extension lists. */
  _targets() {
    const a = this._awning;
    const extension = a.entities.extension ? this._hass.states[a.entities.extension] : null;
    const needs = extension?.attributes?.targets ?? {};
    const short = extension?.attributes?.insufficient ?? [];
    return Object.keys(needs).map((title) => {
      const window = a.windows.find((w) => w.title === title);
      if (window) return { kind: "window", title, name: window.name, item: window, need: needs[title], short: short.includes(title) };
      const area = a.areas.find((x) => x.title === title);
      return { kind: "area", title, name: area?.name ?? title, item: area ?? null, need: needs[title], short: short.includes(title) };
    });
  }

  /** The states this card shows: it renders again only when one changes. */
  _states() {
    const a = this._awning;
    if (!a) return [];
    const ids = [...Object.values(a.entities)];
    const extension = a.entities.extension ? this._hass.states[a.entities.extension] : null;
    if (extension?.attributes?.cover) ids.push(extension.attributes.cover);
    if (extension?.attributes?.valance_cover) ids.push(extension.attributes.valance_cover);
    for (const target of this._targets()) {
      if (target.kind === "window") ids.push(target.item.openLimitAwning);
      else if (target.item) ids.push(...Object.values(target.item.entities));
    }
    return ids.map((id) => (id ? this._hass.states[id] : null));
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
        this._dialog = false;
      });
    }
    const states = this._states();
    const key = [this._hass.language, this._awning, this._dialog];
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
    const root = this.shadowRoot;
    const top = root.querySelector(".top");
    const pic = root.querySelector(".pic");
    const rest = root.querySelector(".rest");
    if (this._awning === undefined) {
      top.innerHTML = pic.innerHTML = rest.innerHTML = "";
      return;
    }
    if (!this._awning) {
      top.innerHTML = `<div class="warning">${escape(t.awningCard.notAnAwning)}</div>`;
      pic.innerHTML = rest.innerHTML = "";
      return;
    }
    top.innerHTML = this._head(t);
    this._setPicture(pic, t);
    rest.innerHTML = this._when(t) + this._figures(t) + this._strategy(t) + this._list(t);
    if (this._dialog) this._renderDialog(t);
  }

  _state(role) {
    const id = this._awning.entities[role];
    return id ? this._hass.states[id] : null;
  }

  _head(t) {
    const needed = this._state("needed");
    const on = needed?.state === "on";
    const label = !known(needed) ? t.awningCard.unknown : on ? t.awningCard.needed : t.awningCard.notNeeded;
    const name = this._config.name || this._awning.name;
    return `<div class="head"><button class="name" data-action="more-info">${escape(name)}</button>
      <span class="chip ${on ? "on" : ""}">${escape(label)}</span></div>`;
  }

  _preview() {
    if ((this._config.picture ?? "preview") === "none") return null;
    return this._state("preview");
  }

  /** The picture changes only when its URL does, so it isn't loaded again every minute. */
  _setPicture(pic, t) {
    const image = this._preview();
    const html = image
      ? `<button class="picture" data-action="enlarge" aria-label="${escape(t.awningCard.enlarge)}"
          title="${escape(t.awningCard.enlarge)}">
          <img src="${escape(imageUrl(image))}" alt="${escape(image.attributes.friendly_name ?? "")}">
          <span class="enlarge"><ha-icon icon="mdi:arrow-expand"></ha-icon></span></button>`
      : "";
    if (pic.dataset.html !== html) {
      pic.dataset.html = html;
      pic.innerHTML = html;
    }
  }

  /** Until when it's needed, or when next: from its calendar, if enabled. */
  _when(t) {
    const calendar = this._state("calendar");
    if (!known(calendar)) return "";
    const time = (text) => {
      const at = new Date(text.replace(" ", "T"));
      if (Number.isNaN(at.getTime())) return "";
      const hhmm = formatTime(this._hass, at);
      return dayOf(this._hass, at) === dayOf(this._hass, new Date())
        ? hhmm
        : `${t.card.tomorrow} ${hhmm}`;
    };
    const { start_time: start, end_time: end } = calendar.attributes;
    const on = calendar.state === "on";
    let text = t.awningCard.neededNone;
    if (on && end) text = t.awningCard.neededUntil(time(end));
    else if (start) text = t.awningCard.neededNext(time(start));
    return `<div class="when ${on ? "on" : ""}">
      <ha-icon icon="mdi:calendar-clock"></ha-icon><span>${escape(text)}</span></div>`;
  }

  _figures(t) {
    const hass = this._hass;
    const figures = [];
    const figure = (entityId, label, value, percent, of = "") =>
      figures.push(`<button class="figure" data-action="more-info" data-entity="${escape(entityId)}">
        ${
          percent === null
            ? ""
            : `<div class="bar" aria-hidden="true"><div style="height: ${percent}%"></div></div>`
        }
        <div><div class="label">${escape(label)}</div><div class="value">${escape(value)}${
          of ? ` <span class="of">${escape(of)}</span>` : ""
        }</div></div></button>`);
    const extension = this._state("extension");
    if (known(extension)) {
      const deciding = extension.attributes.deciding;
      const target = this._targets().find((x) => x.title === deciding);
      figure(
        extension.entity_id,
        t.awningCard.extension,
        hass.formatEntityState(extension),
        clamp(Number(extension.state)),
        deciding && Number(extension.state) > 0
          ? t.awningCard.forTarget(target?.name ?? deciding)
          : ""
      );
    }
    const cover = extension?.attributes?.cover ? hass.states[extension.attributes.cover] : null;
    if (cover) {
      const position = cover.attributes.current_position;
      const value =
        typeof position === "number"
          ? hass.formatEntityAttributeValue?.(cover, "current_position") ?? `${Math.round(position)} %`
          : hass.formatEntityState(cover);
      figure(cover.entity_id, t.awningCard.now, value, typeof position === "number" ? clamp(position) : null);
    }
    const valance = this._state("valance");
    if (known(valance)) {
      figure(valance.entity_id, t.awningCard.valance, hass.formatEntityState(valance), clamp(Number(valance.state)));
    }
    return figures.length ? `<div class="figures">${figures.join("")}</div>` : "";
  }

  /** The valance strategy, to switch (with a motorised valance). */
  _strategy(t) {
    const select = this._state("strategy");
    if (!known(select)) return "";
    return `<div class="switch" role="group">${(select.attributes.options ?? [])
      .map(
        (option) => `<button class="${option === select.state ? "on" : ""}"
          aria-pressed="${option === select.state}" data-action="strategy"
          data-option="${escape(option)}">${escape(t.awningCard.strategy[option] ?? option)}</button>`
      )
      .join("")}</div>`;
  }

  /** Each window and area: what it needs, and how it fares now. */
  _list(t) {
    const hass = this._hass;
    const rows = this._targets().map((target) => {
      const details = [
        target.short
          ? `<span class="short">${escape(t.awningCard.notEnough)}</span>`
          : escape(target.need > 0 ? t.awningCard.needs(`${Math.round(target.need)} %`) : t.awningCard.nothing),
      ];
      let more = target.item?.openLimitAwning ?? null;
      let toggle = "";
      if (target.kind === "window") {
        const limit = more ? hass.states[more] : null;
        if (known(limit)) details.push(escape(t.awningCard.mayStayOpen(hass.formatEntityState(limit))));
      } else if (target.item) {
        const e = target.item.entities;
        more = e.shade || e.sun || null;
        const shade = e.shade ? hass.states[e.shade] : null;
        if (known(shade)) details.push(escape(t.awningCard.inShade(hass.formatEntityState(shade))));
        const required = e.required ? hass.states[e.required] : null;
        if (known(required) && Number(required.state) < 100) {
          details.push(escape(t.awningCard.required(hass.formatEntityState(required))));
        }
        const active = e.active ? hass.states[e.active] : null;
        if (known(active)) {
          const on = active.state === "on";
          toggle = `<button class="toggle ${on ? "on" : ""}" aria-pressed="${on}" data-action="toggle"
            data-entity="${escape(active.entity_id)}">${escape(on ? t.awningCard.active : t.awningCard.inactive)}</button>`;
        }
      }
      const icon = target.kind === "window" ? "mdi:window-closed-variant" : "mdi:table-chair";
      return `<div class="target"><ha-icon icon="${icon}"></ha-icon>
        <div class="what"><button class="tname" data-action="more-info"
          ${more ? `data-entity="${escape(more)}"` : ""}>${escape(target.name)}</button>
        <span class="detail">${details.join(" · ")}</span></div>${toggle}</div>`;
    });
    return rows.length ? `<div class="targets">${rows.join("")}</div>` : "";
  }

  _renderDialog(t) {
    const dialog = this.shadowRoot.querySelector("dialog");
    const image = this._preview();
    if (!image) {
      dialog.close();
      return;
    }
    const html = `<div class="body"><div class="head">
        <span class="title">${escape(this._config.name || this._awning.name)}</span>
        <button class="close" data-action="close" aria-label="${escape(t.awningCard.close)}"
          title="${escape(t.awningCard.close)}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <img src="${escape(imageUrl(image))}" alt="${escape(image.attributes.friendly_name ?? "")}"></div>`;
    if (dialog.dataset.html !== html) {
      dialog.dataset.html = html;
      dialog.innerHTML = html;
    }
    if (!dialog.open) dialog.showModal();
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button || !this._awning) return;
    const a = this._awning.entities;
    switch (button.dataset.action) {
      case "more-info":
        fire(this, "hass-more-info", {
          entityId: button.dataset.entity || a.extension || a.needed,
        });
        break;
      case "enlarge":
        this._dialog = true;
        this._render();
        break;
      case "close":
        this.shadowRoot.querySelector("dialog").close();
        break;
      case "strategy":
        this._hass.callService("select", "select_option", {
          entity_id: a.strategy,
          option: button.dataset.option,
        });
        break;
      case "toggle":
        this._hass.callService("switch", "toggle", { entity_id: button.dataset.entity });
        break;
    }
  }
}

function clamp(value) {
  return Math.min(Math.max(Number.isFinite(value) ? value : 0, 0), 100);
}

/** The card's settings: the awning, a name instead of the device's, the picture. */
class SunExposureAwningCardEditor extends HTMLElement {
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
        name: "awning",
        required: true,
        selector: { entity: { filter: { integration: DOMAIN, domain: "sensor" } } },
      },
      { name: "name", selector: { text: {} } },
      {
        name: "picture",
        selector: {
          select: {
            mode: "dropdown",
            options: PICTURES.map((value) => ({ value, label: t.awningCard.pictures[value] })),
          },
        },
      },
    ];
    this._form.computeLabel = (schema) => t.awningCard[schema.name] ?? schema.name;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, SunExposureAwningCard);
  customElements.define(`${CARD}-editor`, SunExposureAwningCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.awningCard.pickerName,
    description: t.awningCard.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-sun_exposure#overview-dashboard",
  });
}
