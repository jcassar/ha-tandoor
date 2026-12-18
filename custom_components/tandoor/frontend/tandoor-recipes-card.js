/* The recipe picker card of Home Assistant's tandoor integration: choose Tandoor recipes and push them to Joomla.
 *
 *   type: custom:tandoor-recipes-card
 *   title: Recipes to Joomla                  # optional
 *   script: script.tandoor_recipe_to_joomla   # the script run for each recipe (see the integration's Joomla guide)
 *   space: ...                                # optional: a config entry ID or title, when there are several spaces
 *   height: 520                               # optional: the list's height in pixels before it scrolls
 *   joomla_category: 10                       # optional: the Joomla category the recipes go to, to show for each
 *                                             # recipe whether it is there and still the same as in Tandoor
 *
 * Each recipe shows its picture, name, description, times and keywords; the checkboxes on the left choose them. The
 * button runs the script once per chosen recipe, one after the other, with recipe (the name), recipe_id and publish
 * (the switch), and shows each one's result: the article's number, or why Joomla refused it. A recipe already on
 * Joomla (with joomla_category) is sent with its article_id too: the script then updates that article.
 *
 * With joomla_category, each recipe also shows its status, from the category's articles (joomla.get_articles): not
 * on Joomla, on Joomla (published or not, with the article's number), or changed in Tandoor since it was sent. An
 * article is a recipe's by its note ("Tandoor recipe 14 · <when the recipe last changed>", which the script writes)
 * or else by its alias; without that time in the note, by the article's creation date. Filters above the list show
 * the recipes of one status, and those whose article waits unpublished (changed or not).
 *
 * A recipe also drags: dropped on a day of the meals card (tandoor-meals-card), it is planned in Tandoor.
 *
 * The recipes come from the integration over the websocket (tandoor/recipes); their pictures from Home Assistant
 * (/api/tandoor/image/...), fetched signed in, so they show wherever Home Assistant does.
 *
 * Plain JavaScript, no build step and no library: one custom element with a shadow root.
 *
 * Copyright (c) 2026 Cassar & Son Industries L.L.C.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

const ICONS = {
  search: "M9.5,3A6.5,6.5 0 0,1 16,9.5C16,11.11 15.41,12.59 14.44,13.73L14.71,14H15.5L20.5,19L19,20.5L14,15.5V14.71L13.73,14.44C12.59,15.41 11.11,16 9.5,16A6.5,6.5 0 0,1 3,9.5A6.5,6.5 0 0,1 9.5,3M9.5,5C7,5 5,7 5,9.5C5,12 7,14 9.5,14C12,14 14,12 14,9.5C14,7 12,5 9.5,5Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  refresh: "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
  clock: "M12,20A8,8 0 0,0 20,12A8,8 0 0,0 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22C6.47,22 2,17.5 2,12A10,10 0 0,1 12,2M12.5,7V12.25L17,14.92L16.25,16.15L11,13V7H12.5Z",
  open: "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  minus: "M19,13H5V11H19V13Z",
  alert: "M13,13H11V7H13M13,17H11V15H13M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2Z",
  send: "M2,21L23,12L2,3V10L17,12L2,14V21Z",
  dish: "M11,9H9V2H7V9H5V2H3V9C3,11.12 4.66,12.84 6.75,12.97V22H9.25V12.97C11.34,12.84 13,11.12 13,9V2H11V9M16,6V14H18.5V22H21V2C18.24,2 16,4.24 16,6Z",
  people: "M16,13C15.71,13 15.38,13 15.03,13.05C16.19,13.89 17,15 17,16.5V19H23V16.5C23,14.17 18.33,13 16,13M8,13C5.67,13 1,14.17 1,16.5V19H15V16.5C15,14.17 10.33,13 8,13M8,11A3,3 0 0,0 11,8A3,3 0 0,0 8,5A3,3 0 0,0 5,8A3,3 0 0,0 8,11M16,11A3,3 0 0,0 19,8A3,3 0 0,0 16,5A3,3 0 0,0 13,8A3,3 0 0,0 16,11Z",
};

const icon = (name, cls = "") => `<svg class="icon ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`;

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** 90 → "1 h 30 min"; 0 → "". */
function minutes(value) {
  const m = Math.round(Number(value) || 0);
  if (m <= 0) return "";
  const h = Math.floor(m / 60);
  return h ? `${h} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`;
}

/** The keywords worth a chip: not the source site's name, which Tandoor adds as a keyword on import. */
const SITE = /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/i;
const chipWords = (keywords) => keywords.filter((k) => !SITE.test(k));

/** A name as the script makes the article's alias: "Poulet à l'ail" → "poulet-a-l-ail". */
const slug = (v) => String(v ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");

/** A Joomla date ("2026-12-16 15:04:05", in UTC) or an ISO one, as milliseconds; NaN when there is none. */
function when(value) {
  if (!value) return NaN;
  const v = String(value).trim();
  return Date.parse(/^\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?$/.test(v) ? `${v.replace(" ", "T")}Z` : v);
}

/** The integration's logo, served by Home Assistant (frontend.py). */
const LOGO = "/tandoor/logo.png";

const NOTE = /Tandoor recipe (\d+)(?:\s*·\s*(\S+))?/;

const FILTERS = [
  ["all", "All"],
  ["none", "Not on Joomla"],
  ["changed", "Changed"],
  ["same", "On Joomla"],
  ["unpublished", "Unpublished"],
];

/** Whether a recipe's Joomla status is one a filter shows: its kind, or, for Unpublished, an article not published. */
const shows = (filter, status) => filter === "all"
  || (filter === "unpublished" ? !!status?.article && status.article.state !== "published" : status?.kind === filter);

/** Accents and case set aside, for the search. */
const fold = (v) => String(v ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

const STYLE = `
  :host { display: block; }
  [hidden] { display: none !important; }
  ha-card { overflow: clip; display: flex; flex-direction: column; }
  .icon { width: 20px; height: 20px; fill: currentColor; flex: none; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
  button:disabled { cursor: default; }

  header { display: flex; align-items: center; gap: 14px; padding: 18px 18px 12px; }
  .badge { width: 46px; height: 46px; border-radius: 12px; display: grid; place-items: center; flex: none;
    background: #fff; box-shadow: 0 2px 10px rgba(0, 0, 0, .14); overflow: hidden; }
  .badge img { width: 40px; height: 40px; display: block; }
  .titles { flex: 1; min-width: 0; }
  h1 { margin: 0; font-size: 1.15rem; font-weight: 600; line-height: 1.3; color: var(--primary-text-color); }
  .sub { font-size: .85rem; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .round { width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center;
    color: var(--secondary-text-color); transition: background .15s, color .15s; }
  .round:hover:not(:disabled) { background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--primary-text-color); }
  .round.spin .icon { animation: spin 1s linear infinite; }

  .search { margin: 0 18px; display: flex; align-items: center; gap: 8px; height: 42px; padding: 0 8px 0 14px;
    border-radius: 21px; background: var(--secondary-background-color, rgba(127,127,127,.1));
    border: 1px solid transparent; transition: border-color .15s, background .15s; color: var(--secondary-text-color); }
  .search:focus-within { border-color: var(--primary-color); background: var(--card-background-color); }
  .search input { flex: 1; min-width: 0; border: 0; outline: 0; background: none; font: inherit; font-size: .95rem;
    color: var(--primary-text-color); }
  .search .round { width: 28px; height: 28px; }
  .search .round .icon { width: 16px; height: 16px; }

  .bar { display: flex; align-items: center; gap: 10px; padding: 12px 18px 8px; font-size: .85rem;
    color: var(--secondary-text-color); }
  .bar .all { display: flex; align-items: center; gap: 10px; }
  .bar .spacer { flex: 1; }
  .count { padding: 2px 10px; border-radius: 10px; font-weight: 600; font-size: .8rem;
    background: rgba(var(--rgb-primary-color, 3, 169, 244), .14); color: var(--primary-color); }
  .link { color: var(--primary-color); font-weight: 500; }
  .link:hover { text-decoration: underline; }

  .box { width: 22px; height: 22px; border-radius: 7px; flex: none; display: grid; place-items: center;
    border: 2px solid var(--secondary-text-color); color: transparent; transition: all .15s ease; box-sizing: border-box; }
  .box .icon { width: 16px; height: 16px; transform: scale(.4); transition: transform .15s ease; }
  .on > .box, .box.on, .box.some { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .on > .box .icon, .box.on .icon, .box.some .icon { transform: scale(1); }

  .list { overflow-y: auto; padding: 2px 10px 10px; scrollbar-width: thin; }
  .row { display: flex; align-items: center; gap: 14px; padding: 10px; border-radius: 14px; cursor: pointer;
    position: relative; transition: background .15s; outline: none; }
  .row + .row { margin-top: 2px; }
  .row:hover, .row:focus-visible { background: var(--secondary-background-color, rgba(127,127,127,.08)); }
  .row.on { background: rgba(var(--rgb-primary-color, 3, 169, 244), .10); }
  .row.on:hover { background: rgba(var(--rgb-primary-color, 3, 169, 244), .15); }
  .thumb { width: 60px; height: 60px; border-radius: 14px; flex: none; overflow: hidden; position: relative;
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .25), rgba(var(--rgb-primary-color, 3, 169, 244), .08));
    color: var(--primary-color); display: grid; place-items: center; }
  .thumb .icon { width: 24px; height: 24px; opacity: .7; }
  .thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity .3s; }
  .thumb img.loaded { opacity: 1; }
  .text { flex: 1; min-width: 0; }
  .name { font-weight: 600; font-size: .98rem; color: var(--primary-text-color); line-height: 1.3;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .desc { font-size: .85rem; color: var(--secondary-text-color); line-height: 1.35; margin-top: 2px;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .desc.none { font-style: italic; opacity: .7; }
  .meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: 6px; font-size: .75rem;
    color: var(--secondary-text-color); }
  .meta .icon { width: 14px; height: 14px; }
  .meta .time { display: inline-flex; align-items: center; gap: 4px; margin-right: 4px; }
  .chip { padding: 1px 8px; border-radius: 9px; background: var(--secondary-background-color, rgba(127,127,127,.12));
    white-space: nowrap; }
  .result { font-size: .8rem; margin-top: 4px; font-weight: 500; }
  .result.ok { color: var(--success-color, #43a047); }
  .result.err { color: var(--error-color, #db4437); }
  .open { opacity: 0; color: var(--secondary-text-color); }
  .row:hover .open, .row:focus-within .open { opacity: 1; }
  .open .icon { width: 18px; height: 18px; }
  .state { width: 28px; height: 28px; flex: none; display: grid; place-items: center; border-radius: 50%; }
  .state.ok { background: var(--success-color, #43a047); color: #fff; animation: pop .25s ease; }
  .state.err { color: var(--error-color, #db4437); }
  .state.err .icon { width: 24px; height: 24px; }
  .state .icon { width: 18px; height: 18px; }
  .spinner { width: 20px; height: 20px; border-radius: 50%; border: 2.5px solid rgba(var(--rgb-primary-color, 3, 169, 244), .25);
    border-top-color: var(--primary-color); animation: spin .8s linear infinite; }

  .skeleton .thumb, .skeleton .line { background: linear-gradient(90deg, rgba(127,127,127,.12) 25%, rgba(127,127,127,.22) 37%, rgba(127,127,127,.12) 63%);
    background-size: 400% 100%; animation: shimmer 1.4s ease infinite; }
  .skeleton .line { height: 12px; border-radius: 6px; margin: 6px 0; }
  .empty { text-align: center; padding: 36px 18px; color: var(--secondary-text-color); }
  .empty .icon { width: 40px; height: 40px; opacity: .5; display: block; margin: 0 auto 8px; }
  .empty.err { color: var(--error-color, #db4437); }

  /* Kept at the bottom of the screen while the card is longer than it: the button is always in reach. */
  footer { position: sticky; bottom: 0; z-index: 1; display: flex; align-items: center; gap: 12px; padding: 12px 18px 16px;
    border-top: 1px solid var(--divider-color, rgba(127,127,127,.2));
    background: var(--ha-card-background, var(--card-background-color, #fff)); border-radius: 0 0 var(--ha-card-border-radius, 12px) var(--ha-card-border-radius, 12px); }
  .progress { position: absolute; left: 0; top: -1px; height: 3px; width: 0; background: var(--primary-color);
    transition: width .3s ease; border-radius: 0 2px 2px 0; }
  .toggle { display: flex; align-items: center; gap: 12px; font-size: .9rem; color: var(--primary-text-color); user-select: none; text-align: left; }
  .toggle .label { display: flex; flex-direction: column; line-height: 1.25; }
  .switch { width: 38px; height: 22px; border-radius: 11px; background: var(--disabled-color, rgba(127,127,127,.4));
    position: relative; transition: background .2s; flex: none; }
  .switch::after { content: ""; position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%;
    background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,.3); transition: transform .2s; }
  .toggle.on .switch { background: var(--primary-color); }
  .toggle.on .switch::after { transform: translateX(16px); }
  .hint { font-size: .75rem; color: var(--secondary-text-color); }
  footer .spacer { flex: 1; }
  .push { display: inline-flex; align-items: center; gap: 8px; height: 42px; padding: 0 20px; border-radius: 21px;
    background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 600; font-size: .95rem;
    box-shadow: 0 2px 8px rgba(var(--rgb-primary-color, 3, 169, 244), .35); transition: transform .1s, box-shadow .2s, opacity .2s; }
  .push:hover:not(:disabled) { box-shadow: 0 4px 14px rgba(var(--rgb-primary-color, 3, 169, 244), .45); }
  .push:active:not(:disabled) { transform: scale(.97); }
  .push:disabled { opacity: .45; box-shadow: none; }
  .push .icon { width: 18px; height: 18px; }
  .push .spinner { width: 16px; height: 16px; border-color: rgba(255,255,255,.35); border-top-color: #fff; }

  .filters { display: flex; gap: 6px; padding: 12px 18px 0; overflow-x: auto; scrollbar-width: none; }
  .filters button { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 12px; border-radius: 15px;
    font-size: .82rem; font-weight: 500; white-space: nowrap; color: var(--secondary-text-color);
    border: 1px solid var(--divider-color, rgba(127,127,127,.3)); transition: all .15s; }
  .filters button:hover { color: var(--primary-text-color); border-color: var(--secondary-text-color); }
  .filters button.on { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .filters .n { font-size: .75rem; opacity: .75; }
  .pill { display: inline-flex; align-items: center; gap: 5px; padding: 1px 9px 1px 7px; border-radius: 9px;
    font-weight: 600; white-space: nowrap; text-decoration: none; }
  .pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }
  a.pill:hover { text-decoration: underline; }
  .pill.none { color: var(--secondary-text-color); background: var(--secondary-background-color, rgba(127,127,127,.12)); font-weight: 500; }
  .pill.none::before { background: transparent; border: 1.5px solid currentColor; width: 5px; height: 5px; }
  .pill.published { color: var(--success-color, #43a047); background: rgba(67, 160, 71, .14); }
  .pill.unpublished { color: var(--info-color, #039be5); background: rgba(3, 155, 229, .13); }
  .pill.changed { color: var(--warning-color, #f09000); background: rgba(240, 144, 0, .15); }
  .joomla-err { margin: 10px 18px 0; font-size: .8rem; color: var(--warning-color, #f09000); }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes pop { from { transform: scale(.4); } to { transform: scale(1); } }
  @keyframes shimmer { from { background-position: 100% 50%; } to { background-position: 0 50%; } }
  @media (max-width: 450px) { .hint { display: none; } .push { padding: 0 16px; } .meta .chip:nth-of-type(n+2) { display: none; } }
`;

/** The recipe count of every Tandoor space (its Recipes sensor, read every minute): when it changes, a recipe was
 *  added or deleted, and the card reads its list again. */
const rcRecipeStamp = (hass) => Object.values(hass?.entities || {})
  .filter((e) => e.platform === "tandoor" && e.translation_key === "recipes")
  .map((e) => hass.states[e.entity_id]?.state).join(",");

class TandoorRecipesCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._recipes = null; // null while loading
    this._error = "";
    this._query = "";
    this._selected = new Set();
    this._status = new Map(); // recipe ID -> {state: "busy" | "ok" | "err", text}
    this._pictures = new Map(); // recipe ID -> object URL (or "" when it failed)
    this._publish = false;
    this._articles = null; // recipe ID -> its Joomla article, or null when the status is not shown
    this._byAlias = new Map();
    this._joomlaError = "";
    this._filter = "all";
    this._busy = false;
    this._done = 0;
    this._total = 0;
  }

  static getStubConfig() {
    return { script: "script.tandoor_recipe_to_joomla" };
  }

  /** The visual editor (tandoor-card-editor, in tandoor-card.js). */
  static getConfigElement() {
    const text = window.tandoorEditorText;
    return window.tandoorCardEditor({
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "script", required: true, selector: { entity: { domain: "script" } } },
        window.tandoorEditorFields.space,
        { name: "joomla_category", selector: { number: { min: 1, step: 1, mode: "box" } } },
        { name: "height", selector: { number: { min: 200, max: 2000, step: 10, mode: "box", unit_of_measurement: "px" } } },
      ],
      labels: {
        ...text.labels,
        script: "Script run for each recipe",
        joomla_category: "Joomla category ID",
        height: "List height",
      },
      help: {
        ...text.help,
        script: "The script of the Joomla guide (script.tandoor_recipe_to_joomla).",
        joomla_category: "The category the recipes go to: shows which recipes are on Joomla, and whether they changed since.",
        height: "Before the list scrolls.",
      },
      defaults: { title: "Recipes to Joomla", script: "script.tandoor_recipe_to_joomla", height: 520 },
    });
  }

  setConfig(config) {
    this._config = { title: "Recipes to Joomla", script: "script.tandoor_recipe_to_joomla", height: 520, ...config };
    if (this._config.joomla_category !== undefined && !(Number(this._config.joomla_category) > 0)) {
      throw new Error("joomla_category: the Joomla category's ID, a number");
    }
    if (!/^script\.[a-z0-9_]+$/.test(this._config.script)) throw new Error("script: a script's entity ID, such as script.tandoor_recipe_to_joomla");
    if (this.shadowRoot.childElementCount) this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    const stamp = rcRecipeStamp(hass);
    if (first) {
      this._stamp = stamp;
      this._render();
      this._load();
    } else if (stamp !== this._stamp && this._recipes) {
      this._stamp = stamp;
      if (!this._busy) this._load(true);
    }
  }

  getCardSize() {
    return Math.ceil((Number(this._config?.height) || 520) / 50) + 3;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  disconnectedCallback() {
    this._observer?.disconnect();
  }

  // ------------------------------------------------------------------ data

  /** The recipes (and the Joomla articles); quietly, without "Loading", when a recipe was added or deleted. */
  async _load(quiet = false) {
    if (!quiet) {
      this._recipes = null;
      this._render();
    }
    this._error = "";
    try {
      const msg = { type: "tandoor/recipes" };
      if (this._config.space) msg.space = this._config.space;
      const [answer] = await Promise.all([this._hass.connection.sendMessagePromise(msg), this._loadJoomla()]);
      this._space = answer.space;
      this._recipes = answer.recipes;
      const ids = new Set(this._recipes.map((r) => r.id));
      this._selected = new Set([...this._selected].filter((id) => ids.has(id)));
    } catch (err) {
      this._error = err?.message || String(err);
      this._recipes = [];
    }
    this._render();
  }

  /** The category's articles, by the recipe they hold (their note) and by alias. */
  async _loadJoomla() {
    if (!this._config.joomla_category) return;
    try {
      const answer = await this._hass.connection.sendMessagePromise({
        type: "call_service",
        domain: "joomla",
        service: "get_articles",
        service_data: { category_id: Number(this._config.joomla_category), limit: 500 },
        return_response: true,
      });
      const byId = new Map();
      const byAlias = new Map();
      for (const article of answer?.response?.articles || []) {
        const m = NOTE.exec(article.note || "");
        if (m && !byId.has(Number(m[1]))) byId.set(Number(m[1]), { ...article, tandoor_time: m[2] || null });
        if (article.alias && !byAlias.has(article.alias)) byAlias.set(article.alias, { ...article, tandoor_time: null });
      }
      this._articles = byId;
      this._byAlias = byAlias;
      this._joomlaError = "";
    } catch (err) {
      this._articles = null;
      this._joomlaError = `No Joomla status: ${err?.message || err}`;
    }
  }

  /** A recipe's place on Joomla: {kind: "none" | "same" | "changed", article}; null when not shown. */
  _status_of(recipe) {
    if (!this._articles) return null;
    const article = this._articles.get(recipe.id) || this._byAlias.get(slug(recipe.name));
    if (!article) return { kind: "none" };
    let changed;
    if (article.tandoor_time) changed = recipe.updated_at && article.tandoor_time !== recipe.updated_at;
    else changed = when(recipe.updated_at) > when(article.created);
    return { kind: changed ? "changed" : "same", article };
  }

  _shown(ignoreFilter = false) {
    const filter = ignoreFilter || !this._articles ? "all" : this._filter;
    const words = fold(this._query).split(/\s+/).filter(Boolean);
    return (this._recipes || []).filter((r) => {
      if (!shows(filter, this._status_of(r))) return false;
      if (!words.length) return true;
      const hay = fold(`${r.name} ${r.description} ${r.keywords.join(" ")}`);
      return words.every((w) => hay.includes(w));
    });
  }

  async _picture(img) {
    const id = Number(img.dataset.id);
    if (this._pictures.has(id)) {
      this._showPicture(img, this._pictures.get(id));
      return;
    }
    this._pictures.set(id, "");
    try {
      const resp = await this._hass.fetchWithAuth(`${img.dataset.src}?size=80`);
      if (!resp.ok) throw new Error(resp.status);
      const url = URL.createObjectURL(await resp.blob());
      this._pictures.set(id, url);
      this._showPicture(img, url);
    } catch (err) {
      /* the placeholder stays */
    }
  }

  _showPicture(img, url) {
    if (!url) return;
    img.onload = () => img.classList.add("loaded");
    img.src = url;
  }

  // ------------------------------------------------------------------ pushing

  async _push() {
    if (this._busy || !this._selected.size) return;
    const chosen = (this._recipes || []).filter((r) => this._selected.has(r.id));
    const service = this._config.script.split(".")[1];
    this._busy = true;
    this._done = 0;
    this._total = chosen.length;
    for (const r of chosen) this._status.set(r.id, { state: "wait" });
    this._render();
    let ok = 0;
    for (const recipe of chosen) {
      this._status.set(recipe.id, { state: "busy" });
      this._updateRow(recipe.id);
      const existing = this._status_of(recipe)?.article;
      const data = { recipe: recipe.name, recipe_id: recipe.id, publish: this._publish, notify: false };
      if (existing) data.article_id = existing.article_id;
      try {
        const answer = await this._hass.connection.sendMessagePromise({
          type: "call_service",
          domain: "script",
          service,
          service_data: data,
          return_response: true,
        });
        const article = answer?.response?.article_id;
        this._status.set(recipe.id, {
          state: "ok",
          text: !article ? "Sent to Joomla"
            : existing ? `Article ${article} updated${this._publish ? " · published" : ""}`
            : `Article ${article} · ${this._publish ? "published" : "unpublished, to check"}`,
        });
        this._selected.delete(recipe.id);
        ok += 1;
      } catch (err) {
        let text = err?.message || String(err);
        if (/same alias|alias.*exist|already/i.test(text)) text = "Already on Joomla (an article has this name)";
        this._status.set(recipe.id, { state: "err", text });
      }
      this._done += 1;
      this._updateRow(recipe.id);
      this._updateChrome();
    }
    await this._loadJoomla();
    this._busy = false;
    this._render();
    const failed = chosen.length - ok;
    this._toast(failed ? `${ok} sent to Joomla, ${failed} refused` : `${ok} recipe${ok === 1 ? "" : "s"} sent to Joomla`);
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  // ------------------------------------------------------------------ rendering

  _rowHtml(r) {
    const on = this._selected.has(r.id);
    const st = this._status.get(r.id);
    const times = [minutes(r.working_time), r.waiting_time ? `${minutes(r.waiting_time)} wait` : ""].filter(Boolean).join(" · ");
    const chips = chipWords(r.keywords).slice(0, 3).map((k) => `<span class="chip">${esc(k)}</span>`).join("");
    const state = !st ? "" : st.state === "busy" ? `<div class="state"><div class="spinner"></div></div>`
      : st.state === "ok" ? `<div class="state ok">${icon("check")}</div>`
      : st.state === "err" ? `<div class="state err" title="${esc(st.text)}">${icon("alert")}</div>` : "";
    const js = this._status_of(r);
    const pill = !js ? "" : js.kind === "none" ? `<span class="pill none">Not on Joomla</span>`
      : `<a class="pill ${js.kind === "changed" ? "changed" : js.article.state === "published" ? "published" : "unpublished"}"
          href="${esc(js.article.link)}" target="_blank" rel="noopener" title="Article ${esc(js.article.article_id)} on Joomla">${
          js.kind === "changed" ? "Changed in Tandoor" : js.article.state === "published" ? "On Joomla" : "Unpublished"} · ${esc(js.article.article_id)}</a>`;
    const result = st && (st.state === "ok" || st.state === "err") ? `<div class="result ${st.state}">${esc(st.text)}</div>` : "";
    return `
      <div class="row${on ? " on" : ""}" data-id="${r.id}" role="checkbox" aria-checked="${on}" tabindex="0" draggable="true"
        title="Tick to push to Joomla; drag onto a day of the meals card to plan it">
        <div class="box">${icon("check")}</div>
        <div class="thumb">${icon("dish")}${r.image ? `<img data-id="${r.id}" data-src="${esc(r.image)}" alt="">` : ""}</div>
        <div class="text">
          <div class="name">${esc(r.name)}</div>
          <div class="desc${r.description ? "" : " none"}">${esc(r.description || "No description")}</div>
          ${times || chips || pill ? `<div class="meta">${pill}${times ? `<span class="time">${icon("clock")}${esc(times)}</span>` : ""}${
            r.servings ? `<span class="time">${icon("people")}${esc(r.servings)}</span>` : ""}${chips}</div>` : ""}
          ${result}
        </div>
        ${state}
        <a class="open round" href="${esc(r.url)}" target="_blank" rel="noopener" title="Open in Tandoor" tabindex="-1">${icon("open")}</a>
      </div>`;
  }

  _listHtml() {
    if (this._recipes === null) {
      return Array.from({ length: 5 }, () => `
        <div class="row skeleton"><div class="box" style="opacity:.3"></div><div class="thumb"></div>
        <div class="text"><div class="line" style="width:45%"></div><div class="line" style="width:90%"></div><div class="line" style="width:30%"></div></div></div>`).join("");
    }
    if (this._error) {
      return `<div class="empty err">${icon("alert")}${esc(this._error)}<br><br><button class="link" data-act="reload">Try again</button></div>`;
    }
    const shown = this._shown();
    if (!shown.length) {
      return `<div class="empty">${icon("dish")}${!this._recipes.length ? "No recipes in Tandoor yet" : this._query ? `No recipe matches “${esc(this._query)}”` : "No recipe here"}</div>`;
    }
    return shown.map((r) => this._rowHtml(r)).join("");
  }

  _render() {
    if (!this._config) return;
    const root = this.shadowRoot;
    if (!root.querySelector("ha-card")) {
      root.innerHTML = `<style>${STYLE}</style>
        <ha-card>
          <header>
            <div class="badge"><img src="${LOGO}" alt=""></div>
            <div class="titles"><h1></h1><div class="sub"></div></div>
            <button class="round" data-act="reload" title="Reload the recipes">${icon("refresh")}</button>
          </header>
          <label class="search">${icon("search")}<input type="search" placeholder="Search recipes, keywords…" aria-label="Search recipes">
            <button class="round" data-act="clear" title="Clear the search" hidden>${icon("close")}</button></label>
          <div class="filters" hidden></div>
          <div class="joomla-err" hidden></div>
          <div class="bar">
            <button class="all" data-act="all"><span class="box">${icon("check")}</span><span class="all-label">Select all</span></button>
            <span class="spacer"></span><span class="count" hidden></span><button class="link" data-act="none" hidden>Clear</button>
          </div>
          <div class="list"></div>
          <footer>
            <div class="progress"></div>
            <button class="toggle" data-act="publish" role="switch"><span class="switch"></span><span class="label">Publish now<span class="hint"></span></span></button>
            <span class="spacer"></span>
            <button class="push" data-act="push"></button>
          </footer>
        </ha-card>`;
      root.addEventListener("click", (e) => this._click(e));
      root.addEventListener("dragstart", (e) => this._dragStart(e));
      root.addEventListener("dragend", () => window.dispatchEvent(new CustomEvent("tandoor-recipe-drag", { detail: { active: false } })));
      root.addEventListener("keydown", (e) => {
        const row = e.target.closest?.(".row[data-id]");
        if (row && (e.key === " " || e.key === "Enter")) { e.preventDefault(); this._toggle(Number(row.dataset.id)); }
      });
      const input = root.querySelector("input");
      input.addEventListener("input", () => { this._query = input.value; this._renderList(); this._updateChrome(); });
    }
    root.querySelector("h1").textContent = this._config.title;
    root.querySelector(".list").style.maxHeight = `${Number(this._config.height) || 520}px`;
    this._renderList();
    this._updateChrome();
  }

  /** A row dragged out: it carries its recipe, for the meals card to plan, and tells the meals cards to show where. */
  _dragStart(e) {
    const row = e.target.closest?.(".row[data-id]");
    const recipe = row && (this._recipes || []).find((r) => r.id === Number(row.dataset.id));
    if (!recipe) return;
    e.dataTransfer.effectAllowed = "copy";
    e.dataTransfer.setData("application/x-tandoor-recipe",
      JSON.stringify({ id: recipe.id, name: recipe.name, servings: recipe.servings, image: recipe.image }));
    e.dataTransfer.setData("text/plain", recipe.name);
    const thumb = row.querySelector("img.loaded");
    if (thumb) e.dataTransfer.setDragImage(thumb, 30, 30);
    window.dispatchEvent(new CustomEvent("tandoor-recipe-drag", { detail: { active: true } }));
  }

  _renderList() {
    const list = this.shadowRoot.querySelector(".list");
    list.innerHTML = this._listHtml();
    this._observer?.disconnect();
    this._observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) { this._observer.unobserve(entry.target); this._picture(entry.target); }
      }
    }, { root: list, rootMargin: "200px" });
    list.querySelectorAll("img[data-src]").forEach((img) => {
      if (this._pictures.get(Number(img.dataset.id))) this._showPicture(img, this._pictures.get(Number(img.dataset.id)));
      else this._observer.observe(img);
    });
  }

  _updateRow(id) {
    const row = this.shadowRoot.querySelector(`.row[data-id="${id}"]`);
    const recipe = (this._recipes || []).find((r) => r.id === id);
    if (!row || !recipe) return;
    const tmp = document.createElement("div");
    tmp.innerHTML = this._rowHtml(recipe);
    const fresh = tmp.firstElementChild;
    const img = row.querySelector("img.loaded");
    if (img) fresh.querySelector("img")?.replaceWith(img);
    else if (fresh.querySelector("img")) this._observer?.observe(fresh.querySelector("img"));
    row.replaceWith(fresh);
  }

  _updateChrome() {
    const root = this.shadowRoot;
    const total = this._recipes?.length ?? 0;
    const shown = this._shown();
    const picked = shown.filter((r) => this._selected.has(r.id)).length;
    const narrowed = !!this._query || (!!this._articles && this._filter !== "all");
    root.querySelector(".sub").textContent = this._recipes === null ? "Loading the recipes…"
      : `${this._space ? `${this._space} · ` : ""}${total} recipe${total === 1 ? "" : "s"}${narrowed ? ` · ${shown.length} shown` : ""}`;
    root.querySelector('[data-act="reload"]').disabled = this._busy;
    root.querySelector('[data-act="reload"]').classList.toggle("spin", this._recipes === null);
    root.querySelector('[data-act="clear"]').hidden = !this._query;
    const filters = root.querySelector(".filters");
    filters.hidden = !this._articles;
    if (this._articles) {
      const statuses = (this._recipes || []).map((r) => this._status_of(r));
      const counts = Object.fromEntries(FILTERS.map(([key]) => [key, statuses.filter((st) => shows(key, st)).length]));
      filters.innerHTML = FILTERS.map(([key, label]) => `<button data-filter="${key}" class="${this._filter === key ? "on" : ""}"
        ${this._busy ? "disabled" : ""}>${label} <span class="n">${counts[key]}</span></button>`).join("");
    }
    const jerr = root.querySelector(".joomla-err");
    jerr.hidden = !this._joomlaError;
    jerr.textContent = this._joomlaError;
    const allBox = root.querySelector(".all .box");
    allBox.classList.toggle("on", !!shown.length && picked === shown.length);
    allBox.classList.toggle("some", picked > 0 && picked < shown.length);
    allBox.innerHTML = icon(picked > 0 && picked < shown.length ? "minus" : "check");
    root.querySelector(".all-label").textContent = narrowed ? `Select the ${shown.length} shown` : "Select all";
    root.querySelector(".all").disabled = this._busy || !shown.length;
    const count = root.querySelector(".count");
    count.hidden = !this._selected.size;
    count.textContent = `${this._selected.size} selected`;
    root.querySelector('[data-act="none"]').hidden = !this._selected.size || this._busy;
    const toggle = root.querySelector(".toggle");
    toggle.classList.toggle("on", this._publish);
    toggle.setAttribute("aria-checked", String(this._publish));
    toggle.querySelector(".hint").textContent = this._publish ? "On: visitors see it at once" : "Off: waits unpublished in Joomla";
    toggle.disabled = this._busy;
    const push = root.querySelector(".push");
    const n = this._selected.size;
    push.disabled = this._busy || !n;
    push.innerHTML = this._busy ? `<span class="spinner"></span>Pushing ${Math.min(this._done + 1, this._total)} of ${this._total}…`
      : `${icon("send")}${n ? `Push ${n} to Joomla` : "Push to Joomla"}`;
    root.querySelector(".progress").style.width = this._busy || this._done ? `${(this._done / (this._total || 1)) * 100}%` : "0";
    if (!this._busy && this._done === this._total && this._total) setTimeout(() => { root.querySelector(".progress").style.width = "0"; }, 1200);
  }

  _toggle(id) {
    if (this._busy) return;
    if (this._selected.has(id)) this._selected.delete(id);
    else this._selected.add(id);
    const st = this._status.get(id);
    if (st && st.state === "err") this._status.delete(id);
    this._updateRow(id);
    this._updateChrome();
  }

  _click(e) {
    if (e.target.closest("a.open, a.pill")) return; // the links open Tandoor or Joomla
    const filter = e.target.closest("[data-filter]")?.dataset.filter;
    if (filter) {
      this._filter = filter;
      this._renderList();
      return void this._updateChrome();
    }
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act === "reload") return void (this._busy || this._load());
    if (act === "clear") {
      e.preventDefault();
      const input = this.shadowRoot.querySelector("input");
      input.value = this._query = "";
      input.focus();
      this._renderList();
      return void this._updateChrome();
    }
    if (act === "all") {
      const shown = this._shown();
      const every = shown.every((r) => this._selected.has(r.id));
      for (const r of shown) every ? this._selected.delete(r.id) : this._selected.add(r.id);
      this._renderList();
      return void this._updateChrome();
    }
    if (act === "none") {
      this._selected.clear();
      this._renderList();
      return void this._updateChrome();
    }
    if (act === "publish") {
      this._publish = !this._publish;
      return void this._updateChrome();
    }
    if (act === "push") return void this._push();
    const row = e.target.closest(".row[data-id]");
    if (row) this._toggle(Number(row.dataset.id));
  }
}

if (!customElements.get("tandoor-recipes-card")) {
  customElements.define("tandoor-recipes-card", TandoorRecipesCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "tandoor-recipes-card",
    name: "Tandoor recipes to Joomla",
    description: "Choose Tandoor recipes, with their pictures, and push them to Joomla.",
    preview: true,
    documentationURL: "https://github.com/jcassar/ha-tandoor/blob/main/docs/joomla.md#choose-recipes-on-a-dashboard",
  });
}
