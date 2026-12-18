/* The meals card of Home Assistant's tandoor integration: what is planned today, with the recipes' pictures, and any
 * other day, back or ahead.
 *
 *   type: custom:tandoor-meals-card
 *   title: Meals                  # optional: "Today's meals" on today, "Meals" on the other days otherwise
 *   space: ...                    # optional: a config entry ID or title, when there are several spaces
 *   translate: true               # optional: false to show a recipe in another language as written
 *   ai_task: ai_task.xxx           # optional: the AI task that translates
 *
 * The header says which day is shown; the strip of days below it, the arrows and Today move from day to day (a dot
 * marks the days with meals). Each meal shows its recipe's picture, its meal type and time, the recipe's name,
 * description, times and servings, and the meal's note; a meal over several days shows on each of them. A tap on a
 * meal opens its recipe as the Tandoor card shows it (tandoor-recipe-dialog): servings, Cook, Shopping list. Today, the
 * next meal is marked, and the meals already past are dimmed.
 * A meal of a recipe in another language shows in the user's, translated by an AI task (tandoor-card.js).
 *
 * Planning: drag a recipe from the recipe card (tandoor-recipes-card) onto a day of the strip, or onto the day shown;
 * or press + (on a phone, where nothing drags) and search for one. A short form then asks the meal type, servings, a
 * note, and whether its ingredients go on the shopping list, and plans it in Tandoor (tandoor.add_to_meal_plan).
 *
 * The cart in the header, when the shopping list has something left to buy, shows how many items, and opens them;
 * from there the list goes to a phone (tandoor.send_shopping_list): WhatsApp when its integration is installed, or
 * a phone's Companion app notification.
 *
 * The calendar button gives the meal plan's calendar feed (tandoor/calendar_feed): a secret address a phone's
 * calendar or Google Calendar subscribes to, with buttons to do it and to copy it.
 *
 * The meals come from the integration over the websocket (tandoor/meals), three weeks at a time, with the meal types
 * and the shopping list; their pictures from Home Assistant (/api/tandoor/image/...), fetched signed in. Plain
 * JavaScript, no build step and no library.
 *
 * Copyright (c) 2026 Cassar & Son Industries L.L.C.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

const MEAL_ICONS = {
  translate: "M12.87,15.07L10.33,12.56L10.36,12.53C12.1,10.59 13.34,8.36 14.07,6H17V4H10V2H8V4H1V6H12.17C11.5,7.92 10.44,9.75 9,11.35C8.07,10.32 7.3,9.19 6.69,8H4.69C5.42,9.63 6.42,11.17 7.67,12.56L2.58,17.58L4,19L9,14L12.11,17.11L12.87,15.07M18.5,10H16.5L12,22H14L15.12,19H19.87L21,22H23L18.5,10M15.88,17L17.5,12.67L19.12,17H15.88Z",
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
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  minus: "M19,13H5V11H19V13Z",
  phone: "M17,19H7V5H17M17,1H7C5.89,1 5,1.89 5,3V21A2,2 0 0,0 7,23H17A2,2 0 0,0 19,21V3C19,1.89 18.1,1 17,1Z",
  whatsapp: "M12.04,2C6.58,2 2.13,6.45 2.13,11.91C2.13,13.66 2.59,15.36 3.45,16.86L2.05,22L7.3,20.62C8.75,21.41 10.38,21.83 12.04,21.83C17.5,21.83 21.95,17.38 21.95,11.92C21.95,9.27 20.92,6.78 19.05,4.91C17.18,3.03 14.69,2 12.04,2M12.05,3.67C14.25,3.67 16.31,4.53 17.87,6.09C19.42,7.65 20.28,9.72 20.28,11.92C20.28,16.46 16.58,20.15 12.04,20.15C10.56,20.15 9.11,19.76 7.85,19L7.55,18.83L4.43,19.65L5.26,16.61L5.06,16.29C4.24,15 3.8,13.47 3.8,11.91C3.81,7.37 7.5,3.67 12.05,3.67M8.53,7.33C8.37,7.33 8.1,7.39 7.87,7.64C7.65,7.89 7,8.5 7,9.71C7,10.93 7.89,12.1 8,12.27C8.14,12.44 9.76,14.94 12.25,16C12.84,16.27 13.3,16.42 13.66,16.53C14.25,16.72 14.79,16.69 15.22,16.63C15.7,16.56 16.68,16.03 16.89,15.45C17.1,14.87 17.1,14.38 17.04,14.27C16.97,14.17 16.81,14.11 16.56,14C16.31,13.86 15.09,13.26 14.87,13.18C14.64,13.1 14.5,13.06 14.31,13.3C14.15,13.55 13.67,14.11 13.53,14.27C13.38,14.44 13.24,14.46 13,14.34C12.74,14.21 11.94,13.95 11,13.11C10.26,12.45 9.77,11.64 9.62,11.39C9.5,11.15 9.61,11 9.73,10.89C9.84,10.78 10,10.6 10.1,10.45C10.23,10.31 10.27,10.2 10.35,10.04C10.43,9.87 10.39,9.73 10.33,9.61C10.27,9.5 9.77,8.26 9.56,7.77C9.36,7.29 9.16,7.35 9,7.34C8.86,7.34 8.7,7.33 8.53,7.33Z",
  cart: "M17,18C15.89,18 15,18.89 15,20A2,2 0 0,0 17,22A2,2 0 0,0 19,20C19,18.89 18.1,18 17,18M1,2V4H3L6.6,11.59L5.24,14.04C5.09,14.32 5,14.65 5,15A2,2 0 0,0 7,17H19V15H7.42A0.25,0.25 0 0,1 7.17,14.75C7.17,14.7 7.18,14.66 7.2,14.63L8.1,13H15.55C16.3,13 16.96,12.58 17.3,11.97L20.88,5.5C20.95,5.34 21,5.17 21,5A1,1 0 0,0 20,4H5.21L4.27,2M7,18C5.89,18 5,18.89 5,20A2,2 0 0,0 7,22A2,2 0 0,0 9,20C9,18.89 8.1,18 7,18Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  search: "M9.5,3A6.5,6.5 0 0,1 16,9.5C16,11.11 15.41,12.59 14.44,13.73L14.71,14H15.5L20.5,19L19,20.5L14,15.5V14.71L13.73,14.44C12.59,15.41 11.11,16 9.5,16A6.5,6.5 0 0,1 3,9.5A6.5,6.5 0 0,1 9.5,3M9.5,5C7,5 5,7 5,9.5C5,12 7,14 9.5,14C12,14 14,12 14,9.5C14,7 12,5 9.5,5Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  export: "M18 14V17H14V19H18V22L22 18L18 14M20 3H19V1H17V3H7V1H5V3H4C2.9 3 2 3.9 2 5V19C2 20.1 2.9 21 4 21H12.3C12.1 20.4 12 19.7 12 19C12 18.3 12.1 17.6 12.3 17H4V8H20V12.1C20.7 12.2 21.4 12.4 22 12.7V5C22 3.9 21.1 3 20 3Z",
  copy: "M19,21H8V7H19M19,5H8A2,2 0 0,0 6,7V21A2,2 0 0,0 8,23H19A2,2 0 0,0 21,21V7A2,2 0 0,0 19,5M16,1H4A2,2 0 0,0 2,3V17H4V3H16V1Z",
  phone: "M17,19H7V5H17M17,1H7C5.89,1 5,1.89 5,3V21A2,2 0 0,0 7,23H17A2,2 0 0,0 19,21V3C19,1.89 18.1,1 17,1Z",
  open: "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
  lock: "M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z",
};

/** What a recipe card's row carries when dragged (the recipe card sets it): {id, name, servings, image}. */
const DRAG_TYPE = "application/x-tandoor-recipe";

/** Accents and case set aside, for the recipe search. */
const mfold = (v) => String(v ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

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
  ha-card { overflow: clip; container-type: inline-size; position: relative; }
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
  .meal.link { cursor: pointer; }
  .meal.link:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .meal.link:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0,0,0,.16); }
  .meal.past { opacity: .62; }
  .meal.next { box-shadow: 0 0 0 2.5px var(--primary-color), 0 6px 18px rgba(var(--rgb-primary-color, 3, 169, 244), .3); }
  .pic { aspect-ratio: 16 / 10; position: relative; overflow: hidden; display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .35), rgba(var(--rgb-primary-color, 3, 169, 244), .1));
    color: var(--primary-color); }
  .pic > .icon { width: 44px; height: 44px; opacity: .6; }
  .pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity .4s, transform .4s; }
  .pic img.loaded { opacity: 1; }
  .meal.link:hover .pic img { transform: scale(1.03); }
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
  .meta .tr { color: var(--primary-color, #03a9f4); margin-left: auto; }
  .chip { padding: 1px 8px; border-radius: 9px; background: rgba(127,127,127,.14); white-space: nowrap; }
  .note { display: flex; gap: 6px; align-items: flex-start; margin-top: 6px; font-size: .82rem; font-style: italic;
    color: var(--primary-text-color); opacity: .85; }
  .note .icon { width: 15px; height: 15px; margin-top: 1px; opacity: .7; }

  .empty { margin: 0 18px 18px; padding: 30px 18px; border-radius: 16px; text-align: center; color: var(--secondary-text-color);
    border: 1.5px dashed var(--divider-color, rgba(127,127,127,.3)); }
  .empty > .icon { width: 40px; height: 40px; opacity: .5; display: block; margin: 0 auto 8px; }
  .empty .big { font-size: 1rem; font-weight: 500; color: var(--primary-text-color); }
  .empty .hint { font-size: .82rem; margin-top: 6px; }
  .empty.err { color: var(--error-color, #db4437); border-color: currentColor; }
  .plan { display: inline-flex; align-items: center; gap: 8px; margin-top: 10px; height: 38px; padding: 0 18px; border-radius: 19px;
    background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 600; font-size: .9rem; text-decoration: none;
    box-shadow: 0 2px 8px rgba(var(--rgb-primary-color, 3, 169, 244), .35); }
  .plan .icon { width: 18px; height: 18px; }
  .link { color: var(--primary-color); font-weight: 500; }

  .skeleton .pic, .skeleton .line { background: linear-gradient(90deg, rgba(127,127,127,.12) 25%, rgba(127,127,127,.22) 37%, rgba(127,127,127,.12) 63%);
    background-size: 400% 100%; animation: shimmer 1.4s ease infinite; }
  .skeleton .pic::after { display: none; }
  .skeleton .line { height: 12px; border-radius: 6px; margin: 4px 0; }
  .cart { position: relative; }
  .cart .n { position: absolute; top: 2px; right: 0; min-width: 16px; height: 16px; padding: 0 4px; border-radius: 8px;
    box-sizing: border-box; font-size: .65rem; font-weight: 700; line-height: 16px; text-align: center;
    background: var(--accent-color, #ff9800); color: #fff; }
  .add { color: var(--primary-color); }

  /* While a recipe is dragged: the days and the day shown take it. */
  ha-card.dragging .day { outline: 1.5px dashed rgba(var(--rgb-primary-color, 3, 169, 244), .5); outline-offset: -2px; }
  ha-card.dragging .content { outline: 2px dashed rgba(var(--rgb-primary-color, 3, 169, 244), .5); outline-offset: -6px; border-radius: 16px; }
  .day.over, .content.over { background: rgba(var(--rgb-primary-color, 3, 169, 244), .15) !important; }
  .drophint { display: none; margin: 0 18px 12px; padding: 10px; border-radius: 12px; text-align: center; font-size: .85rem;
    font-weight: 500; color: var(--primary-color); background: rgba(var(--rgb-primary-color, 3, 169, 244), .1); }
  ha-card.dragging .drophint { display: block; }

  /* The plan form and the shopping list: a sheet over the card. */
  .sheet-back { position: absolute; inset: 0; z-index: 5; background: rgba(0,0,0,.35); display: flex; align-items: flex-start;
    justify-content: center; padding: 18px; border-radius: inherit; animation: fade .15s ease; }
  .sheet { width: 100%; max-width: 460px; max-height: calc(100% - 4px); overflow: auto; border-radius: 18px; padding: 18px;
    box-sizing: border-box; background: var(--ha-card-background, var(--card-background-color, #fff)); box-shadow: 0 12px 40px rgba(0,0,0,.3);
    animation: rise .18s ease; }
  .sheet h2 { margin: 0; font-size: 1.05rem; font-weight: 600; flex: 1; }
  .sheet .top { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
  .recipe { display: flex; gap: 12px; align-items: center; padding: 8px; border-radius: 14px;
    background: var(--secondary-background-color, rgba(127,127,127,.1)); }
  .thumb { width: 54px; height: 54px; border-radius: 12px; overflow: hidden; flex: none; position: relative; display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .3), rgba(var(--rgb-primary-color, 3, 169, 244), .1));
    color: var(--primary-color); }
  .thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity .3s; }
  .thumb img.loaded { opacity: 1; }
  .recipe .rn { font-weight: 600; }
  .recipe .rs { font-size: .8rem; color: var(--secondary-text-color); }
  .field { margin-top: 14px; }
  .field > label { display: block; font-size: .78rem; font-weight: 600; text-transform: uppercase; letter-spacing: .04em;
    color: var(--secondary-text-color); margin-bottom: 6px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chips button { height: 32px; padding: 0 14px; border-radius: 16px; font-size: .85rem; font-weight: 500;
    border: 1px solid var(--divider-color, rgba(127,127,127,.3)); color: var(--primary-text-color); }
  .chips button .t { color: var(--secondary-text-color); font-weight: 400; margin-left: 4px; }
  .chips button.on { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .chips button.on .t { color: inherit; opacity: .8; }
  .stepper { display: inline-flex; align-items: center; gap: 6px; }
  .stepper .v { min-width: 34px; text-align: center; font-weight: 600; font-size: 1.05rem; }
  .stepper .round { border: 1px solid var(--divider-color, rgba(127,127,127,.3)); width: 32px; height: 32px; }
  .daypick { display: inline-flex; align-items: center; gap: 4px; font-weight: 500; }
  .sheet input[type=text], .sheet input[type=search] { width: 100%; box-sizing: border-box; height: 40px; padding: 0 12px; border-radius: 10px;
    border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: transparent; color: var(--primary-text-color); font: inherit; outline: none; }
  .sheet input:focus { border-color: var(--primary-color); }
  .check { display: flex; align-items: center; gap: 10px; margin-top: 16px; font-size: .9rem; cursor: pointer; user-select: none; }
  .check .box { width: 22px; height: 22px; border-radius: 7px; border: 2px solid var(--secondary-text-color); display: grid; place-items: center;
    box-sizing: border-box; color: transparent; transition: all .15s; }
  .check.on .box { background: var(--primary-color); border-color: var(--primary-color); color: #fff; }
  .check .box .icon { width: 16px; height: 16px; }
  .actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 20px; }
  .btn { height: 40px; padding: 0 18px; border-radius: 20px; font-weight: 600; font-size: .9rem; display: inline-flex; align-items: center; gap: 8px; }
  .btn.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); box-shadow: 0 2px 8px rgba(var(--rgb-primary-color, 3, 169, 244), .35); }
  .btn.primary:disabled { opacity: .5; box-shadow: none; }
  .btn.flat { color: var(--primary-color); }
  .err-line { margin-top: 12px; color: var(--error-color, #db4437); font-size: .85rem; }
  .picker { margin-top: 10px; max-height: 340px; overflow: auto; }
  .pick { display: flex; align-items: center; gap: 12px; width: 100%; padding: 6px; border-radius: 12px; text-align: left; }
  .pick:hover { background: var(--secondary-background-color, rgba(127,127,127,.1)); }
  .pick .thumb { width: 44px; height: 44px; border-radius: 10px; }
  .pick .pn { font-weight: 500; }
  .pick .ps { font-size: .78rem; color: var(--secondary-text-color); display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }
  .items { list-style: none; margin: 0; padding: 0; }
  .items li { display: flex; align-items: baseline; gap: 10px; padding: 8px 4px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.15)); }
  .items li::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--accent-color, #ff9800); flex: none; transform: translateY(-1px); }
  .items .from { margin-left: auto; font-size: .75rem; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 45%; }
  .more { font-size: .8rem; color: var(--secondary-text-color); padding: 8px 4px; }
  .lead { margin: 0 0 14px; font-size: .9rem; line-height: 1.45; color: var(--secondary-text-color); }
  .feedrow { display: flex; gap: 8px; }
  .send { margin-top: 18px; }
  .send h3 { margin: 0 0 8px; font-size: .75rem; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--secondary-text-color); }
  .feedrow.sendrow input { font-family: inherit !important; font-size: .95rem !important; }
  .feedrow.sendrow .btn.wa { background: #25d366; color: #fff; border: 0; }
  .btn:disabled { opacity: .55; cursor: default; }
  .or { margin: 12px 0 8px; font-size: .8rem; color: var(--secondary-text-color); }
  .phones { display: flex; flex-wrap: wrap; gap: 8px; }
  .phones .btn { border: 1px solid var(--divider-color, rgba(127,127,127,.3)); color: var(--primary-color); }
  .sent { margin-top: 10px; font-size: .85rem; color: var(--primary-text-color); }
  .sent.err { color: var(--error-color, #db4437); }
  .feedrow input { flex: 1; min-width: 0; font-family: ui-monospace, Consolas, monospace !important; font-size: .78rem !important; }
  .feedrow .btn { flex: none; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); color: var(--primary-color); }
  .subs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 14px; }
  .subs a { display: flex; align-items: center; gap: 10px; padding: 12px; border-radius: 14px; text-decoration: none;
    color: var(--primary-text-color); background: var(--secondary-background-color, rgba(127,127,127,.1)); transition: background .15s; }
  .subs a:hover { background: rgba(var(--rgb-primary-color, 3, 169, 244), .14); }
  .subs a .icon { color: var(--primary-color); flex: none; }
  .subs b { display: block; font-size: .88rem; font-weight: 600; }
  .subs small { display: block; font-size: .74rem; color: var(--secondary-text-color); }
  .notes { margin-top: 16px; display: grid; gap: 8px; font-size: .8rem; line-height: 1.4; color: var(--secondary-text-color); }
  .notes div { display: flex; gap: 8px; align-items: flex-start; }
  .notes .icon { width: 16px; height: 16px; flex: none; margin-top: 1px; }
  .notes .warn { color: var(--warning-color, #ffa600); }
  @container (max-width: 460px) { .subs { grid-template-columns: 1fr; } }
  @keyframes fade { from { opacity: 0; } }
  @keyframes rise { from { transform: translateY(12px); opacity: 0; } }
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
    .sheet-back { padding: 8px; }
  }
`;

/** The recipe count of every Tandoor space (its Recipes sensor, read every minute): when it changes, a recipe was
 *  added or deleted, and the card reads its list again. */
const mealsRecipeStamp = (hass) => Object.values(hass?.entities || {})
  .filter((e) => e.platform === "tandoor" && e.translation_key === "recipes")
  .map((e) => hass.states[e.entity_id]?.state).join(",");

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
    this._pictures = new Map(); // "address?size" -> a promise of its object URL ("" when it failed)
    this._planUrl = "";
    this._loading = false;
    this._types = []; // the meal types: {id, name, time}
    this._shopping = null; // {count, items, todo_entity_id}
    this._entryId = null;
    this._sheet = null; // the open sheet: {kind: "plan" | "pick" | "cart", ...}
    this._recipes = null; // for the picker: every recipe, loaded when first asked
    this._onDrag = (e) => this._dragState(e.detail?.active);
  }

  static getStubConfig() {
    return {};
  }

  /** The visual editor (tandoor-card-editor, in tandoor-card.js). */
  static getConfigElement() {
    const { space, translate } = window.tandoorEditorFields;
    const text = window.tandoorEditorText;
    return window.tandoorCardEditor({
      schema: [
        { name: "title", selector: { text: {} } },
        space,
        ...translate,
        { name: "whatsapp", selector: { text: { type: "tel" } } },
        { name: "send_to", selector: { object: {} } },
      ],
      labels: { ...text.labels, whatsapp: "WhatsApp number or group", send_to: "Phones to send the shopping list to" },
      help: {
        ...text.help,
        title: "Empty: \"Today's meals\" on today, \"Meals\" on the other days.",
        whatsapp: "With its country code (15125550123): the number to send to until one is typed; each device remembers it.",
        send_to: "Instead of the phones found: a list of { to: notify.mobile_app_xxx, name: My phone }.",
      },
      defaults: { translate: true },
    });
  }

  setConfig(config) {
    this._config = { ...config };
    if (this.shadowRoot.childElementCount) this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    const stamp = mealsRecipeStamp(hass);
    if (first) {
      this._stamp = stamp;
      this._render();
      this._load(this._today);
    } else if (stamp !== this._stamp) {
      this._stamp = stamp;
      this._recipes = null; // read again when a recipe is picked next, or now when the picker is open
      if (this._sheet?.kind === "pick") this._loadPickList();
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
    window.addEventListener("tandoor-recipe-drag", this._onDrag);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    window.removeEventListener("tandoor-recipe-drag", this._onDrag);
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
      this._types = answer.meal_types || [];
      this._shopping = answer.shopping || null;
      this._entryId = answer.entry_id || null;
      this._error = "";
    } catch (err) {
      this._error = err?.message || String(err);
      this._meals = this._meals || [];
    }
    this._loading = false;
    this._render();
  }

  _refresh() {
    if (this._hass && !document.hidden && !this._sheet) this._load(this._shownDay, true);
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

  /** A picture, loaded once per address and size: every image asking for it gets it, even while it loads. */
  async _picture(img) {
    const size = img.dataset.size || 480;
    const key = `${img.dataset.src}?${size}`;
    if (!this._pictures.has(key)) {
      this._pictures.set(key, this._hass.fetchWithAuth(`${img.dataset.src}?size=${size}`)
        .then(async (resp) => (resp.ok ? URL.createObjectURL(await resp.blob()) : ""))
        .catch(() => ""));
    }
    this._show(img, await this._pictures.get(key));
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
    // A recipe in another language, in the user's: its name (unless the meal has its own title), description, keywords.
    const tr = m.recipe_id ? this._tiles?.get(m.recipe_id) : null;
    if (tr) {
      m = { ...m, description: tr.description ?? m.description, keywords: tr.keywords || m.keywords,
        name: m.name === tr.original ? tr.name || m.name : m.name };
    }
    const times = [mminutes(m.working_time), m.waiting_time ? `${mminutes(m.waiting_time)} wait` : ""].filter(Boolean).join(" · ");
    const chips = (m.keywords || []).filter((k) => !MSITE.test(k)).slice(0, 2).map((k) => `<span class="chip">${mesc(k)}</span>`).join("");
    const short = (d) => mesc(this._fmt(d, { weekday: "short", month: "short", day: "numeric" }));
    const until = m.to_date && m.to_date > day ? `<span>${micon("calendar")}until ${short(m.to_date)}</span>`
      : m.date < day ? `<span>${micon("calendar")}since ${short(m.date)}</span>` : "";
    const tag = `<span class="tag">${mesc(m.meal_type || "Meal")}${m.time ? `<span class="t">· ${mesc(this._time(m.time))}</span>` : ""}</span>`;
    // A meal with a recipe opens it, the same view as in the Tandoor card (tandoor-recipe-dialog), for its servings.
    const open = m.recipe_id
      ? ` role="button" tabindex="0" data-recipe="${mesc(m.recipe_id)}" data-servings="${mesc(m.servings || "")}" title="Open ${mesc(m.recipe || m.name)}"`
      : "";
    return `
      <div class="meal${m.recipe_id ? " link" : ""}${state ? ` ${state}` : ""}"${open}>
        <div class="pic">${micon("dish")}${m.image ? `<img data-src="${mesc(m.image)}" alt="">` : ""}${tag}${state === "next" ? `<span class="flag">NEXT</span>` : ""}</div>
        <div class="body">
          <div class="name">${mesc(m.name)}</div>
          ${m.description ? `<div class="desc">${mesc(m.description)}</div>` : ""}
          ${times || m.servings || chips || until ? `<div class="meta">${times ? `<span>${micon("clock")}${mesc(times)}</span>` : ""}${
            m.servings ? `<span>${micon("people")}${mesc(Number(m.servings))}</span>` : ""}${until}${chips}${
            tr ? `<span class="tr" title="Translated from ${mesc(this._langName(tr.from))}">${micon("translate")}</span>` : ""}</div>` : ""}
          ${m.note ? `<div class="note">${micon("note")}<span>${mesc(m.note)}</span></div>` : ""}
        </div>
      </div>`;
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
        <div class="hint">Drag a recipe here, or</div>
        <button class="plan" data-act="add">${micon("plus")}Plan a recipe</button></div>`;
    }
    const isToday = day === this._today;
    const next = isToday ? this._nextId(meals) : null;
    const nowHHMM = (() => { const n = new Date(); return `${String(n.getHours()).padStart(2, "0")}:${String(n.getMinutes()).padStart(2, "0")}`; })();
    const past = (m) => day < this._today || (isToday && m.id !== next && !!m.time && m.time < nowHHMM);
    return `<div class="meals">${meals.map((m) => this._mealHtml(m, m.id === next ? "next" : past(m) ? "past" : "", day)).join("")}</div>`;
  }

  _langName(code) {
    return window.tandoorLanguageName ? window.tandoorLanguageName(code, this._hass?.language) : code;
  }

  /** The shown day's recipes in another language, translated (tandoor-card.js asks Home Assistant's AI task); each
   * recipe asked once, the card drawn again as their translations come. */
  _translateTiles(day) {
    if (this._config.translate === false || !window.tandoorRecipeInLanguage || !this._meals || this._error) return;
    this._tiles = this._tiles || new Map();
    this._asked = this._asked || new Set();
    for (const m of this._mealsOn(day)) {
      if (!m.recipe_id || this._asked.has(m.recipe_id)) continue;
      this._asked.add(m.recipe_id);
      window.tandoorRecipeInLanguage(this._hass, m.recipe_id, { space: this._config.space, aiTask: this._config.ai_task })
        .then((tr) => {
          if (!tr) return void this._asked.delete(m.recipe_id); // asked again later (tandoor-card.js keeps the answer)
          this._tiles.set(m.recipe_id, tr);
          if (!this._sheet) this._render();
        });
    }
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
              <button class="round add" data-act="add" title="Plan a recipe">${micon("plus")}</button>
              <button class="round" data-act="feed" title="Add to my calendar">${micon("export")}</button>
              <button class="round cart" data-act="cart" hidden>${micon("cart")}<span class="n"></span></button>
              <button class="round" data-act="reload" title="Reload the meal plan">${micon("refresh")}</button>
            </div>
          </header>
          <div class="strip"></div>
          <div class="drophint"></div>
          <div class="content"></div>
          <div class="sheet-host"></div>
        </ha-card>`;
      root.addEventListener("click", (e) => this._click(e));
      root.addEventListener("input", (e) => this._input(e));
      root.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && this._sheet) this._close();
        const meal = e.target.closest?.(".meal[data-recipe]");
        if (meal && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          this._openRecipe(meal);
        }
      });
      root.addEventListener("dragover", (e) => this._dragOver(e));
      root.addEventListener("dragleave", (e) => this._dragLeave(e));
      root.addEventListener("drop", (e) => this._drop(e));
    }
    const day = this._shownDay;
    root.querySelector("h1").textContent = this._config.title || (day === this._today ? "Today's meals" : "Meals");
    root.querySelector(".sub").innerHTML = this._sub(day);
    root.querySelector('[data-act="today"]').hidden = day === this._today;
    root.querySelector('[data-act="reload"]').classList.toggle("spin", this._meals === null);
    root.querySelector(".strip").innerHTML = this._stripHtml(day);
    root.querySelector(".content").innerHTML = this._bodyHtml(day);
    this._translateTiles(day);
    root.querySelector(".drophint").textContent = `Drop on a day, or here for ${this._fmt(day, { weekday: "long", month: "short", day: "numeric" })}`;
    const cart = root.querySelector('[data-act="cart"]');
    const count = this._shopping?.count || 0;
    cart.hidden = !count;
    cart.title = `Shopping list: ${count} item${count === 1 ? "" : "s"} to buy`;
    cart.querySelector(".n").textContent = count > 99 ? "99+" : String(count);
    root.querySelectorAll(".pic img[data-src]").forEach((img) => this._picture(img));
    this._renderSheet();
  }

  // ------------------------------------------------------------------ dragging a recipe in

  _dragState(active) {
    this.shadowRoot.querySelector("ha-card")?.classList.toggle("dragging", !!active);
    if (!active) this.shadowRoot.querySelectorAll(".over").forEach((el) => el.classList.remove("over"));
  }

  _dropTarget(e) {
    return e.composedPath().find((el) => el instanceof HTMLElement && (el.matches?.("[data-day]") || el.classList?.contains("content")));
  }

  _dragOver(e) {
    if (!e.dataTransfer?.types?.includes(DRAG_TYPE) || this._sheet) return;
    const target = this._dropTarget(e);
    if (!target) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
    this._dragState(true);
    this.shadowRoot.querySelectorAll(".over").forEach((el) => el !== target && el.classList.remove("over"));
    target.classList.add("over");
  }

  _dragLeave(e) {
    const target = this._dropTarget(e);
    if (target && !target.contains(e.relatedTarget)) target.classList.remove("over");
  }

  _drop(e) {
    const target = this._dropTarget(e);
    const raw = e.dataTransfer?.getData(DRAG_TYPE);
    this._dragState(false);
    if (!target || !raw) return;
    e.preventDefault();
    let recipe;
    try {
      recipe = JSON.parse(raw);
    } catch (err) {
      return;
    }
    const day = target.dataset?.day || this._shownDay;
    this._openPlan(recipe, day);
  }

  // ------------------------------------------------------------------ planning

  /** The meal type a new meal most likely is: on today, the first still ahead; else Dinner, else the first. */
  _guessType(day) {
    const types = this._types;
    if (!types.length) return null;
    if (day === this._today) {
      const n = new Date();
      const hhmm = `${String(n.getHours()).padStart(2, "0")}:${String(n.getMinutes()).padStart(2, "0")}`;
      const ahead = types.find((t) => t.time && t.time > hhmm);
      if (ahead) return ahead.name;
    }
    return (types.find((t) => /dinner|souper|dîner|diner/i.test(t.name)) || types[types.length - 1]).name;
  }

  _openPlan(recipe, day) {
    this._sheet = {
      kind: "plan", recipe, day, type: this._guessType(day), servings: Number(recipe.servings) || 4, note: "", shop: false,
      busy: false, error: "",
    };
    this._renderSheet(true);
  }

  async _openPick() {
    this._sheet = { kind: "pick", day: this._shownDay, query: "" };
    this._renderSheet(true);
    if (!this._recipes) await this._loadPickList();
  }

  /** The recipes to pick from. */
  async _loadPickList() {
    try {
      const msg = { type: "tandoor/recipes" };
      if (this._config.space) msg.space = this._config.space;
      this._recipes = (await this._hass.connection.sendMessagePromise(msg)).recipes;
    } catch (err) {
      this._recipes = [];
      if (this._sheet?.kind === "pick") this._sheet.error = err?.message || String(err);
    }
    if (this._sheet?.kind === "pick") this._renderSheet();
  }

  async _openFeed() {
    this._sheet = { kind: "feed", feed: null, error: "", copied: false };
    this._renderSheet();
    try {
      const msg = { type: "tandoor/calendar_feed" };
      if (this._config.space) msg.space = this._config.space;
      const feed = await this._hass.connection.sendMessagePromise(msg);
      if (this._sheet?.kind === "feed") this._sheet.feed = feed;
    } catch (err) {
      if (this._sheet?.kind === "feed") this._sheet.error = err?.message || String(err);
    }
    if (this._sheet?.kind === "feed") this._renderSheet();
  }

  async _copyFeed() {
    const input = this.shadowRoot.querySelector('[data-in="feedurl"]');
    if (!input) return;
    try {
      await navigator.clipboard.writeText(input.value); // needs https or localhost
    } catch (err) {
      input.select(); // plain http on the home network: the old way
      document.execCommand("copy");
    }
    this._sheet.copied = true;
    this._renderSheet();
  }

  _feedHtml() {
    const sh = this._sheet;
    const closeBtn = `<button class="round" data-act="close" title="Close">${micon("close")}</button>`;
    const top = `<div class="top"><h2>Add to my calendar</h2>${closeBtn}</div>`;
    if (sh.error) return `${top}<div class="err-line">${mesc(sh.error)}</div>`;
    if (!sh.feed) return `${top}<div class="more">Getting the address…</div>`;
    const url = sh.feed.external || sh.feed.internal;
    if (!url) {
      return `${top}<p class="lead">Home Assistant does not know its own address. Set it in Settings → System → Network, then
        come back here.</p>`;
    }
    const webcal = url.replace(/^https?:/, "webcal:");
    const google = `https://calendar.google.com/calendar/r?cid=${encodeURIComponent(webcal)}`;
    const untimed = this._types.filter((t) => !t.time).map((t) => t.name);
    return `${top}
      <p class="lead">Your meal plan as a calendar your phone keeps up to date: every meal at its time, with its recipe.
        Plan in Tandoor or here, and it shows there within the hour.</p>
      <div class="feedrow"><input type="text" data-in="feedurl" readonly value="${mesc(url)}" aria-label="Calendar feed address">
        <button class="btn" data-act="copy">${micon(sh.copied ? "check" : "copy")}${sh.copied ? "Copied" : "Copy"}</button></div>
      <div class="subs">
        <a href="${mesc(webcal)}">${micon("phone")}<span><b>Subscribe on this device</b><small>iPhone, iPad, Mac, Outlook</small></span></a>
        <a href="${mesc(google)}" target="_blank" rel="noopener">${micon("open")}<span><b>Google Calendar</b><small>Android and the web</small></span></a>
      </div>
      <div class="notes">
        ${sh.feed.external ? "" : `<div class="warn">${micon("alert")}<span>This address works only at home: Home Assistant has no address
          outside (Home Assistant Cloud, or an external URL). Google Calendar cannot reach it.</span></div>`}
        ${untimed.length ? `<div>${micon("clock")}<span>${mesc(untimed.join(", "))} ${untimed.length === 1 ? "has" : "have"} no time, so
          ${untimed.length === 1 ? "its meals are" : "their meals are"} all-day events. Give them one in Settings → Devices &amp; services →
          Tandoor Recipes → Configure.</span></div>` : ""}
        <div>${micon("lock")}<span>Keep this address to yourself: anyone who has it can read your meal plan. If it gets out,
          Configure (as above) makes a new one, and this one stops working.</span></div>
      </div>`;
  }

  _close() {
    this._sheet = null;
    this._renderSheet();
  }

  async _plan() {
    const sh = this._sheet;
    if (!sh || sh.busy) return;
    sh.busy = true;
    sh.error = "";
    this._renderSheet();
    const data = { recipe_id: sh.recipe.id, date: sh.day, servings: sh.servings, add_to_shopping_list: sh.shop };
    if (sh.type) data.meal_type = sh.type;
    if (sh.note.trim()) data.note = sh.note.trim();
    if (this._entryId) data.config_entry_id = this._entryId;
    try {
      await this._hass.connection.sendMessagePromise({
        type: "call_service", domain: "tandoor", service: "add_to_meal_plan", service_data: data, return_response: true,
      });
    } catch (err) {
      sh.busy = false;
      sh.error = err?.message || String(err);
      return void this._renderSheet();
    }
    const when = sh.day === this._today ? "today" : this._fmt(sh.day, { weekday: "long", month: "short", day: "numeric" });
    this._toast(`${sh.recipe.name} planned for ${sh.type ? `${sh.type.toLowerCase()} ` : ""}${when}${sh.shop ? ", its ingredients on the shopping list" : ""}`);
    this._sheet = null;
    this._day = sh.day === this._today ? null : sh.day;
    this._loading = false;
    await this._load(sh.day, true);
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  _openTodo() {
    const id = this._shopping?.todo_entity_id;
    const path = id ? `/todo?entity_id=${encodeURIComponent(id)}` : "/todo";
    this._sheet = null;
    this._renderSheet();
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _thumb(image) {
    return `<div class="thumb">${micon("dish")}${image ? `<img data-src="${mesc(image)}" data-size="96" alt="">` : ""}</div>`;
  }

  /** Where the shopping list can go: WhatsApp first when its integration is installed (to the number given here,
   * remembered by the device, or the card's whatsapp option), then each phone with the Companion app. The card's
   * send_to option ([{to, target, name}]) replaces the phones found. */
  _destinations() {
    const services = this._hass?.services || {};
    const whatsapp = !!services.whatsapp?.send_message;
    let phones = this._config.send_to;
    if (!Array.isArray(phones)) {
      const slug = (t) => String(t || "").toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f'’]/g, "").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
      const devices = Object.values(this._hass?.devices || {});
      phones = Object.keys(services.notify || {})
        .filter((s) => s.startsWith("mobile_app_"))
        .sort()
        .map((s) => {
          const id = s.slice("mobile_app_".length);
          const device = devices.find((d) => slug(d.name_by_user || d.name) === id || slug(d.name) === id);
          const name = device ? device.name_by_user || device.name : id.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
          return { to: `notify.${s}`, name };
        });
    }
    return { whatsapp, phones: phones.filter((p) => p && p.to) };
  }

  _sendHtml() {
    const sh = this._sheet;
    const { whatsapp, phones } = this._destinations();
    if (!whatsapp && !phones.length) return "";
    if (sh.wa === undefined) {
      let kept = "";
      try {
        kept = localStorage.getItem("tandoor-card:whatsapp") || "";
      } catch (err) {
        /* private browsing */
      }
      sh.wa = kept || String(this._config.whatsapp || "");
    }
    const busy = !!sh.sending;
    const wa = whatsapp
      ? `<div class="feedrow sendrow"><input type="text" inputmode="tel" data-in="wa" placeholder="WhatsApp number or group" value="${mesc(sh.wa)}"
          aria-label="WhatsApp number or group">
          <button class="btn wa" data-act="send-wa" ${busy ? "disabled" : ""}>${micon("whatsapp")}WhatsApp</button></div>`
      : "";
    const others = phones.length
      ? `${whatsapp ? `<div class="or">or as a notification</div>` : ""}<div class="phones">${phones
          .map((p, i) => `<button class="btn" data-send="${i}" ${busy ? "disabled" : ""}>${micon("phone")}${mesc(p.name || p.to)}</button>`)
          .join("")}</div>`
      : "";
    const status = sh.sent ? `<div class="sent ${sh.sent.error ? "err" : ""}">${mesc(sh.sent.text)}</div>` : busy ? `<div class="sent">Sending…</div>` : "";
    return `<div class="send"><h3>Send to a phone</h3>${wa}${others}${status}</div>`;
  }

  async _send(to, target, name) {
    const sh = this._sheet;
    sh.sending = true;
    sh.sent = null;
    this._renderSheet();
    const data = { to };
    if (target) data.target = target;
    if (this._entryId) data.config_entry_id = this._entryId;
    try {
      await this._hass.callService("tandoor", "send_shopping_list", data);
      sh.sent = { text: `Sent to ${name}.` };
    } catch (err) {
      sh.sent = { error: true, text: `Not sent: ${err?.message || err}` };
    }
    sh.sending = false;
    if (this._sheet === sh) this._renderSheet();
  }

  _sheetHtml() {
    const sh = this._sheet;
    if (sh.kind === "feed") return this._feedHtml();
    const closeBtn = `<button class="round" data-act="close" title="Close">${micon("close")}</button>`;
    if (sh.kind === "cart") {
      const items = this._shopping?.items || [];
      const more = (this._shopping?.count || 0) - items.length;
      return `<div class="top"><h2>Shopping list · ${mesc(this._shopping?.count || 0)} to buy</h2>${closeBtn}</div>
        <ul class="items">${items.map((i) => `<li><span>${mesc(i.summary)}</span>${i.recipe ? `<span class="from">${mesc(i.recipe)}</span>` : ""}</li>`).join("")}</ul>
        ${more > 0 ? `<div class="more">and ${more} more</div>` : ""}
        ${this._sendHtml()}
        <div class="actions"><button class="btn primary" data-act="todo">${micon("cart")}Open the list</button></div>`;
    }
    const dayLabel = mesc(this._fmt(sh.day, { weekday: "long", month: "long", day: "numeric" }));
    if (sh.kind === "pick") {
      const words = mfold(sh.query).split(/\s+/).filter(Boolean);
      const shown = (this._recipes || []).filter((r) => words.every((w) => mfold(`${r.name} ${r.keywords.join(" ")}`).includes(w))).slice(0, 40);
      return `<div class="top"><h2>Plan a recipe · ${dayLabel}</h2>${closeBtn}</div>
        <input type="search" data-in="query" placeholder="Search recipes…" value="${mesc(sh.query)}" autofocus>
        <div class="picker">${this._recipes === null ? `<div class="more">Loading the recipes…</div>`
          : shown.length ? shown.map((r) => `<button class="pick" data-pick="${r.id}">${this._thumb(r.image)}<span><div class="pn">${mesc(r.name)}</div>
            ${r.description ? `<div class="ps">${mesc(r.description)}</div>` : ""}</span></button>`).join("")
          : `<div class="more">No recipe matches</div>`}</div>
        ${sh.error ? `<div class="err-line">${mesc(sh.error)}</div>` : ""}`;
    }
    const r = sh.recipe;
    return `<div class="top"><h2>Plan a meal</h2>${closeBtn}</div>
      <div class="recipe">${this._thumb(r.image)}<div><div class="rn">${mesc(r.name)}</div><div class="rs">to Tandoor's meal plan</div></div></div>
      <div class="field"><label>Day</label><span class="daypick">
        <button class="round" data-act="pday" title="The day before">${micon("left")}</button>${dayLabel}
        <button class="round" data-act="nday" title="The day after">${micon("right")}</button></span></div>
      ${this._types.length ? `<div class="field"><label>Meal</label><div class="chips">${this._types.map((t) => `<button data-type="${mesc(t.name)}"
        class="${t.name === sh.type ? "on" : ""}">${mesc(t.name)}${t.time ? `<span class="t">${mesc(this._time(t.time))}</span>` : ""}</button>`).join("")}</div></div>` : ""}
      <div class="field"><label>Servings</label><span class="stepper">
        <button class="round" data-act="less" title="Fewer">${micon("minus")}</button><span class="v">${mesc(sh.servings)}</span>
        <button class="round" data-act="more" title="More">${micon("plus")}</button></span></div>
      <div class="field"><label>Note</label><input type="text" data-in="note" maxlength="200" placeholder="Optional" value="${mesc(sh.note)}"></div>
      <div class="check${sh.shop ? " on" : ""}" data-act="shop" role="checkbox" aria-checked="${sh.shop}" tabindex="0">
        <span class="box">${micon("check")}</span>Put its ingredients on the shopping list</div>
      ${sh.error ? `<div class="err-line">${mesc(sh.error)}</div>` : ""}
      <div class="actions"><button class="btn flat" data-act="close">Cancel</button>
        <button class="btn primary" data-act="plan" ${sh.busy ? "disabled" : ""}>${sh.busy ? "Planning…" : `${micon("calendar")}Plan it`}</button></div>`;
  }

  _renderSheet(focus = false) {
    const host = this.shadowRoot.querySelector(".sheet-host");
    if (!host) return;
    if (!this._sheet) return void (host.innerHTML = "");
    const active = this.shadowRoot.activeElement?.dataset?.in;
    const caret = this.shadowRoot.activeElement?.selectionStart;
    // Opened once (with its animation); after that only its content changes.
    const sheet = host.querySelector(".sheet");
    if (sheet && sheet.dataset.kind === this._sheet.kind) sheet.innerHTML = this._sheetHtml();
    else {
      host.innerHTML = `<div class="sheet-back" data-act="backdrop"><div class="sheet" role="dialog" aria-modal="true"
        data-kind="${this._sheet.kind}">${this._sheetHtml()}</div></div>`;
    }
    host.querySelectorAll("img[data-src]").forEach((img) => this._picture(img));
    const input = host.querySelector(`[data-in="${active || (focus ? "query" : "")}"]`);
    if (input) {
      input.focus();
      if (caret != null) input.setSelectionRange(caret, caret);
    }
  }

  _input(e) {
    const key = e.target?.dataset?.in;
    if (!key || !this._sheet) return;
    this._sheet[key] = e.target.value;
    if (key === "query") this._renderSheet();
  }

  /** A meal's recipe, in the Tandoor card's recipe view (tandoor-card.js gives it), for the meal's servings; in
   * Tandoor when that view is not there. */
  _openRecipe(meal) {
    const id = Number(meal.dataset.recipe);
    if (window.tandoorOpenRecipe) {
      window.tandoorOpenRecipe(this._hass, id, {
        space: this._config.space,
        servings: Number(meal.dataset.servings) || null,
        translate: this._config.translate,
        aiTask: this._config.ai_task,
      });
      return;
    }
    const m = (this._meals || []).find((x) => x.recipe_id === id);
    if (m?.url) window.open(m.url, "_blank", "noopener");
  }

  _click(e) {
    if (this._sheet) return void this._sheetClick(e);
    const dayBtn = e.target.closest("[data-day]");
    if (dayBtn) return void this._go(dayBtn.dataset.day);
    const meal = e.target.closest(".meal[data-recipe]");
    if (meal) return void this._openRecipe(meal);
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act === "add") return void this._openPick();
    if (act === "feed") return void this._openFeed();
    if (act === "cart") {
      this._sheet = { kind: "cart" };
      return void this._renderSheet();
    }
    if (act === "prev") this._go(addDays(this._shownDay, -1));
    else if (act === "next") this._go(addDays(this._shownDay, 1));
    else if (act === "today") this._go(this._today);
    else if (act === "reload") this._load(this._shownDay);
  }

  _sheetClick(e) {
    const sh = this._sheet;
    const actEl = e.target.closest("[data-act]");
    // The backdrop holds the sheet: a click inside the sheet that hits no button of its own is not on the backdrop.
    const act = actEl?.dataset.act === "backdrop" && e.target !== actEl ? undefined : actEl?.dataset.act;
    if (act === "close" || act === "backdrop") return void this._close();
    if (act === "todo") return void this._openTodo();
    if (act === "copy") return void this._copyFeed();
    if (sh.kind === "cart" && !sh.sending) {
      if (act === "send-wa") {
        const number = String(sh.wa || "").trim();
        if (!number) {
          sh.sent = { error: true, text: "Give the WhatsApp number (with its country code) or group first." };
          return void this._renderSheet();
        }
        try {
          localStorage.setItem("tandoor-card:whatsapp", number);
        } catch (err) {
          /* private browsing: not remembered */
        }
        return void this._send("whatsapp.send_message", number, "WhatsApp");
      }
      const phone = e.target.closest("[data-send]");
      if (phone) {
        const p = this._destinations().phones[Number(phone.dataset.send)];
        if (p) this._send(p.to, p.target, p.name || p.to);
        return;
      }
    }
    const pick = e.target.closest("[data-pick]");
    if (pick) {
      const r = (this._recipes || []).find((x) => String(x.id) === pick.dataset.pick);
      if (r) this._openPlan({ id: r.id, name: r.name, servings: r.servings, image: r.image }, sh.day);
      return;
    }
    if (sh.kind !== "plan" || sh.busy) return;
    const type = e.target.closest("[data-type]");
    if (type) sh.type = type.dataset.type;
    else if (act === "pday") sh.day = addDays(sh.day, -1);
    else if (act === "nday") sh.day = addDays(sh.day, 1);
    else if (act === "less") sh.servings = Math.max(1, sh.servings - 1);
    else if (act === "more") sh.servings = Math.min(100, sh.servings + 1);
    else if (act === "shop") sh.shop = !sh.shop;
    else if (act === "plan") return void this._plan();
    else return;
    this._renderSheet();
  }
}

if (!customElements.get("tandoor-meals-card")) {
  customElements.define("tandoor-meals-card", TandoorMealsCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "tandoor-meals-card",
    name: "Tandoor meals",
    description: "Today's meals from the Tandoor meal plan, with the recipes' pictures; and any other day.",
    preview: true,
    documentationURL: "https://github.com/jcassar/ha-tandoor/blob/main/docs/cards.md",
  });
}
