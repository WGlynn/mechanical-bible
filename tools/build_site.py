#!/usr/bin/env python
"""Build the frontend (PROTOCOL.md section 11) into site/: the static app from frontend/ plus data/ computed from cells.

Usage (from anywhere; always with -I):
  python -I tools/build_site.py                      scope study (texts, imported works and the theme documents)
  python -I tools/build_site.py --scope public       texts and imported works only, no theme documents
  python -I tools/build_site.py --verify [--scope S]  rebuild into a temporary folder and compare with site/, byte for byte
  python -I tools/build_site.py --out DIR            write somewhere other than site/

The site is a view (PROTOCOL.md section 5): computed only from cells and documents already in a ledger, with no ledger
line of its own. It copies, it never composes (rule 4): every string it shows is a field of a cell, a theme document as
written, or a fixed label. The one computation is where each word cell sits inside its verse's text (character
offsets), found by searching the verse for the word in order; a verse where any word is not found gets no offsets.

Locks (section 4). Only public cells, and with --scope study the study cells, can be exported. A cell with any other
scope (curriculum, licensed, or one this script does not know) stops the build with exit 2 and nothing is written.

Output: site/index.html, app.js, style.css (copied from frontend/), and site/data/:
  books.json      the 66 books (id, name, testament, aliases, verses per chapter)
  ch/<Book>.<C>.json   one chapter: root (sha256 of the chapter's sorted verse cell ids, every witness), then every
                  verse with its BSB text, Greek or Hebrew, Septuagint where placed, words,
                  English to original links, variants, Ketiv/Qere, cross references, and (study) the claims citing it
  lex/<G|H><n>.json    Strong's entries, numbers n*100 to n*100+99
  sources.json    every witness used: name, license, attribution, source
  themes.json, theme/<id>.md   (study only) each theme whose claim cells exist, and its document as written
  manifest.json   scope, counts, and the sha256 of every other file in site/
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELLS = os.path.join(ROOT, "texts", "cells")
FRONTEND = os.path.join(ROOT, "frontend")
XREF_PER_VERSE = 12
WEB_FILES = (".html", ".css", ".js", ".svg", ".png", ".ico", ".woff2", ".webmanifest", ".txt")
ELISION = ("’", "ʼ")  # MorphGNT writes U+2019 where the SBLGNT verse cells have U+02BC (CELLS.md 14)

WITNESS_FILES = ["bsb", "sblgnt", "sblgnt-apparatus", "wlc", "lxx-first1kgreek", "morphgnt", "oshb-morph",
                 "bsb-tables", "openbible-xref", "strongs-greek", "strongs-hebrew"]
# Witnesses with no scope field of their own take it from their license (PROTOCOL.md section 4).
OPEN_LICENSE = ("public domain", "cc by")


class LockError(Exception):
    pass


def jdump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def jsonl(name):
    with open(os.path.join(CELLS, name), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def addr(a):
    b, c, v = a.split(".")
    return b, int(c), int(v)


class Locks:
    def __init__(self, scope):
        self.allowed = {"public"} if scope == "public" else {"public", "study"}
        self.counts = collections.Counter()

    def check(self, cell, inherited=None):
        s = cell.get("scope", inherited)
        if s not in self.allowed:
            raise LockError(f"cell {cell.get('id', '?')[:16]} (kind {cell.get('kind')}) has scope {s!r}; "
                            f"this build exports only {sorted(self.allowed)}")
        self.counts[s] += 1


def witness_scope(w):
    if "scope" in w:
        return w["scope"]
    lic = (w.get("license") or "").lower()
    return "public" if lic.startswith(OPEN_LICENSE) else None


def load_witnesses(locks):
    out, scopes = [], {}
    for name in WITNESS_FILES:
        w = json.load(open(os.path.join(CELLS, f"witness-{name}.json"), encoding="utf-8"))
        s = witness_scope(w)
        locks.check(w, s)
        scopes[name] = s
        out.append({k: w.get(k) for k in ("witness", "name", "license", "attribution", "source", "license_note")
                    if w.get(k)})
    return out, scopes


def offsets(text, words):
    """Character offsets of each word in text, searched in order. None if any word is not found."""
    out, cur = [], 0
    for w in words:
        i = text.find(w, cur)
        if i < 0:
            return None
        out.append((i, i + len(w)))
        cur = i + len(w)
    return out


def hebrew_strongs(lemma):
    nums = re.findall(r"\d+", lemma or "")
    return f"H{nums[-1]}" if nums else None


def build(scope, out):
    locks = Locks(scope)
    books = json.load(open(os.path.join(ROOT, "texts", "books.json"), encoding="utf-8"))["books"]
    witnesses, wscope = load_witnesses(locks)
    book_order = {b["id"]: b["order"] for b in books}

    verses = collections.defaultdict(dict)  # (book, ch) -> v -> record
    chap_ids = collections.defaultdict(list)  # (book, ch) -> verse cell ids, for the chapter root

    def note_id(a, cid):
        b, c, _ = addr(a)
        chap_ids[(b, c)].append(cid)

    def rec(a):
        b, c, v = addr(a)
        return verses[(b, c)].setdefault(v, {"n": v})

    for cell in jsonl("verses-bsb.jsonl"):
        locks.check(cell, wscope["bsb"])
        note_id(cell["address"], cell["id"])
        r = rec(cell["address"])
        r["en"] = cell["text"]
        if cell.get("empty"):
            r["e"] = True
    greek_text = {}
    for cell in jsonl("verses-sblgnt.jsonl"):
        locks.check(cell, wscope["sblgnt"])
        note_id(cell["address"], cell["id"])
        rec(cell["address"])["o"] = [{"a": cell["address"], "t": cell["text"]}]
        greek_text[cell["address"]] = cell["text"]
    heb_entry = {}  # heb_address -> (english address, entry)
    for cell in jsonl("verses-wlc.jsonl"):
        locks.check(cell, wscope["wlc"])
        if not cell.get("address"):
            continue  # unmapped by rule (Job 6); verse.py says so too
        note_id(cell["address"], cell["id"])
        e = {"a": cell["heb_address"], "t": cell["text"]}
        rec(cell["address"]).setdefault("o", []).append(e)
        heb_entry[cell["heb_address"]] = (cell["address"], e)
    for cell in jsonl("verses-lxx-first1kgreek.jsonl"):
        locks.check(cell, wscope["lxx-first1kgreek"])
        if cell.get("address"):
            rec(cell["address"]).setdefault("lx", []).append({"a": cell["lxx_address"], "t": cell["text"]})

    # Words. A word's index k counts across all original-language entries of its English verse, in order.
    word_key = {}  # word cell id -> (english address, k)
    lemma_strongs = {}
    for cell in jsonl("greek-lemma-strongs.jsonl"):
        locks.check(cell, wscope["morphgnt"])
        if cell.get("status") == "linked":
            lemma_strongs[cell["key"]] = cell["strongs"]
    greek_words = collections.defaultdict(list)
    for cell in jsonl("words-morphgnt.jsonl"):
        locks.check(cell, wscope["morphgnt"])
        greek_words[cell["address"]].append(cell)
    for a, ws in greek_words.items():
        ws.sort(key=lambda c: c["position"])
        text = greek_text.get(a)
        offs = offsets(text, [w["text"].replace(*ELISION) for w in ws]) if text else None
        if offs is None:
            continue
        entry = rec(a)["o"][0]
        entry["w"] = [[s, e, w["lemma"], f"{w['pos']} {w['parsing']}", lemma_strongs.get(w["lemma"])]
                      for (s, e), w in zip(offs, ws)]
        for k, w in enumerate(ws):
            word_key[w["id"]] = (a, k)
    heb_words = collections.defaultdict(list)
    for cell in jsonl("words-oshb.jsonl"):
        locks.check(cell, wscope["oshb-morph"])
        heb_words[cell["heb_address"]].append(cell)
    by_english = collections.defaultdict(list)
    for ha, ws in heb_words.items():
        if ha in heb_entry:
            by_english[heb_entry[ha][0]].append(ha)
    for a, has in by_english.items():
        r = rec(a)
        k = 0
        for e in r["o"]:  # entries in file order; words numbered across them
            ws = sorted(heb_words.get(e["a"], []), key=lambda c: c["position"])
            offs = offsets(e["t"], [w["text"].replace("/", "") for w in ws]) if ws else None
            if offs is None:
                k = None
                break
            e["w"] = [[s, t, w["lemma"], w["morph"], hebrew_strongs(w["lemma"])] for (s, t), w in zip(offs, ws)]
            for w in ws:
                word_key[w["id"]] = (a, k)
                k += 1
        if k is None:
            for e in r["o"]:
                e.pop("w", None)

    # English to original links (the BSB translators' tables).
    links = collections.defaultdict(list)
    for cell in jsonl("links-bsb-tables.jsonl"):
        locks.check(cell, wscope["bsb-tables"])
        span = cell.get("span") or [-1, -1]
        wk = word_key.get(cell.get("word"))
        k = wk[1] if wk and wk[0] == cell["address"] else -1
        links[cell["address"]].append((cell["bsb_sort"], [span[0], span[1], k, cell.get("strongs"),
                                                          cell.get("source_word")]))
    for a, ls in links.items():
        ls.sort(key=lambda x: x[0])
        rec(a)["lk"] = [x[1] for x in ls]

    for cell in jsonl("variants-sblgnt.jsonl"):
        locks.check(cell, wscope["sblgnt-apparatus"])
        sr = cell.get("sblgnt_reading") or {}
        rec(cell["address"]).setdefault("va", []).append({
            "u": cell["unit"], "m": cell["marker"], "r": cell["raw"].strip(), "g": bool(cell.get("regular")),
            "s": [sr.get("text"), sr.get("witnesses")] if sr else None,
            "x": [[o.get("text"), o.get("witnesses")] for o in cell.get("other_readings") or []]})
    for cell in jsonl("qere-wlc.jsonl"):
        locks.check(cell, wscope["wlc"])
        if cell.get("address"):
            rec(cell["address"]).setdefault("kq", []).append(
                {"h": cell["heb_address"], "p": cell["position"], "k": cell.get("ketiv"), "q": cell["qere"]})

    xr = collections.defaultdict(list)
    for cell in jsonl("xref-openbible.jsonl"):
        locks.check(cell, wscope["openbible-xref"])
        if cell["votes"] > 0:
            xr[cell["from"]].append((cell["votes"], cell["to"]))
    for a, xs in xr.items():
        xs.sort(key=lambda x: (-x[0], x[1]))
        rec(a)["x"] = [[t, v] for v, t in xs[:XREF_PER_VERSE]]

    themes = []
    if scope == "study":
        themes = load_themes(locks, rec)

    # Write.
    data = os.path.join(out, "data")
    os.makedirs(os.path.join(data, "ch"))
    os.makedirs(os.path.join(data, "lex"))
    write = lambda rel, obj: open(os.path.join(data, rel), "w", encoding="utf-8", newline="").write(jdump(obj))
    write("books.json", [{"id": b["id"], "name": b["name"], "t": b["testament"], "aliases": b["aliases"],
                          "vpc": b["verses_per_chapter"]} for b in books])
    nch = 0
    for (b, c), vs in sorted(verses.items(), key=lambda kv: (book_order[kv[0][0]], kv[0][1])):
        root = hashlib.sha256("\n".join(sorted(chap_ids[(b, c)])).encode("utf-8")).hexdigest()
        write(os.path.join("ch", f"{b}.{c}.json"), {"b": b, "c": c, "root": root, "v": [vs[v] for v in sorted(vs)]})
        nch += 1
    buckets = collections.defaultdict(dict)
    for name, prefix in (("lexicon-strongs-greek.jsonl", "G"), ("lexicon-strongs-hebrew.jsonl", "H")):
        for cell in jsonl(name):
            locks.check(cell, wscope["strongs-greek" if prefix == "G" else "strongs-hebrew"])
            n = int(re.sub(r"\D", "", cell["number"]))
            buckets[f"{prefix}{n // 100}"][cell["number"]] = {
                k2: cell.get(k) for k, k2 in (("lemma", "l"), ("transliteration", "tr"), ("pronunciation", "pr"),
                                              ("definition", "d"), ("kjv_definition", "k"), ("derivation", "dv"))
                if cell.get(k)}
    for key, entries in buckets.items():
        write(os.path.join("lex", f"{key}.json"), entries)
    write("sources.json", witnesses)
    if scope == "study":
        os.makedirs(os.path.join(data, "theme"))
        for t in themes:
            shutil.copyfile(t.pop("_path"), os.path.join(data, "theme", f"{t['id']}.md"))
        write("themes.json", themes)
    for name in sorted(os.listdir(FRONTEND)):  # web files only: notes such as DESIGN-PROMPT.md never ship
        src = os.path.join(FRONTEND, name)
        if os.path.isfile(src) and name.lower().endswith(WEB_FILES):
            shutil.copyfile(src, os.path.join(out, name))
    files = {}
    for dp, _, fns in os.walk(out):
        for fn in fns:
            p = os.path.join(dp, fn)
            files[os.path.relpath(p, out).replace(os.sep, "/")] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    open(os.path.join(out, "manifest.json"), "w", encoding="utf-8", newline="").write(jdump(
        {"scope": scope, "chapters": nch, "themes": [t["id"] for t in themes],
         "cells_exported_by_scope": dict(locks.counts), "files": dict(sorted(files.items()))}))
    return nch, len(themes), locks.counts


def load_themes(locks, rec):
    themes = []
    tdir = os.path.join(ROOT, "themes")
    for tid in sorted(os.listdir(tdir)):
        cdir = os.path.join(tdir, tid, "cells")
        if not os.path.exists(os.path.join(cdir, "document.json")):
            continue  # a theme enters the site only once its claim cells exist (run P1 and the gate)
        doc = json.load(open(os.path.join(cdir, "document.json"), encoding="utf-8"))
        locks.check(doc)
        path = os.path.join(ROOT, doc["path"])
        if hashlib.sha256(open(path, "rb").read()).hexdigest() != doc["sha256"]:
            raise LockError(f"{doc['path']} is not the bytes of its live document cell; rebuild its claim cells first")
        claims, by_id = [], {}
        for c in jsonl_path(os.path.join(cdir, "claims.jsonl")):
            locks.check(c)
            head = re.sub(r"^#+\s*Claim\s+\d+\.\s*", "", c["heading"])
            marks = sorted({m.lower() for x in c.get("confidence", []) for m in x.get("marks", [])})
            claims.append({"n": int(c["number"]), "h": head, "m": marks})
            by_id[c["id"]] = int(c["number"])
        seen = set()
        for e in jsonl_path(os.path.join(cdir, "graph.jsonl")):
            locks.check(e)
            if e.get("element") != "edge" or e.get("kind") not in ("quotes", "cites"):
                continue
            cid = e["members"][0]  # a hyperedge: the claim, then every verse it quotes or cites
            for a in e["members"][1:]:
                if cid in by_id and re.match(r"^[1-3]?[A-Za-z]+\.\d+\.\d+$", a) and (a, cid, e["kind"]) not in seen:
                    seen.add((a, cid, e["kind"]))
                    rec(a).setdefault("cl", []).append([tid, by_id[cid], e["kind"]])
        title = open(path, encoding="utf-8").readline().lstrip("# ").strip()
        themes.append({"id": tid, "title": title, "claims": claims, "doc": doc.get("id"), "_path": path})
    return themes


def jsonl_path(p):
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--scope", choices=["public", "study"], default="study")
    ap.add_argument("--out", default=os.path.join(ROOT, "site"))
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="site-build-")
    target = os.path.join(tmp, "site")
    try:
        nch, nth, counts = build(a.scope, target)
    except LockError as e:
        shutil.rmtree(tmp, ignore_errors=True)
        print("LOCK:", e)
        sys.exit(2)
    if a.verify:
        mine = json.load(open(os.path.join(target, "manifest.json"), encoding="utf-8"))
        try:
            theirs = json.load(open(os.path.join(a.out, "manifest.json"), encoding="utf-8"))
        except FileNotFoundError:
            print("verify: MISMATCH (no manifest in", a.out + ")")
            sys.exit(1)
        same = mine == theirs and all(
            open(os.path.join(a.out, f), "rb").read() == open(os.path.join(target, f), "rb").read()
            for f in mine["files"])
        shutil.rmtree(tmp, ignore_errors=True)
        print("verify:", "match" if same else "MISMATCH", f"({a.out}, scope {mine['scope']})")
        sys.exit(0 if same else 1)
    if os.path.exists(a.out):
        shutil.rmtree(a.out)
    shutil.move(target, a.out)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"site written: {a.out} (scope {a.scope}; {nch} chapters; {nth} themes; cells by scope {dict(counts)})")


if __name__ == "__main__":
    main()
