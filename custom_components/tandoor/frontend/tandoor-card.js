/* The Tandoor card of Home Assistant's tandoor integration: Tandoor in a dashboard. Folded, it is a bar with shortcuts
 * to Tandoor's own pages; unfolded, it searches the recipes and opens one, to read and cook it in Home Assistant.
 *
 *   type: custom:tandoor-card
 *   title: Tandoor                # optional
 *   folded: true                  # optional: false to start unfolded
 *   space: ...                    # optional: a config entry ID or title, when there are several spaces
 *
 * The bar: the space's name and how many recipes it has, shortcuts to Tandoor's meal plan, shopping list, recipe
 * import and search, and the arrow that unfolds the card (remembered on this device).
 *
 * Unfolded: a search over the recipes' names, keywords and descriptions (accents and case set aside); without one, the
 * recipes most recently added or changed. A recipe opens in the card: its picture, times and servings; the servings
 * stepper scales the ingredients; an ingredient tapped is struck out (what is already in the bowl); the steps with
 * their own ingredients and times. "Shopping list" puts its ingredients on Tandoor's shopping list, for the servings
 * shown (tandoor.add_to_shopping_list). A recipe of the list drags onto the meals card (tandoor-meals-card) to plan it.
 *
 * The recipe view is its own element (tandoor-recipe); the meals card opens it over the page (tandoor-recipe-dialog,
 * window.tandoorOpenRecipe), so a meal opens the same way.
 *
 * Cook mode ("Cook", tandoor-cook-view): the recipe over the whole screen, for a kitchen tablet. Get ready (the
 * ingredients to tick off), then a step at a time in large text (Next / Back, swipe, arrow keys), then done. A time
 * written in a step starts a timer with a tap; timers run at the top across steps, and ring and vibrate when done.
 * The screen is kept on (Screen Wake Lock, where the browser allows it: HTTPS only).
 *
 * The recipes come from the integration over the websocket (tandoor/recipes, tandoor/recipe, tandoor/links); their
 * pictures from Home Assistant (/api/tandoor/image/...), fetched signed in. Plain JavaScript, no build step and no
 * library.
 *
 * Copyright (c) 2026 Cassar & Son Industries L.L.C.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

const TC_ICONS = {
  down: "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  search: "M9.5,3A6.5,6.5 0 0,1 16,9.5C16,11.11 15.41,12.59 14.44,13.73L14.71,14H15.5L20.5,19L19,20.5L14,15.5V14.71L13.73,14.44C12.59,15.41 11.11,16 9.5,16A6.5,6.5 0 0,1 3,9.5A6.5,6.5 0 0,1 9.5,3M9.5,5C7,5 5,7 5,9.5C5,12 7,14 9.5,14C12,14 14,12 14,9.5C14,7 12,5 9.5,5Z",
  calendar: "M19,19H5V8H19M16,1V3H8V1H6V3H5C3.89,3 3,3.89 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V5C21,3.89 20.1,3 19,3H18V1M17,12H12V17H17V12Z",
  cart: "M17,18C15.89,18 15,18.89 15,20A2,2 0 0,0 17,22A2,2 0 0,0 19,20C19,18.89 18.1,18 17,18M1,2V4H3L6.6,11.59L5.24,14.04C5.09,14.32 5,14.65 5,15A2,2 0 0,0 7,17H19V15H7.42A0.25,0.25 0 0,1 7.17,14.75C7.17,14.7 7.18,14.66 7.2,14.63L8.1,13H15.55C16.3,13 16.96,12.58 17.3,11.97L20.88,5.5C20.95,5.34 21,5.17 21,5A1,1 0 0,0 20,4H5.21L4.27,2M7,18C5.89,18 5,18.89 5,20A2,2 0 0,0 7,22A2,2 0 0,0 9,20C9,18.89 8.1,18 7,18Z",
  import: "M5,20H19V18H5M19,9H15V3H9V9H5L12,16L19,9Z",
  open: "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
  clock: "M12,20A8,8 0 0,0 20,12A8,8 0 0,0 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22C6.47,22 2,17.5 2,12A10,10 0 0,1 12,2M12.5,7V12.25L17,14.92L16.25,16.15L11,13V7H12.5Z",
  wait: "M6,2H18V8H18V8L14,12L18,16V16H18V22H6V16H6V16L10,12L6,8V8H6V2M16,16.5L12,12.5L8,16.5V20H16V16.5M12,11.5L16,7.5V4H8V7.5L12,11.5M10,6H14V6.75L12,8.75L10,6.75V6Z",
  people: "M16,13C15.71,13 15.38,13 15.03,13.05C16.19,13.89 17,15 17,16.5V19H23V16.5C23,14.17 18.33,13 16,13M8,13C5.67,13 1,14.17 1,16.5V19H15V16.5C15,14.17 10.33,13 8,13M8,11A3,3 0 0,0 11,8A3,3 0 0,0 8,5A3,3 0 0,0 5,8A3,3 0 0,0 8,11M16,11A3,3 0 0,0 19,8A3,3 0 0,0 16,5A3,3 0 0,0 13,8A3,3 0 0,0 16,11Z",
  dish: "M11,9H9V2H7V9H5V2H3V9C3,11.12 4.66,12.84 6.75,12.97V22H9.25V12.97C11.34,12.84 13,11.12 13,9V2H11V9M16,6V14H18.5V22H21V2C18.24,2 16,4.24 16,6Z",
  star: "M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  minus: "M19,13H5V11H19V13Z",
  link: "M3.9,12C3.9,10.29 5.29,8.9 7,8.9H11V7H7A5,5 0 0,0 2,12A5,5 0 0,0 7,17H11V15.1H7C5.29,15.1 3.9,13.71 3.9,12M8,13H16V11H8V13M17,7H13V8.9H17C18.71,8.9 20.1,10.29 20.1,12C20.1,13.71 18.71,15.1 17,15.1H13V17H17A5,5 0 0,0 22,12A5,5 0 0,0 17,7Z",
  alert: "M13,13H11V7H13M13,17H11V15H13M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2Z",
  translate: "M12.87,15.07L10.33,12.56L10.36,12.53C12.1,10.59 13.34,8.36 14.07,6H17V4H10V2H8V4H1V6H12.17C11.5,7.92 10.44,9.75 9,11.35C8.07,10.32 7.3,9.19 6.69,8H4.69C5.42,9.63 6.42,11.17 7.67,12.56L2.58,17.58L4,19L9,14L12.11,17.11L12.87,15.07M18.5,10H16.5L12,22H14L15.12,19H19.87L21,22H23L18.5,10M15.88,17L17.5,12.67L19.12,17H15.88Z",
  chef: "M12.5,1.5C10.73,1.5 9.17,2.67 8.67,4.37C8.14,4.13 7.58,4 7,4A4,4 0 0,0 3,8C3,9.82 4.24,11.41 6,11.87V19H19V11.87C20.76,11.41 22,9.82 22,8A4,4 0 0,0 18,4C17.42,4 16.86,4.13 16.33,4.37C15.83,2.67 14.27,1.5 12.5,1.5M12,10.5H13V17.5H12V10.5M9,12.5H10V17.5H9V12.5M15,12.5H16V17.5H15V12.5M6,20V21A1,1 0 0,0 7,22H18A1,1 0 0,0 19,21V20H6Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  left: "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z",
  right: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  timer: "M12,20A7,7 0 0,1 5,13A7,7 0 0,1 12,6A7,7 0 0,1 19,13A7,7 0 0,1 12,20M19.03,7.39L20.45,5.97C20,5.46 19.55,5 19.04,4.56L17.62,6C16.07,4.74 14.12,4 12,4A9,9 0 0,0 3,13A9,9 0 0,0 12,22C17,22 21,17.97 21,13C21,10.88 20.26,8.93 19.03,7.39M11,14H13V8H11M15,1H9V3H15V1Z",
  pause: "M14,19H18V5H14M6,19H10V5H6V19Z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  smaller: "M5.12,14L7.5,7.67L9.87,14M6.5,5L1,19H3.25L4.37,16H10.62L11.75,19H14L8.5,5H6.5M18,7L13,12.07L14.41,13.5L17,10.9V17H19V10.9L21.59,13.5L23,12.07L18,7Z",
  bigger: "M5.12,14L7.5,7.67L9.87,14M6.5,5L1,19H3.25L4.37,16H10.62L11.75,19H14L8.5,5H6.5M18,17L23,11.93L21.59,10.5L19,13.1V7H17V13.1L14.41,10.5L13,11.93L18,17Z",
  screen: "M17,19H7V5H17M17,1H7C5.89,1 5,1.89 5,3V21A2,2 0 0,0 7,23H17A2,2 0 0,0 19,21V3C19,1.89 18.1,1 17,1Z",
};

const TC_DRAG = "application/x-tandoor-recipe";
const TC_LIST = 12; // recipes shown at first, then this many more each time
/** A recipe's language, guessed from its words: the language whose common little words it uses most, when it
 * clearly does ("" when the text is too short or mixed). Enough to tell a French or Spanish recipe from an
 * English one; the AI task translates from it. */
const TC_WORDS = {
  en: "the and of to with in for is until into then add cook minutes stir over from your about each".split(" "),
  fr: "le la les et des du avec pour dans une est jusqu puis ajouter cuire faire sur pendant au aux votre faites ajoutez versez laissez mettez chaque cette feu poivre sel".split(" "),
  es: "el los las y del con para una hasta luego anadir cocinar sobre durante minutos agregar fuego sal pimienta".split(" "),
  it: "il lo gli e di della con per una fino poi aggiungere cuocere sul durante al minuti nel".split(" "),
  de: "der die das und mit fur ein eine bis dann zugeben kochen auf wahrend minuten den dem im".split(" "),
  pt: "o os as e do da com para em uma ate depois adicionar cozinhar sobre durante ao minutos no".split(" "),
  nl: "het een van met voor tot dan toevoegen koken op tijdens je zijn wordt deze ook".split(" "),
};

function tclang(text) {
  const words = tcfold(text).split(/[^a-z]+/).filter(Boolean);
  if (words.length < 12) return "";
  // A word of several languages ("in", "minuten") tells nothing: only a language's own words count.
  const own = (lang, w) => TC_WORDS[lang].includes(w) && !Object.keys(TC_WORDS).some((l) => l !== lang && TC_WORDS[l].includes(w));
  const scores = Object.keys(TC_WORDS)
    .map((lang) => [lang, words.filter((w) => own(lang, w)).length])
    .sort((a, b) => b[1] - a[1]);
  const [[best, top], [, next]] = scores;
  return top >= 4 && top >= next * 1.5 ? best : "";
}

/** "fr" in the user's own words: "French". */
function tclangname(code, shownIn) {
  try {
    const name = new Intl.DisplayNames([shownIn || "en"], { type: "language" }).of(code);
    return name ? name.charAt(0).toUpperCase() + name.slice(1) : code;
  } catch (err) {
    return code;
  }
}

const TC_SITE = /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/i; // the source site, a keyword not worth showing

const tcicon = (name, cls = "") => `<svg class="icon ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${TC_ICONS[name]}"/></svg>`;
const tcesc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const tcfold = (v) => String(v ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/** 90 → "1 h 30 min"; 0 → "". */
function tcminutes(value) {
  const m = Math.round(Number(value) || 0);
  if (m <= 0) return "";
  const h = Math.floor(m / 60);
  return h ? `${h} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`;
}

/** 1.5 → "1½", 0.333 → "⅓", 2.25 → "2¼", 0.4 → "0.4": kitchen amounts. */
const TC_FRACTIONS = [[1 / 8, "⅛"], [1 / 4, "¼"], [1 / 3, "⅓"], [1 / 2, "½"], [2 / 3, "⅔"], [3 / 4, "¾"]];
function tcamount(value) {
  if (value == null || !Number.isFinite(value) || value <= 0) return "";
  const whole = Math.floor(value + 1e-9);
  const rest = value - whole;
  if (rest < 0.02) return String(whole);
  if (whole < 20) {
    const frac = TC_FRACTIONS.find(([f]) => Math.abs(rest - f) < 0.02);
    if (frac) return `${whole || ""}${frac[1]}`;
  }
  return String(Math.round(value * (value < 10 ? 100 : 10)) / (value < 10 ? 100 : 10));
}

/** A step's text without its own number: an imported "2. In a small bowl ..." under the card's step 2. Only when it
 * is the step's one numbered line, so a real list inside a step stays a list. */
function tcunnumber(text) {
  const lines = String(text || "").split("\n");
  const numbered = lines.filter((l) => /^\s*\d+[.)]\s+/.test(l));
  return numbered.length === 1 ? lines.map((l) => l.replace(/^\s*\d+[.)]\s+/, "")).join("\n") : text;
}

/** Tandoor's step text (Markdown) as safe HTML: paragraphs, line breaks, lists, bold and italics; links as text. */
function tcmarkdown(text) {
  const inline = (line) =>
    tcesc(line)
      .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
      .replace(/\*\*([^*]+)\*\*|__([^_]+)__/g, (_, a, b) => `<b>${a ?? b}</b>`)
      .replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)|(^|[^_\w])_([^_\n]+)_(?!\w)/g, (_, p1, a, p2, b) => `${p1 ?? p2}<i>${a ?? b}</i>`);
  const out = [];
  let list = null;
  const close = () => {
    if (list) out.push(`</${list}>`);
    list = null;
  };
  for (const block of String(text || "").replace(/\r/g, "").split(/\n{2,}/)) {
    const lines = block.split("\n").map((l) => l.replace(/\s+$/, "")).filter((l) => l.trim());
    if (!lines.length) continue;
    let para = [];
    const flush = () => {
      if (para.length) out.push(`<p>${para.map(inline).join("<br>")}</p>`);
      para = [];
    };
    for (const line of lines) {
      const item = /^\s*(?:(\d+)[.)]|[-*+])\s+(.*)$/.exec(line);
      if (item) {
        flush();
        const kind = item[1] ? "ol" : "ul";
        if (list !== kind) {
          close();
          list = kind;
          out.push(item[1] && item[1] !== "1" ? `<ol start="${Number(item[1])}">` : `<${kind}>`);
        }
        out.push(`<li>${inline(item[2])}</li>`);
      } else {
        if (list) close();
        para.push(line.replace(/^#+\s*/, ""));
      }
    }
    flush();
    // A numbered step split into blocks ("1. ...", then "2. ...") reads as one list.
  }
  close();
  return out.join("").replace(/<\/ol><ol start="\d+">/g, "");
}

/** An ingredient for some servings: {q: "250 grams", food: "beef", note: "minced"}. */
function tcingredient(ing, scale) {
  const amount = ing.amount != null ? ing.amount * scale : null;
  const many = amount != null && amount > 1;
  const unit = ing.unit ? (many ? ing.unit_plural : ing.unit) : "";
  const food = ing.food ? (many && !ing.unit ? ing.food_plural : ing.food) : ing.text;
  return { q: [tcamount(amount), unit].filter(Boolean).join(" "), food, note: ing.note };
}

/** The other system's amount, for cook mode: metric for an imperial unit and the other way round ("≈ 250 g" for
 * 8.8 oz, "≈ 1 cup" for 240 ml). Teaspoons and tablespoons are the same in both kitchens and stay as they are; a
 * unit it does not know gives "". */
const TC_UNITS = {
  g: ["g", 1], gr: ["g", 1], gram: ["g", 1], gramme: ["g", 1], kg: ["g", 1000], kilogram: ["g", 1000], kilo: ["g", 1000],
  mg: ["g", 0.001],
  ml: ["ml", 1], milliliter: ["ml", 1], millilitre: ["ml", 1], cl: ["ml", 10], centiliter: ["ml", 10], dl: ["ml", 100],
  l: ["ml", 1000], liter: ["ml", 1000], litre: ["ml", 1000],
  oz: ["oz", 28.3495], ounce: ["oz", 28.3495], lb: ["oz", 453.592], lbs: ["oz", 453.592], pound: ["oz", 453.592],
  cup: ["cup", 240], c: ["cup", 240], "fl oz": ["cup", 29.5735], floz: ["cup", 29.5735], "fluid ounce": ["cup", 29.5735],
  pint: ["cup", 473.176], pt: ["cup", 473.176], quart: ["cup", 946.353], qt: ["cup", 946.353], gallon: ["cup", 3785.41], gal: ["cup", 3785.41],
  cm: ["cm", 1], mm: ["cm", 0.1], inch: ["in", 2.54], in: ["in", 2.54],
};

function tcround(value) {
  if (value >= 100) return String(Math.round(value / 5) * 5);
  if (value >= 10) return String(Math.round(value));
  return String(Math.round(value * 10) / 10);
}

function tcconvert(amount, unit) {
  if (amount == null || !Number.isFinite(amount) || amount <= 0 || !unit) return "";
  let key = String(unit).toLowerCase().replace(/\./g, "").trim();
  if (!TC_UNITS[key] && key.endsWith("es") && TC_UNITS[key.slice(0, -2)]) key = key.slice(0, -2);
  else if (!TC_UNITS[key] && key.endsWith("s") && TC_UNITS[key.slice(0, -1)]) key = key.slice(0, -1);
  const known = TC_UNITS[key];
  if (!known) return "";
  const [kind, factor] = known;
  const base = amount * factor; // grams, millilitres or centimetres for metric; grams or millilitres for imperial
  if (kind === "g") {
    const oz = base / 28.3495;
    return oz >= 16 ? `${tcround(oz / 16)} lb` : `${tcround(oz)} oz`;
  }
  if (kind === "ml") {
    if (base < 15) return `${tcamount(Math.round((base / 4.929) * 4) / 4) || tcround(base / 4.929)} tsp`;
    if (base < 60) return `${tcamount(Math.round((base / 14.787) * 2) / 2) || tcround(base / 14.787)} tbsp`;
    const cups = base / 240;
    if (cups >= 8) return `${tcround(base / 946.353)} qt`;
    const quarters = Math.round(cups * 4) / 4;
    return `${tcamount(quarters) || tcround(cups)} ${quarters > 1 ? "cups" : "cup"}`;
  }
  if (kind === "oz") return base >= 1000 ? `${tcround(base / 1000)} kg` : `${tcround(base)} g`;
  if (kind === "cup") return base >= 1000 ? `${tcround(base / 1000)} l` : `${tcround(base)} ml`;
  if (kind === "cm") return `${tcround(base / 2.54)} in`;
  return `${tcround(base)} cm`;
}

/** Oven temperatures in a step, with the other scale after them: "400 degrees F (205 °C)", "180 °C (355 °F)". */
function tctemperatures(html) {
  return html.replace(/(\d{2,3})\s*(?:°|º|degrees?|deg\.?)\s*([FC])\b(?!\s*\()/g, (match, value, scale) => {
    const n = Number(value);
    const other = scale === "F" ? `${Math.round(((n - 32) * 5) / 9 / 5) * 5} °C` : `${Math.round(((n * 9) / 5 + 32) / 5) * 5} °F`;
    return `${match} <span class="alt">(${other})</span>`;
  });
}

/** Durations written in a step ("bake 20 minutes", "1 1/2 hours", "10-12 min", "30 seconds"), in seconds, with where
 * they are. A range counts as its shorter end: check first. Bare "h" and "m" are left alone (too many false hits). */
const TC_DURATION = /(\d+(?:[.,]\d+)?(?:\s+1\/2|\s*½)?)(?:\s*(?:-|–|to)\s*\d+(?:[.,]\d+)?)?\s*(hours?|hrs?|minutes?|mins?|seconds?|secs?)\b/gi;
function tcdurations(text) {
  const out = [];
  for (const m of String(text || "").matchAll(TC_DURATION)) {
    let n = parseFloat(m[1].replace(",", "."));
    if (/1\/2|½/.test(m[1])) n += 0.5;
    const unit = m[2].toLowerCase();
    const seconds = Math.round(n * (unit.startsWith("h") ? 3600 : unit.startsWith("m") ? 60 : 1));
    if (seconds >= 10 && seconds <= 24 * 3600) out.push({ text: m[0], index: m.index, seconds });
  }
  return out;
}

/** "1:05:00", "4:30", "0:09": what is left on a timer. */
function tcclock(seconds) {
  const s = Math.max(0, Math.ceil(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

const TC_STYLE = `
  :host { display: block; }
  [hidden] { display: none !important; }
  ha-card { overflow: clip; container-type: inline-size; }
  .icon { width: 20px; height: 20px; fill: currentColor; flex: none; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
  a { color: inherit; }

  header { display: flex; align-items: center; gap: 14px; padding: 14px 14px 14px 18px; cursor: pointer; user-select: none; }
  .badge { width: 46px; height: 46px; border-radius: 12px; display: grid; place-items: center; flex: none;
    background: #fff; box-shadow: 0 2px 10px rgba(0, 0, 0, .14); overflow: hidden; }
  .badge img { width: 40px; height: 40px; display: block; }
  .titles { flex: 1; min-width: 0; }
  h1 { margin: 0; font-size: 1.15rem; font-weight: 600; line-height: 1.3; color: var(--primary-text-color); }
  .sub { font-size: .85rem; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .links { display: flex; gap: 4px; }
  .round { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; text-decoration: none;
    color: var(--secondary-text-color); transition: background .15s, color .15s, transform .25s; }
  .round:hover { background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--primary-color); }
  .fold { color: var(--primary-text-color); }
  ha-card.open .fold { transform: rotate(180deg); }
  .body { display: grid; grid-template-rows: 0fr; transition: grid-template-rows .25s ease; }
  ha-card.open .body { grid-template-rows: 1fr; }
  .inner { overflow: hidden; min-height: 0; }
  .pane { padding: 0 18px 18px; }

  .searchbox { display: flex; align-items: center; gap: 10px; height: 44px; padding: 0 14px; border-radius: 22px;
    background: var(--secondary-background-color, rgba(127,127,127,.1)); color: var(--secondary-text-color); }
  .searchbox:focus-within { box-shadow: 0 0 0 2px var(--primary-color); }
  .searchbox input { flex: 1; min-width: 0; border: 0; outline: none; background: transparent; font: inherit; font-size: .95rem;
    color: var(--primary-text-color); }
  .label { margin: 14px 2px 8px; font-size: .74rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em;
    color: var(--secondary-text-color); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
  .tile { display: flex; flex-direction: column; border-radius: 14px; overflow: hidden; text-align: left; cursor: pointer;
    background: var(--secondary-background-color, rgba(127,127,127,.08)); transition: transform .15s, box-shadow .15s; }
  .tile:hover { transform: translateY(-2px); box-shadow: 0 8px 18px rgba(0,0,0,.15); }
  .tile:focus-visible { outline: 2px solid var(--primary-color); }
  .pic { aspect-ratio: 4 / 3; position: relative; overflow: hidden; display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .35), rgba(var(--rgb-primary-color, 3, 169, 244), .1));
    color: var(--primary-color); }
  .pic > .icon { width: 36px; height: 36px; opacity: .55; }
  .pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity .35s; }
  .pic img.loaded { opacity: 1; }
  .tile .tn { padding: 8px 10px 2px; font-weight: 600; font-size: .9rem; line-height: 1.25; color: var(--primary-text-color);
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .tile .ts { padding: 0 10px 10px; font-size: .75rem; color: var(--secondary-text-color); display: flex; align-items: center; gap: 4px; margin-top: auto; padding-top: 4px; }
  .tile .ts .icon { width: 14px; height: 14px; }
  .more { display: block; margin: 14px auto 0; height: 36px; padding: 0 18px; border-radius: 18px; font-weight: 600; font-size: .85rem;
    color: var(--primary-color); border: 1px solid rgba(var(--rgb-primary-color, 3, 169, 244), .45); }
  .msg { padding: 26px 12px; text-align: center; color: var(--secondary-text-color); font-size: .9rem; }
  .msg.err { color: var(--error-color, #db4437); }
  .skel { aspect-ratio: 4 / 3.9; border-radius: 14px; background: linear-gradient(90deg, rgba(127,127,127,.12) 25%, rgba(127,127,127,.22) 37%, rgba(127,127,127,.12) 63%);
    background-size: 400% 100%; animation: shimmer 1.4s ease infinite; }

  @container (max-width: 560px) {
    header { padding: 12px 10px 12px 14px; gap: 10px; }
    .pane { padding: 0 12px 14px; }
    .links .opt { display: none; }
    .grid { grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 10px; }
  }
  @keyframes shimmer { from { background-position: 100% 50%; } to { background-position: 0 50%; } }
`;

const TC_RECIPE_STYLE = `
  :host { display: block; container-type: inline-size; }
  .icon { width: 20px; height: 20px; fill: currentColor; flex: none; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
  a { color: inherit; }
  .round { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; text-decoration: none;
    color: var(--secondary-text-color); transition: background .15s, color .15s; }
  .round:hover { background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--primary-color); }
  .pic { position: relative; overflow: hidden; display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .35), rgba(var(--rgb-primary-color, 3, 169, 244), .1));
    color: var(--primary-color); }
  .pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transition: opacity .35s; }
  .pic img.loaded { opacity: 1; }
  .msg { padding: 26px 12px; text-align: center; color: var(--secondary-text-color); font-size: .9rem; }
  .msg.err { color: var(--error-color, #db4437); }
  .skel { border-radius: 16px; aspect-ratio: 16 / 7; background: linear-gradient(90deg, rgba(127,127,127,.12) 25%, rgba(127,127,127,.22) 37%, rgba(127,127,127,.12) 63%);
    background-size: 400% 100%; animation: shimmer 1.4s ease infinite; }
  /* A recipe */
  .rtop { display: flex; align-items: center; gap: 8px; margin: 0 -6px 10px; }
  .rtop .grow { flex: 1; }
  .hero { border-radius: 16px; aspect-ratio: 16 / 7; }
  .hero > .icon { width: 48px; height: 48px; }
  h2 { margin: 14px 0 4px; font-size: 1.3rem; line-height: 1.25; font-weight: 600; color: var(--primary-text-color); }
  .rdesc { margin: 0; font-size: .9rem; line-height: 1.45; color: var(--secondary-text-color); }
  .meta { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  .meta span { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 12px; border-radius: 15px; font-size: .82rem;
    background: var(--secondary-background-color, rgba(127,127,127,.1)); color: var(--primary-text-color); }
  .meta .icon { width: 16px; height: 16px; color: var(--primary-color); }
  .kw { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .kw span { padding: 2px 10px; border-radius: 10px; font-size: .75rem; background: rgba(127,127,127,.14); color: var(--secondary-text-color); }
  .bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 16px; }
  .stepper { display: inline-flex; align-items: center; gap: 4px; height: 40px; padding: 0 4px; border-radius: 20px;
    border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
  .stepper .round { width: 32px; height: 32px; }
  .stepper .v { min-width: 70px; text-align: center; font-weight: 600; font-size: .9rem; }
  .btn { height: 40px; padding: 0 16px; border-radius: 20px; font-weight: 600; font-size: .88rem; display: inline-flex; align-items: center;
    gap: 8px; text-decoration: none; }
  .btn .icon { width: 18px; height: 18px; }
  .btn.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); box-shadow: 0 2px 8px rgba(var(--rgb-primary-color, 3, 169, 244), .35); }
  .btn.primary:disabled { opacity: .55; box-shadow: none; cursor: default; }
  .btn.flat { color: var(--primary-color); }
  .btn.outline { color: var(--primary-color); border: 1px solid rgba(var(--rgb-primary-color, 3, 169, 244), .45); }
  .btn.outline:disabled { opacity: .55; cursor: default; }
  .cols { display: grid; grid-template-columns: minmax(220px, 1fr) 2fr; gap: 26px; margin-top: 20px; align-items: start; }
  h3 { margin: 0 0 8px; font-size: .78rem; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--secondary-text-color); }
  .ings { list-style: none; margin: 0; padding: 0; }
  .ings li { display: flex; gap: 10px; align-items: baseline; padding: 7px 4px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.14));
    font-size: .92rem; cursor: pointer; user-select: none; color: var(--primary-text-color); transition: opacity .15s; }
  .ings li .q { min-width: 62px; font-weight: 600; color: var(--primary-color); white-space: nowrap; }
  .ings li .n { color: var(--secondary-text-color); font-size: .82rem; }
  .ings li.done { opacity: .45; text-decoration: line-through; }
  .ings li.head { cursor: default; border: 0; padding-top: 12px; font-size: .8rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: .04em; color: var(--secondary-text-color); }
  .steps { list-style: none; margin: 0; padding: 0; counter-reset: step; }
  .steps > li { position: relative; padding: 0 0 18px 44px; counter-increment: step; }
  .steps > li::before { content: counter(step); position: absolute; left: 0; top: -2px; width: 30px; height: 30px; border-radius: 50%;
    display: grid; place-items: center; font-weight: 700; font-size: .85rem; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .steps > li::after { content: ""; position: absolute; left: 14px; top: 32px; bottom: 4px; width: 2px; background: var(--divider-color, rgba(127,127,127,.2)); }
  .steps > li:last-child::after { display: none; }
  .steps .sname { font-weight: 600; margin-bottom: 4px; color: var(--primary-text-color); }
  .steps .stime { display: inline-flex; align-items: center; gap: 4px; font-size: .78rem; color: var(--secondary-text-color); margin-bottom: 4px; }
  .steps .stime .icon { width: 14px; height: 14px; }
  .steps .sing { display: flex; flex-wrap: wrap; gap: 6px; margin: 4px 0 6px; }
  .steps .sing span { padding: 2px 9px; border-radius: 10px; font-size: .76rem; background: rgba(var(--rgb-primary-color, 3, 169, 244), .12);
    color: var(--primary-text-color); }
  .text { font-size: .95rem; line-height: 1.55; color: var(--primary-text-color); }
  .text p { margin: 0 0 8px; }
  .text ol, .text ul { margin: 0 0 8px; padding-left: 20px; }
  .text li { margin-bottom: 4px; }
  .toast { margin-top: 12px; padding: 10px 14px; border-radius: 12px; font-size: .88rem; display: flex; gap: 8px; align-items: center;
    background: rgba(var(--rgb-primary-color, 3, 169, 244), .12); color: var(--primary-text-color); }
  .toast.err { background: rgba(219, 68, 55, .12); color: var(--error-color, #db4437); }
  .lang { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; margin-top: 12px; padding: 8px 12px; border-radius: 12px;
    font-size: .85rem; background: rgba(var(--rgb-primary-color, 3, 169, 244), .1); color: var(--primary-text-color); }
  .lang .icon { width: 18px; height: 18px; color: var(--primary-color); }
  .lang span { flex: 1; min-width: 0; }
  .lang button { font-weight: 600; color: var(--primary-color); }
  .lang.busy .icon { animation: tc-pulse 1.2s ease infinite; }
  .lang.err { background: rgba(219, 68, 55, .1); }
  @keyframes tc-pulse { 50% { opacity: .35; } }
  @container (max-width: 560px) {
    .cols { grid-template-columns: 1fr; gap: 18px; }
    .hero { aspect-ratio: 16 / 9; }
  }
  @keyframes shimmer { from { background-position: 100% 50%; } to { background-position: 0 50%; } }
`;

/** The recipe count of every Tandoor space (its Recipes sensor, read every minute): when it changes, a recipe was
 *  added or deleted, and the card reads its list again. */
const tcRecipeStamp = (hass) => Object.values(hass?.entities || {})
  .filter((e) => e.platform === "tandoor" && e.translation_key === "recipes")
  .map((e) => hass.states[e.entity_id]?.state).join(",");

class TandoorCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._recipes = null; // every recipe of the space, loaded when first unfolded
    this._links = null; // Tandoor's pages
    this._error = "";
    this._query = "";
    this._shown = TC_LIST;
    this._recipe = null; // the ID of the recipe open in the card
    this._pictures = new Map();
  }

  static getStubConfig() {
    return { folded: false };
  }

  static getConfigElement() {
    return window.tandoorCardEditor(TC_FORM);
  }

  setConfig(config) {
    this._config = { title: "Tandoor", folded: true, ...config };
    const kept = this._storeKey && localStorage.getItem(this._storeKey);
    this._open = kept ? kept === "open" : !this._config.folded;
    if (this.shadowRoot.childElementCount) this._render();
  }

  get _storeKey() {
    return `tandoor-card:${this._config?.space || ""}:${this._config?.title || ""}`;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    const stamp = tcRecipeStamp(hass);
    if (first) {
      this._stamp = stamp;
      this._render();
      this._loadLinks();
      if (this._open) this._loadRecipes();
    } else if (stamp !== this._stamp) {
      this._stamp = stamp;
      if (this._recipes) this._loadRecipes(true);
    }
  }

  getCardSize() {
    return this._open ? 8 : 1;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  // ------------------------------------------------------------------ data

  _msg(type, extra = {}) {
    const msg = { type, ...extra };
    if (this._config.space) msg.space = this._config.space;
    return this._hass.connection.sendMessagePromise(msg);
  }

  async _loadLinks() {
    try {
      this._links = await this._msg("tandoor/links");
      this._space = this._links.space;
    } catch (err) {
      this._links = null;
    }
    this._renderHeader();
  }

  /** The recipe list, once; again (in place, without "Loading") when a recipe was added or deleted. */
  async _loadRecipes(again = false) {
    if ((this._recipes && !again) || this._loadingList) return;
    this._loadingList = true;
    try {
      const answer = await this._msg("tandoor/recipes");
      this._recipes = answer.recipes;
      this._space = answer.space;
      this._error = "";
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._loadingList = false;
    this._renderHeader();
    if (!(again && this._recipe)) this._renderBody(); // a recipe open stays as it is
  }

  /** A recipe, opened in the card (tandoor-recipe); "Recipes" comes back to the list. */
  _openRecipe(id) {
    this._recipe = id;
    this._renderBody();
    this._scrollTop();
  }

  /** A picture, loaded once per address and size. */
  async _picture(img) {
    const size = img.dataset.size || 480;
    const key = `${img.dataset.src}?${size}`;
    if (!this._pictures.has(key)) {
      this._pictures.set(key, this._hass.fetchWithAuth(`${img.dataset.src}?size=${size}`)
        .then(async (resp) => (resp.ok ? URL.createObjectURL(await resp.blob()) : ""))
        .catch(() => ""));
    }
    const url = await this._pictures.get(key);
    if (!url) return;
    img.onload = () => img.classList.add("loaded");
    img.src = url;
  }

  _pictures_in(root) {
    root.querySelectorAll("img[data-src]").forEach((img) => this._picture(img));
  }

  _scrollTop() {
    const card = this.shadowRoot.querySelector("ha-card");
    if (card && card.getBoundingClientRect().top < 0) card.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ------------------------------------------------------------------ rendering

  _render() {
    const root = this.shadowRoot;
    if (!root.childElementCount) {
      root.innerHTML = `<style>${TC_STYLE}</style>
        <ha-card>
          <header role="button" tabindex="0" aria-expanded="false">
            <div class="badge"><img src="/tandoor/logo.png" alt=""></div>
            <div class="titles"><h1></h1><div class="sub"></div></div>
            <div class="links"></div>
            <span class="round fold" aria-hidden="true">${tcicon("down")}</span>
          </header>
          <div class="body"><div class="inner"><div class="pane"></div></div></div>
        </ha-card>`;
      const header = root.querySelector("header");
      header.addEventListener("click", (e) => {
        if (!e.target.closest("a")) this._toggle();
      });
      header.addEventListener("keydown", (e) => {
        if ((e.key === "Enter" || e.key === " ") && e.target === header) {
          e.preventDefault();
          this._toggle();
        }
      });
      const pane = root.querySelector(".pane");
      pane.addEventListener("click", (e) => this._click(e));
      pane.addEventListener("keydown", (e) => {
        const tile = e.target.closest?.(".tile[data-id]");
        if (tile && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          this._openRecipe(Number(tile.dataset.id));
        }
      });
      pane.addEventListener("input", (e) => {
        if (e.target.matches("input[type=search]")) {
          this._query = e.target.value;
          this._shown = TC_LIST;
          this._renderList();
        }
      });
      pane.addEventListener("dragstart", (e) => this._dragStart(e));
      pane.addEventListener("dragend", () => window.dispatchEvent(new CustomEvent("tandoor-recipe-drag", { detail: { active: false } })));
    }
    this._renderHeader();
    this._renderBody();
  }

  _toggle() {
    this._open = !this._open;
    try {
      localStorage.setItem(this._storeKey, this._open ? "open" : "folded");
    } catch (err) {
      /* private browsing: not remembered */
    }
    if (this._open) this._loadRecipes();
    this._renderHeader();
    this._renderBody();
  }

  _renderHeader() {
    const root = this.shadowRoot;
    const card = root.querySelector("ha-card");
    if (!card) return;
    card.classList.toggle("open", !!this._open);
    root.querySelector("header").setAttribute("aria-expanded", String(!!this._open));
    root.querySelector("h1").textContent = this._config.title;
    const count = this._recipes ? `${this._recipes.length} ${this._recipes.length === 1 ? "recipe" : "recipes"}` : "";
    root.querySelector(".sub").textContent = [this._space, count].filter(Boolean).join(" · ") || "Recipes, meal plan and shopping";
    const l = this._links;
    root.querySelector(".links").innerHTML = l
      ? [
          ["meal_plan", "calendar", "Meal plan in Tandoor", ""],
          ["shopping", "cart", "Shopping list in Tandoor", ""],
          ["import", "import", "Import a recipe in Tandoor", "opt"],
          ["search", "search", "Search in Tandoor", "opt"],
        ]
          .map(([key, icon, label, cls]) =>
            `<a class="round ${cls}" href="${tcesc(l[key])}" target="_blank" rel="noreferrer" title="${label}" aria-label="${label}">${tcicon(icon)}</a>`)
          .join("")
      : "";
  }

  _renderBody() {
    const pane = this.shadowRoot.querySelector(".pane");
    if (!pane) return;
    if (!this._open) {
      pane.innerHTML = "";
      return;
    }
    if (this._recipe) {
      let view = pane.querySelector("tandoor-recipe");
      if (!view || view.recipeId !== this._recipe) {
        pane.innerHTML = "";
        view = document.createElement("tandoor-recipe");
        view.addEventListener("back", () => {
          this._recipe = null;
          this._renderBody();
        });
        pane.append(view);
        view.show(this._hass, this._recipe, {
          space: this._config.space,
          back: true,
          translate: this._config.translate,
          aiTask: this._config.ai_task,
        });
      }
      return;
    }
    if (!pane.querySelector(".searchbox")) {
      pane.innerHTML = `
        <label class="searchbox">${tcicon("search")}
          <input type="search" placeholder="Search the recipes" aria-label="Search the recipes" autocomplete="off">
        </label>
        <div class="list"></div>`;
    }
    const input = pane.querySelector("input[type=search]");
    if (input.value !== this._query) input.value = this._query;
    this._renderList();
  }

  _found() {
    const words = tcfold(this._query).split(/\s+/).filter(Boolean);
    const all = this._recipes || [];
    if (!words.length) {
      return [...all].sort((a, b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")));
    }
    const scored = [];
    for (const r of all) {
      const name = tcfold(r.name);
      const rest = tcfold(`${(r.keywords || []).join(" ")} ${r.description}`);
      if (!words.every((w) => name.includes(w) || rest.includes(w))) continue;
      scored.push([words.every((w) => name.includes(w)) ? 0 : 1, r]);
    }
    return scored.sort((a, b) => a[0] - b[0]).map((s) => s[1]);
  }

  _renderList() {
    const list = this.shadowRoot.querySelector(".list");
    if (!list) return;
    if (this._error) {
      list.innerHTML = `<div class="msg err">${tcicon("alert")}<br>Cannot read the recipes: ${tcesc(this._error)}</div>`;
      return;
    }
    if (!this._recipes) {
      list.innerHTML = `<div class="label">&nbsp;</div><div class="grid">${'<div class="skel"></div>'.repeat(6)}</div>`;
      return;
    }
    const found = this._found();
    if (!found.length) {
      list.innerHTML = `<div class="msg">${this._recipes.length ? `No recipe matches “${tcesc(this._query)}”.` : "No recipe in Tandoor yet."}</div>`;
      return;
    }
    const label = this._query.trim() ? `${found.length} ${found.length === 1 ? "recipe" : "recipes"}` : "Recently added";
    list.innerHTML = `<div class="label">${label}</div>
      <div class="grid">${found.slice(0, this._shown).map((r) => this._tileHtml(r)).join("")}</div>
      ${found.length > this._shown ? `<button class="more" data-act="more">Show more</button>` : ""}`;
    this._pictures_in(list);
  }

  _tileHtml(r) {
    const time = tcminutes((r.working_time || 0) + (r.waiting_time || 0));
    return `<div class="tile" role="button" tabindex="0" draggable="true" data-id="${r.id}" title="${tcesc(r.name)}">
      <div class="pic">${tcicon("dish")}${r.image ? `<img data-src="${tcesc(r.image)}" data-size="320" alt="">` : ""}</div>
      <div class="tn">${tcesc(r.name)}</div>
      <div class="ts">${time ? `${tcicon("clock")}${time}` : r.servings ? `${tcicon("people")}${r.servings}` : "&nbsp;"}</div>
    </div>`;
  }

  _click(e) {
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act === "more") {
      this._shown += TC_LIST;
      this._renderList();
      return;
    }
    const tile = e.target.closest(".tile[data-id]");
    if (tile) this._openRecipe(Number(tile.dataset.id));
  }

  _dragStart(e) {
    const tile = e.target.closest?.(".tile[data-id]");
    const recipe = tile && (this._recipes || []).find((r) => r.id === Number(tile.dataset.id));
    if (!recipe) return;
    e.dataTransfer.effectAllowed = "copy";
    e.dataTransfer.setData(TC_DRAG, JSON.stringify({ id: recipe.id, name: recipe.name, servings: recipe.servings, image: recipe.image }));
    e.dataTransfer.setData("text/plain", recipe.name);
    window.dispatchEvent(new CustomEvent("tandoor-recipe-drag", { detail: { active: true } }));
  }
}

// ==================================================================== a recipe

/** A recipe in full, to read and cook from: in the Tandoor card (with "Recipes" to go back), and in the dialog the
 * meals card opens (tandoor-recipe-dialog, with ×). show(hass, id, {space, servings, back}) loads it; it says "back"
 * or "close" when left. */
class TandoorRecipe extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.recipeId = null;
    this._recipe = null; // the answer of tandoor/recipe, or {loading: id} or {error}
    this._servings = null;
    this._done = new Set(); // the ingredients struck out: "step.index"
    this._toast = null;
    this._pictures = new Map();
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
  }

  show(hass, id, { space, servings, back, translate, aiTask } = {}) {
    this._hass = hass;
    this._autoTranslate = translate !== false;
    this._aiTask = aiTask || null;
    this._space = space;
    this._wanted = Number(servings) > 0 ? Math.round(Number(servings)) : null;
    this._back = !!back;
    this.recipeId = id;
    this._load(id);
  }

  _msg(type, extra = {}) {
    const msg = { type, ...extra };
    if (this._space) msg.space = this._space;
    return this._hass.connection.sendMessagePromise(msg);
  }

  async _load(id) {
    this._recipe = { loading: id };
    this._toast = null;
    this._done = new Set();
    this._lang = null; // {from, to} when the recipe is not in the user's language
    this._tr = null; // its translation: {busy} | {recipe} | {error}
    this._original = false;
    this._render();
    try {
      const recipe = await this._msg("tandoor/recipe", { recipe_id: id });
      if (this._recipe?.loading !== id) return; // gone back meanwhile
      this._recipe = recipe;
      this._servings = this._wanted || recipe.servings || 1;
      const to = String(this._hass.language || this._hass.locale?.language || "en").slice(0, 2).toLowerCase();
      const from = tclang([recipe.name, recipe.description, ...recipe.steps.map((s) => s.instruction)].join(" "));
      if (from && from !== to) {
        this._lang = { from, to };
        if (this._autoTranslate) this._translate();
      }
    } catch (err) {
      if (this._recipe?.loading !== id) return;
      this._recipe = { error: err?.message || String(err) };
    }
    this._render();
  }

  /** The recipe in the user's language, from an AI task (tandoor/translate); kept by Home Assistant once made. */
  async _translate() {
    const id = this._recipe.id;
    this._tr = { busy: true };
    this._original = false;
    this._render();
    const extra = { recipe_id: id, language: this._lang.to, from: this._lang.from };
    if (this._aiTask) extra.entity_id = this._aiTask;
    try {
      const recipe = await this._msg("tandoor/translate", extra);
      if (this._recipe?.id !== id) return;
      this._tr = { recipe };
    } catch (err) {
      if (this._recipe?.id !== id) return;
      this._tr = { error: err?.message || String(err) };
    }
    this._render();
  }

  /** The recipe as shown: its translation, unless the original is asked for. */
  get _view() {
    return this._tr?.recipe && !this._original ? this._tr.recipe : this._recipe;
  }

  _langHtml() {
    if (!this._lang) return "";
    const to = this._lang.to;
    const from = tclangname(this._lang.from, to);
    const into = tclangname(to, to);
    const t = this._tr;
    let text;
    let act = "";
    if (t?.busy) text = `${from} → ${into} · translating…`;
    else if (t?.error) {
      text = `${from} → ${into} · not translated: ${tcesc(t.error)}`;
      act = `<button data-act="translate">Try again</button>`;
    } else if (t?.recipe && !this._original) {
      text = `${from} → ${into}`;
      act = `<button data-act="original">Show the original</button>`;
    } else if (t?.recipe) {
      text = `${from}, as written`;
      act = `<button data-act="translation">Show in ${tcesc(into)}</button>`;
    } else {
      text = `In ${from}`;
      act = `<button data-act="translate">Translate to ${tcesc(into)}</button>`;
    }
    return `<div class="lang ${t?.busy ? "busy" : ""} ${t?.error ? "err" : ""}">${tcicon("translate")}<span>${text}</span>${act}</div>`;
  }

  async _toShopping() {
    const r = this._recipe;
    this._toast = { busy: true };
    this._render();
    try {
      await this._hass.callService("tandoor", "add_to_shopping_list", {
        config_entry_id: r.entry_id,
        recipe_id: r.id,
        servings: this._servings,
      });
      this._toast = { text: `The ingredients for ${this._servings} ${this._servings === 1 ? "serving" : "servings"} are on the shopping list.` };
    } catch (err) {
      this._toast = { error: true, text: `Not added: ${err?.message || err}` };
    }
    this._render();
  }

  /** A picture's object URL ("" when it cannot be had), loaded once per address and size. */
  _pictureUrl(src, size) {
    const key = `${src}?${size}`;
    if (!this._pictures.has(key)) {
      this._pictures.set(key, this._hass.fetchWithAuth(`${src}?size=${size}`)
        .then(async (resp) => (resp.ok ? URL.createObjectURL(await resp.blob()) : ""))
        .catch(() => ""));
    }
    return this._pictures.get(key);
  }

  async _picture(img) {
    const url = await this._pictureUrl(img.dataset.src, img.dataset.size || 480);
    if (!url) return;
    img.onload = () => img.classList.add("loaded");
    img.src = url;
  }

  _render() {
    this.shadowRoot.innerHTML = `<style>${TC_RECIPE_STYLE}</style>${this._recipeHtml()}`;
    this.shadowRoot.querySelectorAll("img[data-src]").forEach((img) => this._picture(img));
  }

  _ingredientText(ing, scale) {
    return tcingredient(ing, scale);
  }

  _recipeHtml() {
    const r = this._recipe.steps ? this._view : this._recipe;
    const leave = this._back
      ? `<button class="btn flat" data-act="back">${tcicon("back")}Recipes</button>`
      : `<button class="round" data-act="close" title="Close" aria-label="Close">${tcicon("close")}</button>`;
    const top = `<div class="rtop">${leave}<span class="grow"></span>
      ${r.url ? `<a class="btn flat" href="${tcesc(r.url)}" target="_blank" rel="noreferrer">${tcicon("open")}Tandoor</a>` : ""}</div>`;
    if (r.loading) {
      return `${top}<div class="skel" style="aspect-ratio:16/7"></div><div class="msg">Opening the recipe…</div>`;
    }
    if (r.error) return `${top}<div class="msg err">Cannot open the recipe: ${tcesc(r.error)}</div>`;
    const lang = this._langHtml();
    const scale = (this._servings || 1) / (r.servings || 1);
    const time = (label, icon, m) => (tcminutes(m) ? `<span title="${label}">${tcicon(icon)}${label} ${tcminutes(m)}</span>` : "");
    const keywords = (r.keywords || []).filter((k) => !TC_SITE.test(k));
    const all = [];
    r.steps.forEach((s, si) => s.ingredients.forEach((ing, ii) => all.push({ ing, key: `${si}.${ii}` })));
    const ings = all.length
      ? `<ul class="ings">${all
          .map(({ ing, key }) => {
            if (ing.header) return `<li class="head">${tcesc(ing.food || ing.note || ing.text)}</li>`;
            const t = this._ingredientText(ing, scale);
            return `<li data-ing="${key}" class="${this._done.has(key) ? "done" : ""}"><span class="q">${tcesc(t.q)}</span>
              <span>${tcesc(t.food)}${t.note ? ` <span class="n">${tcesc(t.note)}</span>` : ""}</span></li>`;
          })
          .join("")}</ul>`
      : `<div class="msg">No ingredients listed.</div>`;
    const steps = r.steps.filter((s) => s.instruction.trim() || s.name || s.ingredients.length);
    // A step's own ingredients, beside it, only when they are spread over several steps (else it repeats the list).
    const spread = steps.filter((s) => s.ingredients.some((i) => !i.header)).length > 1;
    const stepsHtml = steps.length
      ? `<ol class="steps">${steps
          .map((s) => {
            const own = s.ingredients.filter((i) => !i.header).map((i) => {
              const t = this._ingredientText(i, scale);
              return `<span>${tcesc([t.q, t.food].filter(Boolean).join(" "))}</span>`;
            });
            return `<li>${s.name ? `<div class="sname">${tcesc(s.name)}</div>` : ""}
              ${s.time ? `<div class="stime">${tcicon("clock")}${tcminutes(s.time)}</div>` : ""}
              ${own.length && spread ? `<div class="sing">${own.join("")}</div>` : ""}
              <div class="text">${tcmarkdown(tcunnumber(s.instruction))}</div></li>`;
          })
          .join("")}</ol>`
      : `<div class="msg">No steps written.</div>`;
    const toast = this._toast
      ? this._toast.busy
        ? `<div class="toast">Adding to the shopping list…</div>`
        : `<div class="toast ${this._toast.error ? "err" : ""}">${tcicon(this._toast.error ? "alert" : "cart")}${tcesc(this._toast.text)}</div>`
      : "";
    return `${top}
      <div class="pic hero">${tcicon("dish")}${r.image ? `<img data-src="${tcesc(r.image)}" data-size="960" alt="">` : ""}</div>
      ${lang}
      <h2>${tcesc(r.name)}</h2>
      ${r.description ? `<p class="rdesc">${tcesc(r.description)}</p>` : ""}
      <div class="meta">
        ${time("Prep", "clock", r.working_time)}${time("Wait", "wait", r.waiting_time)}
        ${r.rating ? `<span>${tcicon("star")}${Number(r.rating).toFixed(r.rating % 1 ? 1 : 0)}</span>` : ""}
        ${r.source_url ? `<span><a href="${tcesc(r.source_url)}" target="_blank" rel="noreferrer" style="display:inline-flex;gap:6px;align-items:center;text-decoration:none">${tcicon("link")}Source</a></span>` : ""}
      </div>
      ${keywords.length ? `<div class="kw">${keywords.map((k) => `<span>${tcesc(k)}</span>`).join("")}</div>` : ""}
      <div class="bar">
        <span class="stepper">
          <button class="round" data-act="less" aria-label="Fewer servings">${tcicon("minus")}</button>
          <span class="v">${this._servings} ${tcesc(r.servings_text && isNaN(Number(r.servings_text)) ? r.servings_text : this._servings === 1 ? "serving" : "servings")}</span>
          <button class="round" data-act="more-servings" aria-label="More servings">${tcicon("plus")}</button>
        </span>
        <button class="btn primary" data-act="cook">${tcicon("chef")}Cook</button>
        <button class="btn outline" data-act="shop" ${this._toast?.busy ? "disabled" : ""}>${tcicon("cart")}Shopping list</button>
      </div>
      ${toast}
      <div class="cols">
        <section><h3>Ingredients</h3>${ings}</section>
        <section><h3>Steps</h3>${stepsHtml}</section>
      </div>`;
  }

  _click(e) {
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act === "translate") return void this._translate();
    if (act === "original" || act === "translation") {
      this._original = act === "original";
      this._render();
      return;
    }
    if (act === "back" || act === "close") {
      this.dispatchEvent(new CustomEvent(act));
      return;
    }
    if (act === "less" || act === "more-servings") {
      this._servings = Math.max(1, Math.min(100, (this._servings || 1) + (act === "less" ? -1 : 1)));
      this._render();
      return;
    }
    if (act === "cook") {
      this._cook();
      return;
    }
    if (act === "shop") {
      this._toShopping();
      return;
    }
    const ing = e.target.closest("li[data-ing]");
    if (ing) {
      const key = ing.dataset.ing;
      if (this._done.has(key)) this._done.delete(key);
      else this._done.add(key);
      ing.classList.toggle("done", this._done.has(key));
    }
  }

  /** Cook mode: the recipe, a step at a time, over the whole screen (tandoor-cook-view, on the page itself so that no
   * dashboard layout clips it). The ingredients struck out here are struck out there, and back. */
  _cook() {
    if (!this._recipe?.steps) return;
    const view = document.createElement("tandoor-cook-view");
    const thumb = this._recipe.image ? this._pictureUrl(this._recipe.image, 160) : Promise.resolve("");
    // Cook mode reads the recipe as shown: translated, or as written.
    view.open(this._view, this._servings || this._recipe.servings || 1, this._done, thumb);
    view.addEventListener("closed", () => this._render());
  }

}

const TC_DIALOG_STYLE = `
  :host { position: fixed; inset: 0; z-index: 9000; display: block; }
  .back { position: absolute; inset: 0; background: rgba(0,0,0,.45); display: flex; justify-content: center; align-items: flex-start;
    overflow: auto; padding: max(24px, 4vh) 16px; animation: fade .15s ease; }
  .sheet { width: 100%; max-width: 920px; box-sizing: border-box; padding: 18px 22px 24px; border-radius: 20px;
    background: var(--ha-card-background, var(--card-background-color, #fff)); color: var(--primary-text-color);
    box-shadow: 0 16px 50px rgba(0,0,0,.35); animation: rise .2s ease; font-family: var(--ha-font-family-body, Roboto, Noto, sans-serif); }
  @media (max-width: 600px) { .back { padding: 0; } .sheet { border-radius: 0; min-height: 100%; padding: 12px 14px 20px; } }
  @keyframes fade { from { opacity: 0; } }
  @keyframes rise { from { transform: translateY(16px); } }
`;

/** A recipe over the page, from the meals card: the same view as in the Tandoor card. Closed by ×, Escape, or a tap
 * beside it. */
class TandoorRecipeDialog extends HTMLElement {
  static open(hass, id, options = {}) {
    document.querySelector("tandoor-recipe-dialog")?.remove();
    const dialog = document.createElement("tandoor-recipe-dialog");
    document.body.append(dialog);
    dialog._open(hass, id, options);
    return dialog;
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._onKey = (e) => {
      if (e.key === "Escape" && !document.querySelector("tandoor-cook-view")) this.close();
    };
  }

  _open(hass, id, options) {
    this.shadowRoot.innerHTML = `<style>${TC_DIALOG_STYLE}</style>
      <div class="back"><div class="sheet" role="dialog" aria-modal="true"><tandoor-recipe></tandoor-recipe></div></div>`;
    const back = this.shadowRoot.querySelector(".back");
    back.addEventListener("click", (e) => {
      if (e.target === back) this.close();
    });
    const view = this.shadowRoot.querySelector("tandoor-recipe");
    view.addEventListener("close", () => this.close());
    view.show(hass, id, { ...options, back: false });
  }

  connectedCallback() {
    window.addEventListener("keydown", this._onKey);
  }

  disconnectedCallback() {
    window.removeEventListener("keydown", this._onKey);
  }

  close() {
    this.remove();
  }
}

if (!customElements.get("tandoor-recipe")) customElements.define("tandoor-recipe", TandoorRecipe);

/** For the meals card's tiles: a recipe's name, description and keywords in the user's language, with the language it
 * is written in ({from, to, name, description, keywords}); null when it is already in the user's language or cannot be
 * translated. Asked once per page and recipe: Home Assistant keeps the translation, shared with the recipe view. */
const TC_TILES = new Map();
const TC_TILE_RETRY_MS = 15 * 60 * 1000;
function tcRecipeInLanguage(hass, id, { space, aiTask } = {}) {
  const to = String(hass.language || hass.locale?.language || "en").slice(0, 2).toLowerCase();
  const key = `${space || ""}|${id}|${to}`;
  const kept = TC_TILES.get(key);
  if (kept && !(kept.failed && Date.now() - kept.failed > TC_TILE_RETRY_MS)) return kept.answer;
  const send = (type, extra) => hass.connection.sendMessagePromise({ type, ...extra, ...(space ? { space } : {}) });
  const entry = { failed: 0 };
  entry.answer = (async () => {
    try {
      const recipe = await send("tandoor/recipe", { recipe_id: id });
      const from = tclang([recipe.name, recipe.description, ...recipe.steps.map((st) => st.instruction)].join(" "));
      if (!from || from === to) return null;
      const extra = { recipe_id: id, language: to, from };
      if (aiTask) extra.entity_id = aiTask;
      const t = await send("tandoor/translate", extra);
      return { from, to, name: t.name, original: recipe.name, description: t.description, keywords: t.keywords };
    } catch (err) {
      entry.failed = Date.now(); // tried again later, not at every refresh
      return null;
    }
  })();
  TC_TILES.set(key, entry);
  return entry.answer;
}
window.tandoorRecipeInLanguage = tcRecipeInLanguage;
window.tandoorLanguageName = (code, shownIn) => tclangname(code, shownIn);
if (!customElements.get("tandoor-recipe-dialog")) {
  customElements.define("tandoor-recipe-dialog", TandoorRecipeDialog);
  window.tandoorOpenRecipe = (hass, id, options) => TandoorRecipeDialog.open(hass, id, options);
}

// ==================================================================== cook mode

const TC_COOK_STYLE = `
  :host { position: fixed; inset: 0; z-index: 9999; display: block; }
  .icon { width: 24px; height: 24px; fill: currentColor; flex: none; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  .wrap { position: absolute; inset: 0; display: flex; flex-direction: column; overflow: hidden;
    background: var(--primary-background-color, #fafafa); color: var(--primary-text-color, #212121);
    font-family: var(--ha-font-family-body, Roboto, Noto, sans-serif); animation: up .22s ease;
    --cook-base: 2rem; --cook-scale: 1; --cook-size: calc(var(--cook-base) * var(--cook-scale)); }
  .top { display: flex; align-items: center; gap: 12px; padding: 12px 16px 10px; flex: none;
    padding-top: max(12px, env(safe-area-inset-top)); }
  .top .t { flex: 1; min-width: 0; }
  .thumb { width: 48px; height: 48px; border-radius: 12px; overflow: hidden; flex: none; display: grid; place-items: center;
    position: relative; color: var(--primary-color); box-shadow: 0 2px 8px rgba(0,0,0,.18);
    background: linear-gradient(135deg, rgba(var(--rgb-primary-color, 3, 169, 244), .35), rgba(var(--rgb-primary-color, 3, 169, 244), .1)); }
  .thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; animation: fade-in .4s ease; }
  .top .name { font-size: 1.05rem; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .top .where { font-size: .85rem; color: var(--secondary-text-color); }
  .tool { width: 44px; height: 44px; border-radius: 50%; display: grid; place-items: center; color: var(--secondary-text-color);
    transition: background .15s; }
  .tool:hover { background: rgba(127,127,127,.14); color: var(--primary-text-color); }
  .tool.awake { color: var(--primary-color); }
  .bar { height: 4px; background: rgba(127,127,127,.18); flex: none; }
  .bar div { height: 100%; background: var(--primary-color); transition: width .3s ease; }

  .timers { display: flex; flex-wrap: wrap; gap: 8px; padding: 10px 16px 0; flex: none; }
  .timers:empty { display: none; }
  .tmr { display: inline-flex; align-items: center; gap: 8px; height: 44px; padding: 0 6px 0 14px; border-radius: 22px;
    background: var(--card-background-color, #fff); box-shadow: 0 2px 10px rgba(0,0,0,.12); font-weight: 600; }
  .tmr .left { font-variant-numeric: tabular-nums; font-size: 1.15rem; min-width: 56px; }
  .tmr .lbl { font-size: .8rem; font-weight: 500; color: var(--secondary-text-color); max-width: 180px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .dial { position: relative; width: 36px; height: 36px; flex: none; display: grid; place-items: center; margin-left: -8px; }
  .dial svg { position: absolute; inset: 0; width: 100%; height: 100%; transform: rotate(-90deg); }
  .dial circle { fill: none; stroke-width: 3.5; }
  .dial .track { stroke: rgba(127,127,127,.22); }
  .dial .arc { stroke: var(--primary-color); stroke-linecap: round; stroke-dasharray: 100; transition: stroke-dashoffset .25s linear; }
  .dial .icon { width: 16px; height: 16px; }
  .dial .hand { position: absolute; left: 50%; top: 50%; width: 2px; height: 13px; margin-left: -1px; border-radius: 1px;
    background: var(--primary-color); transform-origin: 50% 0; transform: rotate(180deg); animation: sweep 4s linear infinite; opacity: .55; }
  .dial .hand + .icon { display: none; }
  .tmr.paused .hand { animation-play-state: paused; }
  .tmr.paused .arc { stroke: var(--secondary-text-color); }
  .tmr.soon { animation: beat 1s ease infinite; }
  .tmr.soon .arc, .tmr.soon .hand { stroke: var(--warning-color, #ffa600); background: var(--warning-color, #ffa600); }
  .tmr.done .dial .track { stroke: rgba(255,255,255,.3); }
  .tmr.done .dial .arc { stroke: #fff; }
  .tmr.done .dial .hand { display: none; }
  .tmr.done .dial .hand + .icon { display: block; animation: shake .5s ease infinite; }
  .tmr { animation: pop .3s ease; }
  .tmr button { width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; color: var(--secondary-text-color); }
  .tmr button:hover { background: rgba(127,127,127,.14); }
  .tmr.paused .left { opacity: .5; }
  .tmr.done { background: var(--error-color, #db4437); color: #fff; animation: ring 1s ease infinite; cursor: pointer; }
  .tmr.done .lbl, .tmr.done button { color: rgba(255,255,255,.9); }

  .page { flex: 1; min-height: 0; overflow: auto; padding: 18px max(20px, 6vw) 24px; touch-action: pan-y; }
  .page.go-next { animation: from-right .22s ease; }
  .page.go-back { animation: from-left .22s ease; }
  .inner { max-width: 1100px; margin: 0 auto; }
  .kicker { font-size: .8rem; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; color: var(--primary-color); }
  h1 { margin: 6px 0 14px; font-size: calc(var(--cook-size) * 1.15); line-height: 1.2; font-weight: 600; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 18px; }
  .chips span { padding: 6px 14px; border-radius: 18px; font-size: calc(var(--cook-size) * .62);
    background: rgba(var(--rgb-primary-color, 3, 169, 244), .14); }
  .chips b { color: var(--primary-color); font-weight: 700; }
  .text { font-size: var(--cook-size); line-height: 1.5; }
  .text p { margin: 0 0 .6em; }
  .text ol, .text ul { margin: 0 0 .6em; padding-left: 1.2em; }
  .text li { margin-bottom: .3em; }
  .dur { font: inherit; color: var(--primary-color); font-weight: 600; border-bottom: 2px dotted currentColor; border-radius: 0; }
  .dur .icon { width: .85em; height: .85em; vertical-align: -.08em; margin-right: .15em; }
  .start { display: inline-flex; align-items: center; gap: 10px; margin-top: 10px; height: 52px; padding: 0 22px; border-radius: 26px;
    font-weight: 600; font-size: 1.05rem; color: var(--primary-color); border: 2px solid rgba(var(--rgb-primary-color, 3, 169, 244), .5); }
  .start:hover { background: rgba(var(--rgb-primary-color, 3, 169, 244), .1); }
  .ings { list-style: none; margin: 0; padding: 0; columns: 2 320px; column-gap: 40px; }
  .ings li { display: flex; gap: 14px; align-items: center; padding: 12px 4px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.18));
    font-size: calc(var(--cook-size) * .75); cursor: pointer; break-inside: avoid; user-select: none; }
  .ings li .box { width: 28px; height: 28px; border-radius: 8px; border: 2px solid var(--secondary-text-color); flex: none; display: grid;
    place-items: center; color: transparent; box-sizing: border-box; }
  .ings li .box .icon { width: 20px; height: 20px; }
  .ings li .q { font-weight: 700; color: var(--primary-color); min-width: 4.5em; display: flex; flex-direction: column; line-height: 1.2; }
  .alt { font-weight: 400; font-size: .72em; color: var(--secondary-text-color); white-space: nowrap; }
  .text .alt { font-size: .7em; }
  .ings li .n { color: var(--secondary-text-color); font-size: .8em; }
  .ings li.done { opacity: .5; }
  .ings li.done .box { background: var(--primary-color); border-color: var(--primary-color); color: #fff; }
  .ings li.done .f { text-decoration: line-through; }
  .ings li.head { cursor: default; border: 0; padding-top: 18px; font-size: .9rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: .05em; color: var(--secondary-text-color); }
  .facts { display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 20px; }
  .facts span { display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 18px; font-size: 1rem;
    background: rgba(127,127,127,.12); }
  .facts .icon { width: 20px; height: 20px; color: var(--primary-color); }
  .end { text-align: center; padding-top: 8vh; }
  .end .big { font-size: calc(var(--cook-size) * 1.6); font-weight: 600; margin: 12px 0; }
  .end .icon.hero { width: 96px; height: 96px; color: var(--primary-color); }
  .end p { font-size: 1.05rem; color: var(--secondary-text-color); }

  .nav { display: flex; gap: 12px; padding: 12px 16px; flex: none; padding-bottom: max(12px, env(safe-area-inset-bottom));
    border-top: 1px solid var(--divider-color, rgba(127,127,127,.18)); background: var(--card-background-color, #fff); }
  .nav button { height: 64px; border-radius: 32px; font-size: 1.15rem; font-weight: 600; display: inline-flex; align-items: center;
    justify-content: center; gap: 8px; }
  .nav .back { flex: 1; border: 2px solid var(--divider-color, rgba(127,127,127,.3)); }
  .nav .next { flex: 2; background: var(--primary-color); color: var(--text-primary-color, #fff);
    box-shadow: 0 3px 12px rgba(var(--rgb-primary-color, 3, 169, 244), .35); }
  .nav button:disabled { opacity: .35; cursor: default; box-shadow: none; }
  .nav .icon { width: 28px; height: 28px; }
  .note { margin-top: 10px; font-size: .85rem; color: var(--secondary-text-color); display: flex; gap: 8px; align-items: center; }
  .note .icon { width: 18px; height: 18px; }
  @media (max-width: 600px) {
    .wrap { --cook-base: 1.4rem; }
    .tmr .lbl { display: none; }
    .nav button { height: 56px; }
  }
  @keyframes up { from { transform: translateY(40px); } }
  @keyframes from-right { from { transform: translateX(40px); opacity: 0; } }
  @keyframes from-left { from { transform: translateX(-40px); opacity: 0; } }
  @keyframes ring { 50% { transform: scale(1.06); } }
  @keyframes sweep { to { transform: rotate(540deg); } }
  @keyframes beat { 50% { transform: scale(1.04); } }
  @keyframes shake { 25% { transform: rotate(-14deg); } 75% { transform: rotate(14deg); } }
  @keyframes pop { from { transform: scale(.6); opacity: 0; } }
  @keyframes fade-in { from { opacity: 0; } }
`;

const TC_SIZES = [0.7, 0.85, 1, 1.2, 1.45, 1.75]; // cook mode's text sizes, times the screen's own (the third by default)

class TandoorCookView extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._page = 0;
    this._timers = []; // {id, label, total, end (ms) or left (s) when paused, done}
    this._wake = null;
    this._onKey = (e) => this._key(e);
    this._onVisible = () => {
      if (document.visibilityState === "visible") this._stayAwake();
    };
  }

  /** Opens cook mode for a recipe (the answer of tandoor/recipe) for some servings; done: the ingredients struck out. */
  open(recipe, servings, done, thumb) {
    this._recipe = recipe;
    this._thumb = "";
    Promise.resolve(thumb).then((url) => {
      this._thumb = url || "";
      this._renderTop();
    });
    this._scale = servings / (recipe.servings || 1);
    this._servings = servings;
    this._done = done || new Set();
    this._steps = recipe.steps.filter((s) => s.instruction.trim() || s.name || s.ingredients.length);
    let size = 2;
    try {
      size = Number(localStorage.getItem("tandoor-cook-size") ?? 2);
    } catch (err) {
      /* nothing kept */
    }
    this._size = Math.min(TC_SIZES.length - 1, Math.max(0, Number.isFinite(size) ? size : 2));
    document.body.append(this);
    this._build();
    this._render();
    this._stayAwake();
    try {
      // On a tablet, the whole screen; asked from the Cook button's tap. Refused quietly where not allowed.
      this.requestFullscreen?.({ navigationUI: "hide" })?.catch?.(() => {});
    } catch (err) {
      /* not allowed */
    }
  }

  connectedCallback() {
    window.addEventListener("keydown", this._onKey);
    document.addEventListener("visibilitychange", this._onVisible);
    this._tick = setInterval(() => this._tickTimers(), 250);
  }

  disconnectedCallback() {
    window.removeEventListener("keydown", this._onKey);
    document.removeEventListener("visibilitychange", this._onVisible);
    clearInterval(this._tick);
    this._stopRinging();
    this._wake?.release?.().catch?.(() => {});
    this._wake = null;
  }

  get _last() {
    return this._steps.length + 1; // 0: get ready; 1..n: the steps; n + 1: done
  }

  // ------------------------------------------------------------------ the screen kept on

  async _stayAwake() {
    if (!("wakeLock" in navigator)) {
      this._awake = false;
      this._renderTop();
      return;
    }
    try {
      this._wake = await navigator.wakeLock.request("screen");
      this._awake = true;
      this._wake.addEventListener?.("release", () => {
        this._awake = false;
        this._renderTop();
      });
    } catch (err) {
      this._awake = false;
    }
    this._renderTop();
  }

  // ------------------------------------------------------------------ building

  _build() {
    this.shadowRoot.innerHTML = `<style>${TC_COOK_STYLE}</style>
      <div class="wrap" role="dialog" aria-modal="true" aria-label="Cook ${tcesc(this._recipe.name)}">
        <div class="top"></div>
        <div class="bar"><div></div></div>
        <div class="timers" aria-live="polite"></div>
        <div class="page"></div>
        <div class="nav">
          <button class="back" data-act="back">${tcicon("left")}Back</button>
          <button class="next" data-act="next"></button>
        </div>
      </div>`;
    const root = this.shadowRoot;
    root.addEventListener("click", (e) => this._click(e));
    const page = root.querySelector(".page");
    page.addEventListener("pointerdown", (e) => {
      this._swipe = { x: e.clientX, y: e.clientY, t: Date.now() };
    });
    page.addEventListener("pointerup", (e) => {
      const s = this._swipe;
      this._swipe = null;
      if (!s || Date.now() - s.t > 600) return;
      const dx = e.clientX - s.x;
      if (Math.abs(dx) > 70 && Math.abs(dx) > 2 * Math.abs(e.clientY - s.y)) this._go(this._page + (dx < 0 ? 1 : -1));
    });
  }

  _renderTop() {
    const top = this.shadowRoot.querySelector(".top");
    if (!top) return;
    const where = this._page === 0 ? "Get ready" : this._page === this._last ? "Done" : `Step ${this._page} of ${this._steps.length}`;
    const awake = this._awake
      ? `<span class="tool awake" title="The screen stays on while cooking">${tcicon("screen")}</span>`
      : `<span class="tool" title="This browser cannot keep the screen on here (it needs Home Assistant over HTTPS, or the Companion app's Keep screen on)">${tcicon("screen")}</span>`;
    top.innerHTML = `
      <span class="thumb">${tcicon("dish")}${this._thumb ? `<img src="${this._thumb}" alt="">` : ""}</span>
      <div class="t"><div class="name">${tcesc(this._recipe.name)}</div><div class="where">${where} · ${this._servings} ${this._servings === 1 ? "serving" : "servings"}</div></div>
      ${awake}
      <button class="tool" data-act="smaller" title="Smaller text" aria-label="Smaller text">${tcicon("smaller")}</button>
      <button class="tool" data-act="bigger" title="Bigger text" aria-label="Bigger text">${tcicon("bigger")}</button>
      <button class="tool" data-act="close" title="Leave cook mode" aria-label="Leave cook mode">${tcicon("close")}</button>`;
  }

  _render(direction = 0) {
    const root = this.shadowRoot;
    root.querySelector(".wrap").style.setProperty("--cook-scale", String(TC_SIZES[this._size]));
    this._renderTop();
    root.querySelector(".bar div").style.width = `${(100 * this._page) / this._last}%`;
    const page = root.querySelector(".page");
    page.className = `page${direction > 0 ? " go-next" : direction < 0 ? " go-back" : ""}`;
    page.innerHTML = `<div class="inner">${this._page === 0 ? this._readyHtml() : this._page === this._last ? this._endHtml() : this._stepHtml(this._steps[this._page - 1])}</div>`;
    page.scrollTop = 0;
    root.querySelector(".back").disabled = this._page === 0;
    const next = root.querySelector(".next");
    next.innerHTML = this._page === this._last
      ? `${tcicon("check")}Finish`
      : this._page === 0 ? `Start cooking${tcicon("right")}` : this._page === this._steps.length ? `Done${tcicon("check")}` : `Next${tcicon("right")}`;
    this._renderTimers();
  }

  _readyHtml() {
    const r = this._recipe;
    const list = [];
    r.steps.forEach((s, si) => s.ingredients.forEach((ing, ii) => list.push({ ing, key: `${si}.${ii}` })));
    const facts = [
      tcminutes(r.working_time) ? `<span>${tcicon("clock")}Prep ${tcminutes(r.working_time)}</span>` : "",
      tcminutes(r.waiting_time) ? `<span>${tcicon("wait")}Wait ${tcminutes(r.waiting_time)}</span>` : "",
      `<span>${tcicon("people")}${this._servings} ${this._servings === 1 ? "serving" : "servings"}</span>`,
      `<span>${tcicon("chef")}${this._steps.length} ${this._steps.length === 1 ? "step" : "steps"}</span>`,
    ].join("");
    const ings = list.length
      ? `<ul class="ings">${list
          .map(({ ing, key }) => {
            if (ing.header) return `<li class="head">${tcesc(ing.food || ing.note || ing.text)}</li>`;
            const t = tcingredient(ing, this._scale);
            const alt = tcconvert(ing.amount != null ? ing.amount * this._scale : null, ing.unit);
            return `<li data-ing="${key}" class="${this._done.has(key) ? "done" : ""}"><span class="box">${tcicon("check")}</span>
              ${t.q ? `<span class="q">${tcesc(t.q)}${alt ? `<span class="alt">≈ ${tcesc(alt)}</span>` : ""}</span>` : ""}<span class="f">${tcesc(t.food)}${t.note ? ` <span class="n">${tcesc(t.note)}</span>` : ""}</span></li>`;
          })
          .join("")}</ul>`
      : "";
    return `<div class="kicker">Get ready</div><h1>${tcesc(r.name)}</h1><div class="facts">${facts}</div>
      ${ings ? `<div class="kicker" style="margin-bottom:6px">Gather the ingredients · tap each one once it is out</div>${ings}` : ""}`;
  }

  _stepHtml(step) {
    const n = this._page;
    const own = step.ingredients.filter((i) => !i.header).map((i) => {
      const t = tcingredient(i, this._scale);
      const alt = tcconvert(i.amount != null ? i.amount * this._scale : null, i.unit);
      return `<span>${t.q ? `<b>${tcesc(t.q)}</b>${alt ? ` <span class="alt">(≈ ${tcesc(alt)})</span>` : ""} ` : ""}${tcesc(t.food)}</span>`;
    });
    const label = (seconds) => `Step ${n} · ${tcminutes(Math.round(seconds / 60)) || `${seconds} s`}`;
    // The durations in the text become timers to start with a tap: only in the text, never inside a tag.
    const html = tctemperatures(tcmarkdown(tcunnumber(step.instruction)))
      .split(/(<[^>]+>)/)
      .map((part) =>
        part.startsWith("<")
          ? part
          : part.replace(TC_DURATION, (match) => {
              const found = tcdurations(match)[0];
              return found
                ? `<button class="dur" data-timer="${found.seconds}" data-label="${tcesc(label(found.seconds))}" title="Start a timer">${tcicon("timer")}${match}</button>`
                : match;
            }))
      .join("");
    const inText = tcdurations(step.instruction).some((d) => d.seconds === step.time * 60);
    return `<div class="kicker">Step ${n} of ${this._steps.length}${step.time ? ` · ${tcminutes(step.time)}` : ""}</div>
      ${step.name ? `<h1>${tcesc(step.name)}</h1>` : `<div style="height:12px"></div>`}
      ${own.length ? `<div class="chips">${own.join("")}</div>` : ""}
      <div class="text">${html}</div>
      ${step.time && !inText ? `<button class="start" data-timer="${step.time * 60}" data-label="${tcesc(label(step.time * 60))}">${tcicon("timer")}Start a ${tcminutes(step.time)} timer</button>` : ""}`;
  }

  _endHtml() {
    return `<div class="end">${tcicon("chef", "hero")}<div class="big">Bon appétit!</div>
      <p>${tcesc(this._recipe.name)} is ready.</p>
      ${this._timers.some((t) => !t.done) ? `<p class="note" style="justify-content:center">${tcicon("timer")}A timer is still running.</p>` : ""}</div>`;
  }

  // ------------------------------------------------------------------ timers

  _startTimer(seconds, label) {
    this._unlockAudio();
    this._timers.push({ id: Math.random().toString(36).slice(2), label, total: seconds, end: Date.now() + seconds * 1000, done: false });
    this._renderTimers();
  }

  _left(t) {
    return t.end ? (t.end - Date.now()) / 1000 : t.left;
  }

  /** How much of a timer is spent, 0 to 100: the ring empties as it runs. */
  _spent(t) {
    return t.done ? 100 : Math.min(100, Math.max(0, 100 * (1 - this._left(t) / t.total)));
  }

  _tickTimers() {
    let ring = false;
    for (const t of this._timers) {
      if (!t.done && t.end && Date.now() >= t.end) {
        t.done = true;
        t.doneAt = Date.now();
        navigator.vibrate?.([400, 200, 400, 200, 400]);
      }
      // A timer rings for two minutes, unless stopped before.
      if (t.done && Date.now() - t.doneAt < 120000) ring = true;
    }
    if (ring) this._ring();
    else this._stopRinging();
    const box = this.shadowRoot.querySelector(".timers");
    if (!box) return;
    for (const t of this._timers) {
      const pill = box.querySelector(`[data-id="${t.id}"]`);
      if (!pill) continue;
      pill.querySelector(".left").textContent = t.done ? "Done!" : tcclock(this._left(t));
      pill.querySelector(".arc").style.strokeDashoffset = String(this._spent(t));
      pill.classList.toggle("soon", !t.done && !!t.end && this._left(t) <= 10);
    }
    if (this._timers.some((t) => t.done && !box.querySelector(`[data-id="${t.id}"].done`))) this._renderTimers();
  }

  _renderTimers() {
    const box = this.shadowRoot.querySelector(".timers");
    if (!box) return;
    box.innerHTML = this._timers
      .map((t) => `<div class="tmr ${t.done ? "done" : t.end ? "" : "paused"}" data-id="${t.id}" ${t.done ? `data-act="stop" title="Stop"` : ""}>
        <span class="dial"><svg viewBox="0 0 40 40" aria-hidden="true"><circle class="track" cx="20" cy="20" r="17"/>
          <circle class="arc" cx="20" cy="20" r="17" pathLength="100" style="stroke-dashoffset:${this._spent(t)}"/></svg>
          <span class="hand"></span>${tcicon("timer")}</span><span class="left">${t.done ? "Done!" : tcclock(this._left(t))}</span><span class="lbl">${tcesc(t.label)}</span>
        ${t.done ? `<button data-act="stop" aria-label="Stop">${tcicon("close")}</button>` : `
        <button data-act="pause" aria-label="${t.end ? "Pause" : "Resume"}">${tcicon(t.end ? "pause" : "play")}</button>
        <button data-act="stop" aria-label="Cancel">${tcicon("close")}</button>`}
      </div>`)
      .join("");
  }

  _unlockAudio() {
    try {
      this._audio = this._audio || new (window.AudioContext || window.webkitAudioContext)();
      this._audio.resume?.();
    } catch (err) {
      this._audio = null;
    }
  }

  /** Three short beeps every second and a half, while a timer is done and not stopped. */
  _ring() {
    if (!this._audio || (this._lastRing && Date.now() - this._lastRing < 1500)) return;
    this._lastRing = Date.now();
    const ctx = this._audio;
    for (let i = 0; i < 3; i += 1) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const at = ctx.currentTime + i * 0.22;
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.0001, at);
      gain.gain.exponentialRampToValueAtTime(0.4, at + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.18);
      osc.connect(gain).connect(ctx.destination);
      osc.start(at);
      osc.stop(at + 0.2);
    }
  }

  _stopRinging() {
    this._lastRing = 0;
  }

  // ------------------------------------------------------------------ moving around

  _go(page) {
    const to = Math.max(0, Math.min(this._last, page));
    if (to === this._page) return;
    const direction = to > this._page ? 1 : -1;
    this._page = to;
    this._render(direction);
  }

  _key(e) {
    if (e.key === "ArrowRight" || e.key === "PageDown" || (e.key === " " && !e.target.closest?.("button"))) {
      e.preventDefault();
      if (this._page === this._last) this._close();
      else this._go(this._page + 1);
    } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
      e.preventDefault();
      this._go(this._page - 1);
    } else if (e.key === "Escape" && !document.fullscreenElement) {
      this._close();
    }
  }

  _click(e) {
    const timer = e.target.closest("[data-timer]");
    if (timer) {
      this._startTimer(Number(timer.dataset.timer), timer.dataset.label || "Timer");
      return;
    }
    const ing = e.target.closest("li[data-ing]");
    if (ing) {
      const key = ing.dataset.ing;
      if (this._done.has(key)) this._done.delete(key);
      else this._done.add(key);
      ing.classList.toggle("done", this._done.has(key));
      return;
    }
    const actEl = e.target.closest("[data-act]");
    const act = actEl?.dataset.act;
    const tmr = e.target.closest(".tmr[data-id]");
    if (tmr && (act === "stop" || act === "pause")) {
      const t = this._timers.find((x) => x.id === tmr.dataset.id);
      if (!t) return;
      if (act === "stop") this._timers = this._timers.filter((x) => x !== t);
      else if (t.end) {
        t.left = this._left(t);
        t.end = null;
      } else {
        t.end = Date.now() + t.left * 1000;
      }
      this._renderTimers();
      return;
    }
    if (act === "next") {
      if (this._page === this._last) this._close();
      else this._go(this._page + 1);
    } else if (act === "back") this._go(this._page - 1);
    else if (act === "close") this._close();
    else if (act === "smaller" || act === "bigger") {
      this._size = Math.max(0, Math.min(TC_SIZES.length - 1, this._size + (act === "bigger" ? 1 : -1)));
      try {
        localStorage.setItem("tandoor-cook-size", String(this._size));
      } catch (err) {
        /* not kept */
      }
      this.shadowRoot.querySelector(".wrap").style.setProperty("--cook-scale", String(TC_SIZES[this._size]));
    }
  }

  _close() {
    if (this._timers.some((t) => !t.done) && !window.confirm("A timer is still running. Leave cook mode and cancel it?")) return;
    if (document.fullscreenElement === this) document.exitFullscreen?.().catch?.(() => {});
    this.remove();
    this.dispatchEvent(new CustomEvent("closed"));
  }
}

if (!customElements.get("tandoor-cook-view")) customElements.define("tandoor-cook-view", TandoorCookView);

/** The visual editor of the integration's cards: Home Assistant's own form (ha-form). Each card gives its form
 *  (getConfigElement): the fields' schema, labels, help lines and defaults; the defaults are shown filled in, as the
 *  card uses them, and an option left empty is taken out of the card's YAML. */
class TandoorCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...config };
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  async _update() {
    if (!this._config || !this._hass || !this.form) return;
    if (!this._form) {
      // ha-form is Home Assistant's; it comes with the card editors, which loadCardHelpers can bring in.
      if (!customElements.get("ha-form") && window.loadCardHelpers) {
        const helpers = await window.loadCardHelpers();
        const entities = await helpers.createCardElement({ type: "entities", entities: [] });
        await entities.constructor.getConfigElement?.();
      }
      if (this._form) return;
      const { schema, labels = {}, help = {} } = this.form;
      this._form = document.createElement("ha-form");
      this._form.schema = schema;
      this._form.computeLabel = (item) => labels[item.name] || item.name;
      this._form.computeHelper = (item) => help[item.name] || "";
      this._form.addEventListener("value-changed", (ev) => this._changed(ev));
      this.append(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { ...(this.form.defaults || {}), ...this._config };
  }

  _changed(ev) {
    ev.stopPropagation();
    const config = { ...this._config, ...ev.detail.value };
    for (const [key, value] of Object.entries(config)) {
      if (value === undefined || value === null || value === "") delete config[key];
    }
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }
}

if (!customElements.get("tandoor-card-editor")) customElements.define("tandoor-card-editor", TandoorCardEditor);

/** A card's editor, with its form (tandoor-card-editor). */
window.tandoorCardEditor = (form) => {
  const editor = document.createElement("tandoor-card-editor");
  editor.form = form;
  return editor;
};

/** Fields every card has: which Tandoor space, and the translation of a recipe in another language. */
const TC_SPACE_FIELD = { name: "space", selector: { config_entry: { integration: "tandoor" } } };
const TC_TRANSLATE_FIELDS = [
  { name: "translate", selector: { boolean: {} } },
  { name: "ai_task", selector: { entity: { domain: "ai_task" } } },
];
window.tandoorEditorFields = { space: TC_SPACE_FIELD, translate: TC_TRANSLATE_FIELDS };
window.tandoorEditorText = {
  labels: {
    title: "Title",
    space: "Tandoor space",
    translate: "Translate a recipe in another language",
    ai_task: "AI task that translates",
  },
  help: {
    space: "Only needed with several Tandoor spaces: the first one otherwise.",
    translate: "Off: shown as written, translated only when asked.",
    ai_task: "Empty: Home Assistant's default AI task, else the first one that generates data.",
  },
};

const TC_FORM = {
  schema: [
    { name: "title", selector: { text: {} } },
    TC_SPACE_FIELD,
    { name: "folded", selector: { boolean: {} } },
    ...TC_TRANSLATE_FIELDS,
  ],
  labels: { ...window.tandoorEditorText.labels, folded: "Start folded" },
  help: { ...window.tandoorEditorText.help, folded: "Folded: a bar that opens to the recipes; each device remembers it." },
  defaults: { title: "Tandoor", folded: true, translate: true },
};

if (!customElements.get("tandoor-card")) {
  customElements.define("tandoor-card", TandoorCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "tandoor-card",
    name: "Tandoor",
    description: "Search the Tandoor recipes and read one, ingredients and steps, with shortcuts to Tandoor's meal plan and shopping list. Folds into a bar.",
    preview: true,
    documentationURL: "https://github.com/jcassar/ha-tandoor/blob/main/docs/cards.md",
  });
}
