#!/usr/bin/env python3
"""Build the claim, finding and document cells of theme 1 (run P1; spec: themes/01-kingdom-of-god/cells/CLAIMS.md).

Standard library only. Deterministic: running it twice writes byte-identical files.

    python -B tools/build_claims.py                  build themes/01-kingdom-of-god/cells/ (claims.jsonl,
                                                     findings.jsonl, document.json, ledger.jsonl); a cell file
                                                     whose cells changed is recorded in the ledger, which
                                                     needs --reason
    python -B tools/build_claims.py --reason "TEXT"  the reason written on the ledger lines a rebuild appends
    python -B tools/build_claims.py --verify         recompute everything, compare bytes with the cell files,
                                                     replay the ledger, prove Part 1 is reproduced; exit 0 on
                                                     match, 1 on mismatch
    python -B tools/build_claims.py --check          the type check (PROTOCOL.md rule 2), a report: exit 0 always

Inputs: themes/01-kingdom-of-god/KINGDOM-OF-GOD.md, 04-adversarial-log.md and index.json (made by
tools/check_quotes.py --index, which must be fresh for the document: its sha256 is compared), texts/books.json, and
tools/check_quotes.py itself (its quotation pattern, its norm() and its reference parser are imported, not copied).

Exit 2 on any input that does not have the expected shape (the build fails loud, never guesses).
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import unicodedata

GOSPELS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEME = "01-kingdom-of-god"
THEME_DIR = os.path.join(GOSPELS, "themes", THEME)
DOC = "KINGDOM-OF-GOD.md"
LOG = "04-adversarial-log.md"
OUT = os.path.join(THEME_DIR, "cells")
SPENT = os.path.join(OUT, "spent")
FILES = ("claims.jsonl", "findings.jsonl", "document.json")  # ledger order
TRAILING = " \t\r"  # CELLS.md section 4
HEX64 = re.compile(r"^[0-9a-f]{64}$")

READER = {
    "wrote": "synthesis run 2026-11-08, fix pass 2026-11-09 01:10, cut pass 2026-11-09 12:31, "
             "citation fix 2026-11-09 13:50 (session)",
    "extraction": "run P1 2026-11-09",
}
FINDING_READER = {
    "wrote": "reviewer agent 2026-11-08, working from the synthesis as saved at 19:21 CT (the log's line 3)",
    "extraction": "run P1 2026-11-09",
}
GENESIS_REASON = "P1 genesis, theme 1"
# The genesis cells, as written by run P1 (CLAIMS.md). --verify checks the ledger still starts with them.
# claims.jsonl root, findings.jsonl root, document.json id.
P1_GENESIS = (
    "67c25018c8d9373a520f2ea632b5b9fea3318e8f3fb6f463533920795b2a5a2f",
    "f6048d7ef36c6d6d357adaa87cb8c3e3ca7eb3acfabc6ba44a45f53a3cb17237",
    "8928e215b365bba209288c9764e956b6ca91042986b2208f3db3aad394e72de7",
)

LABELS = ("TEXT", "WHERE THE LENSES AGREE", "WHERE THEY SPLIT", "READS IN", "CONFIDENCE")
MARKS = re.compile(r"\b(settled|probable|open)\b", re.I)
NEGATED = re.compile(r"(?:\bnot|\brather than)\s+$", re.I)
CLASSES = ("ERROR", "OVERSTATED", "UNLABELED", "STYLE")


class ShapeError(Exception):
    pass


# ============ The checker, imported (not copied) ============

def load_checker():
    """tools/check_quotes.py as a module. It reads sys.argv at import time (its command line runs at module
    level), so sys.argv is emptied while it loads and restored after."""
    saved = sys.argv
    sys.argv = [saved[0]]
    try:
        spec = importlib.util.spec_from_file_location(
            "check_quotes", os.path.join(GOSPELS, "tools", "check_quotes.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.argv = saved
    return mod


CQ = None


def checker():
    global CQ
    if CQ is None:
        CQ = load_checker()
    return CQ


# ============ Hashing rules (CELLS.md sections 2, 3, 7) ============

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def cell_id(cell):
    body = {k: v for k, v in cell.items() if k != "id"}
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def with_id(cell):
    out = dict(cell)
    out["id"] = cell_id(cell)
    return out


def merkle_root(ids):
    if not ids:
        raise ShapeError("Merkle root of an empty list is undefined")
    level = [bytes.fromhex(i) for i in ids]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest() for i in range(0, len(level), 2)]
    return level[0].hex()


def jsonl(cells):
    return "".join(canonical(c) + "\n" for c in cells).encode("utf-8")


def pretty(cell):
    return (json.dumps(cell, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


# ============ Reading a document ============

def read_doc_lines(path):
    """(raw bytes, decoded text, lines). Lines: split at LF, the empty piece after a final LF dropped, each line
    NFC with trailing SPACE, TAB and CR removed (CELLS.md section 4)."""
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ShapeError("%s: not UTF-8" % os.path.basename(path))
    if text.startswith("﻿"):
        raise ShapeError("%s: starts with a byte order mark" % os.path.basename(path))
    if not text.endswith("\n"):
        raise ShapeError("%s: no final LF" % os.path.basename(path))
    lines = []
    for n, piece in enumerate(text.split("\n")[:-1], 1):
        line = unicodedata.normalize("NFC", piece).rstrip(TRAILING)
        if line and line[-1].isspace():
            raise ShapeError("%s line %d: ends in whitespace outside the stripped set" % (os.path.basename(path), n))
        lines.append(line)
    return raw, text, lines


def block_text(lines):
    return "".join(line + "\n" for line in lines)


# ============ Sentences (the rule CLAIMS.md section 5 states) ============

SENT_END = re.compile(r"[.!?][\"”’')]*(?= [A-ZΑ-Ω\"“])")


def sentences(par):
    """Exact sentences of one paragraph, as (start, end) spans. A sentence ends at . ! or ? (with any closing
    quote marks or brackets right after it) when one space and then a capital letter (Latin or Greek) or an
    opening double quote follow; not after a single capital letter (an initial, as H. Richard Niebuhr), and not
    inside parentheses."""
    spans, start = [], 0
    for m in SENT_END.finditer(par):
        if par[m.start()] == "." and re.search(r"(?:^|[\s(])[A-Z]$", par[:m.start()]):
            continue
        if par.count("(", 0, m.start()) > par.count(")", 0, m.start()):
            continue
        spans.append((start, m.end()))
        start = m.end() + 1
    if start < len(par):
        spans.append((start, len(par)))
    return spans


def outside_brackets(text, i):
    """True when position i is outside every (...) and every straight or curly double-quoted span."""
    depth, quoted = 0, False
    for ch in text[:i]:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == '"':
            quoted = not quoted
        elif ch == "“":
            quoted = True
        elif ch == "”":
            quoted = False
    return depth == 0 and not quoted


def confidence_points(conf):
    """Sub-points of a CONFIDENCE paragraph (label removed), as exact substrings in order. Splits: between
    sentences; at "; " outside brackets and quotations; at ", and " right before a mark word. Each sub-point
    lists the mark words it states (exactly as written) and any it negates ("not settled", "rather than settled")."""
    cuts = []  # (start, end) of separators
    for a, b in sentences(conf)[:-1]:
        cuts.append((b, b + 1))
    for m in re.finditer(r"; ", conf):
        if outside_brackets(conf, m.start()):
            cuts.append((m.start(), m.end()))
    for m in re.finditer(r", and (?=(?:settled|probable|open)\b)", conf, re.I):
        if outside_brackets(conf, m.start()):
            cuts.append((m.start(), m.end()))
    cuts.sort()
    points, pos = [], 0
    for a, b in cuts + [(len(conf), len(conf))]:
        piece = conf[pos:a]
        if piece:
            marks, negated = [], []
            for m in MARKS.finditer(piece):
                (negated if NEGATED.search(piece[:m.start()]) else marks).append(m.group(0))
            points.append({"text": piece, "marks": marks, "negated": negated})
        pos = b
    joined = ""
    rest = conf
    for p in points:  # every character of the paragraph is in a sub-point or a separator
        i = rest.find(p["text"])
        if i < 0 or rest[:i] not in ("", " ", "; ", ", and "):
            raise ShapeError("CONFIDENCE split does not reproduce the paragraph")
        rest = rest[i + len(p["text"]):]
    if rest:
        raise ShapeError("CONFIDENCE split left text over: %r" % rest[:40])
    return points


# ============ References, through the checker's own parser ============

def refs_with_spans(line):
    """Every reference the checker parses on one line, as (start, end, label, book or None, start cv, end cv),
    in order. Named ones from check_quotes.references(); bare ones as its run D --index takes them (BARE matches
    outside the named runs, with BARE_RANGE read after). Built from the checker's own patterns."""
    cq = checker()
    where = []
    named, bare_count = cq.references(line, where)
    groups = {}
    for ref, (r, a, z) in zip(named, where):
        groups.setdefault(r, []).append((a, z, ref))
    spans = [(v[0][0], v[-1][1]) for _, v in sorted(groups.items())]
    out = [(a, z, ref[0], ref[1], ref[2], ref[3]) for v in groups.values() for a, z, ref in v]
    n = 0
    for m in cq.BARE.finditer(line):
        if any(a <= m.start() < z for a, z in spans):
            continue
        n += 1
        c, v = map(int, m.group(0).split(":"))
        r = cq.BARE_RANGE.match(line, m.end())
        e1, e2 = r.group("e1"), r.group("e2")
        end = (c, v) if e1 is None else ((c, int(e1)) if e2 is None else (int(e1), int(e2)))
        out.append((m.start(), r.end(), line[m.start():r.end()], None, (c, v), end))
    if n != bare_count:
        raise ShapeError("bare reference count differs from the checker's")
    return sorted(out, key=lambda x: x[0])


def expand(book, frm, to):
    """Every verse address from frm to to (inclusive) in a book of books.json."""
    (c1, v1), (c2, v2) = frm, to
    out = []
    for c in range(c1, c2 + 1):
        last = v2 if c == c2 else book["verses_per_chapter"][c - 1]
        for v in range(v1 if c == c1 else 1, last + 1):
            out.append("%s.%d.%d" % (book["id"], c, v))
    return out


def parse_addr(a):
    book, c, v = a.rsplit(".", 2)
    return book, (int(c), int(v))


# ============ The index (made by check_quotes.py --index) ============

def load_index(doc_sha):
    path = os.path.join(THEME_DIR, "index.json")
    with open(path, "rb") as f:
        ix = json.loads(f.read().decode("utf-8"))
    if ix.get("id") != cell_id(ix):
        raise ShapeError("index.json: its id does not match its content")
    entry = [d for d in ix["documents"] if d["file"] == DOC]
    if len(entry) != 1:
        raise ShapeError("index.json has no single entry for %s" % DOC)
    if entry[0]["sha256"] != doc_sha:
        raise ShapeError("index.json is stale for %s (sha256 differs); rebuild it with "
                         "python -B tools/check_quotes.py --index themes/%s" % (DOC, THEME))
    return ix, entry[0]


def quotations_with_text(text, entry):
    """The index's quotations of the document, each with the exact string the checker's QUOTE pattern caught,
    its start offset and its line. The two lists must agree item by item (same count, line and normalized text)."""
    cq = checker()
    found = []
    for m in re.finditer(cq.QUOTE, text):
        q = m.group(1)
        if len(q.split()) < 3:
            continue
        found.append((m.start(1), q, text.count("\n", 0, m.start()) + 1))
    qs = entry["quotations"]
    if len(found) != len(qs):
        raise ShapeError("index.json has %d quotations, the checker's pattern finds %d" % (len(qs), len(found)))
    out = []
    for (pos, q, line), iq in zip(found, qs):
        if iq["line"] != line or iq["text"] != cq.norm(unicodedata.normalize("NFC", q)):
            raise ShapeError("index.json quotation at line %d does not match the file" % iq["line"])
        out.append((pos, q, line, iq))
    return out


# ============ Claim cells ============

PART_H = re.compile(r"^## Part (\d+)\. ")
CLAIM_H = re.compile(r"^### Claim (\d+)\. ")
LABEL_P = re.compile(r"^([A-Z][A-Z ]*[A-Z])\. ")


def structure(lines):
    """Part headings and claim headings with their line indexes (0-based); checks the shape."""
    parts = [(i, int(PART_H.match(l).group(1))) for i, l in enumerate(lines) if PART_H.match(l)]
    claims = [(i, int(CLAIM_H.match(l).group(1))) for i, l in enumerate(lines) if CLAIM_H.match(l)]
    if [n for _, n in parts] != list(range(1, len(parts) + 1)) or len(parts) < 2:
        raise ShapeError("%s: Part headings are not 1, 2, ... in order" % DOC)
    if [n for _, n in claims] != list(range(1, len(claims) + 1)) or not claims:
        raise ShapeError("%s: claim headings are not 1, 2, ... in order" % DOC)
    p1, p2 = parts[0][0], parts[1][0]
    if not all(p1 < i < p2 for i, _ in claims):
        raise ShapeError("%s: a claim heading stands outside Part 1" % DOC)
    if any(l.startswith("#") for l in lines[p1 + 1:claims[0][0]]):
        raise ShapeError("%s: a heading stands between Part 1 and Claim 1" % DOC)
    return parts, claims


def claim_blocks(lines, claims, part2):
    """(number, first line index, end line index exclusive) per claim."""
    starts = [i for i, _ in claims] + [part2]
    return [(n, starts[k], starts[k + 1]) for k, (_, n) in enumerate(claims)]


def parse_block(block, number):
    """Heading, then (blank line, labeled paragraph) pairs, then one blank line. Returns (heading, sections) with
    sections as [(label, text after "LABEL. ", index of the paragraph's line in the block)]."""
    if not block or not CLAIM_H.match(block[0]):
        raise ShapeError("Claim %d: block does not start with its heading" % number)
    if len(block) < 4 or block[-1] != "":
        raise ShapeError("Claim %d: block does not end with one blank line" % number)
    body = block[1:-1]
    if len(body) % 2:
        raise ShapeError("Claim %d: unexpected block shape" % number)
    sections = []
    for k in range(0, len(body), 2):
        if body[k] != "":
            raise ShapeError("Claim %d: expected a blank line at block line %d" % (number, k + 2))
        par = body[k + 1]
        m = LABEL_P.match(par)
        if not m:
            raise ShapeError("Claim %d: a paragraph without a label at block line %d" % (number, k + 3))
        sections.append((m.group(1), par[m.end():], k + 2))
    return block[0], sections


def section_sentences(block, sections):
    """(section label, sentence text, block line offset, start in that line) for the heading title and every
    sentence of every labeled paragraph."""
    out = []
    head = block[0]
    title_at = CLAIM_H.match(head).end()
    out.append(("heading", head[title_at:], 0, title_at))
    for label, txt, off in sections:
        skip = len(label) + 2
        for a, b in sentences(txt):
            out.append((label, txt[a:b], off, skip + a))
    return out


def claim_cells(lines, text, entry, ix, books):
    parts, claims = structure(lines)
    quotes = quotations_with_text(text, entry)
    line_start = [0]
    for l in text.split("\n")[:-1]:
        line_start.append(line_start[-1] + len(l) + 1)
    cells = []
    for number, a, z in claim_blocks(lines, claims, parts[1][0]):
        block = lines[a:z]
        heading, sections = parse_block(block, number)
        first, last = a + 1, z  # 1-based file lines of the block
        # references, as the index records them, cross-checked line by line with the checker's parser
        cites, seen = [], set()
        for ln in range(first, last + 1):
            mine = [r[2] for r in refs_with_spans(lines[ln - 1])]
            theirs = [r["ref"] for r in entry["references"] if r["line"] == ln]
            if mine != theirs:
                raise ShapeError("line %d: references differ from index.json" % ln)
        for r in entry["references"]:
            if not first <= r["line"] <= last:
                continue
            if r.get("bare"):
                key = ("bare", r["ref"])
                if key not in seen:
                    seen.add(key)
                    cites.append({"bare": True, "ref": r["ref"]})
                continue
            if not r["resolves"]:
                raise ShapeError("line %d: reference %s does not resolve" % (r["line"], r["ref"]))
            b1, frm = parse_addr(r["from"])
            b2, to = parse_addr(r["to"])
            if b1 != b2:
                raise ShapeError("line %d: a reference runs across books" % r["line"])
            for addr in expand(books[b1], frm, to):
                if addr not in seen:
                    seen.add(addr)
                    cites.append({"address": addr, "bare": False})
        qcells = []
        for pos, q, ln, iq in quotes:
            if not first <= ln <= last:
                continue
            sec = section_of(block, sections, ln - first, pos - line_start[ln - 1])
            found = [[{"address": addr, "id": ix["cells"][iq["witness"]][addr]} for addr in occ]
                     for occ in iq["found"]]
            qcells.append({"quotation": unicodedata.normalize("NFC", q), "section": sec, "verdict": iq["verdict"],
                           "witness": iq["witness"], "found": found})
        memory = [{"section": sec, "sentence": s} for sec, s, _, _ in section_sentences(block, sections)
                  if "from memory" in s]
        conf = [t for lab, t, _ in sections if lab == "CONFIDENCE"]
        cell = {
            "kind": "claim",
            "scope": "study",
            "theme": THEME,
            "document": DOC,
            "number": number,
            "heading": heading,
            "text": block_text(block),
            "sections": [{"label": lab, "text": t} for lab, t, _ in sections],
            "confidence": confidence_points(conf[0]) if len(conf) == 1 else [],
            "cites": cites,
            "quotes": qcells,
            "memory_labels": memory,
            "reader": READER,
        }
        for qc in qcells:
            if qc["quotation"] not in cell["text"]:
                raise ShapeError("Claim %d: a quotation is not inside its text" % number)
        cells.append(with_id(cell))
    return cells, parts, claims


def section_of(block, sections, off, col):
    """The label of the section holding block line off (column col), or "heading"."""
    if off == 0:
        return "heading"
    for label, _, o in sections:
        if o == off:
            return label
    raise ShapeError("a quotation outside every labeled paragraph")


# ============ Finding cells ============

# Targets, a reader's judgment, written out finding by finding (CLAIMS.md section 3 says how it was decided).
# Each: (target, place as the finding words it or "", bases). Bases: "locator" (the finding quotes or locates its
# problem there), "also" (named as carrying the same problem), "fix" (named in the Fix as a place to change).
# The build checks that every Claim, Part and "header" the finding mentions is either a target here or a
# non-target in NOT_TARGETS, and that each "fix" target is named after "Fix:".
TARGETS = {
    1: [("Claim 9", "TEXT", ["locator"])],
    2: [("Claim 1", "TEXT", ["locator"])],
    3: [("Part 3", "first paragraph", ["locator"]), ("Part 6", "", ["locator", "fix"])],
    4: [("header", "", ["locator"]), ("Part 5", "Orthodox", ["locator", "fix"]), ("Part 2", "", ["locator", "fix"]),
        ("Claim 4", "", ["locator"]), ("Part 6", "", ["fix"])],
    5: [("Claim 2", "CONFIDENCE", ["locator"]), ("Claim 7", "", ["also", "fix"])],
    6: [("Claim 2", "CONFIDENCE; heading", ["locator"])],
    7: [("Claim 4", "heading and CONFIDENCE", ["locator"])],
    8: [("Claim 5", "CONFIDENCE", ["locator"])],
    9: [("Claim 5", "WHERE THE LENSES AGREE", ["locator"])],
    10: [("Part 2", "", ["locator"])],
    11: [("Claim 1", "TEXT", ["locator"])],
    12: [("Claim 3", "WHERE THEY SPLIT", ["locator", "fix"]), ("Part 5", "", ["locator"])],
    13: [("Claim 4", "WHERE THE LENSES AGREE", ["locator"]), ("Part 2", "", ["also", "fix"])],
    14: [("Claim 4", "WHERE THEY SPLIT", ["locator"])],
    15: [("Part 4", "", ["locator"])],
    16: [("Part 4", "", ["locator"])],
    17: [("Part 2", "\"The reading\"", ["locator"])],
    18: [("Part 2", "", ["locator"])],
    19: [("Part 2", "\"The reading\" paragraph", ["locator"])],
    20: [("Part 3", "Luke 17:21 paragraph", ["locator"])],
    21: [("Claim 1", "WHERE THEY SPLIT", ["locator"])],
    22: [("Part 5", "Orthodox paragraph", ["locator"])],
    23: [("Part 5", "control paragraph", ["locator"]), ("Claim 1", "", ["also"]), ("Claim 5", "", ["also"]),
         ("Claim 6", "", ["also"]), ("Claim 12", "", ["also"])],
    24: [("Part 2", "", ["locator"]), ("Part 3", "", ["locator"]), ("Part 6", "", ["locator"])],
    25: [("Part 6", "", ["locator"])],
    26: [("Claim 3", "CONFIDENCE", ["locator"])],
    27: [("Part 5", "Catholic", ["locator"])],
    28: [("Claim 2", "TEXT", ["locator"])],
    29: [("document", "", ["none named"])],
}
CONTAINER = "Part 1 named only as the part that holds the claim"
NOT_TARGETS = {
    3: [("Part 2", "named as already making the narrower, true form (Part 2's wording)")],
    5: [("Claim 11", "named as the bridge the John texts depend on (evidence)"),
        ("Claims 2, 5, 7, 8, 12", "the control lens's own claim numbers, quoted from its slip 1"),
        ("Claim 12", "named, and the finding says its mark survives; no change asked"),
        ("Part 5", "its sentence about inherited corrections, quoted as evidence; Finding 23 targets it")],
    7: [("header", "the header's definition of settled, cited as the standard")],
    10: [("Part 6", "named as where one listed rereading stands (evidence)")],
    14: [("Claim 12", "the Second Temple lens's own Claim 12, not this document's")],
    15: [("Claim 5", "its confidence mark, cited as evidence"), ("Part 3", "its open question, cited as evidence")],
    16: [("Claim 5", "its SPLIT paragraph, cited as evidence"),
         ("Part 3", "cited as evidence and as the pointer the fix wording uses")],
    17: [("Part 3", "cited as evidence (the sense is open there)")],
    18: [("Claim 6", "named as stating it correctly (evidence)")],
    19: [("Claim 11", "named as labeling the same idiom (evidence)")],
    20: [("Part 6", "named as saying the NKJV is not on disk (evidence)")],
    29: [],
}
NOTE_FIX = "Revision 2026-11-08 (the fix pass against 04-adversarial-log.md, 29 findings; finished 2026-11-09 01:10 CT)"
NOTE_CUT = "Revision 2026-11-09 (cut pass)"
# The fragment of the revision note that says each finding was applied (exact substrings, checked).
APPLIED = [
    ([1], NOTE_FIX, "1 (the Luke 22:19 bracket begins at given for you; This is My body is outside it)"),
    ([2], NOTE_FIX, "2 (Luke 21:31 and Mark 13:29 read ἐγγύς, not ἤγγικεν)"),
    ([3, 24, 25], NOTE_FIX, "3 with 24 and 25 (one wording for the γενεά claim in Parts 2, 3 and 6, Luke 16:8 "
                            "listed, the Greek grep rerun at 27 verses)"),
    ([4, 18], NOTE_FIX, "4 with 18 (RP redefined as the Byzantine majority text, the NKJV's Textus Receptus "
                        "agreeing at most but not all places; Luke 22:30, Luke 9:23, Matthew 10:8 and Luke 14:24 "
                        "marked as needing a printed NKJV; the Part 5 Orthodox sentence and the Part 2 list "
                        "rewritten; the other RP-to-NKJV transfers labeled from memory; the inheritance from the "
                        "Luke and Matthew text files recorded above)"),
    ([5], NOTE_FIX, "5 (Claim 2's and Claim 7's John legs probable by Claim 11)"),
    ([6], NOTE_FIX, "6 (no sentence states how the tenses relate; the narratives do)"),
    ([7], NOTE_FIX, "7 (Claim 4's heading and CONFIDENCE: Σὺ λέγεις settled, John 18:37 probable, the RP reading "
                    "in the NKJV's rendering from memory)"),
    ([8], NOTE_FIX, "8 (no ranking sentence downgraded to probable, John 6:44 and 6:65 quoted)"),
    ([9], NOTE_FIX, "9 (Luke's demand from 5:32 and 24:47)"),
    ([10], NOTE_FIX, "10 (excludes no text withdrawn; the rereadings listed as costs with Mark 4:28 and Matthew "
                     "13:33 quoted; the critical lens's scoring and counter-reading added)"),
    ([11], NOTE_FIX, "11 (fourteen and nineteen verses)"),
    ([12], NOTE_FIX, "12 (2 Peter 1:16-18, from memory)"),
    ([13], NOTE_FIX, "13 (the Reformed present reign separated from the rival's closings)"),
    ([14], NOTE_FIX, "14 (the Second Temple absence-claim as its Claim 12, probable)"),
    ([15, 16], NOTE_FIX, "15 and 16 (Part 4's receiving and forgiving marked by Claim 5's probable and Part 3's "
                         "open question)"),
    ([17], NOTE_FIX, "17 (Luke 17:21 in Greek in Part 2)"),
    ([19, 20, 21, 22], NOTE_FIX, "19 to 22 (labels)"),
    ([23, 26, 27, 28], NOTE_FIX, "23, 26, 27, 28 (wording)"),
    ([29], NOTE_FIX, "29, the cut pass, applied in the plan's order: from 24,697 words before the pass (26,484 "
                     "after the fixes) to 23,494 before this note; the plan's 16,900 was not reached, because the "
                     "fixes added about 1,800 words and no quotation the log lists as load-bearing was cut."),
    ([29], NOTE_CUT, "Revision 2026-11-09 (cut pass). Step 10 of 04-adversarial-log.md, then a further pass on "
                     "Part 1 TEXT: 23,882 words before, 21,514 after (before this note)."),
]
FINDING_P = re.compile(r"^Finding (\d+)\. (.*)$")
MENTION = re.compile(r"\b(Claim|Part)s? (\d+)((?:, \d+)*(?:,? and \d+)?)")


def mentions(text):
    """Claim and Part numbers the finding names, and whether it names the header. A "Part 1" right before
    ", Claim" is the container of a claim and is returned apart."""
    claims, parts, container = set(), set(), False
    for m in MENTION.finditer(text):
        nums = {int(x) for x in re.findall(r"\d+", m.group(2) + m.group(3))}
        if m.group(1) == "Part" and nums == {1} and text[m.end():m.end() + 7] == ", Claim":
            container = True
        elif m.group(1) == "Claim":
            claims |= nums
        else:
            parts |= nums
    return claims, parts, bool(re.search(r"\bheader\b", text)), container


def target_nums(entries):
    claims, parts, header = set(), set(), False
    for t in entries:
        name = t[0]
        if name == "header":
            header = True
        elif name != "document":
            kind = name.split()[0].rstrip("s")
            nums = {int(x) for x in re.findall(r"\d+", name)}
            (claims if kind == "Claim" else parts).update(nums)
    return claims, parts, header


def class_as_written(rest):
    """The finding's class phrase: from the start to the first ". " outside brackets."""
    depth = 0
    for i, ch in enumerate(rest):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "." and depth == 0 and rest[i + 1:i + 2] == " ":
            return rest[:i]
    raise ShapeError("a finding without a class phrase")


def finding_cells(log_lines, doc_lines):
    try:
        start = log_lines.index("## Findings")
    except ValueError:
        raise ShapeError("%s: no '## Findings' heading" % LOG)
    end = next(i for i in range(start + 1, len(log_lines)) if log_lines[i].startswith("## "))
    found = []
    for i in range(start + 1, end):
        l = log_lines[i]
        if l == "":
            continue
        m = FINDING_P.match(l)
        if not m:
            raise ShapeError("%s line %d: a paragraph in Findings that is not a finding" % (LOG, i + 1))
        found.append((int(m.group(1)), m.group(2), l))
    if [n for n, _, _ in found] != list(range(1, len(found) + 1)):
        raise ShapeError("%s: findings are not numbered 1, 2, ... in order" % LOG)
    notes = {}
    for l in doc_lines:
        for name in (NOTE_FIX, NOTE_CUT):
            if l.startswith(name):
                notes[name] = l
    if set(notes) != {NOTE_FIX, NOTE_CUT}:
        raise ShapeError("%s: a revision note named in the build is missing" % DOC)
    for nums, note, frag in APPLIED:
        if frag not in notes[note]:
            raise ShapeError("revision note fragment not found: %r" % frag[:50])
        if frag.startswith("Revision"):
            continue  # a whole note's opening sentence; it names no finding number
        lead = frag.split(" (")[0].split(", the cut pass")[0]  # "3 with 24 and 25", "19 to 22", "29"
        ns = [int(x) for x in re.findall(r"\d+", lead)]
        named = set(range(ns[0], ns[1] + 1)) if " to " in lead else set(ns)
        if named != set(nums):
            raise ShapeError("revision note fragment %r names %s, the table says %s" % (lead, sorted(named), nums))
    cells = []
    for number, rest, line in found:
        phrase = class_as_written(rest)
        cls = phrase.split()[0]
        if cls not in CLASSES:
            raise ShapeError("Finding %d: class %r is not one of %s" % (number, cls, ", ".join(CLASSES)))
        if number not in TARGETS or number not in set(n for ns, _, _ in APPLIED for n in ns):
            raise ShapeError("Finding %d: no target or applied entry in the build's tables" % number)
        tg, nt = TARGETS[number], NOT_TARGETS.get(number, [])
        mc, mp, mh, container = mentions(line)
        tc, tp, th = target_nums(tg)
        nc, np_, nh = target_nums(nt)
        if (mc, mp, mh) != (tc | nc, tp | np_, th or nh):
            raise ShapeError("Finding %d: mentions claims %s parts %s header %s; tables account for claims %s "
                             "parts %s header %s" % (number, sorted(mc), sorted(mp), mh, sorted(tc | nc),
                                                     sorted(tp | np_), th or nh))
        if tg[0][0] == "document" and (len(tg) > 1 or mc or mp or mh):
            raise ShapeError("Finding %d: target 'document' but the finding names a place" % number)
        fix_at = line.find("Fix:")
        for name, place, bases in tg:
            if "fix" in bases and (fix_at < 0 or name not in line[fix_at:]):
                raise ShapeError("Finding %d: %s marked fix but not named after 'Fix:'" % (number, name))
            if any(part.strip('"') not in line for part in place.split("; ") if place):
                raise ShapeError("Finding %d: place %r not in the finding" % (number, place))
        targets = [{"target": n, "place": p, "basis": b} for n, p, b in tg]
        if container:
            nt = nt + [("Part 1", CONTAINER)]
        cell = {
            "kind": "finding",
            "scope": "study",
            "theme": THEME,
            "log": LOG,
            "number": number,
            "class": cls,
            "class_as_written": phrase,
            "text": line,
            "targets": targets,
            "not_targets": [{"mention": n, "why": w} for n, w in nt],
            "status": "applied",
            "applied_by": [{"note": note, "says": frag} for nums, note, frag in APPLIED if number in nums],
            "reader": FINDING_READER,
        }
        cells.append(with_id(cell))
    return cells


# ============ Document cell ============

def document_cell(raw, lines, claims_cells, parts, claims):
    rel = "themes/%s/%s" % (THEME, DOC)
    first_claim = claims[0][0]
    p1 = parts[0][0]
    ranges = [(0, p1), (p1, first_claim)] + [(parts[k][0], parts[k + 1][0] if k + 1 < len(parts) else len(lines))
                                             for k in range(1, len(parts))]
    uncovered = []
    for a, z in ranges:
        chunk = lines[a:z]
        uncovered.append({"heading": chunk[0], "lines": [a + 1, z],
                          "paragraphs": sum(1 for l in chunk[1:] if l and not l.startswith("#")),
                          "words": len(" ".join(chunk).split())})
    if not lines[0].startswith("# "):
        raise ShapeError("%s: line 1 is not the title heading" % DOC)
    starts = [i for i, _ in claims]
    covered = list(zip(starts, starts[1:] + [parts[1][0]]))
    spans = sorted(ranges + covered)
    if spans[0][0] != 0 or spans[-1][1] != len(lines) or any(x[1] != y[0] for x, y in zip(spans, spans[1:])):
        raise ShapeError("%s: claim blocks and uncovered stretches do not partition the file" % DOC)
    ids = [c["id"] for c in claims_cells]
    cell = {
        "kind": "document",
        "scope": "study",
        "path": rel,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "claims": ids,
        "claims_root": merkle_root(ids),
        "uncovered": uncovered,
    }
    return with_id(cell)


# ============ Everything ============

def compute():
    """Returns (outputs {name: bytes}, roots {file: ledger cell}, details)."""
    cq = checker()
    books = {b["id"]: b for b in cq.CANON}
    raw, text, lines = read_doc_lines(os.path.join(THEME_DIR, DOC))
    ix, entry = load_index(hashlib.sha256(raw).hexdigest())
    claims, parts, heads = claim_cells(lines, text, entry, ix, books)
    _, _, log_lines = read_doc_lines(os.path.join(THEME_DIR, LOG))
    findings = finding_cells(log_lines, lines)
    doc = document_cell(raw, lines, claims, parts, heads)
    outputs = {"claims.jsonl": jsonl(claims), "findings.jsonl": jsonl(findings), "document.json": pretty(doc)}
    roots = {"claims.jsonl": merkle_root([c["id"] for c in claims]),
             "findings.jsonl": merkle_root([c["id"] for c in findings]),
             "document.json": doc["id"]}
    return outputs, roots, {"raw": raw, "text": text, "lines": lines, "claims": claims, "findings": findings,
                            "doc": doc, "parts": parts, "heads": heads, "entry": entry}


def part1_proof(d):
    """Check b: Part 1's lines, as normalized, equal the preamble plus the claim texts in order; and with each LF
    written back as CRLF they equal the file's bytes for those lines (true when CR was the only trailing
    character stripped). Returns a list of problems."""
    lines, parts, heads = d["lines"], d["parts"], d["heads"]
    p1, p2, c1 = parts[0][0], parts[1][0], heads[0][0]
    want = block_text(lines[p1:p2])
    got = block_text(lines[p1:c1]) + "".join(c["text"] for c in d["claims"])
    problems = []
    if got != want:
        problems.append("Part 1 is not reproduced by the preamble and the claim texts")
    pieces = d["raw"].split(b"\n")
    file_bytes = b"\n".join(pieces[p1:p2]) + b"\n"
    if got.replace("\n", "\r\n").encode("utf-8") != file_bytes:
        problems.append("Part 1 with CRLF line ends is not byte-identical to the file")
    return problems


# ============ The ledger ============

def ledger_line(op, cell, name, reason):
    return canonical({"cell": cell, "file": name, "op": op, "reason": reason}) + "\n"


def read_ledger():
    path = os.path.join(OUT, "ledger.jsonl")
    if not os.path.exists(path):
        return None, []
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8")
    if text and not text.endswith("\n"):
        raise ShapeError("ledger.jsonl: no final LF")
    entries = []
    for n, line in enumerate(text.split("\n")[:-1], 1):
        try:
            e = json.loads(line)
        except ValueError:
            raise ShapeError("ledger.jsonl line %d: not JSON" % n)
        if (not isinstance(e, dict) or set(e) != {"cell", "file", "op", "reason"}
                or e["op"] not in ("produce", "spend") or e["file"] not in FILES
                or not isinstance(e["cell"], str) or not HEX64.match(e["cell"])
                or not isinstance(e["reason"], str) or not e["reason"]):
            raise ShapeError("ledger.jsonl line %d: not a ledger line {cell, file, op, reason}" % n)
        if canonical(e) + "\n" != line + "\n":
            raise ShapeError("ledger.jsonl line %d: not in canonical JSON" % n)
        entries.append(e)
    return raw, entries


def replay(entries):
    """Live cell per file. A cell produced twice, or spent while not live, or two live cells for one file, stops."""
    live, seen = {}, set()
    for n, e in enumerate(entries, 1):
        if e["op"] == "produce":
            if e["cell"] in seen:
                raise ShapeError("ledger.jsonl line %d: %s produced a second time" % (n, e["cell"]))
            if e["file"] in live:
                raise ShapeError("ledger.jsonl line %d: %s already has a live cell" % (n, e["file"]))
            seen.add(e["cell"])
            live[e["file"]] = e["cell"]
        else:
            if live.get(e["file"]) != e["cell"]:
                raise ShapeError("ledger.jsonl line %d: spends %s, which is not live" % (n, e["cell"]))
            del live[e["file"]]
    return live


def genesis_lines():
    return [ledger_line("produce", c, f, GENESIS_REASON) for f, c in zip(FILES, P1_GENESIS)]


def genesis_ok(entries):
    if P1_GENESIS is None:
        return True
    return [ledger_line(e["op"], e["cell"], e["file"], e["reason"]) for e in entries[:3]] == genesis_lines()


def on_disk_cell(name):
    """(bytes, ledger cell) for the cell file now on disk, or (None, None)."""
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        return None, None
    with open(path, "rb") as f:
        raw = f.read()
    return raw, file_cell(name, raw)


def file_cell(name, raw):
    """The ledger cell a cell file stands for: the Merkle root of its ids (a .jsonl set) or its id (document)."""
    try:
        if name.endswith(".jsonl"):
            cells = [json.loads(l) for l in raw.decode("utf-8").split("\n")[:-1]]
            if any(c.get("id") != cell_id(c) for c in cells):
                raise ShapeError("%s: a line's id does not match its content" % name)
            return merkle_root([c["id"] for c in cells])
        cell = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise ShapeError("%s: not valid JSON" % name)
    if cell.get("id") != cell_id(cell):
        raise ShapeError("%s: its id does not match its content" % name)
    return cell["id"]


def spent_name(name, cell):
    return cell + (".jsonl" if name.endswith(".jsonl") else ".json")


def plan_ledger(roots, entries, reason):
    if not genesis_ok(entries):
        raise ShapeError("ledger.jsonl: the first three lines are not the P1 genesis lines")
    live = replay(entries)
    append, keep = [], {}
    for name in FILES:
        if live.get(name) == roots[name]:
            continue
        raw, old = on_disk_cell(name)
        if old is not None:
            if live.get(name) != old:
                raise ShapeError("%s holds %s, which the ledger does not have live; the build cannot tell which "
                                 "cell the new one replaces" % (name, old))
            append.append(ledger_line("spend", old, name, reason))
            keep[spent_name(name, old)] = raw
        elif name in live:
            raise ShapeError("%s is missing but the ledger has %s live; restore it" % (name, live[name]))
        append.append(ledger_line("produce", roots[name], name, reason))
    if append and not reason:
        changed = ", ".join(n for n in FILES if live.get(n) != roots[n])
        raise ShapeError("cells changed (%s); give --reason \"...\" for the ledger lines" % changed)
    return append, keep


def write_atomic(path, data):
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def build(reason):
    outputs, roots, d = compute()
    problems = part1_proof(d)
    if problems:
        raise ShapeError("; ".join(problems))
    ledger_raw, entries = read_ledger()
    if ledger_raw is None:
        if any(os.path.exists(os.path.join(OUT, n)) for n in FILES):
            raise ShapeError("ledger.jsonl is missing but cell files exist. It is history and cannot be "
                             "recomputed: restore it")
        if P1_GENESIS is not None and tuple(roots[n] for n in FILES) != P1_GENESIS:
            raise ShapeError("ledger.jsonl is missing and the cells are not the P1 genesis cells; restore the "
                             "ledger")
        append = [ledger_line("produce", roots[n], n, GENESIS_REASON) for n in FILES]
        keep, ledger_raw = {}, b""
    else:
        append, keep = plan_ledger(roots, entries, reason)
    os.makedirs(OUT, exist_ok=True)
    # Order for a run cut off midway (as build_cells.py): spent copies, then the ledger, then the cell files.
    for fname, raw in sorted(keep.items()):
        os.makedirs(SPENT, exist_ok=True)
        path = os.path.join(SPENT, fname)
        if os.path.exists(path):
            with open(path, "rb") as f:
                if f.read() != raw:
                    raise ShapeError("spent/%s exists with other content" % fname)
            continue
        write_atomic(path, raw)
    if append:
        write_atomic(os.path.join(OUT, "ledger.jsonl"), ledger_raw + "".join(append).encode("utf-8"))
    for name in FILES:
        write_atomic(os.path.join(OUT, name), outputs[name])
    print("claims    %2d cells  root %s" % (len(d["claims"]), roots["claims.jsonl"]))
    print("findings  %2d cells  root %s" % (len(d["findings"]), roots["findings.jsonl"]))
    print("document  id %s  claims_root %s" % (roots["document.json"], d["doc"]["claims_root"]))
    for line in append:
        print("ledger + %s" % line.rstrip("\n"))
    return 0


def verify():
    outputs, roots, d = compute()
    bad = 0
    for name in FILES:
        path = os.path.join(OUT, name)
        if not os.path.exists(path):
            print("MISSING   %s" % name)
            bad += 1
            continue
        with open(path, "rb") as f:
            have = f.read()
        if have == outputs[name]:
            print("OK        %s" % name)
            continue
        bad += 1
        print("MISMATCH  %s" % name)
        if name.endswith(".jsonl"):
            hl, wl = have.decode("utf-8").splitlines(), outputs[name].decode("utf-8").splitlines()
            if len(hl) != len(wl):
                print("    line count: file %d, recomputed %d" % (len(hl), len(wl)))
            for i in [i for i in range(min(len(hl), len(wl))) if hl[i] != wl[i]][:10]:
                print("    line %d differs: recomputed number %s" % (i + 1, json.loads(wl[i])["number"]))
    problems = part1_proof(d)
    print(("OK        " if not problems else "MISMATCH  ") + "Part 1 reproduced by the preamble and the %d claim "
          "texts (LF), and byte-identical to the file with CRLF" % len(d["claims"]))
    for p in problems:
        print("    " + p)
    bad += bool(problems)
    counts = {c: sum(1 for f in d["findings"] if f["class"] == c) for c in CLASSES}
    print("OK        finding classes: %s" % ", ".join("%d %s" % (counts[c], c) for c in CLASSES))
    problems = verify_ledger(roots)
    for p in problems:
        print("    " + p)
    bad += bool(problems)
    print("verify: %s" % ("match" if not bad else "%d problem(s)" % bad))
    return 1 if bad else 0


def verify_ledger(roots):
    try:
        raw, entries = read_ledger()
        if raw is None:
            print("MISSING   ledger.jsonl")
            return ["no ledger"]
        problems = []
        if P1_GENESIS is None:
            problems.append("the P1 genesis values are not yet written into the code")
        elif not genesis_ok(entries):
            problems.append("the first three lines are not the P1 genesis lines")
        live = replay(entries)
        if live != roots:
            problems.append("live cells %s, recomputed %s" % (live, roots))
        spent = [e for e in entries if e["op"] == "spend"]
        for e in spent:
            path = os.path.join(SPENT, spent_name(e["file"], e["cell"]))
            if not os.path.exists(path):
                problems.append("spent cell %s has no copy in spent/" % e["cell"])
                continue
            with open(path, "rb") as f:
                if file_cell(e["file"], f.read()) != e["cell"]:
                    problems.append("spent copy %s does not hash to its name" % os.path.basename(path))
    except ShapeError as e:
        problems, entries, spent = [str(e)], [], []
    if problems:
        print("MISMATCH  ledger.jsonl")
    else:
        print("OK        ledger.jsonl  (%d lines; %d spent, each with its copy in spent/; live = the 3 recomputed "
              "cell files)" % (len(entries), len(spent)))
    return problems


# ============ The type check (PROTOCOL.md rule 2; a report, not yet a gate) ============

# Words that name a tradition, a church father, a council or church document, a scholar, a non-biblical source,
# or a later doctrine. Matched as whole words, a trailing s or es allowed; a name written here with a lowercase first
# letter matches either case of that letter, the others match case-sensitively.
NAMES = [
    # traditions and movements
    "Catholic", "Orthodox", "Protestant", "Reformed", "Reformation", "Lutheran", "Luther", "Calvin", "Anabaptist",
    "Pentecostal", "dispensational", "Dispensationalism", "Donatist", "liberation", "social gospel", "Westminster",
    "cessationist", "prosperity", "Second Temple", "Jewish", "rabbi", "rabbinic", "Byzantine liturgy",
    # fathers and medieval writers
    "Fathers", "Origen", "Chrysostom", "Augustine", "Cyril", "Gregory", "Aquinas", "Antony", "Cappadocian",
    "Irenaeus", "Jerome", "Athanasius",
    # councils, creeds, church documents, liturgy
    "Nicene", "Nicaea", "Chalcedon", "council", "creed", "catechism", "CCC", "Lumen Gentium", "Gaudium et Spes",
    "Unam Sanctam", "Redemptoris Missio", "confession", "liturgy", "liturgical",
    # non-biblical ancient sources
    "Targum", "Mishnah", "Talmud", "Kaddish", "Qumran", "1QSa", "Septuagint", "Josephus", "Maccabees",
    "Psalms of Solomon", "Enoch", "Assumption of Moses",
    # scholars
    "Cullmann", "Ladd", "Dodd", "Kümmel", "Allison", "Wright", "Meier", "Perrin", "Sanders", "Weiss", "Schweitzer",
    "Yoder", "Gutierrez", "Crossan", "Schmemann", "Niebuhr", "Warfield", "Bultmann", "Jeremias",
    # later doctrines
    "purgatory", "transubstantiation", "theosis", "synergy", "Trinity", "trinitarian", "two natures",
    "infant baptism", "election", "perseverance", "universalism", "memorialism", "interim ethics",
    "already and not yet", "realized eschatology", "inaugurated eschatology",
    "mediatorial", "harrowing of Hades", "eucharist", "eucharistic", "Mass", "sacrament", "merit", "grace alone",
    "atonement", "pacifism", "rapture", "millennium", "Petrine", "nature and energies",
]
NAME_RE = re.compile(r"(?<![\w])(" + "|".join(
    ("[%s%s]%s" % (n[0], n[0].upper(), re.escape(n[1:]))) if n[0].islower() else re.escape(n)
    for n in sorted(NAMES, key=len, reverse=True)) + r")(?:e?s)?(?![\w])")
FILE_RE = re.compile(r"\blens(?:es)?\b|\b(?:Matthew|Mark|Luke|John) file\b|\b[Tt]he control\b|\.md\b|\bself-audit\b")


def check():
    outputs, roots, d = compute()
    entry, lines = d["entry"], d["lines"]
    heads = d["heads"]
    parts = d["parts"]
    blocks = claim_blocks(lines, heads, parts[1][0])
    print("Type check, PROTOCOL.md rule 2 (run P1, first enforcement): a report, not a gate. Exit 0 always.")
    print("Document: themes/%s/%s (sha256 %s)" % (THEME, DOC, d["doc"]["sha256"]))
    print()
    totals = {"no_mark": 0, "flag_quotes": 0, "settled": 0, "settled_cite_own": 0, "names": 0, "names_file": 0}
    for cell, (number, a, z) in zip(d["claims"], blocks):
        block = lines[a:z]
        _, sections = parse_block(block, number)
        print("== Claim %d. %s" % (number, cell["heading"][len("### Claim %d. " % number):][:90]))
        # 0. the labeled sections found, against the five the document's header promises
        found = tuple(s["label"] for s in cell["sections"])
        print("  [0] sections: %s" % ("the five expected, in order" if found == LABELS else "DIFFER: " + ", ".join(found)))
        # 1. confidence mark
        marked = [p for p in cell["confidence"] if p["marks"]]
        distinct = []
        for p in marked:
            for m in p["marks"]:
                if m.lower() not in distinct:
                    distinct.append(m.lower())
        if marked:
            print("  [1] confidence mark: yes; %d sub-points, %d with a mark (%s)%s" % (
                len(cell["confidence"]), len(marked), ", ".join(distinct),
                "" if len(marked) == len(cell["confidence"]) else "; unmarked: " + " | ".join(
                    '"%s"' % p["text"] for p in cell["confidence"] if not p["marks"])))
        else:
            totals["no_mark"] += 1
            print("  [1] confidence mark: NONE")
        # 2. quotations not IN-CITED
        bad = [q for q in cell["quotes"] if q["verdict"] != "IN-CITED"]
        totals["flag_quotes"] += len(bad)
        print("  [2] quotations: %d; IN-CITED %d; ELSEWHERE %d; NO-REF %d; NOT-FOUND %d" % (
            len(cell["quotes"]), sum(q["verdict"] == "IN-CITED" for q in cell["quotes"]),
            sum(q["verdict"] == "ELSEWHERE" for q in cell["quotes"]),
            sum(q["verdict"] == "NO-REF" for q in cell["quotes"]),
            sum(q["verdict"] == "NOT-FOUND" for q in cell["quotes"])))
        for q in bad:
            occ = [o[0]["address"] + ("-" + o[-1]["address"] if len(o) > 1 else "") for o in q["found"]]
            print('      %s (%s): "%s" | found %d: %s' % (q["verdict"], q["section"], q["quotation"],
                                                         len(occ), ", ".join(occ[:6]) + (" ..." if len(occ) > 6 else "")))
        # 3. settled sub-points and their verses
        conf_off = [off for lab, _, off in sections if lab == "CONFIDENCE"][0]
        conf_line = block[conf_off]
        lab_len = len("CONFIDENCE. ")
        refs = refs_with_spans(conf_line)
        text_cites = sum(1 for lab, _, off in sections if lab == "TEXT" for _ in refs_with_spans(block[off]))
        pos = lab_len
        settled = []
        for p in cell["confidence"]:
            i = conf_line.find(p["text"], pos)
            j = i + len(p["text"])
            pos = j
            if any(m.lower() == "settled" for m in p["marks"]):
                own = [r[2] for r in refs if i <= r[0] < j]
                settled.append((p, own))
        own_n = sum(1 for _, own in settled if own)
        totals["settled"] += len(settled)
        totals["settled_cite_own"] += own_n
        print("  [3] settled sub-points: %d; citing a verse in their own wording: %d; the claim's TEXT paragraph "
              "cites %d references" % (len(settled), own_n, text_cites))
        for p, own in settled:
            print('      %s "%s"' % ("cites " + "; ".join(own) + ":" if own else "no verse in its wording:", p["text"]))
        # 4. names without "from memory" in the same sentence
        flagged = []
        for sec, s, _, _ in section_sentences(block, sections):
            names = sorted(set(m.group(1) for m in NAME_RE.finditer(s)), key=s.find)
            if names and "from memory" not in s:
                flagged.append((sec, s, names, bool(FILE_RE.search(s))))
        totals["names"] += len(flagged)
        totals["names_file"] += sum(1 for f in flagged if f[3])
        print("  [4] sentences naming a tradition, father, council, scholar, source or doctrine without "
              "\"from memory\" in the same sentence: %d (%d of them point to a lens or file)" % (
                  len(flagged), sum(1 for f in flagged if f[3])))
        for sec, s, names, has_file in flagged:
            print("      %s %s [%s]: %s" % ("FILE" if has_file else "NONE", sec, ", ".join(names), s))
        print()
    print("== Totals over %d claims: without a confidence mark %d; quotations not IN-CITED %d; settled sub-points %d,"
          " citing a verse in their own wording %d; flagged name sentences %d (%d pointing to a lens or file, %d "
          "with no pointer)" % (len(d["claims"]), totals["no_mark"], totals["flag_quotes"], totals["settled"],
                                totals["settled_cite_own"], totals["names"], totals["names_file"],
                                totals["names"] - totals["names_file"]))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verify", action="store_true")
    g.add_argument("--check", action="store_true")
    ap.add_argument("--reason", default="", help="reason for the ledger lines a rebuild appends")
    args = ap.parse_args()
    try:
        if args.verify:
            return verify()
        if args.check:
            return check()
        return build(args.reason)
    except ShapeError as e:
        print("build_claims: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
