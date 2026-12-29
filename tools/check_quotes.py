#!/usr/bin/env python
"""Check a study document's scripture quotations and references against the BSB files on disk.
Usage: python -I check_quotes.py <file.md> [...]

Line 1 (same format as v1): for each double-quoted string of 3+ words, normalize quotes/whitespace and look for it as
a substring of the concatenated BSB text, now the whole Bible (66 books, texts/books.json; v1 used the four Gospels).
Reports matched / unmatched counts, counts em/en dashes in the whole file, and checks UTF-8 decoding and the three
closing headers.
Line 2 (new): every scripture reference that names one of the 66 books (Matthew 13:1, Matt 13:1-9, Matt 13:53-14:2,
Luke 1:48, 1:50, Mark 8:12; 8:38, Matt 5:3, 10, one-chapter books as Jude 14) must resolve to verses that exist in
the BSB's numbering per books.json: chapter in range, verse in range, range start before range end. A run of
references continues the book across "," and ";" (and across a short parenthetical before a chapter:verse), not across
a bare "and", which in prose often switches to another book. A bare 17:21 with
no book named in the same run of references is counted but not checked (in the text files the book is the file's
own; clock times also look like this). Books outside the 66 (Sirach 24:8, 1 Enoch 37:1, 4 Ezra 13:3, Psalms of
Solomon 17:21) are not recognized as references. Then the UNMATCHED quotations and the UNRESOLVED references are listed.

Run D (opt-in; with no "--" flag the output above is unchanged, byte for byte):
  check_quotes.py --locate [--near=line|nearest] <file.md> [...]
  check_quotes.py --index [--verify] [--near=line|nearest] <theme folder>
--locate takes the quotations of line 1 (same pattern, same 3-word filter) and finds, with tools/locate.py, every
verse where each occurs in the verse cells of texts/cells/ (CELLS.md). The quotation gets Unicode NFC, then this
checker's straightening (curly quotes made straight, whitespace collapsed). One with a Greek letter is searched in
the SBLGNT cells, one with a Hebrew letter (and no Greek) in the wlc cells (run B2), any other in the BSB cells. A
match may run across consecutive verses, across a chapter boundary too, but not from one book into the next. Each
quotation gets one verdict:
  IN-CITED   found, and one occurrence (its first to last verse) lies wholly inside a nearby reference or range;
  ELSEWHERE  found, but no occurrence lies wholly inside any nearby reference;
  NO-REF     found, but no reference is near it;
  NOT-FOUND  not in the witness searched (expected: from-memory sources, labels, paraphrase, ellipsis, and the
             strings the pattern catches between two quotations).
References. Two kinds, both parsed by line 2's own patterns: the references line 2 resolves (a book of the 66 named),
and the bare chapter:verse strings line 2 counts (its BARE pattern, outside its runs), with line 2's range ending
read after them (13:29-30). A bare one names no book, so it is compared on chapter and verse only, in whatever book
the quotation was found: the check proves the verse number, not the book. Counts show how many IN-CITED rest on a
bare reference alone. A bare string followed by a colon (BSB 3:13: "...") is not one; line 2 skips it too.
Near. A "line" is one line of the file; in these documents a paragraph, a list item, a table row and a heading are
each one line. A "run" is a reference with the references that continue it (Matthew 3:2; 4:17; 10:7 is one run;
bare ones joined by "," or ";" also make one run).
  line (default): every reference on the line or lines the quotation occupies.
  nearest: on those lines, the last run that ends before the quotation, the first run that starts after it, and
           any run inside it. Stricter; it calls a quotation ELSEWHERE when the paragraph cites its verse only
           further away. The two differ only in IN-CITED against ELSEWHERE; NO-REF is the same under both.
Output: per file, one count line, then one line per quotation: line number, verdict, the first 100 characters as
normalized, how many occurrences and up to 6 of them, and up to 8 nearby references ("(no book)" marks a bare one);
occurrences and references that match each other come first, marked *. A last line totals several files.
"matched in the BSB by line 1 but not located" counts quotations line 1 matches that the locator does not find
(only a match from one book into the next could do that).
--index writes <theme folder>/index.json (generated, never edited by hand) for every .md file directly in the
folder: each file's sha256, verdict counts, references in document order (line number; book-named ones with their
from and to addresses and whether they resolve; bare ones marked bare) and quotations (line, normalized text,
witness searched, verdict, nearby references as positions in that list, and every occurrence as the list of verse
addresses it covers); "cells" maps each address in any occurrence to its verse cell id, per witness; plus the near
rule, the witness ids it was built from and an id by the CELLS.md id rule. Layout: one reference, quotation or
cell per line (CELLS.md section 10). Hebrew (run B3): when a quotation of the theme is searched in the wlc cells,
"witnesses" also records the wlc witness id and "cells" has a "wlc" table; a wlc occurrence lists Hebrew addresses
(heb_address, the key of a wlc cell), and that table maps each to its cell id. A theme with no such quotation gets
neither, so its index is byte for byte what it was before run B3. Deterministic: two builds are byte-identical.
--index --verify recomputes it
and compares bytes; exit 0 on a match, 1 on a mismatch (it names each file whose bytes or results changed, or a
changed witness), 2 on bad arguments. Any edit to a .md file in the folder, STATUS.md included, is a mismatch
until the index is rebuilt.
"""
import sys, os, re, io, json
sys.stdout.reconfigure(encoding="utf-8")
TEXTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "texts")
with io.open(os.path.join(TEXTS, "books.json"), encoding="utf-8") as f:
    CANON = json.load(f)["books"]
def norm(s):
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", " ", s).strip()
bsb = ""
for b in CANON:
    with io.open(os.path.join(TEXTS, b["file"]), encoding="utf-8") as f:
        bsb += " ".join(line.split("\t", 1)[1] if "\t" in line else line for line in f.read().splitlines()) + " "
bsb_n = norm(bsb)
HEADERS = ["## Where this lens reads doctrine into the text", "## What following the kingdom looks like on this reading", "## Sources from memory, not on disk"]

# ============ references ============
ALIAS = {}
for b in CANON:
    for a in set(b["aliases"] + [b["bsb_label"]]):
        ALIAS[re.sub(r"\s+", "", a)] = b
def alt(names):
    return "|".join(r"\s*".join(map(re.escape, re.findall(r"\d+|[A-Za-z]+", n))) for n in sorted(names, key=len, reverse=True))
numbered = [a for b in CANON for a in b["aliases"] + [b["bsb_label"]] if re.match(r"^(\d|I{1,3} )", a)]
plain = [a for b in CANON for a in b["aliases"] + [b["bsb_label"]] if a not in numbered]
# A plain name right after a number is a different book (4 Ezra, 2 Baruch), so it is not taken.
BOOK = rf"(?<![\w])(?:(?P<num>{alt(set(numbered))})|(?<!\d\s)(?<!\d)(?P<plain>{alt(set(plain))}))\.?\s+"
RANGE = r"(?:\s*[-\u2013]\s*(?P<e1>\d+)(?::(?P<e2>\d+))?[ab]?)?"
HEAD = re.compile(BOOK + r"(?:(?P<c>\d+):(?P<v>\d+)[ab]?" + RANGE + r"|(?P<sv>\d+)[ab]?(?:\s*[-\u2013]\s*(?P<se>\d+)[ab]?)?)(?![\d:])")
PAREN = r"(?:\s*\([^():\n]{0,60}\))?"
NEXT_CV = re.compile(PAREN + r"\s*[,;]\s*(?:and\s+)?(?P<c>\d+):(?P<v>\d+)[ab]?" + RANGE + r"(?![\d:])")
NEXT_V = re.compile(r"\s*,\s*(?P<v>\d+)[ab]?(?:\s*[-\u2013]\s*(?P<e1>\d+)[ab]?)?(?![\d:])(?!\s*[A-Z])")
BARE = re.compile(r"(?<![\w:.])\d+:\d+(?![\d:])")

def verse_ok(b, c, v):
    return 1 <= c <= b["chapters"] and 1 <= v <= b["verses_per_chapter"][c - 1]

def check(b, start, end):
    """Returns None if the reference resolves, else the reason."""
    for c, v in (start, end):
        if not 1 <= c <= b["chapters"]:
            return f"{b['name']} has {b['chapters']} chapter(s)"
        if not verse_ok(b, c, v):
            return f"{b['name']} {c} has {b['verses_per_chapter'][c - 1]} verses"
    if end < start:
        return "range ends before it starts"
    return None

def fmt(b, s, e):
    if s == e:
        return f"{b['name']} {s[0]}:{s[1]}"
    return f"{b['name']} {s[0]}:{s[1]}-" + (f"{e[1]}" if s[0] == e[0] else f"{e[0]}:{e[1]}")

def references(text, where=None):
    refs, spans = [], []
    for m in HEAD.finditer(text):
        name = re.sub(r"\s+", "", m.group("num") or m.group("plain"))
        b = ALIAS[name]
        if m.group("c") is not None:
            c = int(m.group("c")); start = (c, int(m.group("v")))
            e1, e2 = m.group("e1"), m.group("e2")
            end = start if e1 is None else ((c, int(e1)) if e2 is None else (int(e1), int(e2)))
        elif b["chapters"] == 1:
            c = 1; start = (1, int(m.group("sv"))); end = (1, int(m.group("se") or m.group("sv")))
        else:
            continue  # a chapter-only mention (Matthew 13) is not a verse reference
        refs.append((fmt(b, start, end), b, start, end))
        if where is not None:  # run D: the run number and the span of each reference
            where.append((len(spans), m.start(), m.end()))
        c = end[0]
        pos = m.end()
        while True:
            n = NEXT_CV.match(text, pos)
            if n:
                c = int(n.group("c")); s = (c, int(n.group("v")))
                e1, e2 = n.group("e1"), n.group("e2")
                e = s if e1 is None else ((c, int(e1)) if e2 is None else (int(e1), int(e2)))
            else:
                n = NEXT_V.match(text, pos)
                if not n:
                    break
                s = (c, int(n.group("v"))); e = (c, int(n.group("e1") or n.group("v")))
            refs.append((fmt(b, s, e), b, s, e))
            if where is not None:
                where.append((len(spans), n.start(), n.end()))
            c = e[0]
            pos = n.end()
        spans.append((m.start(), pos))
    bare = sum(1 for m in BARE.finditer(text) if not any(a <= m.start() < z for a, z in spans))
    return refs, bare

# ============ run D: --locate and --index (opt-in; without a -- flag the default loop below runs as before) ============
QUOTE = r"[\"“]([^\"“”]{3,}?)[\"”]"  # the default loop's quotation pattern, unchanged
VERDICTS = ("IN-CITED", "ELSEWHERE", "NO-REF", "NOT-FOUND")
NEARS = ("line", "nearest")
NEAR_DEFAULT = "line"
BARE_REFS = True  # line 2's bare chapter:verse strings count as references with no book, compared on chapter:verse
BARE_JOIN = re.compile(r"\s*[,;]\s*(?:and\s+)?")  # what may stand between two bare references of one run
BARE_RANGE = re.compile(RANGE)  # line 2's range ending, read after a bare chapter:verse (13:29-30)
SHOW, SHOW_NEAR = 6, 8
HEBREW = "wlc"  # tools/locate.py's HEBREW: the witness a quotation with a Hebrew letter is searched in (run B2)


def load_locator():
    import importlib.util  # by path, so -I (which drops the script folder from sys.path) still works
    spec = importlib.util.spec_from_file_location("locate", os.path.join(os.path.dirname(os.path.abspath(__file__)), "locate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Locator(norm)


def inside_ref(h, ref):
    label, b, s, e, line = ref
    return (b is None or b["id"] == h.book) and s <= h.first and h.last <= e


def analyse(text, loc, how):
    """Quotations as line 1 finds them, each with its occurrences, nearby references and verdict; and the references.
    A reference is (label, book, start, end, line); book None is a bare chapter:verse."""
    from bisect import bisect_left
    nl = [m.start() for m in re.finditer("\n", text)]
    line_of = lambda p: bisect_left(nl, p) + 1
    where = []
    named, bare = references(text, where)
    groups = {}
    for ref, (r, a, z) in zip(named, where):
        groups.setdefault(r, []).append((a, z, ref))
    runs = [groups[r] for r in sorted(groups)]
    if BARE_REFS:  # exactly the strings line 2 counts as bare: BARE matches starting outside every named run
        spans = [(v[0][0], v[-1][1]) for v in runs]
        last, n = None, 0
        for m in BARE.finditer(text):
            if any(a <= m.start() < z for a, z in spans):
                continue
            n += 1
            c, v = map(int, m.group(0).split(":"))
            r = BARE_RANGE.match(text, m.end())
            e1, e2 = r.group("e1"), r.group("e2")
            end = (c, v) if e1 is None else ((c, int(e1)) if e2 is None else (int(e1), int(e2)))
            member = (m.start(), r.end(), (text[m.start():r.end()], None, (c, v), end))
            if last is not None and BARE_JOIN.fullmatch(text, last[-1][1], m.start()):
                last.append(member)
            else:
                last = [member]
                runs.append(last)
        assert n == bare, (n, bare)
    runs.sort(key=lambda v: v[0][0])
    reflist, run_list = [], []
    for v in runs:
        idx = []
        for a, z, ref in v:
            reflist.append(ref + (line_of(a),))
            idx.append(len(reflist) - 1)
        run_list.append((v[0][0], v[-1][1], line_of(v[0][0]), idx))
    items = []
    for m in re.finditer(QUOTE, text):
        q = m.group(1)
        if len(q.split()) < 3:
            continue
        qa, qz = m.start(), m.end()
        l1, l2 = line_of(qa), line_of(qz - 1)
        cand = [r for r in run_list if l1 <= r[2] <= l2]
        if how == "nearest":
            before = [r for r in cand if r[1] <= qa][-1:]
            after = [r for r in cand if r[0] >= qz][:1]
            cand = sorted(before + [r for r in cand if r[0] < qz and r[1] > qa] + after)
        near = [k for r in cand for k in r[3]]
        hits = loc.locate(q)
        inside = [h for h in hits if any(inside_ref(h, reflist[k]) for k in near)]
        by_name = any(inside_ref(h, reflist[k]) for h in hits for k in near if reflist[k][1] is not None)
        verdict = "NOT-FOUND" if not hits else "NO-REF" if not near else "IN-CITED" if inside else "ELSEWHERE"
        items.append({"line": l1, "text": loc.normalize(q), "hits": hits, "inside": inside, "near": near,
                      "verdict": verdict, "bare_only": verdict == "IN-CITED" and not by_name,
                      "line1_matched": norm(q) in bsb_n})
    return reflist, bare, items


def counts_of(items):
    c = {v: 0 for v in VERDICTS}
    for it in items:
        c[it["verdict"]] += 1
    return c


def count_text(c, bare_only):
    return ", ".join(f"{v} {c[v]}" + (f" ({bare_only} by a bare chapter:verse only)" if v == "IN-CITED" else "") for v in VERDICTS)


def locate_lines(name, reflist, items, how):
    c = counts_of(items)
    bare_only = sum(1 for it in items if it["bare_only"])
    lost = sum(1 for it in items if it["line1_matched"] and not it["hits"])
    out = [f"== {name} locate (near: {how}): {len(items)} quotations; {count_text(c, bare_only)}; "
           f"matched in the BSB by line 1 but not located {lost}"]
    for it in items:
        hits = it["inside"] + [h for h in it["hits"] if h not in it["inside"]]
        shown = ", ".join(h.label() + ("*" if h in it["inside"] else "") for h in hits[:SHOW])
        if len(hits) > SHOW:
            shown += f", +{len(hits) - SHOW} more"
        hit_refs = [k for k in it["near"] if any(inside_ref(h, reflist[k]) for h in it["inside"])]
        refs = hit_refs + [k for k in it["near"] if k not in hit_refs]
        near = "; ".join(reflist[k][0] + (" (no book)" if reflist[k][1] is None else "") + ("*" if k in hit_refs else "")
                         for k in refs[:SHOW_NEAR]) or "none"
        if len(refs) > SHOW_NEAR:
            near += f"; +{len(refs) - SHOW_NEAR} more"
        out.append(f"   L{it['line']} {it['verdict']}: \"{it['text'][:100]}\" | found {len(hits)}{': ' + shown if hits else ''} | near: {near}")
    return out, c, bare_only


def layout(o, depth, ind=0):
    """JSON with sorted keys: dicts and lists opened one item per line down to depth, compact below it."""
    if depth == 0 or not isinstance(o, (dict, list)) or not o:
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    pad = " " * (ind + 1)
    if isinstance(o, dict):
        items = [pad + json.dumps(k, ensure_ascii=False) + ": " + layout(o[k], depth - 1, ind + 1) for k in sorted(o)]
        return "{\n" + ",\n".join(items) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + layout(x, depth - 1, ind + 1) for x in o) + "\n" + " " * ind + "]"


def index_bytes(folder, loc, how):
    import hashlib
    docs, cells = [], {w: {} for w in loc.witness_id}
    hebrew = False  # run B3: did any quotation of the theme go to the wlc cells?
    for f in sorted(n for n in os.listdir(folder) if n.endswith(".md") and os.path.isfile(os.path.join(folder, n))):
        raw = open(os.path.join(folder, f), "rb").read()
        entry = {"file": f, "sha256": hashlib.sha256(raw).hexdigest()}
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            entry["error"] = "not UTF-8"
            docs.append(entry)
            continue
        reflist, bare, items = analyse(text, loc, how)
        entry["counts"] = counts_of(items)
        entry["counts"]["IN-CITED by a bare chapter:verse only"] = sum(1 for it in items if it["bare_only"])
        entry["references"] = [{"ref": label, "line": ln, "bare": True} if b is None else
                               {"ref": label, "line": ln, "from": f"{b['id']}.{s[0]}.{s[1]}", "to": f"{b['id']}.{e[0]}.{e[1]}",
                                "resolves": check(b, s, e) is None} for label, b, s, e, ln in reflist]
        entry["quotations"] = [{"line": it["line"], "text": it["text"], "witness": loc.witness_for(it["text"]),
                                "verdict": it["verdict"], "near": it["near"],
                                "found": [[a for a, _ in h.cells] for h in it["hits"]]} for it in items]
        for it, q in zip(items, entry["quotations"]):
            if q["witness"] == HEBREW:
                hebrew = True
                cells.setdefault(q["witness"], {})
            for h in it["hits"]:
                cells[h.witness].update(h.cells)
        docs.append(entry)
    witnesses = dict(loc.witness_id)
    if hebrew:  # recorded only then, so an index of a theme that quotes no Hebrew keeps its bytes (run B3)
        if not loc.hebrew_witness_id:
            raise RuntimeError("a quotation went to the wlc cells but the locator recorded no wlc witness id")
        witnesses[HEBREW] = loc.hebrew_witness_id
    cell = {"kind": "index", "theme": os.path.basename(os.path.normpath(folder)), "near": how,
            "made_by": "tools/check_quotes.py --index (run D); generated, never edited by hand",
            "witnesses": witnesses, "cells": cells, "documents": docs}
    canon = json.dumps(cell, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    cell["id"] = hashlib.sha256(canon.encode("utf-8")).hexdigest()  # the CELLS.md id rule
    return (layout(cell, 4) + "\n").encode("utf-8")


def index_diff(old_bytes, new_bytes):
    """Plain-words reasons why two index files differ."""
    try:
        old = json.loads(old_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return ["index.json on disk is not valid JSON"]
    new = json.loads(new_bytes.decode("utf-8"))
    why = [f"{k} differs" for k in ("near", "witnesses", "cells", "theme", "made_by", "kind") if old.get(k) != new.get(k)]
    od = {d.get("file"): d for d in old.get("documents", [])}
    nd = {d["file"]: d for d in new["documents"]}
    why += [f"{f}: in index.json, no longer in the folder" for f in sorted(set(od) - set(nd))]
    why += [f"{f}: in the folder, not in index.json" for f in sorted(set(nd) - set(od))]
    for f in sorted(set(od) & set(nd)):
        if od[f].get("sha256") != nd[f]["sha256"]:
            why.append(f"{f}: the document changed since the index was built (sha256)")
        elif od[f] != nd[f]:
            why.append(f"{f}: same document, different results (cells or code changed)")
    return why or ["the bytes differ (layout or id); the parsed content is the same"]


def run_d(args):
    opts = [a for a in args if a.startswith("--")]
    paths = [a for a in args if not a.startswith("--")]
    how = NEAR_DEFAULT
    for o in opts:
        if o.startswith("--near="):
            how = o.split("=", 1)[1]
    bad = [o for o in opts if o not in ("--locate", "--index", "--verify", "--help") and not o.startswith("--near=")]
    if "--help" in opts:
        print(__doc__)
        return 0
    if bad or how not in NEARS or ("--locate" in opts) == ("--index" in opts) or ("--verify" in opts and "--index" not in opts):
        print("usage: check_quotes.py --locate [--near=line|nearest] <file.md> [...]\n"
              "       check_quotes.py --index [--verify] [--near=line|nearest] <theme folder>\n"
              "       check_quotes.py --help", file=sys.stderr)
        return 2
    loc = load_locator()
    if "--index" in opts:
        if len(paths) != 1 or not os.path.isdir(paths[0]):
            print("--index takes one theme folder", file=sys.stderr)
            return 2
        target = os.path.join(paths[0], "index.json")
        data = index_bytes(paths[0], loc, how)
        n = len(json.loads(data.decode("utf-8"))["documents"])
        if "--verify" in opts:
            old = open(target, "rb").read() if os.path.exists(target) else None
            if old == data:
                print(f"index verify: match ({target}, {n} documents, near: {how})")
                return 0
            print(f"index verify: MISMATCH ({target})")
            for line in (["index.json does not exist"] if old is None else index_diff(old, data)):
                print("   " + line)
            return 1
        with open(target, "wb") as f:
            f.write(data)
        print(f"index written: {target} ({n} documents, near: {how}, {len(data)} bytes)")
        return 0
    total, total_bare = {v: 0 for v in VERDICTS}, 0
    for path in paths:
        raw = open(path, "rb").read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            print(path, "NOT UTF-8:", e)
            continue
        reflist, bare, items = analyse(text, loc, how)
        lines, c, bare_only = locate_lines(os.path.basename(path), reflist, items, how)
        print("\n".join(lines))
        for v in VERDICTS:
            total[v] += c[v]
        total_bare += bare_only
    if len(paths) > 1:
        print(f"== total, {len(paths)} files (near: {how}): {sum(total.values())} quotations; {count_text(total, total_bare)}")
    return 0


if any(a.startswith("--") for a in sys.argv[1:]):
    sys.exit(run_d(sys.argv[1:]))

for path in sys.argv[1:]:
    raw = open(path, "rb").read()
    try:
        text = raw.decode("utf-8"); enc = "utf-8 ok" + (" (BOM)" if text.startswith("﻿") else "")
    except UnicodeDecodeError as e:
        print(path, "NOT UTF-8:", e); continue
    quotes = re.findall(r"[\"“]([^\"“”]{3,}?)[\"”]", text)
    quotes = [q for q in quotes if len(q.split()) >= 3]
    matched, unmatched = [], []
    for q in quotes:
        (matched if norm(q) in bsb_n else unmatched).append(q)
    dashes = len(re.findall(r"[\u2014\u2013]", text))
    words = len(text.split())
    hdrs = [h for h in HEADERS if h in text]
    print(f"== {os.path.basename(path)}: {enc}; {words} words; quotes>=3 words: {len(quotes)}, matched BSB {len(matched)}, unmatched {len(unmatched)}; em/en dashes {dashes}; closing headers present {len(hdrs)}/3")
    refs, bare = references(text)
    bad = [(s, check(b, a, z)) for s, b, a, z in refs if check(b, a, z)]
    nbooks = len({b["id"] for _, b, _, _ in refs})
    print(f"== {os.path.basename(path)} references: {len(refs)} with a book named ({nbooks} books), resolved in books.json {len(refs) - len(bad)}, unresolved {len(bad)}; other chapter:verse {bare} (no book of the 66 named: bare, or a book outside the 66; not checked)")
    for q in unmatched:
        print("   UNMATCHED:", q[:140])
    for s, why in bad:
        print(f"   UNRESOLVED: {s} ({why})")
