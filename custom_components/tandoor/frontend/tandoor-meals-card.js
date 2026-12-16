/* The meals card of Home Assistant's tandoor integration: what is planned today, with the recipes' pictures, and any
 * other day, back or ahead.
 *
 *   type: custom:tandoor-meals-card
 *   title: Meals                  # optional: "Today's meals" on today, "Meals" on the other days otherwise
 *   space: ...                    # optional: a config entry ID or title, when there are several spaces
 *
 * The header says which day is shown; the strip of days below it, the arrows and Today move from day to day (a dot
 * marks the days with meals). Each meal shows its recipe's picture, its meal type and time, the recipe's name,
 * description, times and servings, and the meal's note; a meal over several days shows on each of them. Today, the
 * next meal is marked, and the meals already past are dimmed.
 *
 * The meals come from the integration over the websocket (tandoor/meals), three weeks at a time; their pictures from
 * Home Assistant (/api/tandoor/image/...), fetched signed in. Plain JavaScript, no build step and no library.
 *
 * Copyright (c) 2026 Cassar & Son Industries L.L.C.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

const MEAL_ICONS = {
  left: "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z",
  right: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  refresh: "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
  clock: "M12,20A8,8 0 0,0 20,12A8,8 0 0,0 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22C6.47,22 2,17.5 2,12A10,10 0 0,1 12,2M12.5,7V12.25L17,14.92L16.25,16.15L11,13V7H12.5Z",
  people: "M16,13C15.71,13 15.38,13 15.03,13.05C16.19,13.89 17,15 17,16.5V19H23V16.5C23,14.17 18.33,13 16,13M8,13C5.67,13 1,14.17 1,16.5V19H15V16.5C15,14.17 10.33,13 8,13M8,11A3,3 0 0,0 11,8A3,3 0 0,0 8,5A3,3 0 0,0 5,8A3,3 0 0,0 8,11M16,11A3,3 0 0,0 19,8A3,3 0 0,0 16,5A3,3 0 0,0 13,8A3,3 0 0,0 16,11Z",
  dish: "M11,9H9V2H7V9H5V2H3V9C3,11.12 4.66,12.84 6.75,12.97V22H9.25V12.97C11.34,12.84 13,11.12 13,9V2H11V9M16,6V14H18.5V22H21V2C18.24,2 16,4.24 16,6Z",
  note: "M14,10H19.5L14,4.5V10M5,3H15L21,9V19A2,2 0 0,1 19,21H5C3.89,21 3,20.1 3,19V5C3,3.89 3.89,3 5,3M5,12V14H19V12H5M5,16V18H14V16H5Z",
  open: "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
  calendar: "M19,19H5V8H19M16,1V3H8V1H6V3H5C3.89,3 3,3.89 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V5C21,3.89 20.1,3 19,3H18V1M17,12H12V17H17V12Z",
  alert: "M13,13H11V7H13M13,17H11V15H13M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2Z",
};

const micon = (name, cls = "") => `<svg class="icon ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${MEAL_ICONS[name]}"/></svg>`;

const mesc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** 90 → "1 h 30 min"; 0 → "". */
function mminutes(value) {
  const m = Math.round(Number(value) || 0);
  if (m <= 0) return "";
  const h = Math.floor(m / 60);
  return h ? `${h} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`;
}

/** Days as "2026-12-16", counted in whole days (no time zone or daylight saving surprises: noon UTC). */
const DAY = 86400000;
const toDay = (iso) => Date.parse(`${iso}T12:00:00Z`);
const fromDay = (ms) => new Date(ms).toISOString().slice(0, 10);
const addDays = (iso, n) => fromDay(toDay(iso) + n * DAY);
const localToday = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

/** The source site's name, which Tandoor adds as a keyword on import, is no keyword worth showing. */
const MSITE = /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/i;

const WINDOW_BACK = 7;
const WINDOW_DAYS = 21;
const STRIP_DAYS = 7;
const REFRESH_MS = 10 * 60 * 1000;

const MEALS_STYLE = `
  :host { display: block; }
  [hidden] { display: none !important; }
  ha-card { overflow: clip; container-type: inline-size; }
  .icon { width: 20px; height: 20px; fill: currentColor; flex: none; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
  a { color: inherit; }

  header { display: flex; align-items: center; gap: 14px; padding: 18px 18px 10px; }
  .badge { width: 46px; height: 46px; border-radius: 12px; display: grid; place-items: center; flex: none;
    background: #fff; box-shadow: 0 2px 10px rgba(0, 0, 0, .14); overflow: hidden; }
  .badge img { width: 40px; height: 40px; display: block; }
  .titles { flex: 1; min-width: 0; }
  h1 { margin: 0; font-size: 1.15rem; font-weight: 600; line-height: 1.3; color: var(--primary-text-color); }
  .sub { font-size: .85rem; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sub b { color: var(--primary-color); font-weight: 600; }
  .sub .short { display: none; }
  .nav { display: flex; align-items: center; gap: 2px; }
  .round { width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center;
    color: var(--secondary-text-color); transition: background .15s, color .15s; }
  .round:hover { background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--primary-text-color); }
  .round.spin .icon { animation: spin 1s linear infinite; }
  .today { height: 30px; padding: 0 12px; border-radius: 15px; font-size: .82rem; font-weight: 600;
    color: var(--primary-color); border: 1px solid rgba(var(--rgb-primary-color, 3, 169, 244), .45); margin: 0 4px; }
  .today:hover { background: rgba(var(--rgb-primary-color, 3, 169, 244), .1); }

  .strip { display: grid; grid-template-columns: repeat(${STRIP_DAYS}, 1fr); gap: 6px; padding: 4px 18px 14px; }
  .day { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 7px 0 6px; border-radius: 14px;
    color: var(--secondary-text-color); transition: background .15s, color .15s; position: relative; }
  .day:hover { background: var(--secondary-background-color, rgba(127,127,127,.1)); }
  .day .wd { font-size: .7rem; font-weight: 500; text-transform: uppercase; letter-spacing: .04em; }
  .day .n { font-size: 1.05rem; font-weight: 600; color: var(--primary-text-color); }
  .day .dot { width: 5px; height: 5px; border-radius: 50%; background: transparent; margin-top: 1px; }
  .day.has .dot { background: var(--primary-color); }
  .day.is-today .n { color: var(--primary-color); }
  .day.on { background: var(--primary-color); color: rgba(255,255,255,.85); box-shadow: 0 3px 10px rgba(var(--rgb-primary-color, 3, 169, 244), .35); }
  .day.on .n { color: var(--text-primary-color, #fff); }
  .day.on.has .dot { background: var(--text-primary-color, #fff); }

  .meals { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; padding: 0 18px 18px; }
  .meal { border-radius: 16px; overflow: hidden; background: var(--secondary-background-color, rgba(127,127,127,.08));
    display: flex; flex-direction: column; position: relative; transition: transform .15s, box-shadow .15s, opacity .2s;
    text-decoration: none; color: inherit; }
  a.meal:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0,0,0,.16); }
  .meal.past { opacity: .62; }
  .meal.next { box-shadow: 0 0 0 2.5px var(--primary-color), 0 6px 18px rgba(var(--rgb-primary-color, 3, 169, 244), .3); }
  .pic { aspect-ratio: 16 / 10; position: relative; overflow: hidden; display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .35), rgba(var(--rgb-primary-color, 3, 169, 244), .1));
    color: var(--primary-color); }
  .pic > .icon { width: 44px; height: 44px; opacity: .6; }
  .pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity .4s, transform .4s; }
  .pic img.loaded { opacity: 1; }
  a.meal:hover .pic img { transform: scale(1.03); }
  .pic::after { content: ""; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,.45) 0%, rgba(0,0,0,0) 38%); pointer-events: none; }
  .tag { position: absolute; z-index: 1; top: 10px; left: 10px; display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 10px; border-radius: 14px; background: rgba(0,0,0,.5); color: #fff; font-size: .78rem; font-weight: 600;
    backdrop-filter: blur(6px); }
  .tag .icon { width: 14px; height: 14px; }
  .tag .t { font-weight: 500; opacity: .9; }
  .flag { position: absolute; z-index: 1; top: 10px; right: 10px; padding: 4px 10px; border-radius: 14px; font-size: .75rem;
    font-weight: 700; letter-spacing: .03em; background: var(--primary-color); color: var(--text-primary-color, #fff);
    box-shadow: 0 2px 8px rgba(0,0,0,.25); }
  .body { padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 4px; flex: 1; }
  .name { font-weight: 600; font-size: 1.02rem; line-height: 1.3; color: var(--primary-text-color); }
  .desc { font-size: .85rem; color: var(--secondary-text-color); line-height: 1.4;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; margin-top: 6px; font-size: .78rem;
    color: var(--secondary-text-color); }
  .meta span { display: inline-flex; align-items: center; gap: 4px; }
  .meta .icon { width: 15px; height: 15px; }
  .chip { padding: 1px 8px; border-radius: 9px; background: rgba(127,127,127,.14); white-space: nowrap; }
  .note { display: flex; gap: 6px; align-items: flex-start; margin-top: 6px; font-size: .82rem; font-style: italic;
    color: var(--primary-text-color); opacity: .85; }
  .note .icon { width: 15px; height: 15px; margin-top: 1px; opacity: .7; }

  .empty { margin: 0 18px 18px; padding: 30px 18px; border-radius: 16px; text-align: center; color: var(--secondary-text-color);
    border: 1.5px dashed var(--divider-color, rgba(127,127,127,.3)); }
  .empty > .icon { width: 40px; height: 40px; opacity: .5; display: block; margin: 0 auto 8px; }
  .empty .big { font-size: 1rem; font-weight: 500; color: var(--primary-text-color); }
  .empty.err { color: var(--error-color, #db4437); border-color: currentColor; }
  .plan { display: inline-flex; align-items: center; gap: 8px; margin-top: 14px; height: 38px; padding: 0 18px; border-radius: 19px;
    background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 600; font-size: .9rem; text-decoration: none;
    box-shadow: 0 2px 8px rgba(var(--rgb-primary-color, 3, 169, 244), .35); }
  .plan .icon { width: 18px; height: 18px; }
  .link { color: var(--primary-color); font-weight: 500; }

  .skeleton .pic, .skeleton .line { background: linear-gradient(90deg, rgba(127,127,127,.12) 25%, rgba(127,127,127,.22) 37%, rgba(127,127,127,.12) 63%);
    background-size: 400% 100%; animation: shimmer 1.4s ease infinite; }
  .skeleton .pic::after { display: none; }
  .skeleton .line { height: 12px; border-radius: 6px; margin: 4px 0; }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes shimmer { from { background-position: 100% 50%; } to { background-position: 0 50%; } }
  /* On a narrow card (a phone): the strip of days does the arrows' job, and the date is said once, shorter. */
  @container (max-width: 460px) {
    header { padding: 14px 12px 8px; gap: 10px; }
    .nav .arrow { display: none; }
    .sub .long { display: none; }
    .sub .short { display: inline; }
    .strip { gap: 3px; padding: 4px 10px 12px; }
    .meals { padding: 0 12px 12px; }
    .empty { margin: 0 12px 12px; }
  }
`;

class TandoorMealsCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._meals = null; // null while loading
    this._error = "";
    this._from = null; // the days loaded: from .. to
    this._to = null;
    this._today = localToday();
    this._day = null; // the day shown; today when null
    this._pictures = new Map(); // image URL -> object URL ("" when it failed)
    this._planUrl = "";
    this._loading = false;
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    this._config = { ...config };
    if (this.shadowRoot.childElementCount) this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._render();
      this._load(this._today);
    }
  }

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  connectedCallback() {
    clearInterval(this._timer);
    this._timer = setInterval(() => this._refresh(), REFRESH_MS);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  get _shownDay() {
    return this._day || this._today;
  }

  // ------------------------------------------------------------------ data

  /** Three weeks of meals around a day: a week back, two ahead. */
  async _load(day, quiet = false) {
    if (this._loading) return;
    this._loading = true;
    if (!quiet) {
      this._meals = null;
      this._error = "";
      this._render();
    }
    const start = addDays(day, -WINDOW_BACK);
    try {
      const msg = { type: "tandoor/meals", start, days: WINDOW_DAYS };
      if (this._config.space) msg.space = this._config.space;
      const answer = await this._hass.connection.sendMessagePromise(msg);
      this._meals = answer.meals;
      this._from = answer.start;
      this._to = answer.end;
      this._today = answer.today || this._today;
      this._planUrl = answer.meal_plan_url || "";
      this._error = "";
    } catch (err) {
      this._error = err?.message || String(err);
      this._meals = this._meals || [];
    }
    this._loading = false;
    this._render();
  }

  _refresh() {
    if (this._hass && !document.hidden) this._load(this._shownDay, true);
  }

  _go(day) {
    this._day = day === this._today ? null : day;
    if (!this._from || day < this._from || addDays(day, STRIP_DAYS) > this._to) this._load(day);
    else this._render();
  }

  /** The meals on a day, a meal over several days on each of them. */
  _mealsOn(day) {
    return (this._meals || []).filter((m) => m.date <= day && (m.to_date || m.date) >= day);
  }

  /** Today's next meal: the first whose time is still ahead (or, without times, none). */
  _nextId(meals) {
    const now = new Date();
    const hhmm = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    return meals.find((m) => m.time && m.time > hhmm)?.id ?? null;
  }

  async _picture(img) {
    const src = img.dataset.src;
    if (this._pictures.has(src)) return void this._show(img, this._pictures.get(src));
    this._pictures.set(src, "");
    try {
      const resp = await this._hass.fetchWithAuth(`${src}?size=480`);
      if (!resp.ok) throw new Error(resp.status);
      const url = URL.createObjectURL(await resp.blob());
      this._pictures.set(src, url);
      this._show(img, url);
    } catch (err) {
      /* the placeholder stays */
    }
  }

  _show(img, url) {
    if (!url) return;
    img.onload = () => img.classList.add("loaded");
    img.src = url;
  }

  // ------------------------------------------------------------------ rendering

  _fmt(day, options) {
    const lang = this._hass?.locale?.language || this._hass?.language || navigator.language;
    try {
      return new Intl.DateTimeFormat(lang, { timeZone: "UTC", ...options }).format(new Date(toDay(day)));
    } catch (err) {
      return day;
    }
  }

  _time(hhmm) {
    if (!hhmm) return "";
    const [h, m] = hhmm.split(":").map(Number);
    const lang = this._hass?.locale?.language || this._hass?.language || navigator.language;
    const h12 = this._hass?.locale?.time_format === "12" ? true : this._hass?.locale?.time_format === "24" ? false : undefined;
    try {
      return new Intl.DateTimeFormat(lang, { hour: "numeric", minute: "2-digit", hour12: h12, timeZone: "UTC" })
        .format(new Date(Date.UTC(2000, 0, 1, h, m)));
    } catch (err) {
      return hhmm;
    }
  }

  _sub(day) {
    const offset = Math.round((toDay(day) - toDay(this._today)) / DAY);
    const rel = offset === 0 ? "Today" : offset === 1 ? "Tomorrow" : offset === -1 ? "Yesterday" : "";
    const date = this._fmt(day, { weekday: "long", month: "long", day: "numeric" });
    const short = this._fmt(day, { weekday: "short", month: "short", day: "numeric" });
    return rel ? `<b>${rel}</b><span class="long"> · ${mesc(date)}</span>`
      : `<span class="long">${mesc(date)}</span><span class="short">${mesc(short)}</span>`;
  }

  _stripHtml(day) {
    const first = addDays(day, -Math.floor(STRIP_DAYS / 2));
    return Array.from({ length: STRIP_DAYS }, (_, i) => {
      const d = addDays(first, i);
      const has = this._meals && this._mealsOn(d).length;
      return `<button class="day${d === day ? " on" : ""}${d === this._today ? " is-today" : ""}${has ? " has" : ""}"
        data-day="${d}" title="${mesc(this._fmt(d, { weekday: "long", month: "long", day: "numeric" }))}">
        <span class="wd">${mesc(this._fmt(d, { weekday: "short" }))}</span><span class="n">${mesc(this._fmt(d, { day: "numeric" }))}</span><span class="dot"></span></button>`;
    }).join("");
  }

  _mealHtml(m, state, day) {
    const times = [mminutes(m.working_time), m.waiting_time ? `${mminutes(m.waiting_time)} wait` : ""].filter(Boolean).join(" · ");
    const chips = (m.keywords || []).filter((k) => !MSITE.test(k)).slice(0, 2).map((k) => `<span class="chip">${mesc(k)}</span>`).join("");
    const short = (d) => mesc(this._fmt(d, { weekday: "short", month: "short", day: "numeric" }));
    const until = m.to_date && m.to_date > day ? `<span>${micon("calendar")}until ${short(m.to_date)}</span>`
      : m.date < day ? `<span>${micon("calendar")}since ${short(m.date)}</span>` : "";
    const tag = `<span class="tag">${mesc(m.meal_type || "Meal")}${m.time ? `<span class="t">· ${mesc(this._time(m.time))}</span>` : ""}</span>`;
    const tagName = m.url ? "a" : "div";
    const href = m.url ? ` href="${mesc(m.url)}" target="_blank" rel="noopener" title="Open ${mesc(m.recipe || m.name)} in Tandoor"` : "";
    return `
      <${tagName} class="meal${state ? ` ${state}` : ""}"${href}>
        <div class="pic">${micon("dish")}${m.image ? `<img data-src="${mesc(m.image)}" alt="">` : ""}${tag}${state === "next" ? `<span class="flag">NEXT</span>` : ""}</div>
        <div class="body">
          <div class="name">${mesc(m.name)}</div>
          ${m.description ? `<div class="desc">${mesc(m.description)}</div>` : ""}
          ${times || m.servings || chips || until ? `<div class="meta">${times ? `<span>${micon("clock")}${mesc(times)}</span>` : ""}${
            m.servings ? `<span>${micon("people")}${mesc(Number(m.servings))}</span>` : ""}${until}${chips}</div>` : ""}
          ${m.note ? `<div class="note">${micon("note")}<span>${mesc(m.note)}</span></div>` : ""}
        </div>
      </${tagName}>`;
  }

  _bodyHtml(day) {
    if (this._meals === null) {
      return `<div class="meals">${Array.from({ length: 3 }, () => `<div class="meal skeleton"><div class="pic"></div>
        <div class="body"><div class="line" style="width:60%"></div><div class="line" style="width:95%"></div><div class="line" style="width:40%"></div></div></div>`).join("")}</div>`;
    }
    if (this._error) {
      return `<div class="empty err">${micon("alert")}${mesc(this._error)}<br><br><button class="link" data-act="reload">Try again</button></div>`;
    }
    const meals = this._mealsOn(day);
    if (!meals.length) {
      const when = day === this._today ? "today" : this._fmt(day, { weekday: "long", month: "long", day: "numeric" });
      return `<div class="empty">${micon("dish")}<div class="big">Nothing planned for ${mesc(when)}</div>
        ${this._planUrl ? `<a class="plan" href="${mesc(this._planUrl)}" target="_blank" rel="noopener">${micon("calendar")}Plan it in Tandoor</a>` : ""}</div>`;
    }
    const isToday = day === this._today;
    const next = isToday ? this._nextId(meals) : null;
    const nowHHMM = (() => { const n = new Date(); return `${String(n.getHours()).padStart(2, "0")}:${String(n.getMinutes()).padStart(2, "0")}`; })();
    const past = (m) => day < this._today || (isToday && m.id !== next && !!m.time && m.time < nowHHMM);
    return `<div class="meals">${meals.map((m) => this._mealHtml(m, m.id === next ? "next" : past(m) ? "past" : "", day)).join("")}</div>`;
  }

  _render() {
    if (!this._config) return;
    const root = this.shadowRoot;
    if (!root.querySelector("ha-card")) {
      root.innerHTML = `<style>${MEALS_STYLE}</style>
        <ha-card>
          <header>
            <div class="badge"><img src="/tandoor/logo.png" alt=""></div>
            <div class="titles"><h1></h1><div class="sub"></div></div>
            <div class="nav">
              <button class="round arrow" data-act="prev" title="The day before">${micon("left")}</button>
              <button class="today" data-act="today" hidden>Today</button>
              <button class="round arrow" data-act="next" title="The day after">${micon("right")}</button>
              <button class="round" data-act="reload" title="Reload the meal plan">${micon("refresh")}</button>
            </div>
          </header>
          <div class="strip"></div>
          <div class="content"></div>
        </ha-card>`;
      root.addEventListener("click", (e) => this._click(e));
    }
    const day = this._shownDay;
    root.querySelector("h1").textContent = this._config.title || (day === this._today ? "Today's meals" : "Meals");
    root.querySelector(".sub").innerHTML = this._sub(day);
    root.querySelector('[data-act="today"]').hidden = day === this._today;
    root.querySelector('[data-act="reload"]').classList.toggle("spin", this._meals === null);
    root.querySelector(".strip").innerHTML = this._stripHtml(day);
    root.querySelector(".content").innerHTML = this._bodyHtml(day);
    root.querySelectorAll(".pic img[data-src]").forEach((img) => this._picture(img));
  }

  _click(e) {
    const dayBtn = e.target.closest("[data-day]");
    if (dayBtn) return void this._go(dayBtn.dataset.day);
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act === "prev") this._go(addDays(this._shownDay, -1));
    else if (act === "next") this._go(addDays(this._shownDay, 1));
    else if (act === "today") this._go(this._today);
    else if (act === "reload") this._load(this._shownDay);
  }
}

if (!customElements.get("tandoor-meals-card")) {
  customElements.define("tandoor-meals-card", TandoorMealsCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "tandoor-meals-card",
    name: "Tandoor meals",
    description: "Today's meals from the Tandoor meal plan, with the recipes' pictures; and any other day.",
    preview: false,
    documentationURL: "https://github.com/jcassar/ha-tandoor/blob/main/docs/cards.md",
  });
}
