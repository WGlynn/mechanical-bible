#!/usr/bin/env python
"""Print Bible passages from the local files: SBLGNT (Greek) and BSB (English) for the 27 New Testament
books, WLC (Hebrew) and BSB for the 39 Old Testament books (texts/books.json lists all 66).

Every quotation in the study is copied from these files. This tool prints them so a reader
never has to load a whole book into context or quote from memory.

Usage (run from anywhere; always with -I):
  python -I tools/verse.py Matt 13:1-9          Greek and BSB, interleaved
  python -I .../verse.py Matt 13:1-9 --bsb                                             BSB only
  python -I .../verse.py Matt 13:1-9 --greek                                           Greek only
  python -I .../verse.py Matt 13                                                       whole chapter
  python -I .../verse.py Matt 13:1-9 Luke 17:20-21 John 3:3-5                          several passages
  python -I .../verse.py Matt 13:53-14:2                                               across a chapter break
  python -I .../verse.py Gen 1:1 Ps 23:1-3 Rom 8:28                                    any book; Hebrew and BSB in the Old Testament
  python -I .../verse.py Ps 51:1                                                       Old Testament: the Hebrew verse or verses the map places at each BSB verse
  python -I .../verse.py Mal 4:5 --greek                                               --greek in the Old Testament: the Hebrew only
  python -I .../verse.py Gen 8:17 --qere                                               the Qere (read form) of each Ketiv/Qere pair, as [Q] lines
  python -I .../verse.py Jude 14-15                                                    one-chapter books (Obad, Phlm, 2John, 3John, Jude): a bare number is a verse
  python -I .../verse.py books                                                         the 66 books, names accepted, chapter and verse counts
  python -I .../verse.py grep βασιλε Matt                                              every Greek verse containing it (accents ignored), with its BSB line
  python -I .../verse.py grep kingdom Mark --bsb                                       grep the English instead
  python -I .../verse.py grep βασιλε all                                               all books with Greek on disk (the 27 NT books)
  python -I .../verse.py grep βασιλε gospels --greek                                   the four Gospels only (the old output of `all`)
  python -I .../verse.py grep shepherd ot --bsb                                        scopes: a book, ot, nt, all (66 books), gospels (the four)
  python -I .../verse.py grep אלהים Gen                                                a term in Hebrew letters greps the Hebrew (points and accents ignored)
  python -I .../verse.py apparatus Luke 17:21                                          variant-apparatus lines for a verse (any NT book)
  python -I .../verse.py apparatus Jude 14                                             one-chapter books: a bare number is a verse here too
Books: any name in `verse.py books` (Matt, Matthew, Mt; Gen, Genesis; Ps, Psalm, Psalms; 1Cor, "1 Cor"; ...),
case, spaces and dots ignored. On disk: Greek and apparatus for all 27 New Testament books; Hebrew (WLC) for all 39
Old Testament books (run B1, 2026-11-09).
Hebrew (run B1). A reference is always in English (BSB) numbering. An Old Testament passage prints, before each BSB
line, the Hebrew verse or verses that texts/versification/heb-to-eng.json places at that BSB verse, each [H] line under
its own Hebrew number (Mal 4:5 prints Hebrew Mal 3:23; Joel 2:28 prints Hebrew Joel 3:1; Ps 51:1 prints Hebrew 51:1,
51:2 and 51:3, since the BSB puts the psalm's title inside its verse 1). A Hebrew verse the BSB divides between two of
its verses (Ps 13:6, Isa 63:19) is printed once, with a note naming both. Where the map places no Hebrew it says so
on the [H] line: a chapter the map leaves unmapped (Job 6), or a BSB verse the Hebrew does not have (Neh 7:68). With
--greek an Old Testament passage prints the [H] lines only. --bsb prints the BSB lines only, as before run B1.
Hebrew grep (run B2, 2026-11-09). Without --bsb, a term containing a Hebrew letter searches the Hebrew (WLC) of the
Old Testament books in the scope, with points and accents ignored on both sides (as the Greek grep ignores accents),
verse by verse in Hebrew numbering. Each hit prints its [H] line under its Hebrew number, then the BSB verse or
verses the map places it at ([B] lines), or says that the map places it at none (Job 6). The text searched is the
Ketiv, the written form (CELLS.md section 12.2). A term without a Hebrew letter searches the Greek as before; in a
scope with no New Testament book it now says the text on disk there is Hebrew, instead of saying the Hebrew is not on
disk. A term with a Hebrew letter in a scope with no Old Testament book is searched in the Greek as before (and finds
nothing), so those outputs are unchanged. The notes that said Hebrew is not on disk (grep, books, --bsb), false since
run B1, now say what is on disk; `books` marks the Old Testament books Heb+BSB. Unchanged in run B2, byte for byte:
every New Testament and Gospel passage, grep and apparatus, and every BSB grep (--bsb).
Ketiv and Qere (run B2). The [H] line has the Ketiv, the form written in the text, unpointed as the source gives it;
the Qere, the form read aloud, is in the qere cells (texts/cells/qere-wlc.jsonl, CELLS.md section 13). After the [H]
line of a verse that has a Ketiv/Qere pair (1,260 pairs at 1,108 Hebrew verses), passages and Hebrew grep print one
[K] line naming the word numbers of its pairs. With --qere they print instead one [Q] line per pair: the word number,
the Ketiv and the Qere, each as the source gives it ("none" for a Qere read where nothing is written, or a Ketiv that
is not read). The word number is the cell's position: counting the verse's words from 1 (the maqaf separates words),
the number of the Ketiv's first word; for a Qere with no Ketiv, the number of the word it is read before. --qere
changes nothing else, and nothing with --bsb, which prints no [H] lines.
Scope change 2026-11-09: `grep <term> all --bsb` now searches all 66 books; the old four-Gospel output is
`grep <term> gospels --bsb`, byte for byte.
Scope change 2026-11-09, run A (Greek and apparatus for Acts to Revelation added): Greek grep over all or nt
(with --greek, or with no flag) now searches the 27 New Testament books, so it can print more verses than before;
the old four-Gospel output is `grep <term> gospels --greek` (or `grep <term> gospels`), byte for byte. The note on
stderr still names how many books it could not search (now the 39 of the Old Testament). Passages, Greek grep and
apparatus in Acts to Revelation print the Greek, and `books` marks those books Greek+BSB. A BSB grep (--bsb) still
prints the Greek line beside a hit in the four Gospels only, so its output is unchanged in every scope. Where the two numberings
differ (11 addresses outside the Gospels, listed in texts/README.md) each gap is labeled: "(no verse with this
number in the SBLGNT ...)" or "(... in the BSB ...)"; Romans 16:24, empty in the BSB but printed in the SBLGNT, is
labeled as that. --bsb prints the BSB's verse numbers only. Passages, grep and apparatus for the four Gospels and
passages and grep for the Old Testament print as before; the lines that name which books have Greek on disk now say
all 27 New Testament books.
"""
import sys, re, unicodedata, os, json

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "texts")
with open(os.path.join(ROOT, "books.json"), encoding="utf-8") as _f:
    CANON = json.load(_f)["books"]


def norm_name(s):
    return re.sub(r"[\s._]", "", s).lower()


BOOKS = {norm_name(a): b for b in CANON for a in b["aliases"]}
GREEK_BOOKS = [b["name"] for b in CANON if b["greek"]]
_noted = set()


def greek_on_disk():
    """'all 27 New Testament books' when every NT book has Greek on disk, else the names (the old wording)."""
    nt = [b["name"] for b in CANON if b["testament"] == "NT"]
    return f"all {len(nt)} New Testament books" if GREEK_BOOKS == nt else ", ".join(GREEK_BOOKS)


def note_once(kind):
    if kind in _noted:
        return
    _noted.add(kind)
    if kind == "hebrew":
        # printed only by --bsb (since run B1); reworded in run B2, when "Hebrew not on disk yet" had become false
        print("== --bsb: Old Testament passages print the BSB only; the Hebrew (WLC) is on disk, and without --bsb "
              "it prints beside the BSB.")
    elif kind == "hebrew-on":
        print(HEBREW_NOTE)
    elif kind == "lxx":  # run C
        lxx_note()
    elif kind == "lxx-nt":  # run C
        print("== --lxx: the Septuagint is the Old Testament in Greek; a New Testament passage prints as it does "
              "without --lxx.")
    else:
        print(f"== Greek not on disk yet outside {greek_on_disk()}: other New Testament passages print the BSB only.")


def find_book(name):
    return BOOKS.get(norm_name(name))


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").casefold()


def _read(path):
    out = {}
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^.+? (\d+):(\d+)\t(.*)$", line.rstrip("\n"))
            if m:
                out[(int(m.group(1)), int(m.group(2)))] = m.group(3).strip()
    return out


def load(b):
    """b is a books.json entry. Returns (short id, BSB label, greek dict or None, bsb dict)."""
    greek = _read(b["greek"]) if b["greek"] else None
    return b["id"], b["bsb_label"], greek, _read(b["file"])


def parse_ref(ref, one_chapter=False):
    """'13' -> whole chapter; '13:1' ; '13:1-9' ; '13:53-14:2'. Returns (start, end) as (ch, v) tuples, end=None for a chapter.
    In a one-chapter book a bare '14' or '14-15' is a verse number or range in chapter 1."""
    if one_chapter:
        m = re.match(r"^(\d+)(?:-(\d+))?$", ref)
        if m:
            return (1, int(m.group(1))), (1, int(m.group(2) or m.group(1)))
    m = re.match(r"^(\d+)$", ref)
    if m:
        return (int(m.group(1)), 1), None
    m = re.match(r"^(\d+):(\d+)$", ref)
    if m:
        a = (int(m.group(1)), int(m.group(2)))
        return a, a
    m = re.match(r"^(\d+):(\d+)-(\d+)$", ref)
    if m:
        return (int(m.group(1)), int(m.group(2))), (int(m.group(1)), int(m.group(3)))
    m = re.match(r"^(\d+):(\d+)-(\d+):(\d+)$", ref)
    if m:
        return (int(m.group(1)), int(m.group(2))), (int(m.group(3)), int(m.group(4)))
    raise SystemExit(f"cannot parse reference: {ref}")


# The labels for a verse number one side lacks. In the four Gospels only the first label of each function
# can occur (every missing Greek verse is one the BSB prints empty), so their output is as before run A.
NUMBERING = "see texts/README.md, verse counts"


def greek_gap(bt):
    if not bt:
        return "(absent from the critical text)"
    return f"(no verse with this number in the SBLGNT; {NUMBERING})"


def bsb_gap(bt, g):
    if bt is None:
        return f"(no verse with this number in the BSB; {NUMBERING})"
    if g is not None:
        return "(empty in the BSB, though the SBLGNT prints this verse)"
    return "(empty in the BSB: not in the critical text)"


# ============ The Hebrew (run B1): the WLC placed beside the BSB by the verse map ============

VERSE_MAP = os.path.join(ROOT, "versification", "heb-to-eng.json")
HEBREW_NOTE = ("== Old Testament: the Hebrew is the WLC (texts/wlc), placed by English verse with "
               "texts/versification/heb-to-eng.json; each [H] line carries the Hebrew verse number.")
_map = None


def hebrew_map():
    """(by English address: [Hebrew entries that it holds whole], by English address: [split Hebrew entries],
    English addresses with no Hebrew verse, unmapped chapters by 'Book.chapter')."""
    global _map
    if _map is None:
        with open(VERSE_MAP, encoding="utf-8") as f:
            m = json.load(f)
        whole, split = {}, {}
        for r in m["verses"]:
            if r["eng"]:
                whole.setdefault(r["eng"], []).append(r)
            for a in r.get("split", []):
                split.setdefault(a, []).append(r)
        _map = (whole, split, set(m["english_without_hebrew"]), {u["chapter"]: u for u in m["unmapped_chapters"]})
    return _map


QERE_CELLS = os.path.join(ROOT, "cells", "qere-wlc.jsonl")
QERE = False  # --qere (run B2): print the Qere of each pair instead of the [K] mark
_qere = None


def qere_pairs():
    """Hebrew address -> its qere cells (run B2, CELLS.md section 13), in the order of the file (word order)."""
    global _qere
    if _qere is None:
        _qere = {}
        with open(QERE_CELLS, encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                _qere.setdefault(c["heb_address"], []).append(c)
    return _qere


def kq_lines(bid, c, v):
    """The [K] line, or with --qere the [Q] lines, for Hebrew verse c:v; none when it has no Ketiv/Qere pair."""
    pairs = qere_pairs().get(f"{bid}.{c}.{v}", [])
    if not pairs:
        return []
    if not QERE:
        words = ", ".join(str(q["position"]) for q in pairs)
        return [f"{bid} {c}:{v} [K] Ketiv/Qere at word{'s' if len(pairs) > 1 else ''} {words}: the [H] line has the "
                f"Ketiv (as written); --qere prints the Qere (as read)"]
    return [f"{bid} {c}:{v} [Q] word {q['position']}: Ketiv {q['ketiv'] or '(none: read, not written)'}; "
            f"Qere {q['qere'] or '(none: written, not read)'}" for q in pairs]


def show_hebrew(b, ref, mode):
    """An Old Testament passage with the Hebrew: in the default mode each BSB line follows the Hebrew verse or verses
    the map places at it; with --greek the Hebrew only. The BSB lines are the ones --bsb prints."""
    bid, bname = b["id"], b["bsb_label"]
    bsb = _read(b["file"])
    heb = _read(b["hebrew"])
    start, end = parse_ref(ref, b["chapters"] == 1)
    keys = sorted(bsb)
    sel = [k for k in keys if k[0] == start[0]] if end is None else [k for k in keys if start <= k <= end]
    if not sel:
        print(f"no verses for {bname} {ref}")
        return
    if mode != "bsb":  # mode is bsb here only with --lxx (run C)
        note_once("hebrew-on")
    if LXX_ON:
        note_once("lxx")
    whole, split, eng_only, unmapped = hebrew_map()
    shown = set()

    def hline(r, prefix=""):
        _, c, v = r["heb"].split(".")
        print(f"{bid} {c}:{v} [H] {prefix}{heb[(int(c), int(v))]}")
        for line in kq_lines(bid, c, v):
            print(line)

    for k in sel:
        a = f"{bid}.{k[0]}.{k[1]}"
        rows, parts = (whole.get(a, []), split.get(a, [])) if mode != "bsb" else ([], [])
        for r in rows:
            hline(r)
        for r in parts:
            other = " and ".join(x.split(".", 1)[1].replace(".", ":") for x in r["split"])
            _, c, v = r["heb"].split(".")
            if r["heb"] in shown:
                print(f"{bid} {c}:{v} [H] (printed above: this Hebrew verse runs across BSB {other})")
            else:
                hline(r, f"(this Hebrew verse runs across BSB {other}) ")
                shown.add(r["heb"])
        if not rows and not parts and mode != "bsb":
            u = unmapped.get(f"{bid}.{k[0]}")
            if u:
                why = (f"no Hebrew placed here: texts/versification/heb-to-eng.json leaves {bname} {k[0]} unmapped, "
                       f"{u['why']}; Hebrew {u['heb_verses']} verses, BSB {u['eng_verses']}. The chapter's Hebrew is "
                       f"in texts/wlc/{bid}.txt in Hebrew numbering")
            elif a in eng_only:
                why = (f"no Hebrew verse: the Hebrew text has no verse for BSB {k[0]}:{k[1]}; see "
                       f"english_without_hebrew in texts/versification/heb-to-eng.json")
            else:
                why = "no Hebrew placed here (texts/versification/heb-to-eng.json)"
            print(f"{bid} {k[0]}:{k[1]} [H] ({why})")
        if LXX_ON:
            for line in lxx_lines(bid, k[0], k[1]):
                print(line)
        if mode in ("both", "bsb"):  # bsb only with --lxx (run C)
            bt = bsb.get(k)
            print(f"{bname} {k[0]}:{k[1]} [B] {bt if bt else bsb_gap(bt, None)}")


def show(b, ref, mode):
    if b["testament"] == "OT" and b.get("hebrew") and (mode != "bsb" or LXX_ON):
        show_hebrew(b, ref, mode)
        return
    if LXX_ON:
        note_once("lxx-nt")
    gfile, bname, greek, bsb = load(b)
    start, end = parse_ref(ref, b["chapters"] == 1)
    if greek is None:
        note_once("hebrew" if b["testament"] == "OT" else "greek")
        if mode == "greek":
            print(f"no Greek or Hebrew on disk for {bname} {ref}; nothing printed (drop --greek for the BSB)")
            return
        mode = "bsb"
        greek = {}
    # --bsb prints the BSB's own verse numbers; the other modes also show a verse number only the SBLGNT has.
    keys = sorted(bsb) if mode == "bsb" else sorted(set(greek) | set(bsb))
    if end is None:
        sel = [k for k in keys if k[0] == start[0]]
    else:
        sel = [k for k in keys if start <= k <= end]
    if not sel:
        print(f"no verses for {bname} {ref}")
        return
    for k in sel:
        g = greek.get(k)
        bt = bsb.get(k)
        if mode in ("both", "greek"):
            print(f"{gfile} {k[0]}:{k[1]} [G] {g if g is not None else greek_gap(bt)}")
        if mode in ("both", "bsb"):
            print(f"{bname} {k[0]}:{k[1]} [B] {bt if bt else bsb_gap(bt, g)}")
        if mode == "both":
            print()


def scope_books(scope):
    s = norm_name(scope)
    if s == "all":
        return CANON
    if s in ("ot", "nt"):
        return [b for b in CANON if b["testament"] == s.upper()]
    if s == "gospels":
        return [b for b in CANON if b["id"] in ("Matt", "Mark", "Luke", "John")]
    b = find_book(scope)
    if b is None:
        raise SystemExit(f"unknown book or scope: {scope} (a book from `verse.py books`, or ot, nt, all, gospels)")
    return [b]


# A BSB grep (--bsb) prints the Greek line beside each hit only in the books that had Greek on disk before run A,
# so `grep <term> all --bsb` and `nt --bsb` print exactly what they printed before; `verse.py <ref>` shows the Greek.
BSB_GREP_WITH_GREEK = ("Matt", "Mark", "Luke", "John")


def has_hebrew_letter(s):
    return any(unicodedata.category(c).startswith("L") and unicodedata.name(c, "").startswith("HEBREW") for c in s)


def grep(term, scope, mode):
    books = scope_books(scope)
    if mode != "bsb":
        if has_hebrew_letter(term) and any(b.get("hebrew") for b in books):
            grep_hebrew(term, scope, books)
            return
        skipped = [b for b in books if not b["greek"]]
        books = [b for b in books if b["greek"]]
        # Reworded in run B2: the books without Greek are the Old Testament, whose Hebrew is on disk since run B1.
        if not books:
            print(f"== no Greek on disk for {scope} (its text on disk is the Hebrew); nothing searched. Give the term "
                  f"in Hebrew letters to grep the Hebrew, or add --bsb to grep the English.")
            return
        if skipped:
            print(f"note: Greek grep searched {len(books)} book(s) with Greek on disk; {len(skipped)} book(s) in '{scope}' have no Greek "
                  f"and were not searched (their text on disk is the Hebrew: a term in Hebrew letters greps it; add --bsb to "
                  f"grep the English)", file=sys.stderr)
    total = 0
    needle = strip_accents(term)
    for b in books:
        gfile, bname, greek, bsb = load(b)
        hits = []
        for k in sorted(set(greek or {}) | set(bsb)):
            hay = bsb.get(k, "") if mode == "bsb" else greek.get(k, "")
            if needle in strip_accents(hay):
                hits.append(k)
        for k in hits:
            if greek is None or (mode == "bsb" and b["id"] not in BSB_GREP_WITH_GREEK):
                print(f"{bname} {k[0]}:{k[1]} [B] {bsb.get(k, '(empty)')}")
                continue
            g, bt = greek.get(k), bsb.get(k)
            # In the four Gospels a hit always has both lines, so only the first form of each label prints there.
            print(f"{gfile} {k[0]}:{k[1]} [G] {g if g is not None else ('(absent)' if not bt else '(no verse with this number in the SBLGNT)')}")
            print(f"{bname} {k[0]}:{k[1]} [B] {bt if bt else ('(no verse with this number in the BSB)' if bt is None else '(empty)')}")
            print()
        print(f"== {bname}: {len(hits)} verses contain '{term}' ({'BSB' if mode == 'bsb' else 'Greek, accents ignored'})")
        total += len(hits)
    if len(books) > 1:
        print(f"== total: {total}")


def hebrew_by_number():
    """Hebrew address -> its entry in texts/versification/heb-to-eng.json; and the unmapped chapters."""
    with open(VERSE_MAP, encoding="utf-8") as f:
        m = json.load(f)
    return {r["heb"]: r for r in m["verses"]}, {u["chapter"]: u for u in m["unmapped_chapters"]}


def grep_hebrew(term, scope, books):
    """Run B2: every Hebrew verse (Hebrew numbering) of the Old Testament books in the scope whose text contains the
    term, points and accents ignored on both sides; each with the BSB verse or verses the map places it at."""
    skipped = [b for b in books if not b.get("hebrew")]
    books = [b for b in books if b.get("hebrew")]
    if skipped:
        print(f"note: Hebrew grep searched {len(books)} Old Testament book(s); {len(skipped)} book(s) in '{scope}' have no "
              f"Hebrew and were not searched (a term without Hebrew letters greps the Greek; add --bsb to grep the "
              f"English)", file=sys.stderr)
    by_heb, unmapped = hebrew_by_number()
    needle = strip_accents(term)
    total = 0
    for b in books:
        bid, bname = b["id"], b["bsb_label"]
        heb, bsb = _read(b["hebrew"]), _read(b["file"])
        hits = [k for k in sorted(heb) if needle in strip_accents(heb[k])]
        for k in hits:
            r = by_heb[f"{bid}.{k[0]}.{k[1]}"]
            eng = [r["eng"]] if r["eng"] else r.get("split", [])
            across = (f"(this Hebrew verse runs across BSB "
                      f"{' and '.join(x.split('.', 1)[1].replace('.', ':') for x in r['split'])}) ") if r.get("split") else ""
            print(f"{bid} {k[0]}:{k[1]} [H] {across}{heb[k]}")
            for line in kq_lines(bid, k[0], k[1]):
                print(line)
            for a in eng:
                _, c, v = a.split(".")
                bt = bsb.get((int(c), int(v)))
                print(f"{bname} {c}:{v} [B] {bt if bt else bsb_gap(bt, None)}")
            if not eng:
                u = unmapped.get(f"{bid}.{k[0]}")
                why = (f"texts/versification/heb-to-eng.json leaves {bname} {k[0]} unmapped, {u['why']}" if u else
                       "texts/versification/heb-to-eng.json places it at none")
                print(f"{bname} [B] (no BSB verse placed for Hebrew {k[0]}:{k[1]}: {why})")
            print()
        print(f"== {bname}: {len(hits)} Hebrew verses contain '{term}' (Hebrew, points and accents ignored; Hebrew "
              f"verse numbers)")
        total += len(hits)
    if len(books) > 1:
        print(f"== total: {total}")


def apparatus(b, ref):
    # The apparatus file is blocks: a header line "Luke 17:21", then one line per variation unit
    # ("17:21 reading WH Treg NA28 ] other reading RP"), then a blank line.
    if not b["apparatus"]:
        print(f"== no apparatus on disk for {b['name']} (the SBLGNT apparatus on disk covers {greek_on_disk()})")
        return
    if b["chapters"] == 1 and re.match(r"^\d+$", ref):
        ref = f"1:{ref}"  # Jude 14 is Jude 1:14, as in passages
    gfile, bname = b["id"], b["bsb_label"]
    path = os.path.join(ROOT, b["apparatus"])
    # Every apparatus file heads its blocks with the BSB's book name ("Matthew 6:13", "Romans 1:1", "1 Corinthians 1:1");
    # the short id is accepted too.
    headers = {f"{gfile} {ref}", f"{bname} {ref}"}
    found, inside = 0, False
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.strip() in headers:
                inside = True
                continue
            if inside:
                if not line.strip():
                    break
                print(f"{gfile} {ref} | {line}")
                found += 1
    print(f"== {found} variation unit(s) for {gfile} {ref}. Format: 'SBLGNT reading <witnesses> ] other reading <witnesses>'. "
          f"WH = Westcott-Hort, Treg = Tregelles, NA28 = Nestle-Aland 28 where listed, NIV = Greek behind the NIV, RP = Byzantine text behind the KJV/NKJV. "
          f"No block means the SBLGNT records no variant for this verse.")


def list_books():
    for b in CANON:
        on = "Greek+BSB" if b["greek"] else ("Heb+BSB" if b.get("hebrew") else "BSB")  # Heb+BSB: run B2
        print(f"{b['order']:2d} {b['id']:<6} {b['name']:<16} {b['testament']} {b['chapters']:3d} ch {b['verses']:5d} vv  {on:<9}  names: {', '.join(b['aliases'])}")
    ot = [b for b in CANON if b["testament"] == "OT"]
    nt = [b for b in CANON if b["testament"] == "NT"]
    print(f"== {len(CANON)} books ({len(ot)} OT, {len(nt)} NT), {sum(b['chapters'] for b in CANON)} chapters, "
          f"{sum(b['verses'] for b in CANON)} BSB verse lines ({sum(b['verses'] for b in ot)} OT, {sum(b['verses'] for b in nt)} NT). "
          f"Greek on disk: {greek_on_disk()}. Hebrew on disk: {hebrew_on_disk()}.")


def hebrew_on_disk():
    """Run B2: the books with Hebrew on disk, in the words greek_on_disk() uses."""
    ot = [b["name"] for b in CANON if b["testament"] == "OT"]
    have = [b["name"] for b in CANON if b.get("hebrew")]
    if not have:
        return "none"
    return f"all {len(ot)} Old Testament books (WLC)" if have == ot else ", ".join(have)


# ============ Cross references (run E): imported judgment, never what the text says ============

XREF_CELLS = os.path.join(ROOT, "cells", "xref-openbible.jsonl")
XREF_WITNESS = os.path.join(ROOT, "cells", "witness-openbible-xref.json")
XREF_HELP = """verse.py xref: the cross references from one verse (run E, texts/cells/CELLS.md section 14).

  python -I .../verse.py xref Matt 5:3                 every cross reference from Matthew 5:3, highest votes first
  python -I .../verse.py xref Ps 23:1 --top 5          only the five with the most votes
  python -I .../verse.py xref John 3:16 --min 50       only those with 50 votes or more (--min may be negative)
  python -I .../verse.py xref Jude 14                  one-chapter books: a bare number is a verse, as in passages

Each line is one xref cell of texts/cells/xref-openbible.jsonl and ends with the cell's own label: a cross reference is
imported judgment (crowd-voted on openbible.info, seeded mostly from the Treasury of Scripture Knowledge), not a claim of
the text. The target is printed as verse.py reads it (Ps 89:11-12), so it can be passed to verse.py to print it. Ties in
votes keep the canonical order of the target. References stand at the address the source gives, in English numbering:
the source's 3 John 1:15 is an SBLGNT verse number (BSB 3 John 1:14 holds its words), and is asked as 3John 1:15. The
last line gives the attribution the CC BY 4.0 license of the data asks for (texts/cells/witness-openbible-xref.json)."""


def xref_place(a):
    """Matt.5.3 -> 'Matt 5:3'."""
    b, c, v = a.rsplit(".", 2)
    return f"{b} {c}:{v}"


def xref_target(to):
    """A cell's `to` as verse.py reads it: 'Isa 57:15', 'Ps 89:11-12', 'Gen 11:32-12:1', or across books
    'Lev 27:34-Num 1:1'."""
    ends = to.split("-")
    if len(ends) == 1:
        return xref_place(to)
    (b1, c1, v1), (b2, c2, v2) = (e.rsplit(".", 2) for e in ends)
    if b1 != b2:
        return f"{xref_place(ends[0])}-{xref_place(ends[1])}"
    return f"{b1} {c1}:{v1}-{c2}:{v2}" if c1 != c2 else f"{b1} {c1}:{v1}-{v2}"


def xref(args):
    """Run E: list the xref cells whose `from` is the verse asked, highest votes first, each with its label."""
    if not args or args[0] in ("-h", "--help"):
        print(XREF_HELP)
        return
    limits, rest, i = {}, [], 0
    while i < len(args):
        if args[i] in ("--min", "--top"):
            if i + 1 >= len(args) or not re.fullmatch(r"-?\d+", args[i + 1]):
                raise SystemExit(f"{args[i]} takes a whole number (verse.py xref --help)")
            limits[args[i]] = int(args[i + 1])
            i += 2
            continue
        rest.append(args[i])
        i += 1
    if limits.get("--top", 1) < 1:
        raise SystemExit("--top takes a number of 1 or more")
    b, j = take_book(rest, 0)
    if b is None or j != len(rest) - 1:
        raise SystemExit("usage: xref <book> <chapter:verse> [--min N] [--top N] (verse.py xref --help)")
    start, end = parse_ref(rest[j], b["chapters"] == 1)
    if end != start:
        raise SystemExit(f"xref takes one verse, not {rest[j]}: ask verse by verse")
    _, bname, greek, bsb = load(b)
    if start not in bsb and start not in (greek or {}):
        raise SystemExit(f"no verse {bname} {start[0]}:{start[1]} on disk")
    address = f"{b['id']}.{start[0]}.{start[1]}"
    needle = f'"from":"{address}"'
    cells = []
    with open(XREF_CELLS, encoding="utf-8") as f:
        for line in f:
            if needle in line:
                c = json.loads(line)
                if c["from"] == address:
                    cells.append(c)
    with open(XREF_WITNESS, encoding="utf-8") as f:
        witness = json.load(f)
    cells.sort(key=lambda c: -c["votes"])  # stable: equal votes keep the file's canonical order of the target
    kept = [c for c in cells if "--min" not in limits or c["votes"] >= limits["--min"]]
    shown = kept[:limits["--top"]] if "--top" in limits else kept
    place = xref_place(address)
    what = [f"{len(cells)} in all"]
    if "--min" in limits:
        what.append(f"{len(kept)} with {limits['--min']} votes or more")
    what.append(f"{len(shown)} shown" + (f" (--top {limits['--top']})" if "--top" in limits else "")
                + ", highest votes first")
    print(f"== cross references from {place} in texts/cells/xref-openbible.jsonl: {'; '.join(what)}")
    for c in shown:
        print(f"{place} [X] -> {xref_target(c['to'])} (votes {c['votes']}): {c['label']}")
    print(f"== source: {witness['attribution']}")


# ============ Words and lemmas (run F1): imported judgment, never what the text says ============

CELLS_DIR = os.path.join(ROOT, "cells")
WORDS_HELP = """verse.py words: each word of a passage with its lemma, Strong's number and parsing (run F1, texts/cells/CELLS.md
section 15).

  python -I .../verse.py words John 1:1                the Greek words of John 1:1 (MorphGNT)
  python -I .../verse.py words Gen 1:1                 the Hebrew words of the Hebrew verse or verses the map places at Gen 1:1 (OSHB)
  python -I .../verse.py words Matt 6:9-13 Ps 23:1     several passages, as for printing passages

New Testament: one [W] line per word cell of texts/cells/words-morphgnt.jsonl: its position, the word as MorphGNT gives
it (with punctuation and the SBLGNT sigla), the lemma, the Strong's number, the part of speech and the parsing code;
the lemma, part of speech and parsing as MorphGNT codes them. MorphGNT gives no Strong's numbers: the number is the one
the link view of run F2 (texts/cells/greek-lemma-strongs.jsonl) gives the lemma, where exactly one Strong's Greek entry
has that lemma after one normalization; otherwise the line says "none (unlinked)" or "none (ambiguous: ...)" with the entries that match, and
the link is never guessed (verse.py strongs --help). Since run F3 the spelling rule also drops the iota subscript, and a
lemma no entry matches by spelling is linked to the number the BSB translation tables give every word of it they
name; such a number is followed by "(by the BSB tables' pairing)". 30 verses have no word cells: their MorphGNT words do not
reproduce the SBLGNT verse (John 7:53 to 8:11 are not in MorphGNT; 18 others differ in punctuation, a siglum, a
capital or a space); the line says so. Old Testament: the Hebrew verse or verses texts/versification/heb-to-eng.json places at each BSB verse, under
their Hebrew numbers as the [H] lines of a passage are; one [W] line per word cell of texts/cells/words-oshb.jsonl: its
position (counted as the qere cells count, the maqaf separating words), the word with the OSHB's morpheme divider /,
the lemma as the OSHB gives it (parts joined by /: a Strong's-based number, a number with a letter or + after it, or a
one-letter prefix part), the Strong's number of each part that has one (H and its digits), and the morphology code.
"(Ketiv)" marks a word written but read otherwise (verse.py <ref> --qere prints the Qere).
The lemma, the parsing, the morpheme division and the Strong's link are imported judgment, the source's analysis, not a
claim of the text; the header line of each passage says so, and the last lines give the attribution each source's
license asks for (for the Greek since run F2 also the Strong's dictionary's)."""
LEMMA_HELP = """verse.py lemma: the verses where a lemma stands, from the lemma views (run F1, texts/HYPERGRAPH.md section 14).

  python -I .../verse.py lemma βασιλεία                 a Greek lemma, as MorphGNT writes it (texts/cells/lemma-greek.jsonl)
  python -I .../verse.py lemma H430                     a Hebrew Strong's-based number (texts/cells/lemma-hebrew.jsonl);
                                                        430 and h430 are the same; every lemma part with that number counts
  python -I .../verse.py lemma 1254 a                   one lemma part exactly, with its letter (also H1254a); 1177+ likewise
  python -I .../verse.py lemma c                        a one-letter prefix part of the OSHB lemmas
  python -I .../verse.py lemma βασιλεία --limit 10      only the first 10 verses (all are counted)

One line per verse, in canonical order, with the number of the lemma's words in it. Hebrew verses are listed under
their Hebrew numbers, with the BSB verse the map places them at where that differs (or none, Job 6). A Greek lemma must
match exactly (Unicode NFC); if it does not, the lemmas that match with accents and case ignored are suggested. The
counts are of the word cells (texts/cells/CELLS.md section 15), and a lemma is imported judgment, the source's
analysis, not a claim of the text."""
_words_witness = {}
_links = {}


def greek_links():
    """Run F2: the nodes of texts/cells/greek-lemma-strongs.jsonl, by lemma."""
    if not _links:
        with open(os.path.join(CELLS_DIR, "greek-lemma-strongs.jsonl"), encoding="utf-8") as f:
            for line in f:
                n = json.loads(line)
                _links[n["id"]] = n
    return _links


def greek_strongs(lemma):
    """The Strong's number the link view gives a MorphGNT lemma, or why it gives none."""
    n = greek_links().get(lemma)
    if n is None or n["status"] == "unlinked":
        return "none (unlinked)"
    if n["status"] == "ambiguous":
        return "none (ambiguous: %s)" % " ".join(c[0] for c in n["candidates"])
    if n.get("rule") == "bsb-tables":  # run F3: linked by the BSB tables' pairing, not by spelling
        return "%s (by the BSB tables' pairing)" % n["strongs"]
    return n["strongs"]


def words_witness(key):
    if key not in _words_witness:
        with open(os.path.join(CELLS_DIR, f"witness-{key}.json"), encoding="utf-8") as f:
            _words_witness[key] = json.load(f)
    return _words_witness[key]


def word_cells(name, field, book_id):
    """The word cells of one book from texts/cells/<name>, by the value of `field` (address or heb_address), in file
    order. Only lines naming the book are parsed."""
    needle = f'"{field}":"{book_id}.'
    out = {}
    with open(os.path.join(CELLS_DIR, name), encoding="utf-8") as f:
        for line in f:
            if needle in line:
                c = json.loads(line)
                if c[field].split(".")[0] == book_id:
                    out.setdefault(c[field], []).append(c)
    return out


def strongs(lemma):
    """The Strong's numbers in an OSHB lemma: each part with a number, written H and its digits; 'none' if no part has one."""
    nums = [f"H{m.group(1)}" for m in (re.match(r"^(\d+)", part) for part in lemma.split("/")) if m]
    return " ".join(nums) if nums else "none"


def words(args):
    """Run F1: the word cells of each passage, with their lemmas and parsing."""
    if not args or args[0] in ("-h", "--help"):
        print(WORDS_HELP)
        return
    sources, i = set(), 0
    while i < len(args):
        b, j = take_book(args, i)
        if b is None:
            raise SystemExit(f"unknown book: {args[i]} (verse.py words --help)")
        if j >= len(args):
            raise SystemExit(f"missing reference after {' '.join(args[i:j])}")
        start, end = parse_ref(args[j], b["chapters"] == 1)
        if b["testament"] == "NT":
            words_greek(b, start, end, args[j])
            sources.update(("morphgnt", "strongs-greek"))
        else:
            words_hebrew(b, start, end, args[j])
            sources.add("oshb-morph")
        i = j + 1
    for key in ("morphgnt", "strongs-greek", "oshb-morph"):
        if key in sources:
            print(f"== source ({key}): {words_witness(key)['attribution']}")


def in_range(keys, start, end):
    keys = sorted(keys)
    return [k for k in keys if k[0] == start[0]] if end is None else [k for k in keys if start <= k <= end]


def words_greek(b, start, end, ref):
    bid = b["id"]
    _, bname, greek, bsb = load(b)
    sel = in_range(set(greek or {}) | set(bsb), start, end)
    if not sel:
        print(f"no verses for {bname} {ref}")
        return
    cells = word_cells("words-morphgnt.jsonl", "address", bid)
    without = {x["address"]: x["why"] for x in words_witness("morphgnt")["verses_without_words"]}
    print(f"== words of {bid} {ref} (texts/cells/words-morphgnt.jsonl): position, word, lemma, Strong's number, part of "
          f"speech, parsing: the lemma, part of speech and parsing as MorphGNT codes them (MorphGNT gives no Strong's "
          f"numbers), the Strong's number by the lemma link of texts/cells/greek-lemma-strongs.jsonl (run F2). Imported "
          f"judgment, not a claim of the text")
    for k in sel:
        a = f"{bid}.{k[0]}.{k[1]}"
        ws = cells.get(a, [])
        if not ws:
            why = without.get(a) or ("no SBLGNT verse with this number" if k not in (greek or {}) else "no word cells")
            print(f"{bid} {k[0]}:{k[1]} [W] (no words: {why})")
            continue
        for w in ws:
            print(f"{bid} {k[0]}:{k[1]} [W] {w['position']:>2} {w['text']}  lemma {w['lemma']}  Strong's "
                  f"{greek_strongs(w['lemma'])}  {w['pos']} {w['parsing']}")


def words_hebrew(b, start, end, ref):
    bid, bname = b["id"], b["bsb_label"]
    bsb = _read(b["file"])
    sel = in_range(bsb, start, end)
    if not sel:
        print(f"no verses for {bname} {ref}")
        return
    whole, split, eng_only, unmapped = hebrew_map()
    cells = word_cells("words-oshb.jsonl", "heb_address", bid)
    print(f"== words of {bid} {ref} (texts/cells/words-oshb.jsonl), under Hebrew verse numbers: position, word with the "
          f"OSHB's morpheme divider /, lemma, Strong's number, morphology, as the OSHB codes them. Imported judgment, "
          f"not a claim of the text")
    shown = set()
    for k in sel:
        a = f"{bid}.{k[0]}.{k[1]}"
        rows = [r["heb"] for r in whole.get(a, [])] + [r["heb"] for r in split.get(a, [])]
        if not rows:
            u = unmapped.get(f"{bid}.{k[0]}")
            why = (f"texts/versification/heb-to-eng.json leaves {bname} {k[0]} unmapped" if u else
                   "the Hebrew text has no verse for it" if a in eng_only else "the map places no Hebrew here")
            print(f"{bid} {k[0]}:{k[1]} [W] (BSB verse; no Hebrew words placed: {why})")
            continue
        for heb in rows:
            _, c, v = heb.split(".")
            if heb in shown:
                print(f"{bid} {c}:{v} [W] (printed above: this Hebrew verse runs across two BSB verses)")
                continue
            shown.add(heb)
            if heb != a:
                print(f"{bid} {c}:{v} [W] (Hebrew {c}:{v}, placed at BSB {k[0]}:{k[1]})")
            for w in cells.get(heb, []):
                ketiv = " (Ketiv)" if w["type"] == "x-ketiv" else ""
                print(f"{bid} {c}:{v} [W] {w['position']:>2} {w['text']}{ketiv}  lemma {w['lemma']}  Strong's "
                      f"{strongs(w['lemma'])}  morph {w['morph']}")


HEBREW_NUMBER = re.compile(r"^[Hh]?(\d+)(?:\s*([a-z]|\+))?$")


def lemma(args):
    """Run F1: the verses of one lemma, from texts/cells/lemma-greek.jsonl or texts/cells/lemma-hebrew.jsonl."""
    if not args or args[0] in ("-h", "--help"):
        print(LEMMA_HELP)
        return
    limit, rest, i = None, [], 0
    while i < len(args):
        if args[i] == "--limit":
            if i + 1 >= len(args) or not re.fullmatch(r"\d+", args[i + 1]) or int(args[i + 1]) < 1:
                raise SystemExit("--limit takes a whole number of 1 or more (verse.py lemma --help)")
            limit = int(args[i + 1])
            i += 2
            continue
        rest.append(args[i])
        i += 1
    term = unicodedata.normalize("NFC", " ".join(rest)).strip()
    if not term:
        raise SystemExit("usage: lemma <lemma or number> [--limit N] (verse.py lemma --help)")
    m = HEBREW_NUMBER.match(term)
    hebrew = bool(m) or re.fullmatch(r"[a-z]", term) is not None
    view = "lemma-hebrew.jsonl" if hebrew else "lemma-greek.jsonl"
    with open(os.path.join(CELLS_DIR, view), encoding="utf-8") as f:
        nodes = [json.loads(line) for line in f]
    if m and m.group(2):
        want = f"{m.group(1)}{'+' if m.group(2) == '+' else ' ' + m.group(2)}"
        found = [n for n in nodes if n["id"] == want]
    elif m:
        found = [n for n in nodes if n.get("number") == m.group(1)]
    else:
        found = [n for n in nodes if n["id"] == term]
    if not found:
        # printed on stdout, which is UTF-8 (stderr may not be), so a Greek lemma prints as itself; exit 1
        near = [] if hebrew else [n["id"] for n in nodes if strip_accents(n["id"]) == strip_accents(term)]
        print(f"no {'Hebrew lemma part' if hebrew else 'Greek lemma'} {term} in texts/cells/{view}"
              + (f"; with accents and case ignored: {', '.join(near)}" if near else ""))
        raise SystemExit(1)
    key = "oshb-morph" if hebrew else "morphgnt"
    plural = lambda n, word: f"{n} {word}" + ("" if n == 1 else "s")
    for n in found:
        what = (f"Hebrew lemma part {n['id']} (Strong's number H{n['number']})" if n.get("number") else
                f"Hebrew lemma part {n['id']} (a one-letter prefix part of the OSHB lemmas)") if hebrew else (
            f"Greek lemma {n['id']}")
        shown = n["verses"][:limit] if limit else n["verses"]
        print(f"== {what} in texts/cells/{view} ({n['license']}; imported judgment, not a claim of the text): "
              f"{plural(n['occurrences'], 'word')} in {plural(n['verse_count'], 'Hebrew verse' if hebrew else 'verse')}; "
              f"{len(shown)} shown")
        for v in shown:
            if hebrew:
                heb, eng, count = v
                where = "" if eng == heb else (f" (BSB {xref_place(eng)})" if eng else " (no BSB verse placed)")
                print(f"{xref_place(heb)}{where} ({count})")
            else:
                print(f"{xref_place(v[0])} ({v[1]})")
        if len(shown) < n["verse_count"]:
            print(f"== ... {n['verse_count'] - len(shown)} more verses (--limit {limit})")
    if len(found) > 1:
        print(f"== {len(found)} lemma parts with the number {m.group(1)}: {', '.join(n['id'] for n in found)}; "
              f"{sum(n['occurrences'] for n in found)} words in all")
    print(f"== source ({key}): {words_witness(key)['attribution']}")


STRONGS_HELP = """verse.py strongs: one entry of Strong's dictionaries, and where it occurs (run F2, texts/cells/CELLS.md section 16).

  python -I .../verse.py strongs G932                   a Greek entry (texts/cells/lexicon-strongs-greek.jsonl)
  python -I .../verse.py strongs H430                   a Hebrew entry (texts/cells/lexicon-strongs-hebrew.jsonl)
                                                        g932, G0932 and H0430 are the same

The entry is printed field by field as the lexicon cell has it (the Open Scriptures edition's values in Unicode NFC),
with the cell's label: a dictionary entry is imported judgment, not a claim of the text. Then the count of verses where
it occurs, from the views: Greek, the verses of every MorphGNT lemma that texts/cells/greek-lemma-strongs.jsonl links
to the entry (texts/cells/lemma-greek.jsonl), counted in the 7,909 Greek verses that have word cells; a lemma that
matches this entry and another one is ambiguous, is not counted, and is named. Since run F3 a lemma can also be linked
by the BSB tables' pairing instead of by spelling; such lemmas are named on a line of their own. Hebrew, the Hebrew verses of every OSHB
lemma part with the entry's number (texts/cells/lemma-hebrew.jsonl): a part resolves by its digits, so 1254 a and
1254 b both count for H1254 (the letter or + is the OSHB's own mark). `verse.py lemma` lists the verses. The last line
gives the attribution the license of the dictionary asks for."""
STRONGS_NUMBER = re.compile(r"^([HhGg])0*([1-9][0-9]*)$")
STRONGS_FIELDS = ("lemma", "transliteration", "pronunciation", "derivation", "definition", "kjv_definition")


def strongs_entry(args):
    """Run F2: one lexicon cell, with its label, and the count of verses where it occurs."""
    if not args or args[0] in ("-h", "--help"):
        print(STRONGS_HELP)
        return
    m = STRONGS_NUMBER.match(" ".join(args).strip())
    if len(args) != 1 or not m:
        raise SystemExit("usage: strongs <H or G and a number, such as G932 or H430> (verse.py strongs --help)")
    letter = m.group(1).upper()
    number = f"{letter}{m.group(2)}"
    key = "strongs-hebrew" if letter == "H" else "strongs-greek"
    name = f"lexicon-{key}.jsonl"
    cell, needle = None, f'"number":"{number}"'
    with open(os.path.join(CELLS_DIR, name), encoding="utf-8") as f:
        for line in f:
            if needle in line:
                c = json.loads(line)
                if c["number"] == number:
                    cell = c
                    break
    if cell is None:
        print(f"no entry {number} in texts/cells/{name} (the dictionary has no such number)")
        raise SystemExit(1)
    plural = lambda n, word: f"{n:,} {word}" + ("" if n == 1 else "s")
    print(f"== Strong's {number} (texts/cells/{name}, cell {cell['id']}): {cell['label']}")
    for field in STRONGS_FIELDS:
        if field in cell:
            print(f"{field}: {cell[field] if cell[field] is not None else '(none in the source)'}")
    if letter == "G":
        links = greek_links()
        linked = [n for n in links.values() if n["strongs"] == number]
        unclear = [n for n in links.values() if n["status"] == "ambiguous" and number in (c[0] for c in n["candidates"])]
        with open(os.path.join(CELLS_DIR, "lemma-greek.jsonl"), encoding="utf-8") as f:
            nodes = {n["id"]: n for n in map(json.loads, f) if n["id"] in {x["id"] for x in linked}}
        verses = {v[0] for n in nodes.values() for v in n["verses"]}
        words_n = sum(n["occurrences"] for n in nodes.values())
        if linked:
            print(f"== occurs in {plural(len(verses), 'verse')} ({plural(words_n, 'word')}) of the Greek New Testament, as "
                  f"the MorphGNT lemma{'s' if len(linked) > 1 else ''} {', '.join(n['id'] for n in linked)} linked to it "
                  f"(texts/cells/greek-lemma-strongs.jsonl, texts/cells/lemma-greek.jsonl); the link is imported judgment "
                  f"too, counted in the 7,909 verses that have word cells")
            by_tables = [n["id"] for n in linked if n.get("rule") == "bsb-tables"]
            if by_tables:  # run F3: say which links rest on the BSB tables' pairing rather than on spelling
                print(f"== linked by the BSB tables' pairing, not by spelling (run F3): {', '.join(by_tables)}")
        else:
            unlinked = sum(n["status"] == "unlinked" for n in links.values())
            print(f"== occurs in 0 verses: no MorphGNT lemma is linked to it (texts/cells/greek-lemma-strongs.jsonl, "
                  f"where {unlinked:,} lemmas match no entry: a lemma spelled otherwise than the entry is linked only where the BSB "
                  f"tables give its words one number, run F3)")
        for n in unclear:
            print(f"== not counted: the MorphGNT lemma {n['id']} ({plural(n['occurrences'], 'word')}) matches this entry "
                  f"and {', '.join(c[0] for c in n['candidates'] if c[0] != number)} too, so it is linked to none")
    else:
        with open(os.path.join(CELLS_DIR, "lemma-hebrew.jsonl"), encoding="utf-8") as f:
            nodes = [n for n in map(json.loads, f) if n.get("number") == m.group(2)]
        verses = {v[0] for n in nodes for v in n["verses"]}
        words_n = sum(n["occurrences"] for n in nodes)
        if nodes:
            print(f"== occurs in {plural(len(verses), 'Hebrew verse')} ({plural(words_n, 'word')}), as the OSHB lemma "
                  f"part{'s' if len(nodes) > 1 else ''} {', '.join(n['id'] for n in nodes)} (texts/cells/lemma-hebrew.jsonl), "
                  f"resolved by the digits of the part; counted in Hebrew numbering")
        else:
            print("== occurs in 0 Hebrew verses: no OSHB lemma part has this number (texts/cells/lemma-hebrew.jsonl)")
    print(f"== source ({key}): {words_witness(key)['attribution']}")


# ============ Interlinear (run F3): the BSB translators' word alignment, imported judgment ============

INTERLINEAR_HELP = """verse.py interlinear: each English span of a BSB verse beside the Hebrew or Greek word behind it, from the link
cells of the BSB translation tables (run F3, texts/cells/CELLS.md section 17).

  python -I .../verse.py interlinear John 3:16              one verse
  python -I .../verse.py interlinear Matt 6:9-13 Gen 1:1    several passages, as for printing passages

For each verse: the [B] line (the BSB verse cell), then one [I] line per link cell, in the BSB's English order: the
English span as it stands in the verse, then the word cell the tables' word lines up with (Greek: MorphGNT, Hebrew:
OSHB, with its morpheme divider /), its place in the verse, and the Strong's number as the tables give it. A row of the
tables with no English of its own is printed as such, with the mark the tables give ("-", "vvv" or ". . .", kept as
given; the tables do not say on disk what each mark means). A verse with no link cell says why (its English or its
words do not line up with the tables; texts/cells/witness-bsb-tables.json lists every such verse). The alignment is
the BSB translators' judgment, imported as given: not a claim of the text. The last lines give the attributions."""
_links_by_book = {}
LINK_LABEL = "imported judgment: the BSB translators' word alignment, not a claim of the text"  # every link cell's label


def link_cells_of(bid):
    """Run F3: the link cells of one book from texts/cells/links-bsb-tables.jsonl, by address, in file order."""
    if bid not in _links_by_book:
        _links_by_book[bid] = word_cells("links-bsb-tables.jsonl", "address", bid)
    return _links_by_book[bid]


def bsb_cells(bid):
    """The bsb verse cells' texts of one book, by address (the text the link cells' spans count in)."""
    needle, out = f'"address":"{bid}.', {}
    with open(os.path.join(CELLS_DIR, "verses-bsb.jsonl"), encoding="utf-8") as f:
        for line in f:
            if needle in line:
                c = json.loads(line)
                if c["address"].split(".")[0] == bid:
                    out[c["address"]] = c["text"]
    return out


def interlinear(args):
    """Run F3: the link cells of each passage, each English span beside its word."""
    if not args or args[0] in ("-h", "--help"):
        print(INTERLINEAR_HELP)
        return
    witness = words_witness("bsb-tables")
    without = {x["address"]: x["why"] for x in witness["verses_without_links"]}
    sources, i = set(), 0
    while i < len(args):
        b, j = take_book(args, i)
        if b is None:
            raise SystemExit(f"unknown book: {args[i]} (verse.py interlinear --help)")
        if j >= len(args):
            raise SystemExit(f"missing reference after {' '.join(args[i:j])}")
        start, end = parse_ref(args[j], b["chapters"] == 1)
        bid, nt = b["id"], b["testament"] == "NT"
        texts = bsb_cells(bid)
        keys = [tuple(int(x) for x in a.split(".")[1:]) for a in texts]
        sel = in_range(keys, start, end)
        if not sel:
            print(f"no verses for {b['bsb_label']} {args[j]}")
            i = j + 1
            continue
        key = "morphgnt" if nt else "oshb-morph"
        words_of = {c["id"]: c for ws in word_cells(f"words-{'morphgnt' if nt else 'oshb'}.jsonl", "address",
                                                    bid).values() for c in ws}
        print(f"== interlinear of {bid} {args[j]} (texts/cells/links-bsb-tables.jsonl): each English span of the BSB "
              f"verse beside the {'Greek' if nt else 'Hebrew'} word the BSB translation tables set it against, in the "
              f"BSB's English order; the word as its word cell gives it (texts/cells/words-{'morphgnt' if nt else 'oshb'}"
              f".jsonl), its place in the verse, and the Strong's number as the tables give it. Every link cell is "
              f"labeled: {LINK_LABEL}")
        links = link_cells_of(bid)
        for k in sel:
            a = f"{bid}.{k[0]}.{k[1]}"
            text = texts[a]
            print(f"{bid} {k[0]}:{k[1]} [B] {text if text else '(the BSB prints this verse empty)'}")
            cells = links.get(a, [])
            if not cells:
                print(f"{bid} {k[0]}:{k[1]} [I] (no links: {without.get(a, 'no link cell has this address')})")
                continue
            for c in cells:
                w = words_of[c["word"]]
                if c["span"]:
                    english = text[c["span"][0]:c["span"][1]]
                else:
                    mark = c["english"].strip()
                    english = (f'(no English in this row; the tables give "{mark}")' if mark else
                               "(no English in this row; the tables give none)")
                if nt or w["heb_address"] == a:
                    place = f"word {w['position']}"
                else:
                    place = f"Hebrew {w['heb_address'].split('.', 1)[1].replace('.', ':')}, word {w['position']}"
                print(f"{bid} {k[0]}:{k[1]} [I] {english} | {w['text']} ({place}; Strong's "
                      f"{c['strongs'] or 'none in the tables'})")
        sources.update(("bsb-tables", key))
        i = j + 1
    for key in ("bsb-tables", "morphgnt", "oshb-morph"):
        if key in sources:
            print(f"== source ({key}): {words_witness(key)['attribution']}")


# ============ The Septuagint (run C): Swete as digitized by First1KGreek, CELLS.md section 18 ============

LXX_CELLS = os.path.join(ROOT, "cells", "verses-lxx-first1kgreek.jsonl")
LXX_WITNESS = os.path.join(ROOT, "cells", "witness-lxx-first1kgreek.json")
LXX_ON = False  # --lxx: Old Testament passages also print the LXX verses the map places at each BSB verse
_lxx = None
LXX_HELP = """verse.py lxx: the Septuagint (run C, CELLS.md section 18), H. B. Swete's The Old Testament in Greek as
First1KGreek digitized it (CC BY-SA 4.0: credit, and ShareAlike for anything published that copies it).

  python -I .../verse.py Gen 1:1 --lxx          an Old Testament passage, with [L] lines: the LXX verses the map
                                                places at each BSB verse, under the LXX's own address
  python -I .../verse.py Isa 7:14 --lxx --bsb   [L] and [B] lines only; with --greek, [H] and [L] only
  python -I .../verse.py lxx Ps 22:1            the LXX in its own numbering (Ps 22 is the BSB's Psalm 23)
  python -I .../verse.py lxx Ps 22              a whole LXX chapter
  python -I .../verse.py lxx 3Kgdms 2:35a-35c   a range, by the order of the source (labels such as 35a allowed)
  python -I .../verse.py lxx Tob 1:1 Sir 0:0    any work, deuterocanonical books included (Sir 0:0 is the prologue)
  python -I .../verse.py lxx books              the 55 works: key, Greek title, English counterpart, cell counts

Placement. An [L] line stands at a BSB verse only when the map places it there: its chapter passed the stated check
(the LXX chapter's numbered verses are 1 to n, one English chapter with the same number, one less or one more has n
verses and passes run B1's anchor check at both ends, and no other does), and the verse passed the verse test (its own
English verse scores strictly higher with it than any other within three of its number, and it holds no printed verse
number; CELLS.md 18.4). An address says where a verse lines up, not that the two hold the same words. Lettered verses
(3Kgdms 2:35a), text the
source numbers by no verse (written with verse 0: psalm titles, the prologue of Sirach), the deuterocanonical books,
and every chapter the check does not map have no English address; verse.py lxx prints them. Where nothing is placed
at a BSB verse, the [L] line says so and names the unmapped LXX chapters that had that chapter as a candidate. Before
an LXX verse 1, the text its chapter has before verse 1 (verse 0, a psalm title) is printed, labeled, since the BSB
prints a psalm title inside its verse 1; that text keeps no English address.
Text. The cells keep the digitization's text as given, OCR errors and marks from the page included (CELLS.md 18.3);
nothing is corrected. Ecclesiastes has no text file in the source."""


def lxx_data():
    """(cells in canonical order, by English address: [cells], by LXX address: cell, the witness cell)."""
    global _lxx
    if _lxx is None:
        cells = []
        with open(LXX_CELLS, encoding="utf-8") as f:
            for line in f:
                cells.append(json.loads(line))
        with open(LXX_WITNESS, encoding="utf-8") as f:
            w = json.load(f)
        by_eng, by_lxx = {}, {}
        for c in cells:
            by_lxx[c["lxx_address"]] = c
            if c["address"]:
                by_eng.setdefault(c["address"], []).append(c)
        _lxx = (cells, by_eng, by_lxx, w)
    return _lxx


def lxx_note():
    w = lxx_data()[3]
    print(f"== Septuagint (--lxx): {w['name']}, {w['license']}. Each [L] line carries the LXX's own address; it is "
          f"placed at a BSB verse only where the map places it: its chapter passes the check and the verse the verse test "
          f"(verse.py lxx --help). Credit: "
          f"{w['attribution']}")


def lxx_english_chapter(work, ch):
    """The English chapter (book id, chapter) at the position of LXX chapter number ch in the work's counterpart
    (2 Esdras: Ezra's chapters, then Nehemiah's), or None."""
    if not work["english"] or not ch.isdigit():
        return None
    seq = [(b["id"], n) for e in work["english"].split("+") for b in CANON if b["id"] == e
           for n in range(1, b["chapters"] + 1)]
    return seq[int(ch) - 1] if 0 < int(ch) <= len(seq) else None


def lxx_lines(bid, c, v):
    """The [L] lines for BSB verse c:v of book bid."""
    cells, by_eng, by_lxx, w = lxx_data()
    out = []
    for x in by_eng.get(f"{bid}.{c}.{v}", []):
        k, lc, lv = x["lxx_address"].split(".")
        title = by_lxx.get(f"{k}.{lc}.0") if lv == "1" else None
        if title:
            out.append(f"{k} {lc}:0 [L] (before verse 1, numbered by no verse in the source; no English address) "
                       f"{title['text']}")
        out.append(f"{k} {lc}:{lv} [L] " + (x["text"] or "(empty in this digitization: the verse div holds only "
                                                         "notes)"))
    if out:
        return out
    works = {x["key"]: x for x in w["works"]}
    if not any(bid in (x["english"] or "").split("+") for x in w["works"]):
        return [f"{bid} {c}:{v} [L] (no Septuagint text on disk for this book: the source has no text file for it)"]
    tested, near = [], []
    for r in w["chapters"]:
        k, lc = r["lxx"].split(".")
        if r["eng"] == f"{bid}.{c}":  # a mapped chapter whose verse of this number the verse test left out
            for s in r.get("verse_test_left_out", []):
                n, why = s.split(": ", 1)
                if n == str(v):
                    tested.append(f"the verse test leaves out LXX {k} {lc}:{n} ({why}); verse.py lxx {k} {lc}:{n} "
                                  f"prints it")
            continue
        if r["eng"] is not None:
            continue
        named = any(s.startswith(f"{bid}.{c}:") for s in r.get("candidates", []))
        if named or ("candidates" not in r and lxx_english_chapter(works[k], lc) == (bid, c)):
            near.append((k, lc, r["why"]))
    parts = list(tested)
    if near:
        names = "; ".join(f"{k} {lc} ({why})" for k, lc, why in near)
        k, lc, _ = near[0]
        parts.append(f"the map leaves unmapped: {names}; verse.py lxx {k} {lc} prints the LXX in its own numbering")
    if not parts:
        return [f"{bid} {c}:{v} [L] (no LXX verse placed here)"]
    return [f"{bid} {c}:{v} [L] (no LXX verse placed here; {'; '.join(parts)})"]


def lxx_cmd(args):
    if not args or args[0] in ("-h", "--help"):
        print(LXX_HELP)
        return
    cells, _, by_lxx, w = lxx_data()
    label = {b["id"]: b["bsb_label"] for b in CANON}
    if args[0] == "books":
        for x in w["works"]:
            mine = [c for c in cells if c["lxx_address"].split(".")[0] == x["key"]]
            print(f"{x['key']:<7} {x['title']} | English: {x['english'] or 'none'} | cells {len(mine)}, with an "
                  f"English address {sum(1 for c in mine if c['address'])}")
        print(f"== source ({w['witness']}): {w['attribution']}")
        return
    keys = {norm_name(x["key"]): x["key"] for x in w["works"]}
    i = 0
    while i < len(args):
        key = keys.get(norm_name(args[i]))
        if key is None:
            raise SystemExit(f"unknown Septuagint work: {args[i]} (verse.py lxx books lists the keys)")
        if i + 1 >= len(args):
            raise SystemExit(f"missing reference after {args[i]}")
        m = re.match(r"^([^:\s]+)(?::([^-\s]+)(?:-([^-\s]+))?)?$", args[i + 1])
        if not m:
            raise SystemExit(f"cannot parse reference: {args[i + 1]}")
        ch, v1, v2 = m.group(1), m.group(2), m.group(3) or m.group(2)
        rows = [c for c in cells if c["lxx_address"].split(".")[:2] == [key, ch]]
        if not rows:
            print(f"no LXX chapter {key} {ch}")
            i += 2
            continue
        if v1 is not None:
            labels = [c["lxx_address"].split(".")[2] for c in rows]
            if v1 not in labels or v2 not in labels or labels.index(v2) < labels.index(v1):
                print(f"no LXX verses {key} {args[i + 1]} (this chapter's labels run {labels[0]} to {labels[-1]})")
                i += 2
                continue
            rows = rows[labels.index(v1):labels.index(v2) + 1]
        for c in rows:
            _, lc, lv = c["lxx_address"].split(".")
            if c["address"]:
                b, ec, ev = c["address"].split(".")
                where = f"BSB {label[b]} {ec}:{ev}"
            else:
                where = "no English address"
            print(f"{key} {lc}:{lv} [L] {c['text'] or '(empty in this digitization: the verse div holds only notes)'}"
                  f"  ({where})")
        i += 2
    print(f"== source ({w['witness']}): {w['attribution']}")


def take_book(argv, i):
    """Match the longest run of 1 to 3 arguments that names a book ('1 Sam', 'Song of Solomon'). Returns (book, next index)."""
    for n in (3, 2, 1):
        if i + n <= len(argv):
            b = find_book("".join(argv[i:i + n]))
            if b is not None:
                return b, i + n
    return None, i


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    if argv[0] == "xref":  # run E; before the flags below, which xref does not take
        xref(argv[1:])
        return
    if argv[0] in ("words", "lemma"):  # run F1; their own flags, and their own --help
        (words if argv[0] == "words" else lemma)(argv[1:])
        return
    if argv[0] == "strongs":  # run F2; its own --help
        strongs_entry(argv[1:])
        return
    if argv[0] == "interlinear":  # run F3; its own --help
        interlinear(argv[1:])
        return
    if argv[0] == "lxx":  # run C; its own --help
        lxx_cmd(argv[1:])
        return
    global QERE, LXX_ON
    mode = "both"
    if "--lxx" in argv:  # run C
        LXX_ON = True; argv = [a for a in argv if a != "--lxx"]
        if not argv:
            raise SystemExit("--lxx needs a passage, for example: verse.py Gen 1:1 --lxx (verse.py lxx --help)")
    if "--qere" in argv:
        QERE = True; argv = [a for a in argv if a != "--qere"]
    if "--bsb" in argv:
        mode = "bsb"; argv = [a for a in argv if a != "--bsb"]
    if "--greek" in argv:
        mode = "greek"; argv = [a for a in argv if a != "--greek"]
    if argv[0] == "books":
        list_books()
        return
    if argv[0] == "grep":
        if len(argv) < 3:
            raise SystemExit("usage: grep <term> <book|ot|nt|all|gospels> [--bsb]")
        grep(argv[1], "".join(argv[2:]), mode)
        return
    if argv[0] == "apparatus":
        if len(argv) < 3:
            raise SystemExit("usage: apparatus <book> <chapter:verse>")
        b = find_book("".join(argv[1:-1]))
        if b is None:
            raise SystemExit(f"unknown book: {' '.join(argv[1:-1])} (run verse.py books)")
        apparatus(b, argv[-1])
        return
    # passages: pairs of book ref
    i = 0
    while i < len(argv):
        b, j = take_book(argv, i)
        if b is None:
            raise SystemExit(f"unknown book: {argv[i]} (run verse.py books for the names accepted)")
        if j >= len(argv):
            raise SystemExit(f"missing reference after {' '.join(argv[i:j])}")
        show(b, argv[j], mode)
        i = j + 1


if __name__ == "__main__":
    main(sys.argv[1:])
