// The Mechanical Bible: a read-only reader over the cells (PROTOCOL.md section 11).
// It displays cells and documents as they are. It never summarizes, ranks or interprets.

const TITLE = "The Mechanical Bible";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const view = $("#view"), margin = $("#margin"), tip = $("#tip");
const cache = new Map();
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = (s) => s.toLowerCase().replace(/[\s.]/g, "");

function load(path, kind = "json") {
  if (!cache.has(path)) {
    cache.set(path, fetch(path).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return kind === "json" ? r.json() : r.text();
    }));
  }
  return cache.get(path);
}

let BOOKS = [], BY_ID = {}, ALIAS = {}, MANIFEST = null, THEMES = [], REF_RE = null;
let current = null; // the chapter or study on screen
const prefs = Object.assign({ orig: true, lxx: false, marks: true }, JSON.parse(localStorage.getItem("mb-prefs") || "{}"));
const savePrefs = () => localStorage.setItem("mb-prefs", JSON.stringify(prefs));

// ============ References ============

const addrParts = (a) => { const [b, c, v] = a.split("."); return { b, c: +c, v: +v }; };
const fmtAddr = (a) => { const p = addrParts(a); return `${BY_ID[p.b]?.name ?? p.b} ${p.c}:${p.v}`; };
const readHash = (b, c, v) => `#/read/${b}/${c}${v ? "/" + v : ""}`;
const refHash = (to) => { const p = addrParts(to.split("-")[0]); return readHash(p.b, p.c, p.v); };

function fmtRange(to) {
  const [x, y] = to.split("-");
  if (!y) return fmtAddr(x);
  const p = addrParts(x), q = addrParts(y);
  if (p.b !== q.b) return `${fmtAddr(x)} to ${fmtAddr(y)}`;
  return p.c === q.c ? `${fmtAddr(x)}-${q.v}` : `${fmtAddr(x)}-${q.c}:${q.v}`;
}

function parseRef(s) {
  const m = s.trim().match(/^([1-3]?\s*[A-Za-z][A-Za-z .]*?)\s*(\d+)(?:\s*[:.]\s*(\d+)(?:\s*-\s*(\d+))?)?$/);
  if (!m) return null;
  const id = ALIAS[norm(m[1])];
  if (!id) return null;
  const b = BY_ID[id];
  let c = +m[2], v = m[3] ? +m[3] : null;
  if (b.vpc.length === 1 && !m[3]) { v = c; c = 1; } // one-chapter books: Jude 14
  if (c < 1 || c > b.vpc.length) return null;
  return { b: id, c, v };
}

function neighbor(b, c, d) {
  const nc = c + d;
  if (nc >= 1 && nc <= b.vpc.length) return { b: b.id, c: nc };
  const nb = BOOKS[b.i + d];
  return nb ? { b: nb.id, c: d > 0 ? 1 : nb.vpc.length } : null;
}

function buildRefRe() {
  const names = new Set();
  BOOKS.forEach((b) => [b.name, b.id, ...b.aliases].forEach((a) => { if (/^[1-3]?\s?[A-Z][a-z]/.test(a)) names.add(a); }));
  const alts = [...names].sort((a, b) => b.length - a.length)
    .map((a) => a.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s/g, "\\s?")).join("|");
  REF_RE = new RegExp(`(?<![\\w])(${alts})\\.?\\s(\\d{1,3}):(\\d{1,3})(?:-(?:(\\d{1,3}):)?(\\d{1,3}))?(?![\\d])`, "g");
}
const CONT_RE = /^([,;]\s*)(?:(\d{1,3}):)?(\d{1,3})(?:-(?:(\d{1,3}):)?(\d{1,3}))?(?![\d:])/;

function refLink(label, b, c, v, ec, ev) {
  const book = BY_ID[b];
  if (!book || c > book.vpc.length || ec > book.vpc.length) return document.createTextNode(label);
  const a = document.createElement("a");
  a.className = "ref";
  a.textContent = label;
  a.href = readHash(b, c, v);
  a.dataset.to = ev ? `${b}.${c}.${v}-${b}.${ec}.${ev}` : `${b}.${c}.${v}`;
  return a;
}

// A run of references continues its book across "," and ";" (a bare number after a comma is a verse of the same
// chapter), the way the study's checker reads them. Anything else is left as text.
function linkify(text) {
  REF_RE.lastIndex = 0;
  let m, last = 0, any = false;
  const frag = document.createDocumentFragment();
  while ((m = REF_RE.exec(text))) {
    const id = ALIAS[norm(m[1])];
    if (!id) continue;
    frag.append(text.slice(last, m.index));
    let c = +m[2];
    frag.append(refLink(m[0], id, c, +m[3], m[4] ? +m[4] : c, m[5] ? +m[5] : null));
    let pos = m.index + m[0].length;
    for (;;) {
      const r = CONT_RE.exec(text.slice(pos));
      if (!r) break;
      const sep = r[1], hasCh = r[2] != null;
      if (sep.trim() === ";" && !hasCh) break;
      const cc = hasCh ? +r[2] : c;
      frag.append(sep, refLink(r[0].slice(sep.length), id, cc, +r[3], r[4] ? +r[4] : cc, r[5] ? +r[5] : null));
      c = cc;
      pos += r[0].length;
    }
    last = pos;
    any = true;
    REF_RE.lastIndex = pos;
  }
  if (!any) return null;
  frag.append(text.slice(last));
  return frag;
}

function linkifyEl(root) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement.closest("a, code, pre") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((n) => { const f = linkify(n.nodeValue); if (f) n.replaceWith(f); });
}

// ============ Router ============

async function boot() {
  try {
    [BOOKS, MANIFEST] = await Promise.all([load("data/books.json"), load("manifest.json")]);
    if (MANIFEST.themes.length) THEMES = await load("data/themes.json");
  } catch (e) {
    view.innerHTML = `<p class="err">The data did not load (${esc(e.message)}). Serve the folder over HTTP, for example
      <code>python -m http.server 8000 -d site</code>, and open <code>http://localhost:8000</code>.</p>`;
    return;
  }
  BOOKS.forEach((b, i) => { b.i = i; BY_ID[b.id] = b; [b.id, b.name, ...b.aliases].forEach((a) => (ALIAS[norm(a)] = b.id)); });
  buildRefRe();
  window.addEventListener("hashchange", route);
  route();
}

function setNav(section) {
  const s = section === "theme" ? "themes" : section;
  $$(".nav a").forEach((a) => a.classList.toggle("on", a.dataset.nav === s));
}

function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  setNav(parts[0] || "");
  hideTip();
  if (parts[0] === "read" && parts[1]) return showChapter(parts[1], +parts[2] || 1, parts[3] ? +parts[3] : null);
  closeMargin();
  if (parts[0] === "read") return showBooks();
  if (parts[0] === "themes") return showThemes();
  if (parts[0] === "theme" && parts[1]) return showTheme(parts[1], parts[2]);
  if (parts[0] === "sources") return showSources();
  return showHome();
}

const notFound = () => { current = null; view.innerHTML = `<p class="err">Nothing here. <a href="#/">Back to the start</a>.</p>`; };

// ============ Home, books ============

function showHome() {
  current = null;
  document.title = TITLE;
  const n = THEMES.length;
  view.innerHTML = `<section class="home">
    <h1>The text, its witnesses,<br>and readings that <em>show their work</em>.</h1>
    <p class="lede">Every verse here is copied from a published edition kept on disk. Programs fetch and check. The study was drafted by an AI.</p>
    <div class="doors">
      <a class="door" href="#/read"><h2>Read</h2><p>All 66 books in the Berean Standard Bible, beside the Greek of the New Testament
        and the Hebrew of the Old, with the Septuagint where its verse could be placed.</p></a>
      ${n ? `<a class="door" href="#/themes"><h2>Studies</h2><p>${n} ${n > 1 ? "themes" : "theme"} read across the four Gospels,
        with every scripture quotation checked against the text.</p></a>` : ""}
      <a class="door" href="#/sources"><h2>Sources</h2><p>Every edition and reference work, its license, and the rules this site keeps.</p></a>
    </div>
    <div class="floor"><h2>What is checked, and what is not</h2><ul>
      <li>The texts are copies of published editions. Each verse is a cell named by the hash of its text, rebuilt from the source files and checked.</li>
      <li>Word alignments, lemmas, parsing, Strong's entries and cross references are other people's judgment, imported and labeled as such. They are not claims of the text.</li>
      <li>In the studies, every scripture quotation is checked against the text on disk. The studies are drafted by an AI, Claude. What they report of traditions and scholars comes from its memory, is labeled, and has not been checked against their works. No outside expert has reviewed them yet.</li>
      <li>Nothing here decides what a passage means. The interpretation in the studies is the AI's reading, labeled as interpretation, with the disagreements shown.</li>
    </ul></div></section>`;
}

function showBooks() {
  current = null;
  document.title = `Read · ${TITLE}`;
  const col = (t) => BOOKS.filter((b) => b.t === t).map((b) => `<details><summary>${esc(b.name)} <span>${b.vpc.length}</span></summary>
    <div class="chgrid">${b.vpc.map((_, i) => `<a href="${readHash(b.id, i + 1)}">${i + 1}</a>`).join("")}</div></details>`).join("");
  view.innerHTML = `<section class="books"><div><h2>Old Testament</h2>${col("OT")}</div><div><h2>New Testament</h2>${col("NT")}</div></section>`;
}

// ============ Chapter ============

async function showChapter(bid, c, v) {
  const b = BY_ID[bid] || BY_ID[ALIAS[norm(bid)]];
  if (!b || c < 1 || c > b.vpc.length) return notFound();
  // Any other spelling of the address (john, 1 cor, no chapter) goes to the one canonical form first.
  const here = readHash(b.id, c, v);
  if (location.hash !== here) return location.replace(here);
  if (!(current && current.b === b.id && current.c === c && document.contains(current.el))) {
    view.innerHTML = `<p class="loading">Opening ${esc(b.name)} ${c}</p>`;
    let data;
    try { data = await load(`data/ch/${b.id}.${c}.json`); } catch (e) { view.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
    if (location.hash !== here) return; // the reader moved on while this loaded
    renderChapter(b, c, data);
  }
  if (v) openVerse(v, true);
  else if (notesStartOpen()) openVerse(current.data.v[0].n, false);
  else closeMargin();
}

function renderChapter(b, c, data) {
  const nt = b.t === "NT", lang = nt ? "grc" : "hbo";
  const hasLxx = data.v.some((x) => x.lx), hasMarks = data.v.some((x) => x.va || x.kq);
  const prev = neighbor(b, c, -1), next = neighbor(b, c, 1);
  document.title = `${b.name} ${c} · ${TITLE}`;
  view.innerHTML = `<article class="chapter${prefs.orig ? "" : " no-orig"}${prefs.lxx ? " show-lxx" : ""}${prefs.marks ? " show-var" : ""}">
    <header class="ch-head"><div class="ch-num">${c}</div><div>
      <div class="ch-book">${esc(b.name)}</div>
      <div class="ch-tools">
        <label class="toggle"><input type="checkbox" data-pref="orig"${prefs.orig ? " checked" : ""}> ${nt ? "Greek" : "Hebrew"}</label>
        ${!nt && hasLxx ? `<label class="toggle"><input type="checkbox" data-pref="lxx"${prefs.lxx ? " checked" : ""}> Septuagint</label>` : ""}
        ${hasMarks ? `<label class="toggle"><input type="checkbox" data-pref="marks"${prefs.marks ? " checked" : ""}> ${nt ? "variant marks" : "Ketiv and Qere marks"}</label>` : ""}
        <span>Choose a verse number for its words, variants and cross references.</span>
      </div></div></header>
    <div class="colheads"><span></span><span>Berean Standard Bible</span>
      <span class="h-orig${nt ? "" : " rtl"}">${nt ? "SBL Greek New Testament" : "Westminster Leningrad Codex"}</span></div>
    <ol class="verses">${data.v.map((x, i) => verseRow(b, c, x, lang, i)).join("")}</ol>
    <nav class="ch-nav">
      ${prev ? `<a href="${readHash(prev.b, prev.c)}"><span class="k">Previous</span>${esc(BY_ID[prev.b].name)} ${prev.c}</a>` : "<span></span>"}
      ${next ? `<a href="${readHash(next.b, next.c)}" style="text-align:right"><span class="k">Next</span>${esc(BY_ID[next.b].name)} ${next.c}</a>` : "<span></span>"}
    </nav></article>`;
  const el = $(".chapter", view);
  current = { b: b.id, c, data, el, lang };
  el.addEventListener("change", (e) => {
    const p = e.target.dataset.pref;
    if (!p) return;
    prefs[p] = e.target.checked;
    savePrefs();
    if (p === "orig") el.classList.toggle("no-orig", !prefs.orig);
    if (p === "lxx") el.classList.toggle("show-lxx", prefs.lxx);
    if (p === "marks") el.classList.toggle("show-var", prefs.marks);
  });
  el.addEventListener("click", (e) => {
    const btn = e.target.closest(".vnum");
    if (!btn) return;
    keepNotes(true);
    const h = readHash(b.id, c, btn.dataset.v);
    if (location.hash === h) openVerse(+btn.dataset.v, false);
    else location.hash = h;
  });
  el.addEventListener("mouseover", (e) => align(e, true));
  el.addEventListener("mouseout", (e) => align(e, false));
  window.scrollTo(0, 0);
}

function verseRow(b, c, x, lang, i) {
  const en = x.en == null
    ? `<div class="en empty">Not a verse in the BSB's numbering.</div>`
    : x.e ? `<div class="en empty">The BSB prints this verse number with no text.</div>` : `<div class="en">${enSpans(x)}</div>`;
  const marks = (x.va ? `<span class="vmark" title="${x.va.length} variation unit${x.va.length > 1 ? "s" : ""} in the apparatus">var</span>` : "")
    + (x.kq ? `<span class="vmark" title="Ketiv and Qere">K/Q</span>` : "");
  const orig = `<div class="orig" lang="${lang}">${x.o ? origSpans(b, c, x, lang) : ""}${marks}</div>`;
  const lxx = x.lx ? `<div class="lxx" lang="grc"><span class="lab">LXX ${x.lx.map((l) => esc(lxxAddr(l.a))).join(", ")}</span>${x.lx.map((l) => esc(l.t)).join(" ")}</div>` : "";
  return `<li class="verse" id="v${x.n}" style="--i:${Math.min(i, 40)}"><button class="vnum" data-v="${x.n}" aria-label="Notes on verse ${x.n}">${x.n}</button>${en}${orig}${lxx}</li>`;
}

const lxxAddr = (a) => a.replace(/\.(\d+)\.(\d+)$/, " $1:$2");

function enSpans(x) {
  const t = x.en;
  if (!x.lk) return esc(t);
  const spans = new Map();
  for (const [s, e, k] of x.lk) {
    if (s < 0) continue;
    const key = `${s}:${e}`;
    if (!spans.has(key)) spans.set(key, { s, e, ks: [] });
    if (k >= 0) spans.get(key).ks.push(k);
  }
  let out = "", cur = 0;
  for (const sp of [...spans.values()].sort((a, b) => a.s - b.s)) {
    if (sp.s < cur) continue;
    out += esc(t.slice(cur, sp.s));
    out += sp.ks.length ? `<span class="w" data-k="${sp.ks.join(" ")}">${esc(t.slice(sp.s, sp.e))}</span>` : esc(t.slice(sp.s, sp.e));
    cur = sp.e;
  }
  return out + esc(t.slice(cur));
}

function origSpans(b, c, x, lang) {
  let k = 0;
  return x.o.map((o) => {
    let html = "";
    if (o.w) {
      let cur = 0;
      for (const [s, e] of o.w) {
        html += esc(o.t.slice(cur, s)) + `<span class="ow" data-k="${k}">${esc(o.t.slice(s, e))}</span>`;
        cur = e;
        k++;
      }
      html += esc(o.t.slice(cur));
    } else html = esc(o.t);
    const own = `${b.id}.${c}.${x.n}`;
    const note = o.a !== own ? `<span class="heb-addr">${lang === "hbo" ? "Hebrew " : ""}${esc(o.a.split(".").slice(1).join(":"))}</span>` : "";
    return `<span class="o-entry">${html}${note}</span>`;
  }).join(" ");
}

// Hovering an English phrase lights the original word the BSB translators' tables give for it, and back.
function align(e, on) {
  const w = e.target.closest(".w[data-k], .ow");
  if (!w) return;
  const li = w.closest(".verse");
  const ks = w.dataset.k.split(" ");
  const targets = w.classList.contains("ow")
    ? $$(`.w[data-k~="${ks[0]}"]`, li)
    : ks.flatMap((k) => $$(`.ow[data-k="${k}"]`, li));
  [w, ...targets].forEach((t) => t.classList.toggle("lit", on));
}

// ============ The margin ============

// On a wide screen the notes column starts open on the first verse. Closing it is remembered; choosing a verse turns it back on.
const notesStartOpen = () => prefs.notes !== false && matchMedia("(min-width: 1200px)").matches;
const keepNotes = (on) => { if ((prefs.notes !== false) !== on) { prefs.notes = on; savePrefs(); } };

function openVerse(n, scroll) {
  const x = current?.data?.v.find((y) => y.n === n);
  if (!x) return closeMargin();
  $$(".verse.sel", current.el).forEach((el) => el.classList.remove("sel"));
  const li = $(`#v${n}`, current.el);
  li?.classList.add("sel");
  renderMargin(x);
  if (scroll && li) li.scrollIntoView({ block: "center" });
}

function closeMargin(updateHash = false) {
  margin.hidden = true;
  margin.innerHTML = "";
  document.body.classList.remove("has-margin");
  if (current?.el) $$(".verse.sel", current.el).forEach((el) => el.classList.remove("sel"));
  if (updateHash && current?.b) history.replaceState(null, "", readHash(current.b, current.c));
}

const sec = (title, kind, chip, body, note) => `<section class="m-sec"><h3>${esc(title)} <span class="chip ${kind}">${esc(chip)}</span></h3>
  ${body}${note ? `<p class="note">${esc(note)}</p>` : ""}</section>`;

function renderMargin(x) {
  const b = BY_ID[current.b], c = current.c, nt = b.t === "NT", lang = current.lang;
  const own = `${b.id}.${c}.${x.n}`;
  let html = `<div class="m-head"><h2>${esc(b.name)} ${c}:${x.n}</h2><button class="m-close" data-close>close</button></div>`;
  html += sec("The text", "text", "copied from the editions",
    `<p class="m-text">${x.en && !x.e ? esc(x.en) : "<em>No BSB text.</em>"}</p>`
    + (x.o || []).map((o) => `<p class="m-text ${lang}" lang="${lang}">${esc(o.t)}${o.a !== own
      ? ` <span class="note">(${nt ? "" : "Hebrew "}${esc(o.a.split(".").slice(1).join(":"))})</span>` : ""}</p>`).join(""));
  const words = wordsTable(x, lang);
  if (words) {
    html += sec("The words", "imported", "imported judgment", words, nt
      ? "English to Greek: the BSB translators' own tables. Lemma and parsing: MorphGNT. Entries: Strong's dictionary (1890), Open Scriptures edition."
      : "English to Hebrew: the BSB translators' own tables. Morphology: the Open Scriptures Hebrew Bible. Entries: Strong's dictionary (1894), Open Scriptures edition.");
  }
  if (x.va) {
    html += sec("Variants", "text", "the SBLGNT apparatus", x.va.map(varHtml).join(""),
      "WH: Westcott and Hort (1881). Treg: Tregelles. NIV: the Greek behind the NIV. RP: Robinson and Pierpont (2005), the Byzantine text, the text type behind the KJV and NKJV. NA28 as the apparatus names it.");
  }
  if (x.kq) {
    html += sec("Ketiv and Qere", "text", "the Westminster Leningrad Codex", x.kq.map((q) => `<p class="var">word ${q.p}${q.h !== own ? ` (Hebrew ${esc(q.h.split(".").slice(1).join(":"))})` : ""}:
      written <span class="rd hbo" lang="hbo">${esc(q.k || "nothing")}</span>, read <span class="rd hbo" lang="hbo">${esc(q.q)}</span></p>`).join(""),
      "Ketiv: what the manuscript writes. Qere: what its marginal note says to read.");
  }
  if (x.lx) {
    html += sec("Septuagint", "text", "Swete, First1KGreek", x.lx.map((l) => `<p class="m-text grc" lang="grc">${esc(l.t)} <span class="note">(${esc(lxxAddr(l.a))})</span></p>`).join(""),
      "Shown only where a strict verse test placed it here. A verse with no Septuagint shown may still have one: not proven is not absent.");
  }
  if (x.x) {
    html += sec("Cross references", "imported", "imported judgment",
      `<ul class="xrefs">${x.x.map(([to, votes]) => `<li><a class="ref" href="${refHash(to)}" data-to="${esc(to)}">${esc(fmtRange(to))}</a><span class="votes">${votes}</span></li>`).join("")}</ul>`,
      "Chosen and voted on by readers of openbible.info. The number is their votes; the twelve with the most are shown.");
  }
  if (x.cl) {
    const seen = new Map();
    for (const [t, n, kind] of x.cl) { const key = `${t}/${n}`; if (!seen.has(key) || kind === "quotes") seen.set(key, [t, n, kind]); }
    html += sec("Studies citing this verse", "study", "a reading", `<ul class="claims">${[...seen.values()].map(([t, n, kind]) => {
      const th = THEMES.find((z) => z.id === t), cl = th?.claims.find((z) => z.n === n);
      return `<li><span class="kind">${kind === "quotes" ? "quotes" : "cites"}</span><a href="#/theme/${t}/claim-${n}">${esc(th?.title ?? t)}: Claim ${n}</a>${cl ? `<br><span class="note">${esc(cl.h)}</span>` : ""}</li>`;
    }).join("")}</ul>`);
  }
  margin.innerHTML = html;
  margin.hidden = false;
  margin.scrollTop = 0;
  document.body.classList.add("has-margin");
}

function wordsTable(x, lang) {
  if (!x.lk) return "";
  const words = (x.o || []).flatMap((o) => o.w || []);
  return `<table class="words"><tbody>${x.lk.map(([s, e, k, strongs, src]) => {
    const w = k >= 0 ? words[k] : null;
    const en = s >= 0 ? esc(x.en.slice(s, e)) : `<span class="none">not in the English</span>`;
    const lemma = w && lang === "grc" ? esc(w[2]) : "";
    return `<tr><td>${en}</td><td class="src ${lang}" lang="${lang}">${esc(src || "")}</td>
      <td class="lem">${lemma}<div class="par" title="${lang === "grc" ? "MorphGNT part of speech and parsing code" : "OSHB morphology code"}">${w ? esc(w[3]) : ""}</div></td>
      <td>${strongs ? `<button class="sbtn" data-s="${esc(strongs)}">${esc(strongs)}</button>` : ""}</td></tr>`;
  }).join("")}</tbody></table>`;
}

function varHtml(v) {
  const rd = (r) => `<span class="rd" lang="grc">${esc(r[0])}</span> <span class="wits">${esc((r[1] || []).join(" "))}</span>`;
  return `<div class="var">${v.s ? `SBLGNT ${rd(v.s)}` : ""}${v.x.map((r) => `<br>against ${rd(r)}`).join("")}<span class="raw">${esc(v.r)}</span></div>`;
}

async function showLexicon(btn) {
  const tr = btn.closest("tr"), open = tr.nextElementSibling;
  if (open?.classList.contains("lexrow")) { open.remove(); btn.classList.remove("on"); return; }
  btn.classList.add("on");
  const num = btn.dataset.s, m = num.match(/^([GH])0*(\d+)/);
  let entry = null;
  if (m) {
    try { const bucket = await load(`data/lex/${m[1]}${Math.floor(+m[2] / 100)}.json`); entry = bucket[num] ?? bucket[m[1] + m[2]]; } catch { entry = null; }
  }
  const row = document.createElement("tr");
  row.className = "lexrow";
  const l = m && m[1] === "G" ? "grc" : "hbo";
  row.innerHTML = `<td colspan="4">${entry ? `<p><span class="lx-lemma ${l}" lang="${l}">${esc(entry.l)}</span>${esc(entry.tr || "")}${entry.pr ? `, ${esc(entry.pr)}` : ""}</p>
    ${entry.d ? `<p>${esc(entry.d)}</p>` : ""}${entry.k ? `<p><em>KJV:</em> ${esc(entry.k)}</p>` : ""}${entry.dv ? `<p class="note">${esc(entry.dv)}</p>` : ""}`
    : `No entry on disk for ${esc(num)}.`}</td>`;
  tr.after(row);
}

margin.addEventListener("click", (e) => {
  if (e.target.closest("[data-close]")) { keepNotes(false); return closeMargin(true); }
  const sb = e.target.closest(".sbtn");
  if (sb) showLexicon(sb);
});

// ============ Previews of a reference ============

let tipFor = null;
const hideTip = () => { tipFor = null; tip.hidden = true; };

async function previewHtml(to) {
  const [x, y] = to.split("-"), p = addrParts(x), q = y ? addrParts(y) : p;
  try {
    const d = await load(`data/ch/${p.b}.${p.c}.json`);
    const end = q.b === p.b && q.c === p.c ? q.v : Infinity;
    const vs = d.v.filter((v) => v.n >= p.v && v.n <= end);
    return `<b>${esc(fmtRange(to))}</b>${vs.slice(0, 4).map((v) => `<sup>${v.n}</sup>${esc(v.en ?? "")}`).join(" ")}${vs.length > 4 || end === Infinity ? " ..." : ""}`;
  } catch { return `<b>${esc(fmtRange(to))}</b>`; }
}

function placeTip(a) {
  const r = a.getBoundingClientRect();
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  const x = Math.min(window.innerWidth - w - 12, Math.max(12, r.left));
  const y = r.bottom + 8 + h > window.innerHeight - 8 ? r.top - h - 8 : r.bottom + 8;
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}

document.addEventListener("mouseover", async (e) => {
  const a = e.target.closest("a.ref[data-to]");
  if (!a || tipFor === a.dataset.to) return;
  tipFor = a.dataset.to;
  const html = await previewHtml(a.dataset.to);
  if (tipFor !== a.dataset.to) return;
  tip.innerHTML = html;
  placeTip(a);
});
document.addEventListener("mouseout", (e) => { if (e.target.closest("a.ref")) hideTip(); });

// ============ Studies ============

function showThemes() {
  current = null;
  document.title = `Studies · ${TITLE}`;
  view.innerHTML = `<section class="themes"><h1>Studies</h1>
    <p class="lede">One theme at a time, read across Matthew, Mark, Luke and John. Each keeps three things apart: what the text says, the strongest readings of it, and where later doctrine reads something in.</p>
    ${THEMES.map((t) => `<a class="tcard" href="#/theme/${t.id}"><h2>${esc(t.title)}</h2><ol>${t.claims.map((c) => `<li>${esc(c.h)}</li>`).join("")}</ol></a>`).join("")
      || `<p class="soon">No study is published in this build.</p>`}</section>`;
}

async function showTheme(id, anchor) {
  const t = THEMES.find((z) => z.id === id);
  if (!t) return notFound();
  if (!(current?.theme === id && document.contains(current.el))) {
    view.innerHTML = `<p class="loading">Opening the study</p>`;
    let src;
    try { src = await load(`data/theme/${id}.md`, "text"); } catch (e) { view.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
    view.innerHTML = `<div class="doc-wrap"><nav class="toc" aria-label="Contents"></nav><article class="doc">${md(src)}
      <p class="doc-honest">Shown exactly as written. Scripture quotations are checked against the text on disk; what it says
      about traditions and scholars is from its writers' memory, as it says where it matters.</p></article></div>`;
    const doc = $(".doc", view);
    decorateDoc(doc, t);
    linkifyEl(doc);
    buildToc($(".toc", view), doc, id);
    current = { theme: id, el: $(".doc-wrap", view) };
    document.title = `${t.title} · ${TITLE}`;
  }
  const target = anchor && document.getElementById(anchor);
  if (target) target.scrollIntoView({ block: "start" });
  else window.scrollTo(0, 0);
}

const slug = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "").slice(0, 60);

function decorateDoc(doc, t) {
  $$("h2, h3, h4", doc).forEach((h) => {
    const text = h.textContent;
    let m;
    if ((m = text.match(/^Claim (\d+)\./))) {
      h.id = `claim-${m[1]}`;
      const cl = t.claims.find((z) => z.n === +m[1]);
      if (cl?.m.length) h.insertAdjacentHTML("beforeend", `<span class="cl-marks">${cl.m.map((x) => `<span class="chip mark-${esc(x)}">${esc(x)}</span>`).join("")}</span>`);
    } else if ((m = text.match(/^Part (\d+)\./))) h.id = `part-${m[1]}`;
    else h.id = slug(text);
  });
  // A paragraph that opens with a label in capitals (TEXT. READS IN. CONFIDENCE.) gets the label set as a rubric.
  $$("p", doc).forEach((p) => {
    const n = p.firstChild;
    if (n?.nodeType !== 3) return;
    const m = n.nodeValue.match(/^([A-Z][A-Z ]{2,})\.\s/);
    if (!m) return;
    const lead = document.createElement("span");
    lead.className = "lead";
    lead.textContent = m[1] + ".";
    n.nodeValue = n.nodeValue.slice(m[1].length + 1);
    p.prepend(lead);
  });
}

function buildToc(nav, doc, id) {
  nav.innerHTML = $$("h2, h3", doc).map((h) => {
    const label = h.tagName === "H3" ? h.firstChild?.textContent ?? h.textContent : h.textContent;
    return `<a class="${h.tagName.toLowerCase()}" href="#/theme/${id}/${h.id}">${esc(label.replace(/^(Claim \d+)\.\s.*$/, "$1"))}</a>`;
  }).join("");
}

// ============ Markdown (enough for the study documents) ============

const LIST = /^(\s*)([-*+]|\d+[.)])\s+/;

function md(src) {
  const lines = src.replace(/\r\n?/g, "\n").split("\n");
  const out = [];
  let para = [];
  const flush = () => { if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; } };
  for (let i = 0; i < lines.length;) {
    const l = lines[i];
    let m;
    if (!l.trim()) { flush(); i++; continue; }
    if ((m = l.match(/^(#{1,6})\s+(.*)$/))) { flush(); out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); i++; continue; }
    if (/^```/.test(l)) {
      flush();
      const buf = [];
      for (i++; i < lines.length && !/^```/.test(lines[i]); i++) buf.push(lines[i]);
      i++;
      out.push(`<pre><code>${esc(buf.join("\n"))}</code></pre>`);
      continue;
    }
    if (/^\s*\|/.test(l)) { flush(); const buf = []; while (i < lines.length && /^\s*\|/.test(lines[i])) buf.push(lines[i++]); out.push(table(buf)); continue; }
    if (/^>\s?/.test(l)) { flush(); const buf = []; while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, "")); out.push(`<blockquote>${md(buf.join("\n"))}</blockquote>`); continue; }
    if (LIST.test(l)) {
      flush();
      const buf = [];
      while (i < lines.length && (LIST.test(lines[i]) || (buf.length && /^\s+\S/.test(lines[i])))) buf.push(lines[i++]);
      out.push(list(buf));
      continue;
    }
    if (/^(-{3,}|\*{3,})\s*$/.test(l)) { flush(); out.push("<hr>"); i++; continue; }
    para.push(l.trim());
    i++;
  }
  flush();
  return out.join("\n");
}

function list(lines) {
  const items = [];
  for (const raw of lines) {
    const m = raw.match(LIST);
    if (m) items.push({ ind: m[1].replace(/\t/g, "  ").length, tag: /\d/.test(m[2]) ? "ol" : "ul", text: raw.slice(m[0].length) });
    else if (items.length) items[items.length - 1].text += " " + raw.trim();
  }
  let i = 0;
  const render = (ind) => {
    const tag = items[i].tag;
    let h = `<${tag}>`;
    while (i < items.length && items[i].ind >= ind) {
      if (items[i].ind > ind) { h = h.replace(/<\/li>$/, "") + render(items[i].ind) + "</li>"; continue; }
      h += `<li>${inline(items[i].text)}</li>`;
      i++;
    }
    return h + `</${tag}>`;
  };
  let h = "";
  while (i < items.length) h += render(items[i].ind);
  return h;
}

function table(rows) {
  const cells = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  const body = rows.slice(1).filter((r) => !/^\s*\|?\s*:?-{2,}/.test(r));
  return `<table><thead><tr>${cells(rows[0]).map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead>
    <tbody>${body.map((r) => `<tr>${cells(r).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

function inline(s) {
  const codes = [];
  s = s.replace(/`([^`]+)`/g, (_, c) => { codes.push(c); return `\u0000${codes.length - 1}\u0000`; });
  s = esc(s);
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, t, u) => (/^(https?:|#)/.test(u) ? `<a href="${u}">${t}</a>` : t));
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?!\w)/g, "$1<em>$2</em>");
  s = s.replace(/(^|[^\w])_([^_\s][^_]*?)_(?!\w)/g, "$1<em>$2</em>");
  return s.replace(/\u0000(\d+)\u0000/g, (_, n) => `<code>${esc(codes[+n])}</code>`);
}

// ============ Sources ============

async function showSources() {
  current = null;
  document.title = `Sources · ${TITLE}`;
  let src;
  try { src = await load("data/sources.json"); } catch (e) { view.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
  const n = MANIFEST.themes.length;
  view.innerHTML = `<section class="sources"><h1>Sources</h1>
    <p class="lede">Every text and reference work this site shows, with its license. This build: ${MANIFEST.chapters} chapters${n ? ` and ${n} ${n > 1 ? "studies" : "study"}` : ", texts only"}.</p>
    <p class="lede">The data this site serves that is derived from MorphGNT (CC BY-SA 3.0), the First1KGreek Septuagint (CC BY-SA 4.0) and the Open Scriptures edition of Strong's (CC BY-SA) is shared under those same licenses. The other texts are public domain or CC BY 4.0, as listed with each.</p>
    ${src.map((s) => `<div class="src-item"><h2>${esc(s.name)}</h2><div class="lic">${esc(s.license)}</div>
      ${s.attribution ? `<p>${esc(s.attribution)}</p>` : ""}${s.license_note ? `<p>${esc(s.license_note)}</p>` : ""}
      ${s.source && /^https?:/.test(s.source) ? `<p><a href="${esc(s.source)}">${esc(s.source)}</a></p>` : s.source ? `<p>${esc(s.source)}</p>` : ""}</div>`).join("")}
    <div class="floor" style="margin-top:2rem"><h2>The rules this site keeps</h2><ol class="rules">
      <li>Every scripture quotation in a study is copied from the text and checked against it by a program.</li>
      <li>Every statement that is not the text says what it is: a reading, or a place where later doctrine reads something in, with its confidence.</li>
      <li>Nothing is overwritten. A correction keeps its reason.</li>
      <li>The site's code never writes interpretation. It copies the texts and other people's labeled work, checks quotations, and shows the studies as written. The studies themselves are drafted by an AI, Claude.</li>
    </ol></div></section>`;
}

// ============ Keys and the passage box ============

document.addEventListener("keydown", (e) => {
  if (e.target.closest("input, textarea")) return;
  if (e.key === "Escape" && !margin.hidden) { keepNotes(false); return closeMargin(true); }
  if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && current?.b && document.contains(current.el)) {
    const n = neighbor(BY_ID[current.b], current.c, e.key === "ArrowLeft" ? -1 : 1);
    if (n) location.hash = readHash(n.b, n.c);
  }
});

$("#goto").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = $("#goto-input"), r = parseRef(input.value);
  if (!r) { input.setCustomValidity("Try a reference like John 3:16"); input.reportValidity(); return; }
  input.blur();
  location.hash = readHash(r.b, r.c, r.v);
});
$("#goto-input").addEventListener("input", (e) => e.target.setCustomValidity(""));

boot();
