#!/usr/bin/env python3
"""Build the hypergraph export (run I; spec: texts/HYPERGRAPH.md) from the cells that already exist.

Standard library only. Deterministic: running it twice writes byte-identical files. It reads the cell files and
the two ledgers, and writes three graph files:

    themes/01-kingdom-of-god/cells/graph.jsonl   scope study: verse, variant, theme, document, claim and finding
                                                 nodes; attaches, contains, cites, quotes and targets edges
    texts/cells/graph-public.jsonl               scope public: verse and variant nodes, attaches edges only
    texts/cells/graph-xref.jsonl                 scope public (run E): the verse nodes of graph-public.jsonl, byte for
                                                 byte, and one xref edge per cross reference cell of
                                                 texts/cells/xref-openbible.jsonl (imported judgment, with its label)

The cross references (about 345,000) are kept out of the first two files on purpose; graph-xref.jsonl is a view of
its own, verified with the others and, like them, recorded in no ledger.

Run F1 adds two more views of the same kind (texts/HYPERGRAPH.md section 14), each a file of lemma nodes only:
    texts/cells/lemma-greek.jsonl                scope public: one node per MorphGNT lemma of the morphgnt word cells,
                                                 with the verses where it stands and the count in each (CC BY-SA 3.0,
                                                 as the lemmas are; every node names the license)
    texts/cells/lemma-hebrew.jsonl               scope public: one node per part of the OSHB lemmas of the oshb-morph
                                                 word cells (a Strong's-based number, or a prefix letter), with the
                                                 Hebrew verses (and their English addresses) and the count in each
They are views like graph-xref.jsonl: recomputed and compared by --verify, recorded in no ledger.

Run F2 adds one more view of that kind (texts/HYPERGRAPH.md section 15), the Greek lemma to Strong's link table:
    texts/cells/greek-lemma-strongs.jsonl        scope public: one node per MorphGNT lemma of the morphgnt word cells,
                                                 with the Strong's Greek lexicon cell (texts/cells/lexicon-strongs-
                                                 greek.jsonl) whose lemma equals it after one normalization (NFC, then
                                                 the doubled rho with breathings read as plain rho rho): linked when
                                                 exactly one entry matches, ambiguous when several do, unlinked when
                                                 none does; never a guess (CC BY-SA, as both sources are)
Run F3 (texts/HYPERGRAPH.md section 16) changes that view only: the spelling rule also drops the iota subscript, a
lemma no entry matches by spelling is linked to the number the link cells of the BSB translation tables
(texts/cells/links-bsb-tables.jsonl, which the build reads and checks against their witness) give every word of it
they name (rule bsb-tables), and every node records its rule and what the tables give its words (bsb_tables).

Variant nodes are of two witnesses (run B3): the units of the SBLGNT apparatus (variants-sblgnt.jsonl) and the
Ketiv/Qere pairs of the WLC (qere-wlc.jsonl, CELLS.md section 13.2). Each variant node names its witness key in
`witness`, and each has an attaches edge to the verse node of its English address. A qere cell whose address is null
(3 cells, in Job 6, the chapter the verse map leaves unmapped) stands at no verse node and has no node.

    python -B tools/build_graph.py                     build both graph files
    python -B tools/build_graph.py --verify            recompute both, compare bytes with the files, check the
                                                       ledgers; exit 0 on match, 1 on mismatch
    python -B tools/build_graph.py --reason "TEXT"     the reason for the ledger lines a changed graph needs
    python -B tools/build_graph.py --ledger --reason "TEXT"
                                                       also record a graph in a ledger that has no graph line yet
                                                       (see texts/HYPERGRAPH.md section 6 before using it)

The public graph takes only public lines. The writer checks every line it is given against the scope of the file,
on its own, after the lines are chosen: a study, curriculum or licensed node or edge given for graph-public.jsonl stops
the build with exit 2 and a message naming the line, and nothing is written.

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

TOOLS = os.path.dirname(os.path.abspath(__file__))
GOSPELS = os.path.dirname(TOOLS)
TEXTS = os.path.join(GOSPELS, "texts")
TEXT_CELLS = os.path.join(TEXTS, "cells")
THEME = "01-kingdom-of-god"
THEME_DIR = os.path.join(GOSPELS, "themes", THEME)
THEME_CELLS = os.path.join(THEME_DIR, "cells")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

# The two graph files: (store folder, file name, scope of the file).
STUDY_GRAPH = (THEME_CELLS, "graph.jsonl", "study")
PUBLIC_GRAPH = (TEXT_CELLS, "graph-public.jsonl", "public")
GRAPHS = (STUDY_GRAPH, PUBLIC_GRAPH)

# Locks (PROTOCOL.md section 4), the ranks of tools/gate.py check 9: a line may join only lines of its own rank or
# a lower one (a wider scope), and a file takes no line narrower than its own scope.
SCOPES = {"public": 0, "study": 1, "curriculum": 2, "licensed": 2}
# Text cells take their scope from their witness, which records the license (PROTOCOL.md section 4). These are the
# open licenses section 4 lists; a witness recording any other license gives its cells no scope, and the build stops.
OPEN_LICENSE_PREFIXES = ("public domain", "CC BY 4.0")
WITNESS_KEYS = ("bsb", "sblgnt", "sblgnt-apparatus", "wlc", "openbible-xref", "oshb-morph", "morphgnt",
                "strongs-hebrew", "strongs-greek", "bsb-tables", "lxx-first1kgreek")
# (tools/build_cells.py's order; oshb-morph and morphgnt since run F1, the two strongs witnesses since run F2,
# bsb-tables since run F3, lxx-first1kgreek since run C. The Septuagint witness is read only so that the witnesses
# here are the ledger's whole live set: its verse cells are not graph nodes, and no graph file changes.)
VERSE_WITNESSES = ("bsb", "sblgnt")
# The Hebrew (run B1): wlc verse cells are in Hebrew numbering, and their English `address` (from the verse map) can be
# null, or shared by several Hebrew verses (a psalm title and its first verse). So they are not one per witness like
# `cells`: a verse node lists them apart, in `wlc_cells`: every wlc cell whose address is the node's, in Hebrew order.
HEBREW_WITNESS = "wlc"
# Run B3: the variant cells of each witness that has them, in this order (tools/build_cells.py's witness order).
VARIANT_FILES = (("sblgnt-apparatus", "variants-sblgnt.jsonl", "variant_count", "root"),
                 (HEBREW_WITNESS, "qere-wlc.jsonl", "qere_count", "qere_root"))
THEME_FILES = ("claims.jsonl", "findings.jsonl", "document.json")  # tools/build_claims.py's ledger order
# Run E: the cross reference cells (CELLS.md section 14) and their view. The view is not in GRAPHS, which are the files
# a ledger may record (HYPERGRAPH.md section 6): graph-xref.jsonl is a view only.
XREF_WITNESS, XREF_FILE = "openbible-xref", "xref-openbible.jsonl"
XREF_GRAPH = (TEXT_CELLS, "graph-xref.jsonl", "public")
# Run F1: the word cells (CELLS.md section 15) and the lemma views made from them (HYPERGRAPH.md section 14). Like
# graph-xref.jsonl, the views are not in GRAPHS: no ledger records them.
WORD_FILES = (("oshb-morph", "words-oshb.jsonl"), ("morphgnt", "words-morphgnt.jsonl"))
LEMMA_HEBREW = (TEXT_CELLS, "lemma-hebrew.jsonl", "public")
LEMMA_GREEK = (TEXT_CELLS, "lemma-greek.jsonl", "public")
HEBREW_PART = re.compile(r"^([0-9]+)(?: [a-z]|\+)?$")  # a lemma part with a number; else a prefix letter (a to z)
# Run F2: the lexicon cells (CELLS.md section 16) and the Greek lemma to Strong's link view (HYPERGRAPH.md section 15).
# Like the lemma views, the link view is not in GRAPHS: no ledger records it.
LEXICON_FILES = (("strongs-hebrew", "lexicon-strongs-hebrew.jsonl"), ("strongs-greek", "lexicon-strongs-greek.jsonl"))
LINK_VIEW = (TEXT_CELLS, "greek-lemma-strongs.jsonl", "public")
LINK_LEXICON = "strongs-greek"
# The one normalization both sides of the link pass through: Unicode NFC, then U+1FE4 U+1FE5 (rho with psili, rho with
# dasia: the breathings an older printing puts on a doubled rho, as Strong's lemmas write it) read as U+03C1 U+03C1
# (plain rho rho, as MorphGNT writes it). Nothing else: accents, case, diaeresis and iota subscript are kept, since they
# can tell words apart (texts/HYPERGRAPH.md section 15 gives the tests).
LINK_RHO = ("\u1fe4\u1fe5", "\u03c1\u03c1")
# Run F3 (follow-up c of run F2): the iota subscript U+0345 is dropped as well, after NFD. Decided from the evidence of
# texts/F3-baseline/survey-7.txt: no lemma linked by the rule above loses or changes its link, none becomes ambiguous,
# and for the 22 lemmas it links the BSB tables give their words that entry's number wherever they give one.
LINK_IOTA = "\u0345"
# Run F3: the link cells of the BSB translation tables (CELLS.md section 17). Follow-up b of run F2: a lemma that no
# entry matches by spelling is linked to the entry whose number the tables give, in the link cells, to every word of it
# they name, when that is one number (rule bsb-tables, texts/HYPERGRAPH.md section 16).
LINK_CELLS = ("bsb-tables", "links-bsb-tables.jsonl")

NODE_ORDER = ("verse", "variant", "theme", "document", "claim", "finding", "lemma", "strongs-link")
EDGE_ORDER = ("attaches", "contains", "cites", "quotes", "targets", "xref")
PUBLIC_NODE_KINDS = ("verse", "variant")
PUBLIC_EDGE_KINDS = ("attaches",)


class ShapeError(Exception):
    pass


class ExportError(ShapeError):
    """A line asked into a graph file at a wider scope than its own."""


# ============ Hashing rules (texts/cells/CELLS.md sections 2, 3, 7) ============

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def cell_id(cell):
    body = {k: v for k, v in cell.items() if k != "id"}
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def merkle_root(hex_ids):
    nodes = [bytes.fromhex(h) for h in hex_ids]
    if not nodes:
        raise ShapeError("a root over no leaves is undefined")
    while len(nodes) > 1:
        if len(nodes) % 2:
            nodes.append(nodes[-1])
        nodes = [hashlib.sha256(nodes[i] + nodes[i + 1]).digest() for i in range(0, len(nodes), 2)]
    return nodes[0].hex()


def graph_root(data):
    """The root of a graph file: the CELLS.md section 7 rule over the SHA-256 of each line's UTF-8 bytes (without
    its LF), in file order."""
    text = data.decode("utf-8")
    if not text.endswith("\n"):
        raise ShapeError("a graph file must end with LF")
    lines = text.split("\n")[:-1]
    return merkle_root([hashlib.sha256(l.encode("utf-8")).hexdigest() for l in lines])


# ============ Reading the cells ============

def rel(path):
    return os.path.relpath(path, GOSPELS).replace("\\", "/")


def read_bytes(path):
    if not os.path.exists(path):
        raise ShapeError("%s: missing" % rel(path))
    with open(path, "rb") as f:
        return f.read()


def read_jsonl_cells(path):
    """Every line a cell in canonical JSON whose id is its hash (CELLS.md section 1)."""
    text = read_bytes(path).decode("utf-8")
    if not text.endswith("\n"):
        raise ShapeError("%s: no final LF" % rel(path))
    cells = []
    for n, line in enumerate(text.split("\n")[:-1], 1):
        try:
            c = json.loads(line)
        except ValueError:
            raise ShapeError("%s line %d: not JSON" % (rel(path), n))
        if not isinstance(c, dict) or canonical(c) != line or c.get("id") != cell_id(c):
            raise ShapeError("%s line %d: not a cell in canonical JSON whose id is its hash" % (rel(path), n))
        cells.append(c)
    return cells


def read_json_cell(path):
    c = json.loads(read_bytes(path).decode("utf-8"))
    if not isinstance(c, dict) or c.get("id") != cell_id(c):
        raise ShapeError("%s: its id does not match its content" % rel(path))
    return c


def read_ledger(path):
    text = read_bytes(path).decode("utf-8")
    if text and not text.endswith("\n"):
        raise ShapeError("%s: no final LF" % rel(path))
    entries = []
    for n, line in enumerate(text.split("\n")[:-1], 1):
        try:
            e = json.loads(line)
        except ValueError:
            raise ShapeError("%s line %d: not JSON" % (rel(path), n))
        if (not isinstance(e, dict) or e.get("op") not in ("produce", "spend") or not isinstance(e.get("cell"), str)
                or not HEX64.match(e["cell"]) or not isinstance(e.get("reason"), str) or not e["reason"].strip()):
            raise ShapeError("%s line %d: not a ledger line" % (rel(path), n))
        entries.append((n, e))
    return entries


def replay(path, entries, key):
    """Live cells after the ledger, grouped by key(entry). A cell produced twice, a spend of a cell not live, or two
    live cells under one key stops the build."""
    live, seen = {}, set()
    for n, e in entries:
        k = key(e)
        if e["op"] == "produce":
            if e["cell"] in seen:
                raise ShapeError("%s line %d: %s produced a second time" % (rel(path), n, e["cell"][:16]))
            seen.add(e["cell"])
            live.setdefault(k, []).append(e["cell"])
        else:
            if e["cell"] not in live.get(k, []):
                raise ShapeError("%s line %d: spends %s, which is not live" % (rel(path), n, e["cell"][:16]))
            live[k].remove(e["cell"])
    return {k: v for k, v in live.items() if v}


def text_key(e):
    """Text ledger lines: a graph line names its file; every other line is a witness line (CELLS.md section 8)."""
    return e.get("file", "witness")


def theme_key(e):
    return e.get("file")


def load_books():
    books = json.loads(read_bytes(os.path.join(TEXTS, "books.json")).decode("utf-8"))["books"]
    return {b["id"]: b for b in books}


def open_license(license_text):
    return isinstance(license_text, str) and any(
        license_text == p or license_text.startswith(p + " ") for p in OPEN_LICENSE_PREFIXES)


def text_store():
    """The witness, verse and variant cells, checked against their witnesses and the text ledger."""
    witnesses = {k: read_json_cell(os.path.join(TEXT_CELLS, "witness-%s.json" % k)) for k in WITNESS_KEYS}
    verses = {k: read_jsonl_cells(os.path.join(TEXT_CELLS, "verses-%s.jsonl" % k))
              for k in VERSE_WITNESSES + (HEBREW_WITNESS,)}
    variants = {k: read_jsonl_cells(os.path.join(TEXT_CELLS, name)) for k, name, _, _ in VARIANT_FILES}
    for k, w in witnesses.items():
        if w.get("kind") != "witness" or w.get("witness") != k:
            raise ShapeError("witness-%s.json is not the %s witness cell" % (k, k))
        if "scope" in w:
            if w["scope"] not in SCOPES:
                raise ShapeError("witness-%s.json has an unknown scope %r" % (k, w["scope"]))
        elif not open_license(w.get("license")):
            raise ShapeError("witness %s records the license %r, which gives its cells no scope (PROTOCOL.md "
                             "section 4)" % (k, w.get("license")))
    for k in VERSE_WITNESSES + (HEBREW_WITNESS,):
        cells = verses[k]
        if any(c.get("kind") != "verse" or c.get("witness") != k for c in cells):
            raise ShapeError("verses-%s.jsonl holds a cell that is not a %s verse cell" % (k, k))
        w = witnesses[k]
        if w.get("verse_count") != len(cells) or w.get("root") != merkle_root([c["id"] for c in cells]):
            raise ShapeError("verses-%s.jsonl does not match the root of its witness cell" % k)
    for k, name, count_key, root_key in VARIANT_FILES:
        w = witnesses[k]
        if any(c.get("kind") != "variant" or c.get("witness") != k for c in variants[k]):
            raise ShapeError("%s holds a cell that is not a %s variant cell" % (name, k))
        if w.get(count_key) != len(variants[k]) or w.get(root_key) != merkle_root([c["id"] for c in variants[k]]):
            raise ShapeError("%s does not match the %s and %s of its witness cell" % (name, count_key, root_key))
    # a Ketiv/Qere pair stands in a wlc verse cell: its two addresses must be that cell's
    heb = {c["heb_address"]: c for c in verses[HEBREW_WITNESS]}
    for c in variants[HEBREW_WITNESS]:
        v = heb.get(c.get("heb_address"))
        if v is None or v.get("address") != c.get("address"):
            raise ShapeError("qere cell %s: its heb_address and address are not those of a wlc verse cell"
                             % c["id"][:16])
    # run E: the cross reference cells, each kind xref with a scope field of its own, under the witness's count and root
    xrefs = read_jsonl_cells(os.path.join(TEXT_CELLS, XREF_FILE))
    w = witnesses[XREF_WITNESS]
    if any(c.get("kind") != "xref" or c.get("witness") != XREF_WITNESS or c.get("scope") not in SCOPES for c in xrefs):
        raise ShapeError("%s holds a cell that is not an xref cell of %s with a known scope" % (XREF_FILE, XREF_WITNESS))
    if w.get("xref_count") != len(xrefs) or w.get("root") != merkle_root([c["id"] for c in xrefs]):
        raise ShapeError("%s does not match the xref_count and root of its witness cell" % XREF_FILE)
    # run F1: the word cells, each kind word with a scope field, under their witness's word_count and root
    words = {}
    for k, name in WORD_FILES:
        words[k] = read_jsonl_cells(os.path.join(TEXT_CELLS, name))
        w = witnesses[k]
        if any(c.get("kind") != "word" or c.get("witness") != k or c.get("scope") not in SCOPES for c in words[k]):
            raise ShapeError("%s holds a cell that is not a word cell of %s with a known scope" % (name, k))
        if w.get("word_count") != len(words[k]) or w.get("root") != merkle_root([c["id"] for c in words[k]]):
            raise ShapeError("%s does not match the word_count and root of its witness cell" % name)
    # run F2: the lexicon cells, each kind lexicon with a scope field, under their witness's entry_count and root
    lexicons = {}
    for k, name in LEXICON_FILES:
        lexicons[k] = read_jsonl_cells(os.path.join(TEXT_CELLS, name))
        w = witnesses[k]
        if any(c.get("kind") != "lexicon" or c.get("witness") != k or c.get("scope") not in SCOPES
               or not isinstance(c.get("lemma"), str) or not isinstance(c.get("number"), str) for c in lexicons[k]):
            raise ShapeError("%s holds a cell that is not a lexicon cell of %s with a known scope" % (name, k))
        if w.get("entry_count") != len(lexicons[k]) or w.get("root") != merkle_root([c["id"] for c in lexicons[k]]):
            raise ShapeError("%s does not match the entry_count and root of its witness cell" % name)
    # run F3: the link cells, each kind link with a scope field, under their witness's link_count and root, each naming
    # a word cell
    k, name = LINK_CELLS
    links = read_jsonl_cells(os.path.join(TEXT_CELLS, name))
    w = witnesses[k]
    word_ids = {c["id"] for ws in words.values() for c in ws}
    if any(c.get("kind") != "link" or c.get("witness") != k or c.get("scope") not in SCOPES
           or c.get("word") not in word_ids for c in links):
        raise ShapeError("%s holds a cell that is not a link cell of %s with a known scope naming a word cell"
                         % (name, k))
    if w.get("link_count") != len(links) or w.get("root") != merkle_root([c["id"] for c in links]):
        raise ShapeError("%s does not match the link_count and root of its witness cell" % name)
    path = os.path.join(TEXT_CELLS, "ledger.jsonl")
    live = replay(path, read_ledger(path), text_key)
    if sorted(live.get("witness", [])) != sorted(w["id"] for w in witnesses.values()):
        raise ShapeError("texts/cells: the witness files are not the live witnesses of the ledger; run "
                         "python -B tools/build_cells.py --verify")
    return witnesses, verses, variants, xrefs, words, lexicons, links


def witness_scope(w):
    """A text cell's scope is its witness's (PROTOCOL.md section 4): the witness's scope field if it has one, else
    public for an open license (text_store() has already refused any other)."""
    return w.get("scope", "public")


def theme_store():
    """The live claim, finding and document cells of the theme (live = produced and not spent)."""
    claims = read_jsonl_cells(os.path.join(THEME_CELLS, "claims.jsonl"))
    findings = read_jsonl_cells(os.path.join(THEME_CELLS, "findings.jsonl"))
    doc = read_json_cell(os.path.join(THEME_CELLS, "document.json"))
    path = os.path.join(THEME_CELLS, "ledger.jsonl")
    live = replay(path, read_ledger(path), theme_key)
    want = {"claims.jsonl": merkle_root([c["id"] for c in claims]),
            "findings.jsonl": merkle_root([c["id"] for c in findings]),
            "document.json": doc["id"]}
    for name in THEME_FILES:
        if live.get(name) != [want[name]]:
            raise ShapeError("%s is not the live %s cell of the theme ledger; run python -B tools/build_claims.py "
                             "--verify" % (name, name))
    if [c.get("kind") for c in claims] != ["claim"] * len(claims) or \
            [c.get("number") for c in claims] != list(range(1, len(claims) + 1)):
        raise ShapeError("claims.jsonl: not claim cells numbered 1 to %d in order" % len(claims))
    if [c.get("kind") for c in findings] != ["finding"] * len(findings) or \
            [c.get("number") for c in findings] != list(range(1, len(findings) + 1)):
        raise ShapeError("findings.jsonl: not finding cells numbered 1 to %d in order" % len(findings))
    if doc.get("kind") != "document" or doc.get("claims") != [c["id"] for c in claims]:
        raise ShapeError("document.json does not list the claim cells in order")
    for c in claims + findings + [doc]:
        if c.get("scope") not in SCOPES:
            raise ShapeError("%s cell %s has no known scope" % (c.get("kind"), c["id"][:16]))
    return claims, findings, doc


# ============ Bare references (texts/HYPERGRAPH.md section 4, cites) ============

BC = None


def claims_tool():
    """tools/build_claims.py, and through it tools/check_quotes.py (imported, not copied): the checker's quotation
    pattern, reference parser and analyse()."""
    global BC
    if BC is None:
        spec = importlib.util.spec_from_file_location("graph_build_claims", os.path.join(TOOLS, "build_claims.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        BC = mod
    return BC


def split_address(a):
    book, c, v = a.rsplit(".", 2)
    return book, (int(c), int(v))


class FoundHit:
    """One occurrence of a quotation, as the claim cell records it, in the shape the checker's inside_ref() reads."""

    def __init__(self, occ):
        addrs = [split_address(o["address"]) for o in occ]
        if len({b for b, _ in addrs}) != 1:
            raise ShapeError("an occurrence runs across books")
        self.book, self.first, self.last = addrs[0][0], addrs[0][1], addrs[-1][1]


class FoundLocator:
    """Stands in for tools/locate.py inside the checker's analyse(): it hands back, quotation by quotation, the
    occurrences the claim cell already records. So no text is searched again; the hits are the cell's own."""

    def __init__(self, claim):
        self.claim, self.quotes, self.i = claim, claim["quotes"], 0

    def normalize(self, quotation):
        return claims_tool().checker().norm(unicodedata.normalize("NFC", quotation))

    def locate(self, quotation):
        if self.i >= len(self.quotes) or unicodedata.normalize("NFC", quotation) != self.quotes[self.i]["quotation"]:
            raise ShapeError("Claim %d: the quotations in its text are not its quotes list" % self.claim["number"])
        quote = self.quotes[self.i]
        self.i += 1
        return [FoundHit(occ) for occ in quote["found"]]


def bare_books(claim):
    """For each bare chapter:verse string of the claim (as printed), the books the claim's own quotations place it
    in. The test is the checker's own, in its `nearest` mode (CELLS.md section 10): a quotation that has the bare
    reference among its nearest references has an occurrence wholly inside that chapter and verse, in book B.

    As a check that the stand-in locator is the real one, the same analyse() in the shipped `line` mode must give
    every quotation the verdict the claim cell records; any difference stops the build."""
    cq = claims_tool().checker()
    _, _, items = cq.analyse(claim["text"], FoundLocator(claim), "line")
    if [it["verdict"] for it in items] != [q["verdict"] for q in claim["quotes"]]:
        raise ShapeError("Claim %d: the checker's verdicts on its text differ from the cell's" % claim["number"])
    reflist, _, items = cq.analyse(claim["text"], FoundLocator(claim), "nearest")
    books, ranges = {}, {}
    for it in items:
        for k in it["near"]:
            label, book, start, end, _ = reflist[k]
            if book is not None:
                continue
            ranges[label] = (start, end)
            for h in it["hits"]:
                if cq.inside_ref(h, reflist[k]):
                    books.setdefault(label, set()).add(h.book)
    return books, ranges


def bare_entries(claim, books_json, verse_ids):
    """The cites edge's `bare` list: one entry per bare reference of the claim, in the order of its cites, with the
    books the evidence names and, when it names exactly one, the addresses the reference is placed at. A bare
    reference names one place; evidence for two books is a conflict the build does not resolve."""
    found, ranges = bare_books(claim)
    out = []
    for x in claim["cites"]:
        if not x["bare"]:
            continue
        bks = sorted(found.get(x["ref"], ()), key=lambda b: books_json[b]["order"])
        placed = []
        if len(bks) == 1:
            frm, to = ranges[x["ref"]]
            try:
                placed = claims_tool().expand(books_json[bks[0]], frm, to)
            except IndexError:
                placed = [None]
            if not placed or any(a not in verse_ids for a in placed):
                raise ShapeError("Claim %d: bare reference %s does not resolve in %s" % (
                    claim["number"], x["ref"], bks[0]))
        out.append({"ref": x["ref"], "books": bks, "placed": placed})
    return out


# ============ The graph (texts/HYPERGRAPH.md sections 2 to 4) ============

def node(kind, ident, id_type, scope, **fields):
    n = {"element": "node", "kind": kind, "id": ident, "id_type": id_type, "scope": scope}
    n.update(fields)
    return n


def edge(kind, members, roles, scope_of, **fields):
    for m in members:
        if m not in scope_of:
            raise ShapeError("a %s edge names %s, which is no node" % (kind, m))
    ranks = sorted({scope_of[m] for m in members}, key=lambda s: SCOPES[s])
    top = [s for s in ranks if SCOPES[s] == SCOPES[ranks[-1]]]
    if len(top) != 1:
        raise ShapeError("an edge joins %s and %s cells; no rule gives it a scope" % tuple(top[:2]))
    e = {"element": "edge", "kind": kind, "members": list(members), "roles": list(roles), "scope": top[0]}
    e.update(fields)
    return e


def compute():
    """Every line of the study graph in order, the public graph's lines, and counts."""
    books = load_books()
    order = {b: books[b]["order"] for b in books}
    witnesses, verses, variants, xrefs, words, lexicons, links = text_store()
    claims, findings, doc = theme_store()

    # verse nodes: one per address, holding the verse cell id of each witness that has one
    by_addr = {}
    for k in VERSE_WITNESSES:
        for c in verses[k]:
            by_addr.setdefault(c["address"], {})[k] = c
    def addr_key(a):
        b, cv = split_address(a)
        return (order[b], cv)
    # wlc cells by their English address (a cell whose address is null stands at no verse node), in Hebrew order
    hebrew_at = {}
    for c in verses[HEBREW_WITNESS]:
        if c.get("address") is None:
            continue
        if c["address"] not in by_addr:
            raise ShapeError("wlc cell %s has the address %s, which no BSB or SBLGNT verse cell has"
                             % (c["heb_address"], c["address"]))
        hebrew_at.setdefault(c["address"], []).append(c)
    nodes, scope_of = [], {}
    for a in sorted(by_addr, key=addr_key):
        cells = by_addr[a]
        fields = {"cells": {k: cells[k]["id"] for k in VERSE_WITNESSES if k in cells}}
        empty = [k for k in VERSE_WITNESSES if k in cells and cells[k]["empty"]]
        if empty:
            fields["empty"] = empty
        heb = hebrew_at.get(a, [])
        if heb:
            fields["wlc_cells"] = [c["id"] for c in heb]
        # one node for the cells of several witnesses: it takes the narrowest of their scopes
        scope = max((witness_scope(witnesses[k]) for k in list(cells) + ([HEBREW_WITNESS] if heb else [])),
                    key=lambda s: SCOPES[s])
        nodes.append(node("verse", a, "address", scope, **fields))
    # variant nodes (run B3: both witnesses), each with its witness key; a qere cell with a null address has none
    attached = []
    for k, _, _, _ in VARIANT_FILES:
        for c in variants[k]:
            if k == HEBREW_WITNESS and c["address"] is None:
                continue
            if c["address"] not in by_addr:
                raise ShapeError("variant %s stands at %s, which no verse cell has" % (c["id"][:16], c["address"]))
            fields = {"unit": c["unit"]} if k == "sblgnt-apparatus" else                 {"heb_address": c["heb_address"], "position": c["position"]}
            nodes.append(node("variant", c["id"], "cell", witness_scope(witnesses[k]), address=c["address"],
                              witness=k, **fields))
            attached.append(c)
    nodes.append(node("theme", THEME, "name", "study"))
    nodes.append(node("document", doc["id"], "cell", doc["scope"], path=doc["path"], sha256=doc["sha256"]))
    for c in claims:
        nodes.append(node("claim", c["id"], "cell", c["scope"], number=c["number"], heading=c["heading"],
                          confidence=c["confidence"]))
    for f in findings:
        nodes.append(node("finding", f["id"], "cell", f["scope"], number=f["number"], **{
            "class": f["class"], "class_as_written": f["class_as_written"], "status": f["status"]}))
    for n in nodes:
        if n["id"] in scope_of:
            raise ShapeError("two nodes share the id %s" % n["id"])
        scope_of[n["id"]] = n["scope"]

    edges = []
    for c in attached:
        edges.append(edge("attaches", [c["id"], c["address"]], ["variant", "verse"], scope_of))
    edges.append(edge("contains", [THEME, doc["id"]], ["theme", "document"], scope_of))
    edges.append(edge("contains", [doc["id"]] + doc["claims"], ["document"] + ["claim"] * len(doc["claims"]),
                      scope_of))
    for c in claims:
        for n, q in enumerate(c["quotes"], 1):
            if q["witness"] not in VERSE_WITNESSES:
                # a wlc occurrence lists Hebrew addresses (CELLS.md section 13.5), not verse node ids (run B3)
                raise ShapeError("Claim %d, quotation %d is searched in the %s cells; its occurrences are in Hebrew "
                                 "numbering, and the graph does not place them yet (texts/HYPERGRAPH.md section 9)"
                                 % (c["number"], n, q["witness"]))
    for c in claims:
        bare = bare_entries(c, books, by_addr)
        placed = iter(bare)
        named = {x["address"] for x in c["cites"] if not x["bare"]}
        members, roles = [c["id"]], ["claim"]
        for x in c["cites"]:
            if x["bare"]:
                for a in next(placed)["placed"]:
                    if a not in named and a not in members:
                        members.append(a)
                        roles.append("cited-bare")
            elif x["address"] not in members:
                members.append(x["address"])
                roles.append("cited")
        edges.append(edge("cites", members, roles, scope_of, bare=bare))
    for c in claims:
        for n, q in enumerate(c["quotes"], 1):
            occurrences = [[o["address"] for o in occ] for occ in q["found"]]
            members = [c["id"]]
            for occ in occurrences:
                for a in occ:
                    if a not in members:
                        members.append(a)
            edges.append(edge("quotes", members, ["claim"] + ["found-in"] * (len(members) - 1), scope_of, n=n,
                              quotation=q["quotation"], section=q["section"], verdict=q["verdict"],
                              witness=q["witness"], occurrences=occurrences))
    claim_by_number = {c["number"]: c["id"] for c in claims}
    for f in findings:
        members, roles, targets = [f["id"]], ["finding"], []
        for t in f["targets"]:
            m = re.fullmatch(r"Claim (\d+)", t["target"])
            if m:
                if int(m.group(1)) not in claim_by_number:
                    raise ShapeError("Finding %d targets %s, which is no live claim" % (f["number"], t["target"]))
                ident, role = claim_by_number[int(m.group(1))], "claim"
            elif re.fullmatch(r"Part \d+|header|document", t["target"]):
                ident, role = doc["id"], "document"
            else:
                raise ShapeError("Finding %d: target %r is not a claim, a Part, the header or the document"
                                 % (f["number"], t["target"]))
            if ident not in members:
                members.append(ident)
                roles.append(role)
            targets.append({"target": t["target"], "place": t["place"], "basis": t["basis"],
                            "member": members.index(ident)})
        edges.append(edge("targets", members, roles, scope_of, targets=targets))

    for e in edges:
        for m in e["members"]:
            if m not in scope_of:
                raise ShapeError("a %s edge names %s, which is no node" % (e["kind"], m))
    lines = nodes + edges
    public = [l for l in lines if (l["element"] == "node" and l["kind"] in PUBLIC_NODE_KINDS)
              or (l["element"] == "edge" and l["kind"] in PUBLIC_EDGE_KINDS)]
    views = lemma_lines(witnesses, words)
    views[LINK_VIEW[:2]] = link_lines(witnesses, words, lexicons, links)
    return lines, public, xref_lines(nodes, scope_of, xrefs), views


def xref_lines(nodes, scope_of, xrefs):
    """Run E (texts/HYPERGRAPH.md section 13): the verse nodes, the same objects as in the other two files, then one
    xref edge per xref cell, in the cells' order: members the from verse and every verse of to_verses (roles from and
    to), with the cell's id, votes and label. The edge is no wider than its cell: it takes the narrower of the cell's
    scope and its members', so a cell narrower than public would be refused by the public file's guard."""
    out = [n for n in nodes if n["kind"] == "verse"]
    for c in xrefs:
        if not c["to_verses"] or (c["to"] != c["to_verses"][0] if len(c["to_verses"]) == 1
                                  else c["to"] != "%s-%s" % (c["to_verses"][0], c["to_verses"][-1])):
            raise ShapeError("xref cell %s: its to_verses do not run from the first end of to to the last" % c["id"][:16])
        e = edge("xref", [c["from"]] + c["to_verses"], ["from"] + ["to"] * len(c["to_verses"]), scope_of,
                 cell=c["id"], votes=c["votes"], label=c["label"])
        if SCOPES[c["scope"]] > SCOPES[e["scope"]]:
            e["scope"] = c["scope"]
        out.append(e)
    return out


def lemma_lines(witnesses, words):
    """Run F1 (texts/HYPERGRAPH.md section 14): the lines of the two lemma views, as {file: lines}. One node per lemma,
    id the lemma as the word cells give it, with the verses where it stands, in the cells' order, and the number of
    its words in each. Greek: the lemma field of the morphgnt cells; verses are [address, count]. Hebrew: each part of
    the lemma field of the oshb-morph cells, split at "/", is a lemma of its own (a part with a number has `number`,
    its digits, the Strong's-based number; a prefix letter has none); verses are [Hebrew address, English address or
    null, count]. A node takes the narrowest scope of the cells it counts, and names their witness and its license.
    Nodes are in code point order of the lemma (Greek), or by number, then the part, then the letters (Hebrew)."""
    out = {}
    for (folder, name, _), key, split in ((LEMMA_GREEK, "morphgnt", False), (LEMMA_HEBREW, "oshb-morph", True)):
        at, scope = {}, {}
        for c in words[key]:
            for lemma in (c["lemma"].split("/") if split else [c["lemma"]]):
                verse = (c["heb_address"], c["address"]) if split else (c["address"],)
                counts_at = at.setdefault(lemma, {})
                counts_at[verse] = counts_at.get(verse, 0) + 1
                if SCOPES[c["scope"]] > SCOPES[scope.get(lemma, "public")]:
                    scope[lemma] = c["scope"]
        w = witnesses[key]
        if split:
            for lemma in at:
                if not (HEBREW_PART.match(lemma) or re.fullmatch(r"[a-z]", lemma)):
                    raise ShapeError("%s: the lemma part %r is neither a number nor a prefix letter" % (name, lemma))
            order = sorted(at, key=lambda x: (0, int(HEBREW_PART.match(x).group(1)), x) if HEBREW_PART.match(x)
                           else (1, 0, x))
        else:
            order = sorted(at)
        lines = []
        for lemma in order:
            fields = {"witness": key, "license": w["license"]}
            if split:
                m = HEBREW_PART.match(lemma)
                fields["number"] = m.group(1) if m else None
            fields["occurrences"] = sum(at[lemma].values())
            fields["verse_count"] = len(at[lemma])
            fields["verses"] = [list(v) + [n] for v, n in at[lemma].items()]
            lines.append(node("lemma", lemma, "lemma", scope.get(lemma, "public"), **fields))
        out[(folder, name)] = lines
    return out


def link_key(lemma):
    """The spelling rule of the link (LINK_RHO, LINK_IOTA above): NFC, then the doubled rho with breathings as plain rho
    rho, then (since run F3) the iota subscript dropped."""
    s = unicodedata.normalize("NFC", lemma).replace(*LINK_RHO)
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", s).replace(LINK_IOTA, ""))


def link_lines(witnesses, words, lexicons, links):
    """Run F2 (texts/HYPERGRAPH.md section 15): the lines of the Greek lemma to Strong's link view. One node per lemma of
    the morphgnt word cells, in code point order of the lemma (the order of lemma-greek.jsonl), id the lemma. Its
    candidates are the Strong's Greek lexicon cells whose lemma has the same link_key, as [number, cell id] in the
    order of the number: status linked (exactly one; strongs and cell name it), ambiguous (several) or unlinked (none);
    strongs and cell are null unless linked. A node takes the narrowest scope of the word cells it counts and of its
    candidates, and names both witnesses and both licenses.
    Run F3 (texts/HYPERGRAPH.md section 16): bsb_tables lists, as [number or null, count] (numbers in order, null
    last), what the link cells of the BSB translation tables give the lemma's words. A lemma with no candidate is linked
    by rule bsb-tables when that list is one number (no null) naming a lexicon cell; rule is spelling for a lemma
    linked by its candidates, bsb-tables for one linked so, and null for the rest. A node linked by bsb-tables also
    takes the scope of the link cells it counts, and names their witness and license."""
    lexicon_by_number = {c["number"]: c for c in lexicons[LINK_LEXICON]}
    lemma_of = {c["id"]: c["lemma"] for c in words["morphgnt"]}
    told, told_scope = {}, {}
    for c in links:
        lemma = lemma_of.get(c["word"])
        if lemma is None:
            continue  # a link cell of a Hebrew word
        tally = told.setdefault(lemma, {})
        tally[c["strongs"]] = tally.get(c["strongs"], 0) + 1
        if SCOPES[c["scope"]] > SCOPES[told_scope.get(lemma, "public")]:
            told_scope[lemma] = c["scope"]
    by_key = {}
    for c in lexicons[LINK_LEXICON]:
        by_key.setdefault(link_key(c["lemma"]), []).append(c)
    occ, scope = {}, {}
    for c in words["morphgnt"]:
        occ[c["lemma"]] = occ.get(c["lemma"], 0) + 1
        if SCOPES[c["scope"]] > SCOPES[scope.get(c["lemma"], "public")]:
            scope[c["lemma"]] = c["scope"]
    license_text = "%s (the lemma, morphgnt); %s (the entry, %s)" % (
        witnesses["morphgnt"]["license"], witnesses[LINK_LEXICON]["license"], LINK_LEXICON)
    lines = []
    for lemma in sorted(occ):
        key = link_key(lemma)
        cands = sorted(by_key.get(key, []), key=lambda c: int(c["number"][1:]))
        s = scope.get(lemma, "public")
        for c in cands:
            if SCOPES[c["scope"]] > SCOPES[s]:
                s = c["scope"]
        one = cands[0] if len(cands) == 1 else None
        tally = told.get(lemma, {})
        evidence = sorted(tally.items(), key=lambda nc: (nc[0] is None, int(nc[0][1:]) if nc[0] else 0))
        rule, lic = ("spelling" if one else None), license_text
        if not cands and len(tally) == 1 and evidence[0][0] in lexicon_by_number:
            one, rule = lexicon_by_number[evidence[0][0]], "bsb-tables"
            lic = "%s; %s (the pairing, %s)" % (license_text, witnesses[LINK_CELLS[0]]["license"], LINK_CELLS[0])
            for x in (one["scope"], told_scope.get(lemma, "public")):
                if SCOPES[x] > SCOPES[s]:
                    s = x
        lines.append(node("strongs-link", lemma, "lemma", s, witness="morphgnt", lexicon=LINK_LEXICON,
                          license=lic, key=key, occurrences=occ[lemma],
                          status="linked" if one else ("ambiguous" if cands else "unlinked"),
                          strongs=one["number"] if one else None, cell=one["id"] if one else None,
                          candidates=[[c["number"], c["id"]] for c in cands], rule=rule,
                          bsb_tables=[list(nc) for nc in evidence]))
    return lines


def counts(lines):
    out = {}
    for l in lines:
        out[(l["element"], l["kind"])] = out.get((l["element"], l["kind"]), 0) + 1
    return out


# ============ Writing a graph file: the scope guard ============

def graph_bytes(lines, file_scope, name):
    """The bytes of one graph file. Every line is checked against the file's scope here, after the lines were
    chosen and apart from how: a line narrower than the file (study, curriculum or licensed in the public file; curriculum or
    licensed in the study file), a node or edge without a known scope, an edge joining a node narrower than itself,
    or an edge naming a node that is not in the same file stops the build. The order is checked too."""
    rank = SCOPES[file_scope]
    ids, out, seen = {}, [], set()
    kinds = []
    for n, l in enumerate(lines, 1):
        scope = l.get("scope")
        if scope not in SCOPES:
            raise ExportError("%s line %d: a %s %s with no known scope" % (name, n, l.get("kind"), l.get("element")))
        if SCOPES[scope] > rank:
            raise ExportError("%s line %d: refused: a %s %s %s cannot be written into the %s graph (PROTOCOL.md "
                              "section 4: no cell is exported at a wider scope than its own)" % (
                                  name, n, scope, l.get("kind"), l.get("element"), file_scope))
        if l["element"] == "node":
            if l["id"] in ids:
                raise ShapeError("%s line %d: a second node with the id %s" % (name, n, l["id"]))
            ids[l["id"]] = scope
        else:
            for m in l["members"]:
                if m not in ids:
                    raise ExportError("%s line %d: refused: the %s edge names %s, which is no node of this file"
                                      % (name, n, l["kind"], m))
                if SCOPES[ids[m]] > SCOPES[scope]:
                    raise ExportError("%s line %d: refused: a %s edge joins a %s node" % (name, n, scope, ids[m]))
            if len(l["roles"]) != len(l["members"]):
                raise ShapeError("%s line %d: roles and members differ in length" % (name, n))
        kinds.append((l["element"], l["kind"]))
        text = canonical(l)
        if text in seen:
            raise ShapeError("%s line %d: a repeated line" % (name, n))
        seen.add(text)
        out.append(text + "\n")
    want = [("node", k) for k in NODE_ORDER] + [("edge", k) for k in EDGE_ORDER]
    pos = [want.index(k) if k in want else -1 for k in kinds]
    if -1 in pos or pos != sorted(pos):
        raise ShapeError("%s: the lines are not in the documented order" % name)
    return "".join(out).encode("utf-8")


def outputs():
    lines, public, xref, lemmas = compute()
    data = {}
    chosen = ((STUDY_GRAPH, lines), (PUBLIC_GRAPH, public), (XREF_GRAPH, xref),
              (LEMMA_GREEK, lemmas[LEMMA_GREEK[:2]]), (LEMMA_HEBREW, lemmas[LEMMA_HEBREW[:2]]),
              (LINK_VIEW, lemmas[LINK_VIEW[:2]]))
    for (folder, name, scope), these in chosen:
        data[(folder, name)] = graph_bytes(these, scope, name)
    return chosen, data


# ============ The ledgers (texts/HYPERGRAPH.md section 6) ============

def ledger_path(folder):
    return os.path.join(folder, "ledger.jsonl")


def ledger_line(op, cell, name, reason):
    return canonical({"cell": cell, "file": name, "op": op, "reason": reason}) + "\n"


def live_graph(folder, name):
    path = ledger_path(folder)
    key = text_key if folder == TEXT_CELLS else theme_key
    live = replay(path, read_ledger(path), key).get(name, [])
    if len(live) > 1:
        raise ShapeError("%s: two live cells for %s" % (rel(path), name))
    return live[0] if live else None


def spent_graphs(folder, name):
    path = ledger_path(folder)
    return [e["cell"] for _, e in read_ledger(path) if e.get("file") == name and e["op"] == "spend"]


def plan(data, reason, start):
    """Per graph file: the ledger lines to append and the spent copy to keep."""
    plans = []
    for folder, name, _ in GRAPHS:
        root = graph_root(data[(folder, name)])
        live = live_graph(folder, name)
        if live == root:
            continue
        if live is None and not start:
            continue  # this ledger records no graph yet: left alone without --ledger (HYPERGRAPH.md section 6)
        lines, keep = [], None
        if live is not None:
            path = os.path.join(folder, name)
            old = read_bytes(path) if os.path.exists(path) else None
            if old is None or graph_root(old) != live:
                raise ShapeError("%s on disk is not the live graph %s of %s; the build cannot tell which graph the "
                                 "new one replaces" % (rel(path), live[:16], rel(ledger_path(folder))))
            lines.append(ledger_line("spend", live, name, reason))
            keep = (os.path.join(folder, "spent", live + ".jsonl"), old)
        lines.append(ledger_line("produce", root, name, reason))
        plans.append((folder, name, lines, keep))
    if plans and not reason:
        raise ShapeError("graph changed (%s); give --reason \"...\" for the ledger lines" % ", ".join(
            p[1] for p in plans))
    return plans


def write_atomic(path, data):
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


# ============ Modes ============

def print_counts(chosen_files, data):
    for (folder, name, scope), chosen in chosen_files:
        c = counts(chosen)
        print("%s  scope %s  %d lines  root %s" % (rel(os.path.join(folder, name)), scope, len(chosen),
                                                  graph_root(data[(folder, name)])))
        print("    nodes: " + ", ".join("%s %d" % (k, c[("node", k)]) for k in NODE_ORDER if ("node", k) in c))
        print("    edges: " + (", ".join("%s %d" % (k, c[("edge", k)]) for k in EDGE_ORDER if ("edge", k) in c)
                                or "none"))
        if (folder, name) == LINK_VIEW[:2]:  # run F2: how many lemmas, and their words, each status has
            print("    links: " + ", ".join("%s %d lemmas (%d words)" % (
                s, sum(l["status"] == s for l in chosen), sum(l["occurrences"] for l in chosen if l["status"] == s))
                for s in ("linked", "ambiguous", "unlinked")))
            print("    linked by rule (run F3): " + ", ".join("%s %d lemmas (%d words)" % (
                r, sum(l["rule"] == r for l in chosen), sum(l["occurrences"] for l in chosen if l["rule"] == r))
                for r in ("spelling", "bsb-tables")))


def build(reason, start):
    chosen, data = outputs()
    plans = plan(data, reason, start)
    # Order for a run cut off midway (as tools/build_cells.py): spent copies, then the ledgers, then the graphs.
    for folder, name, _, keep in plans:
        if keep is not None:
            path, raw = keep
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.exists(path):
                if read_bytes(path) != raw:
                    raise ShapeError("%s exists with other content" % rel(path))
            else:
                write_atomic(path, raw)
    for folder, name, add, _ in plans:
        path = ledger_path(folder)
        write_atomic(path, read_bytes(path) + "".join(add).encode("utf-8"))
    for (folder, name), raw in sorted(data.items()):
        write_atomic(os.path.join(folder, name), raw)
    print_counts(chosen, data)
    for folder, name, add, _ in plans:
        for l in add:
            print("ledger + %s  %s" % (rel(ledger_path(folder)), l.rstrip("\n")))
    for folder, name, _ in GRAPHS:
        if live_graph(folder, name) is None:
            print("PENDING   %s records no %s line (the build appends one only with --ledger; HYPERGRAPH.md "
                  "section 6)" % (rel(ledger_path(folder)), name))
    return 0


def verify():
    chosen, data = outputs()
    bad = []
    for (folder, name), want in sorted(data.items()):
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            print("MISSING   %s" % rel(path))
            bad.append(name)
            continue
        have = read_bytes(path)
        if have == want:
            print("OK        %s  (%d lines, root %s)" % (rel(path), want.count(b"\n"), graph_root(want)))
            continue
        bad.append(name)
        print("MISMATCH  %s" % rel(path))
        hl, wl = have.decode("utf-8", "replace").split("\n"), want.decode("utf-8").split("\n")
        if len(hl) != len(wl):
            print("    line count: file %d, recomputed %d" % (len(hl) - 1, len(wl) - 1))
        diffs = [i for i in range(min(len(hl), len(wl))) if hl[i] != wl[i]]
        for i in diffs[:10]:
            print("    line %d differs" % (i + 1))
        if len(diffs) > 10:
            print("    ... %d differing lines in all" % len(diffs))
    for folder, name, _ in GRAPHS:
        lpath = rel(ledger_path(folder))
        try:
            live = live_graph(folder, name)
            root = graph_root(data[(folder, name)])
            problems = []
            if live is not None and live != root:
                problems.append("the live %s is %s, the recomputed root is %s" % (name, live[:16], root[:16]))
            for c in spent_graphs(folder, name):
                p = os.path.join(folder, "spent", c + ".jsonl")
                if not os.path.exists(p):
                    problems.append("spent %s has no copy (%s)" % (c[:16], rel(p)))
                elif graph_root(read_bytes(p)) != c:
                    problems.append("the spent copy %s does not hash to its name" % rel(p))
        except ShapeError as e:
            live, problems = None, [str(e)]
        if problems:
            bad.append(lpath)
            print("MISMATCH  %s (%s)" % (lpath, name))
            for p in problems:
                print("    " + p)
        elif live is None:
            print("PENDING   %s records no %s line yet (HYPERGRAPH.md section 6)" % (lpath, name))
        else:
            print("OK        %s: %s live = the recomputed root" % (lpath, name))
    if not bad:
        print_counts(chosen, data)
    print("verify: %s" % ("match" if not bad else "%d problem(s)" % len(bad)))
    return 1 if bad else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--verify", action="store_true", help="recompute and compare; write nothing")
    ap.add_argument("--reason", default="", help="reason for the ledger lines a build appends")
    ap.add_argument("--ledger", action="store_true",
                    help="record a graph in a ledger that has no graph line yet (HYPERGRAPH.md section 6)")
    args = ap.parse_args()
    try:
        if args.verify:
            if args.reason or args.ledger:
                print("build_graph: --verify writes nothing; it takes no --reason or --ledger", file=sys.stderr)
                return 2
            return verify()
        return build(args.reason, args.ledger)
    except ShapeError as e:
        print("build_graph: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
