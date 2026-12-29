#!/usr/bin/env python3
"""The Hebrew-to-English verse map, texts/versification/heb-to-eng.json (written in run B1, moved to tools/ in run B2).

Usage (run from the gospels folder; VerseMap.xml is a downloaded file, so run with -I):
    python -I -B tools/build_verse_map.py <gospels folder>            write the map
    python -I -B tools/build_verse_map.py <gospels folder> --report   also print the interior diagnostic (see below)

Run B1 wrote and ran this code as texts/B1-baseline/scripts/build_versemap.py, with its anchor check in anchors.py
beside it; run B2 moved both here (this file and tools/verse_map_anchors.py), unchanged in what they write: a
rebuild gives a byte-identical map (texts/B2-progress.md). The map's header still names the B1 paths in made_by
and anchor_check.doc (MADE_BY and ANCHOR_DOC below), because those are the map's own record of what made it and
changing them would change the map's bytes, and with them the wlc witness. The copies under
texts/B1-baseline/scripts are B1's record; these files are the live ones.

Standard library only. Deterministic: two runs write byte-identical files. Inputs: texts/books.json, texts/wlc/<id>.txt,
the BSB book files, texts/versification/VerseMap.xml (a byte copy of the one in the morphhb download). It never guesses:
an input of an unexpected shape, or evidence below that no longer holds, stops the build with exit 2.

One entry per Hebrew verse. "eng" is the one English (BSB) verse that holds the whole Hebrew verse, or null.
Rules, in this order of preference (the brief for run B1):
  a  VerseMap.xml, the versification file that ships with the source. It compares the WLC with the KJV and, in its own
     words, "catalogs versification differences". A verse it lists gets the KJV verse it names; a verse it does not list,
     in a chapter it touches (in either numbering), keeps its number ("unlisted": true), since the file lists only the
     differences. That reading must cover every BSB verse of every English chapter it reaches, each verse at least
     once, and name no verse the BSB lacks; otherwise the build stops. A Hebrew verse that VerseMap splits between two
     KJV verses gets eng null and "split": the two English verses. The KJV is not the BSB, so each of the 7 partial
     entries was read against the BSB text (EVIDENCE below, checked on every build): the BSB follows 4 of them and
     not 3; those 3 are set aside for the BSB, and the verses they name are read as VerseMap reads any verse it does
     not list.
  b  identity, for a chapter VerseMap does not touch, whose Hebrew and BSB verse counts are equal, and whose first and
     last verses pass the anchor check (verse_map_anchors.py): over the first 4 verses, and again over the last 4, the Hebrew
     verses share more anchored words with the BSB verses of the same numbers than with the BSB verses one earlier
     or one later.
  c  unmapped: every other chapter. Its verses get eng null; the chapter is listed with its two verse counts.
The anchor check is also run on the first and last 4 English verses of every chapter rule a reaches, as evidence.
Where it does not pass there (Daniel 4 and 5, both Aramaic), the chapter stays rule a and is read by hand (READINGS,
also checked on every build).
"""
import collections
import hashlib
import json
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET



def _load_anchors():
    """tools/verse_map_anchors.py, loaded by path so that -I (which leaves the script's folder off sys.path) works."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "verse_map_anchors", os.path.join(os.path.dirname(os.path.abspath(__file__)), "verse_map_anchors.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


anchors = _load_anchors()
# The map's record of what made it (header fields made_by and anchor_check.doc), kept as run B1 wrote them: see the
# docstring. A later run that changes what the map says should name this file and its own run here.
MADE_BY = "texts/B1-baseline/scripts/build_versemap.py (run B1, 2026-11-09)"
ANCHOR_DOC = "texts/B1-baseline/scripts/anchors.py"

WINDOW = 4
NSV = "{http://www.APTBibleTools.com/namespace}"

# The 7 partial entries of VerseMap.xml, each read against the BSB text. A string check per entry is run on every
# build; "follows" says whether the BSB divides the verses as the KJV entry does.
EVIDENCE = (
    {"entry": ["1Kgs.18.34!a", "1Kgs.18.33!b"], "follows": False,
     "bsb": [["1Kgs.18.33", "ends", "placed it on the wood,"],
             ["1Kgs.18.34", "starts", "and said, “Fill four waterpots"]],
     "heb": [["1Kgs.18.34", "starts", "ויאמר מלאו ארבעה כדים"]],
     "why": "the BSB starts 18:34 with the words that start Hebrew 18:34 (he said, fill four jars), which the KJV "
            "puts at the end of its 18:33; so the BSB divides here as the Hebrew does"},
    {"entry": ["1Kgs.20.3!a", "1Kgs.20.2!b"], "follows": False,
     "bsb": [["1Kgs.20.2", "ends", "to Ahab king of Israel,"],
             ["1Kgs.20.3", "starts", "saying, “This is what Ben-hadad says"]],
     "heb": [["1Kgs.20.3", "starts", "ויאמר לו כה אמר בן הדד"]],
     "why": "the BSB starts 20:3 with the words that start Hebrew 20:3 (thus says Ben-hadad), which the KJV puts at "
            "the end of its 20:2; so the BSB divides here as the Hebrew does"},
    {"entry": ["1Kgs.22.21!b", "1Kgs.22.22!a"], "follows": False,
     "bsb": [["1Kgs.22.21", "ends", "‘By what means?’ asked the LORD."]],
     "heb": [["1Kgs.22.21", "ends", "ויאמר יהוה אליו במה"]],
     "why": "the BSB ends 22:21 with the words that end Hebrew 22:21 (the LORD said to him, by what?), which the KJV "
            "puts at the start of its 22:22; so the BSB divides here as the Hebrew does"},
    {"entry": ["1Kgs.22.44", "1Kgs.22.43!b"], "follows": True,
     "bsb": [["1Kgs.22.43", "contains", "The high places, however, were not removed"],
             ["1Kgs.22.44", "starts", "Jehoshaphat also made peace with the king of Israel."]],
     "heb": [["1Kgs.22.44", "starts", "אך הבמות לא סרו"]],
     "why": "the BSB ends 22:43 with the words of Hebrew 22:44 (but the high places were not removed), as the KJV does"},
    {"entry": ["Isa.63.19!b", "Isa.64.1"], "follows": True,
     "bsb": [["Isa.63.19", "ends", "like those not called by Your name."],
             ["Isa.64.1", "starts", "If only You would rend the heavens"]],
     "heb": [["Isa.63.19", "contains", "לא נקרא שמך עליהם לוא קרעת שמים"]],
     "why": "the BSB, as the KJV, puts the second half of Hebrew 63:19 (rend the heavens) in 64:1"},
    {"entry": ["Ps.13.6!a", "Ps.13.5"], "follows": True,
     "bsb": [["Ps.13.5", "starts", "But I have trusted in Your loving devotion"]],
     "heb": [["Ps.13.6", "contains", "בחסדך בטחתי"]],
     "why": "the BSB, as the KJV, gives the first half of Hebrew 13:6 (I trusted in your loving devotion) as 13:5"},
    {"entry": ["Ps.13.6!b", "Ps.13.6"], "follows": True,
     "bsb": [["Ps.13.6", "starts", "I will sing to the LORD"]],
     "heb": [["Ps.13.6", "contains", "אשירה ליהוה"]],
     "why": "the BSB, as the KJV, gives the second half of Hebrew 13:6 (I will sing to the LORD) as 13:6"},
)

# The rule a chapters whose anchor check did not pass, each read by hand. Rule a does not rest on the check (VerseMap is
# the source's own map), so these stay rule a; the reading is the evidence instead, checked on every build like EVIDENCE.
# Both are Daniel's Aramaic chapters: the learned word pairs come from the other books, almost all of them Hebrew.
READINGS = {
    "Dan.4": {"bsb": [["Dan.4.1", "contains", "Nebuchadnezzar"], ["Dan.4.37", "contains", "Nebuchadnezzar"]],
              "heb": [["Dan.3.31", "contains", "נבוכדנצר"], ["Dan.4.34", "contains", "נבוכדנצר"]],
              "why": "first verse: BSB 4:1 and Hebrew 3:31 both open with King Nebuchadnezzar's address to all peoples; "
                     "last verse: BSB 4:37 and Hebrew 4:34 both have Nebuchadnezzar praising the King of heaven"},
    "Dan.5": {"bsb": [["Dan.5.1", "contains", "Belshazzar"], ["Dan.5.31", "contains", "Darius"],
                      ["Dan.5.31", "contains", "sixty-two"]],
              "heb": [["Dan.5.1", "contains", "בלשאצר"], ["Dan.6.1", "contains", "דריוש"],
                      ["Dan.6.1", "contains", "שתין ותרתין"]],
              "why": "first verse: Belshazzar in BSB 5:1 and Hebrew 5:1; last verse: Darius and the number sixty-two in "
                     "BSB 5:31 and Hebrew 6:1"},
}

RULES = {
    "a": "VerseMap.xml (WLC against KJV, shipped with the source), read for the BSB: a listed verse gets the verse it "
         "names; an unlisted verse in a chapter it touches keeps its number (unlisted: true); coverage of every BSB "
         "verse checked; the 7 partial entries read against the BSB text (set_aside lists the 3 the BSB does not follow)",
    "b": "identity: VerseMap does not touch the chapter, the Hebrew and BSB verse counts are equal, and the anchor "
         "check passes at both ends (check)",
    "c": "unmapped: eng is null for every verse of the chapter; the chapter is listed in unmapped_chapters",
}


class ShapeError(Exception):
    pass


def skeleton(text):
    """Consonants only, words joined by one space: points and accents removed, maqaf and paseq made spaces."""
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return " ".join(w for w in re.split("[^א-ת]+", bare) if w)


def read_verses(path, label):
    out = {}
    with open(path, "rb") as f:
        data = f.read().decode("utf-8")
    if data.startswith("\ufeff"):
        raise ShapeError("%s: byte order mark" % path)
    for n, line in enumerate(data.split("\n")[:-1] if data.endswith("\n") else data.split("\n"), 1):
        line = line[:-1] if line.endswith("\r") else line
        ref, _, text = line.partition("\t")
        m = re.match(r"^(.+) ([1-9][0-9]*):([1-9][0-9]*)$", ref)
        if not m or m.group(1) != label:
            raise ShapeError("%s line %d: reference %r" % (path, n, ref))
        key = (int(m.group(2)), int(m.group(3)))
        if key in out:
            raise ShapeError("%s line %d: duplicate %s" % (path, n, ref))
        out[key] = text.rstrip(" \t\r")
    return out


def addr(bid, key):
    return "%s.%d.%d" % (bid, key[0], key[1])


def parse_addr(a):
    m = re.match(r"^([1-3]?[A-Za-z]+)\.([1-9][0-9]*)\.([1-9][0-9]*)(?:!([ab]))?$", a)
    if not m:
        raise ShapeError("VerseMap.xml: address %r" % a)
    return m.group(1), (int(m.group(2)), int(m.group(3))), m.group(4)


def load(gospels):
    T = os.path.join(gospels, "texts")
    with open(os.path.join(T, "books.json"), "rb") as f:
        books = [b for b in json.loads(f.read().decode("utf-8"))["books"] if b["testament"] == "OT"]
    heb = {b["id"]: read_verses(os.path.join(T, "wlc", b["id"] + ".txt"), b["id"]) for b in books}
    eng = {b["id"]: read_verses(os.path.join(T, b["file"]), b["bsb_label"]) for b in books}
    vm_path = os.path.join(T, "versification", "VerseMap.xml")
    with open(vm_path, "rb") as f:
        vm_bytes = f.read()
    root = ET.fromstring(vm_bytes)
    if root.tag != NSV + "verseMap":
        raise ShapeError("VerseMap.xml: root is not verseMap")
    entries = []
    for bk in root:
        if bk.tag != NSV + "book":
            raise ShapeError("VerseMap.xml: unexpected element %s" % bk.tag)
        for v in bk:
            if v.tag != NSV + "verse" or set(v.attrib) != {"wlc", "kjv", "type"} or v.get("type") not in ("full", "partial"):
                raise ShapeError("VerseMap.xml: unexpected entry %r" % (v.attrib,))
            wb, wk, wp = parse_addr(v.get("wlc"))
            kb, kk, kp = parse_addr(v.get("kjv"))
            if wb != bk.get("osisID") or kb != wb:
                raise ShapeError("VerseMap.xml: an entry across books: %r" % (v.attrib,))
            if (v.get("type") == "partial") != bool(wp or kp):
                raise ShapeError("VerseMap.xml: type and part marks disagree: %r" % (v.attrib,))
            entries.append({"book": wb, "wlc": v.get("wlc"), "kjv": v.get("kjv"), "type": v.get("type"),
                            "wkey": wk, "wpart": wp, "kkey": kk, "kpart": kp})
    comment = re.search(rb"<!--(.*?)-->", vm_bytes, re.S)
    said = " ".join(comment.group(1).decode("utf-8").split()) if comment else ""
    return books, heb, eng, entries, hashlib.sha256(vm_bytes).hexdigest(), said


def check_evidence(heb, eng, entries):
    partial = [(e["wlc"], e["kjv"]) for e in entries if e["type"] == "partial"]
    if sorted(partial) != sorted(tuple(x["entry"]) for x in EVIDENCE):
        raise ShapeError("VerseMap.xml partial entries are not the 7 read for the BSB: %s" % partial)
    for x in list(EVIDENCE) + list(READINGS.values()):
        for side, table, norm in (("bsb", eng, lambda s: s), ("heb", heb, skeleton)):
            for a, how, words in x[side]:
                bid, key, _ = parse_addr(a)
                text = norm(table[bid].get(key, ""))
                ok = {"starts": text.startswith(words), "ends": text.endswith(words), "contains": words in text}[how]
                if not ok:
                    raise ShapeError("evidence no longer holds: %s %s %s %r" % (side, a, how, words))


def build(gospels, report=False):
    books, heb, eng, entries, vm_sha, said = load(gospels)
    check_evidence(heb, eng, entries)
    set_aside = {tuple(x["entry"]) for x in EVIDENCE if not x["follows"]}
    used = [e for e in entries if (e["wlc"], e["kjv"]) not in set_aside]
    by_book = {b["id"]: b for b in books}

    # ---- rule a: the chapters VerseMap touches, for the BSB (set-aside entries removed) ----
    touched_heb, touched_eng, listed = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(list)
    for e in used:
        touched_heb[e["book"]].add(e["wkey"][0])
        touched_eng[e["book"]].add(e["kkey"][0])
        listed[(e["book"], e["wkey"])].append(e)
    verses, chapters = {}, []
    for b in books:
        bid = b["id"]
        a_chapters = touched_heb[bid] | touched_eng[bid]
        for key in sorted(heb[bid]):
            if key[0] not in a_chapters:
                continue
            ents = listed.get((bid, key), [])
            rec = {"heb": addr(bid, key), "rule": "a"}
            if not ents:
                if key not in eng[bid]:
                    raise ShapeError("%s: unlisted, and the BSB has no verse with that number" % addr(bid, key))
                rec.update(eng=addr(bid, key), unlisted=True)
            elif any(x["wpart"] for x in ents):
                # VerseMap splits this Hebrew verse: its parts go to different KJV verses; the part not listed keeps
                # the verse's own number
                parts = {x["wpart"]: x["kkey"] for x in ents}
                for p in ("a", "b"):
                    parts.setdefault(p, key)
                split = sorted({parts["a"], parts["b"]})
                if len(split) != 2 or any(k not in eng[bid] for k in split):
                    raise ShapeError("%s: a split VerseMap cannot place in the BSB" % addr(bid, key))
                rec.update(eng=None, split=[addr(bid, k) for k in split])
            else:
                if len(ents) != 1 or ents[0]["kkey"] not in eng[bid]:
                    raise ShapeError("%s: VerseMap target not one BSB verse" % addr(bid, key))
                rec["eng"] = addr(bid, ents[0]["kkey"])
            if ents:
                rec["entry"] = [[x["wlc"], x["kjv"], x["type"]] for x in ents]
            verses[(bid, key)] = rec
    # coverage of every BSB verse of each English chapter rule a reaches
    cover = collections.Counter()
    for (bid, key), r in verses.items():
        for a in ([r["eng"]] if r.get("eng") else r.get("split", [])):
            cover[a] += 1
    eng_only = []
    for b in books:
        bid = b["id"]
        for c in sorted(touched_eng[bid] | touched_heb[bid]):
            if c > b["chapters"]:
                continue
            for v in range(1, b["verses_per_chapter"][c - 1] + 1):
                if cover["%s.%d.%d" % (bid, c, v)] == 0:
                    eng_only.append("%s.%d.%d" % (bid, c, v))
    # ---- rule b candidates ----
    cands = []
    for b in books:
        bid = b["id"]
        nheb = collections.Counter(k[0] for k in heb[bid])
        for c in sorted(nheb):
            if (bid, (c, 1)) in verses:
                continue
            ne = b["verses_per_chapter"][c - 1] if c <= b["chapters"] else 0
            cands.append((bid, c, nheb[c], ne))
    pairs = [(bid, heb[bid][(c, v)], eng[bid][(c, v)]) for bid, c, nh, ne in cands if nh == ne for v in range(1, nh + 1)]
    lex = anchors.Lexicon(pairs)

    ekeys = {bid: sorted(eng[bid]) for bid in eng}
    eidx = {bid: {k: i for i, k in enumerate(ekeys[bid])} for bid in eng}
    memo = {}

    def score(bid, htext, ekey):
        k = (bid, htext, ekey)
        if k not in memo:
            memo[k] = lex.anchors(htext, eng[bid][ekey], bid)
        return memo[k]

    def window_check(bid, window, hebtext):
        """window: English keys; hebtext(ekey) -> Hebrew text aligned with it ('' for none). Returns the check record."""
        s = []
        for d in (-1, 0, 1):
            tot = 0
            for ek in window:
                h = hebtext(ek)
                j = eidx[bid][ek] + d
                if h and 0 <= j < len(ekeys[bid]):
                    tot += len(score(bid, h, ekeys[bid][j]))
            s.append(tot)
        return {"scores": s, "pass": s[1] >= 1 and s[1] > s[0] and s[1] > s[2]}

    def ends(bid, c, n, hebtext):
        first = [(c, v) for v in range(1, min(WINDOW, n) + 1)]
        last = [(c, v) for v in range(max(1, n - WINDOW + 1), n + 1)]
        out = {}
        for name, win, edge in (("first", first, first[0]), ("last", last, last[-1])):
            r = window_check(bid, win, hebtext)
            h = hebtext(edge)
            r["verse"] = addr(bid, edge)
            r["anchors"] = [[a[0], a[1]] for a in score(bid, h, edge)] if h else []
            out[name] = r
        return out

    # rule b: identity chapters with the check
    unmapped = []
    for bid, c, nh, ne in cands:
        rec = {"chapter": "%s.%d" % (bid, c), "heb_verses": nh, "eng_verses": ne}
        if nh == ne:
            chk = ends(bid, c, nh, lambda ek, bid=bid: heb[bid].get(ek, ""))
            rec["check"] = chk
            ok = chk["first"]["pass"] and chk["last"]["pass"]
        else:
            ok = False
            rec["why"] = "the Hebrew and BSB verse counts differ"
        rec["rule"] = "b" if ok else "c"
        if not ok and "why" not in rec:
            rec["why"] = "the anchor check failed at the %s" % " and ".join(
                n for n in ("first", "last") if not rec["check"][n]["pass"])
        if not ok:
            unmapped.append({"chapter": rec["chapter"], "heb_verses": nh, "eng_verses": ne, "why": rec["why"]})
        chapters.append(rec)
        for v in range(1, nh + 1):
            verses[(bid, (c, v))] = {"heb": addr(bid, (c, v)), "rule": rec["rule"],
                                     "eng": addr(bid, (c, v)) if ok else None}
    # rule a: the same check on the English chapters it reaches, as evidence
    heb_for = collections.defaultdict(list)
    for (bid, key) in sorted(verses, key=lambda x: (by_book[x[0]]["order"], x[1])):
        r = verses[(bid, key)]
        if r["rule"] == "a" and r.get("eng"):
            heb_for[r["eng"]].append(heb[bid][key])
    a_checks = []
    for b in books:
        bid = b["id"]
        for c in sorted(touched_eng[bid] | touched_heb[bid]):
            if c > b["chapters"]:
                continue
            n = b["verses_per_chapter"][c - 1]
            chk = ends(bid, c, n, lambda ek, bid=bid: " ".join(heb_for.get(addr(bid, ek), [])))
            rec = {"eng_chapter": "%s.%d" % (bid, c), "eng_verses": n,
                   "heb_verses_mapped_in": sum(len(heb_for.get("%s.%d.%d" % (bid, c, v), []))
                                               for v in range(1, n + 1)),
                   "check": chk, "pass": chk["first"]["pass"] and chk["last"]["pass"]}
            if rec["eng_chapter"] in READINGS:
                rec["read_by_hand"] = READINGS[rec["eng_chapter"]]
            a_checks.append(rec)
    failed = sorted(x["eng_chapter"] for x in a_checks if not x["pass"])
    if failed != sorted(READINGS):
        raise ShapeError("rule a chapters whose check failed are %s; each needs a reading by hand in READINGS, and "
                         "READINGS names %s" % (failed, sorted(READINGS)))
    for b in books:
        bid = b["id"]
        for c in sorted(touched_heb[bid] | touched_eng[bid]):
            nh = sum(1 for k in heb[bid] if k[0] == c)
            if nh == 0:
                continue
            ne = b["verses_per_chapter"][c - 1] if c <= b["chapters"] else 0
            chapters.append({"chapter": "%s.%d" % (bid, c), "heb_verses": nh, "eng_verses": ne, "rule": "a"})
    chapters.sort(key=lambda r: (by_book[r["chapter"].split(".")[0]]["order"], int(r["chapter"].split(".")[1])))

    # control: every rule b candidate checked as if its Hebrew stood one verse later, then one verse earlier
    control = {"tested": 0, "false_pass": 0, "false_pass_one_end": 0}
    for bid, c, nh, ne in cands:
        if nh != ne or nh < 2:
            continue
        for d in (1, -1):
            def shifted(ek, bid=bid, d=d):
                j = eidx[bid][ek] - d
                return heb[bid].get(ekeys[bid][j], "") if 0 <= j < len(ekeys[bid]) and ekeys[bid][j][0] == c else ""
            chk = ends(bid, c, nh, shifted)
            control["tested"] += 1
            control["false_pass"] += chk["first"]["pass"] and chk["last"]["pass"]
            control["false_pass_one_end"] += chk["first"]["pass"] != chk["last"]["pass"]
    # each partial entry's reading is noted on the Hebrew verse it names, whatever rule mapped that verse
    for x in EVIDENCE:
        bid, key, _ = parse_addr(x["entry"][0])
        verses[(bid, key)].setdefault("notes", []).append(
            ("VerseMap partial entry %s to %s, followed by the BSB: " if x["follows"] else
             "VerseMap partial entry %s to %s, set aside for the BSB: ") % tuple(x["entry"]) + x["why"])
    # ---- output ----
    order = sorted(verses, key=lambda x: (by_book[x[0]]["order"], x[1]))
    if len(order) != sum(len(heb[b["id"]]) for b in books):
        raise ShapeError("not every Hebrew verse has an entry")
    vlist = []
    for k in order:
        r = verses[k]
        out = {"heb": r["heb"], "eng": r.get("eng"), "rule": r["rule"]}
        for f in ("unlisted", "split", "entry", "notes"):
            if f in r:
                out[f] = r[f]
        vlist.append(out)
    counts = collections.OrderedDict()
    per_book = collections.OrderedDict()
    for b in books:
        bid = b["id"]
        rs = [verses[(bid, k)] for k in sorted(heb[bid])]
        per_book[bid] = {"heb_verses": len(rs),
                         "a": sum(r["rule"] == "a" and r.get("eng") is not None for r in rs),
                         "a_split": sum(r["rule"] == "a" and r.get("eng") is None for r in rs),
                         "b": sum(r["rule"] == "b" for r in rs),
                         "c": sum(r["rule"] == "c" for r in rs)}
    for f in ("heb_verses", "a", "a_split", "b", "c"):
        counts[f] = sum(p[f] for p in per_book.values())
    counts["a_unlisted"] = sum(1 for r in vlist if r.get("unlisted"))
    counts["chapters"] = dict(sorted(collections.Counter(r["rule"] for r in chapters).items()))
    counts["eng_verses_with_hebrew"] = len(cover) + sum(1 for r in vlist if r["rule"] == "b")
    header = collections.OrderedDict([
        ("kind", "verse-map"),
        ("from", "wlc: Hebrew numbering (texts/wlc, from the OSIS osisIDs)"),
        ("to", "bsb: English numbering (texts/books.json verses_per_chapter)"),
        ("made_by", MADE_BY),
        ("eng_means", "the one English verse that holds the whole Hebrew verse; null when the map gives none (rule c, or "
                      "a Hebrew verse that VerseMap splits between two English verses, listed in split)"),
        ("rules", RULES),
        ("source_map", {"file": "versification/VerseMap.xml", "sha256": vm_sha, "entries": len(entries),
                        "full": sum(e["type"] == "full" for e in entries),
                        "partial": sum(e["type"] == "partial" for e in entries), "its_comment": said}),
        ("set_aside", [{"entry": x["entry"], "why": x["why"], "bsb": x["bsb"], "heb": x["heb"]}
                       for x in EVIDENCE if not x["follows"]]),
        ("followed_partials", [{"entry": x["entry"], "why": x["why"], "bsb": x["bsb"], "heb": x["heb"]}
                               for x in EVIDENCE if x["follows"]]),
        ("anchor_check", {"window": WINDOW, "min_co": anchors.MIN_CO, "min_dice": anchors.MIN_DICE,
                          "training_pairs": lex.n_pairs, "doc": ANCHOR_DOC,
                          "control": control}),
        ("counts", counts),
        ("per_book", per_book),
        ("english_without_hebrew", eng_only),
        ("unmapped_chapters", unmapped),
        ("rule_a_checks_failed", [{"eng_chapter": x["eng_chapter"], "read_by_hand": x["read_by_hand"]}
                                  for x in a_checks if not x["pass"]]),
    ])
    text = "{\n" + "".join("  %s: %s,\n" % (json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in header.items())
    for name, rows in (("rule_a_checks", a_checks), ("chapters", chapters)):
        text += '  "%s": [\n' % name + ",\n".join("    " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n  ],\n"
    text += '  "verses": [\n' + ",\n".join("    " + json.dumps(r, ensure_ascii=False) for r in vlist) + "\n  ]\n}\n"
    json.loads(text)
    path = os.path.join(gospels, "texts", "versification", "heb-to-eng.json")
    with open(path + ".tmp", "wb") as f:
        f.write(text.encode("utf-8"))
    os.replace(path + ".tmp", path)
    print("heb-to-eng.json: %d Hebrew verses; a %d (of them unlisted %d), a split %d, b %d, c %d; chapters %s; "
          "English verses with no Hebrew %s; rule a checks failed (read by hand) %s; control false passes %d of %d" % (
              counts["heb_verses"], counts["a"], counts["a_unlisted"], counts["a_split"], counts["b"], counts["c"],
              dict(counts["chapters"]), eng_only, [x["eng_chapter"] for x in header["rule_a_checks_failed"]],
              control["false_pass"],
              control["tested"]))
    if report:
        interior(books, heb, eng, verses, ekeys, eidx, score, by_book)
    return 0


def interior(books, heb, eng, verses, ekeys, eidx, score, by_book):
    """Diagnostic only, not a rule: inside every mapped chapter, each run of 4 English verses whose Hebrew scores
    higher against the BSB shifted by one verse than as mapped. Printed for a reader; nothing depends on it."""
    heb_for = collections.defaultdict(list)
    for (bid, key), r in verses.items():
        if r.get("eng"):
            heb_for[r["eng"]].append(heb[bid][key])
    flagged = 0
    for b in books:
        bid = b["id"]
        for c in range(1, b["chapters"] + 1):
            n = b["verses_per_chapter"][c - 1]
            for start in range(1, max(1, n - WINDOW + 1) + 1):
                win = [(c, v) for v in range(start, min(n, start + WINDOW - 1) + 1)]
                if not all(heb_for.get(addr(bid, k)) for k in win):
                    continue
                s = []
                for d in (-1, 0, 1):
                    tot = 0
                    for ek in win:
                        j = eidx[bid][ek] + d
                        if 0 <= j < len(ekeys[bid]):
                            tot += len(score(bid, " ".join(heb_for[addr(bid, ek)]), ekeys[bid][j]))
                    s.append(tot)
                if max(s[0], s[2]) > s[1]:
                    flagged += 1
                    print("INTERIOR %s %d:%d-%d scores (one earlier, as mapped, one later) %s" % (
                        bid, c, win[0][1], win[-1][1], s))
    print("interior windows where a shift scores higher: %d" % flagged)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if a != "--report"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    try:
        sys.exit(build(args[0], "--report" in sys.argv[1:]))
    except ShapeError as e:
        print("build_versemap: %s" % e, file=sys.stderr)
        sys.exit(2)
