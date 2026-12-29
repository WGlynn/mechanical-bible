#!/usr/bin/env python3
"""The WLC importer (written in run B1, moved to tools/ in run B2): the Westminster Leningrad Codex from the Open Scriptures Hebrew Bible OSIS files into
texts/wlc/<id>.txt (one verse per line) and texts/wlc-morph/<id>.jsonl (every token of every verse).

Usage (the source folder is an untrusted download, so run with -I and pass paths as arguments):
    python -I -B tools/import_wlc.py texts/_raw/morphhb texts

Run B1 wrote and ran this code as texts/B1-baseline/scripts/import_wlc.py; run B2 moved it here unchanged in what it
writes (a rebuild with this file gives byte-identical texts/wlc, texts/wlc-morph and texts/versification/VerseMap.xml;
texts/B2-progress.md). The copy under texts/B1-baseline/scripts is B1's record; this file is the live one.

Standard library only. Deterministic: two runs write byte-identical files. Any input of an unexpected shape stops
the import with exit 2 before anything is written.

Text line, texts/wlc/<id>.txt: "<id> <chapter>:<verse><TAB><text>", in the Hebrew numbering the OSIS osisID gives,
UTF-8 without BOM, LF line ends, a final LF. The text is built from the verse's children in document order:
  - w (a word): its text exactly as given, with the morpheme divider "/" removed (the OSHB puts it inside words as
    markup; it is not part of the text). Letters inside a word that the OSIS marks large, small or suspended are
    kept as letters; the mark itself is recorded in the morph file only.
  - seg x-maqqef, x-sof-pasuq, x-paseq: its text (U+05BE, U+05C3, U+05C0) as given.
  - seg x-pe and x-samekh (the open and closed section marks) and x-reversednun (the inverted nun): left out of the
    text line. They are layout and scribal marks around the words, not words. Kept in the morph file.
  - note (Qere readings, WLC and OSHB notes): left out of the text line. Kept in the morph file.
  - A child whose tail holds whitespace is followed by one space. Runs of spaces become one; the ends are stripped.
    Where the OSIS has no whitespace between two children (a word and its maqaf, a word and sof pasuq, and 12
    places where two words are written as one), nothing is inserted.
The text is not NFC-normalized here: the file keeps the source's character order. The verse cells apply NFC
(texts/cells/CELLS.md sections 4 and 12).

Morph line, texts/wlc-morph/<id>.jsonl: one canonical JSON object per verse (keys sorted, no spaces, non-ASCII as
itself), {"heb_address": "Gen.1.1", "tokens": [...]}, each token one child of the verse, in order:
  {"t": "w", "text": <as given, "/" kept>, "lemma", "morph", "id", "n" (if given), "type" (if given),
   "marks" (if any: [[seg type, text], ...]), "space": <whitespace follows>}
  {"t": "seg", "type", "text", "subType" (if given: x-ketiv, a maqaf written in the Ketiv), "space"}
  {"t": "note", "attrs": {...}, "content": [...], "space"}; content is a list of strings (whitespace-only strings
   dropped) and elements {"tag", "attrs", "content"}.
Nothing was built on the morph files in run B1. Since run B2, tools/build_cells.py makes the qere cells from them
(texts/cells/CELLS.md section 13).

Two source files are also copied byte for byte: LICENSE.md to texts/wlc/LICENSE.md (the license and attribution travel
with the text) and VerseMap.xml to texts/versification/VerseMap.xml (the input of build_versemap.py). And
texts/wlc/source-sha256.txt records the sha256 of every downloaded file read (the 39 OSIS files, LICENSE.md,
VerseMap.xml), one "<sha256>  <file name>" line each, sorted by name (the sha256sum layout), so anyone holding the same
download can check that the texts here were made from it.
"""
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

NS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
TEXT_SEGS = ("x-maqqef", "x-sof-pasuq", "x-paseq")
SKIP_SEGS = ("x-pe", "x-samekh", "x-reversednun")
INNER_SEGS = ("x-large", "x-small", "x-suspended")
W_ATTRS = ("lemma", "morph", "id", "n", "type")


class ShapeError(Exception):
    pass


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def local(tag):
    if not tag.startswith(NS):
        raise ShapeError("element outside the OSIS namespace: %s" % tag)
    return tag[len(NS):]


def generic(el):
    out = {"tag": local(el.tag), "attrs": dict(sorted(el.attrib.items())), "content": []}
    if el.text and el.text.strip():
        out["content"].append(el.text)
    for c in el:
        out["content"].append(generic(c))
        if c.tail and c.tail.strip():
            out["content"].append(c.tail)
    return out


def has_space(tail):
    if tail is None or tail == "":
        return False
    if tail.strip():
        raise ShapeError("text outside an element: %r" % tail)
    return True


def word(el, where):
    for a in el.attrib:
        if a not in W_ATTRS:
            raise ShapeError("%s: unexpected attribute %s on w" % (where, a))
    marks = []
    for c in el:
        if local(c.tag) != "seg" or c.get("type") not in INNER_SEGS or len(c):
            raise ShapeError("%s: unexpected element inside a word" % where)
        marks.append([c.get("type"), c.text or ""])
    raw = "".join(el.itertext())
    if not raw or re.search(r"\s", raw):
        raise ShapeError("%s: a word that is empty or holds whitespace: %r" % (where, raw))
    tok = {"t": "w", "text": raw}
    for a in W_ATTRS:
        if el.get(a) is not None:
            tok[a] = el.get(a)
    if marks:
        tok["marks"] = marks
    return tok, raw.replace("/", "")


def verse(v, where):
    if v.text and v.text.strip():
        raise ShapeError("%s: text before the first element" % where)
    parts, tokens = [], []
    for c in v:
        tag = local(c.tag)
        space = has_space(c.tail)
        if tag == "w":
            tok, text = word(c, where)
            parts.append(text)
        elif tag == "seg":
            typ = c.get("type")
            if len(c) or set(c.attrib) - {"type", "subType"} or (c.get("subType") not in (None, "x-ketiv")):
                raise ShapeError("%s: unexpected seg shape" % where)
            if typ in TEXT_SEGS:
                parts.append(c.text or "")
            elif typ not in SKIP_SEGS:
                raise ShapeError("%s: unknown seg type %r" % (where, typ))
            tok = {"t": "seg", "type": typ, "text": c.text or ""}
            if c.get("subType"):
                tok["subType"] = c.get("subType")  # x-ketiv: a maqaf of the Ketiv (6 places); kept in the text
        elif tag == "note":
            g = generic(c)
            tok = {"t": "note", "attrs": g["attrs"], "content": g["content"]}
        else:
            raise ShapeError("%s: unexpected element %s in a verse" % (where, tag))
        tok["space"] = space
        tokens.append(tok)
        if space:
            parts.append(" ")
    text = re.sub(" +", " ", "".join(parts)).strip(" ")
    if not text or re.search(r"[\t\r\n]", text):
        raise ShapeError("%s: empty text, or a TAB or line end in it" % where)
    return text, tokens


def book(path, bid):
    root = ET.parse(path).getroot()
    if local(root.tag) != "osis":
        raise ShapeError("%s: root is not osis" % path)
    texts = root.findall(NS + "osisText")
    if len(texts) != 1:
        raise ShapeError("%s: not one osisText" % path)
    divs = texts[0].findall(NS + "div")
    if len(divs) != 1 or divs[0].get("osisID") != bid or divs[0].get("type") != "book":
        raise ShapeError("%s: not one book div with osisID %s" % (path, bid))
    lines, morph = [], []
    for ci, ch in enumerate(list(divs[0]), 1):
        if local(ch.tag) != "chapter" or ch.get("osisID") != "%s.%d" % (bid, ci):
            raise ShapeError("%s: chapter %d is not %s.%d" % (path, ci, bid, ci))
        for vi, v in enumerate(ch, 1):
            want = "%s.%d.%d" % (bid, ci, vi)
            if local(v.tag) != "verse" or v.get("osisID") != want or set(v.attrib) != {"osisID"}:
                raise ShapeError("%s: verse %d of chapter %d is not %s" % (path, vi, ci, want))
            text, tokens = verse(v, want)
            lines.append("%s %d:%d\t%s\n" % (bid, ci, vi, text))
            morph.append(canonical({"heb_address": want, "tokens": tokens}) + "\n")
    return "".join(lines).encode("utf-8"), "".join(morph).encode("utf-8")


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, texts = argv
    with open(os.path.join(texts, "books.json"), "rb") as f:
        books = [b for b in json.loads(f.read().decode("utf-8"))["books"] if b["testament"] == "OT"]
    have = sorted(f[:-4] for f in os.listdir(src) if f.endswith(".xml") and f != "VerseMap.xml")
    if sorted(b["id"] for b in books) != have:
        raise ShapeError("the source books are not the 39 Old Testament ids of books.json: %s" % have)
    out = {}
    for b in books:
        t, m = book(os.path.join(src, b["id"] + ".xml"), b["id"])
        out[os.path.join(texts, "wlc", b["id"] + ".txt")] = t
        out[os.path.join(texts, "wlc-morph", b["id"] + ".jsonl")] = m
    for name, dest in (("LICENSE.md", "wlc"), ("VerseMap.xml", "versification")):
        with open(os.path.join(src, name), "rb") as f:
            out[os.path.join(texts, dest, name)] = f.read()
    names = sorted([b["id"] + ".xml" for b in books] + ["LICENSE.md", "VerseMap.xml"])
    sums = []
    for name in names:
        with open(os.path.join(src, name), "rb") as f:
            sums.append("%s  %s\n" % (hashlib.sha256(f.read()).hexdigest(), name))
    out[os.path.join(texts, "wlc", "source-sha256.txt")] = "".join(sums).encode("ascii")
    for d in ("wlc", "wlc-morph", "versification"):
        os.makedirs(os.path.join(texts, d), exist_ok=True)
    n = 0
    for path in sorted(out):
        with open(path + ".tmp", "wb") as f:
            f.write(out[path])
        os.replace(path + ".tmp", path)
        if path.endswith(".txt") and os.path.basename(path)[:-4] in {b["id"] for b in books}:
            n += out[path].count(b"\n")
    print("import_wlc: %d books, %d verse lines, written to %s/wlc and %s/wlc-morph" % (len(books), n, texts, texts))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except ShapeError as e:
        print("import_wlc: %s" % e, file=sys.stderr)
        sys.exit(2)
