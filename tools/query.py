#!/usr/bin/env python3
"""Ask the hypergraph (run I; spec: texts/HYPERGRAPH.md section 7). Standard library only; it reads only the graph
files that tools/build_graph.py writes, never the cells, the texts or the studies.

    python -B tools/query.py claims-citing <address>   every claim that cites a verse, with its confidence marks
    python -B tools/query.py disputed-quotes           every claim quotation found in a verse that has at least one
                                                       variant unit in the SBLGNT apparatus (the Ketiv/Qere pairs
                                                       of the WLC are not counted; run B3)
    python -B tools/query.py finding <n>               a finding and the claims (or the document) it targets
    python -B tools/query.py verse <address>           the verse's cells (the Hebrew ones too, run B2), its
                                                       Ketiv/Qere pairs (run B3) and SBLGNT variant units, and every
                                                       claim that cites or quotes it
    python -B tools/query.py xrefs <address>           the cross references from the verse and to it, highest votes
                                                       first, each with its votes and its label (run E: imported
                                                       judgment, not a claim of the text)

    python -B tools/query.py lemma <lemma or number>   run F1: the verses where a lemma stands, with the count in each,
                                                       from texts/cells/lemma-greek.jsonl (a Greek lemma as MorphGNT
                                                       writes it) or texts/cells/lemma-hebrew.jsonl (H430, 430, 1254a,
                                                       or a one-letter prefix part); query.py lemma --help
    python -B tools/query.py strongs <number>          run F2: one Strong's entry (G932, H430) from its lexicon cell
                                                       (texts/cells/lexicon-strongs-*.jsonl; with english, one of
                                                       the two commands that read cells), with the MorphGNT lemmas the link view links to it
                                                       (texts/cells/greek-lemma-strongs.jsonl) or the OSHB lemma parts
                                                       with its number, and their verses; query.py strongs --help
    python -B tools/query.py english <word> <address>  run F3: which Hebrew or Greek word stands behind an English word
                                                       of a BSB verse, from the link cells of the BSB translation
                                                       tables (texts/cells/links-bsb-tables.jsonl; like strongs, it
                                                       reads cells); query.py english --help

An address is a verse address in the cell form, for example Luke.17.21. The study graph
(themes/01-kingdom-of-god/cells/graph.jsonl) is read by default; --public reads texts/cells/graph-public.jsonl,
which holds no claim or finding, so only the verse command has anything to show there. xrefs always reads
texts/cells/graph-xref.jsonl, the one file with xref edges (run E), with or without --public.
Exit 0 on an answer, 1 when the asked verse or finding is not in the graph, 2 on bad arguments or a bad file.
"""
import argparse
import hashlib
import json
import os
import re
import sys

GOSPELS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDY = os.path.join(GOSPELS, "themes", "01-kingdom-of-god", "cells", "graph.jsonl")
PUBLIC = os.path.join(GOSPELS, "texts", "cells", "graph-public.jsonl")
XREF = os.path.join(GOSPELS, "texts", "cells", "graph-xref.jsonl")  # run E: the cross reference view
LEXICONS = {"G": os.path.join(GOSPELS, "texts", "cells", "lexicon-strongs-greek.jsonl"),  # run F2: the lexicon cells
            "H": os.path.join(GOSPELS, "texts", "cells", "lexicon-strongs-hebrew.jsonl")}
LINK_VIEW = os.path.join(GOSPELS, "texts", "cells", "greek-lemma-strongs.jsonl")  # run F2: the Greek link view
LEMMA_VIEWS = {"greek": os.path.join(GOSPELS, "texts", "cells", "lemma-greek.jsonl"),  # run F1: the lemma views
               "hebrew": os.path.join(GOSPELS, "texts", "cells", "lemma-hebrew.jsonl")}
APPARATUS, HEBREW = "sblgnt-apparatus", "wlc"  # the witness keys of the two kinds of variant node (run B3)
BARE = re.compile("(\\d+):(\\d+)[ab]?(?:\\s*[-\u2013]\\s*(\\d+)(?::(\\d+))?[ab]?)?")


class Graph:
    def __init__(self, path):
        with open(path, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8")
        if not text.endswith("\n"):
            raise ValueError("%s: no final LF" % path)
        lines = text.split("\n")[:-1]
        self.path, self.root = path, root_of(lines)
        self.nodes, self.edges, self.by_member = {}, [], {}
        for line in lines:
            o = json.loads(line)
            if o["element"] == "node":
                self.nodes[o["id"]] = o
            else:
                self.edges.append(o)
                for m in set(o["members"]):
                    self.by_member.setdefault(m, []).append(o)

    def edges_of(self, ident, kind):
        return [e for e in self.by_member.get(ident, []) if e["kind"] == kind]

    def of_kind(self, kind):
        return [n for n in self.nodes.values() if n["kind"] == kind]

    def variants_at(self, address, witness):
        """The variant nodes attached to the address whose witness is the one asked (run B3: every variant node names
        its witness, sblgnt-apparatus or wlc), in file order."""
        out = []
        for e in self.edges_of(address, "attaches"):
            var = self.nodes[e["members"][0]]
            if var["witness"] == witness:
                out.append(var)
        return out

    def variant_count(self, address):
        """SBLGNT apparatus units only: a Ketiv/Qere pair is not a place where editions differ (run B3)."""
        return len(self.variants_at(address, APPARATUS))


def root_of(lines):
    """The graph file's root (texts/HYPERGRAPH.md section 5): the CELLS.md section 7 rule over each line's SHA-256."""
    nodes = [hashlib.sha256(l.encode("utf-8")).digest() for l in lines]
    while len(nodes) > 1:
        if len(nodes) % 2:
            nodes.append(nodes[-1])
        nodes = [hashlib.sha256(nodes[i] + nodes[i + 1]).digest() for i in range(0, len(nodes), 2)]
    return nodes[0].hex() if nodes else "none"


def eight(quotation):
    words = quotation.split()
    return " ".join(words[:8]) + (" ..." if len(words) > 8 else "")


def claim_name(c):
    return "Claim %d. %s" % (c["number"], c["heading"].split(". ", 1)[1] if ". " in c["heading"] else c["heading"])


def marks_of(point):
    m = ", ".join(point["marks"]) or "no mark"
    if point["negated"]:
        m += "; not " + ", ".join(point["negated"])
    return m


def chapter_verse(address):
    _, c, v = address.rsplit(".", 2)
    return int(c), int(v)


def bare_cv(ref):
    """The chapter:verse range of a bare reference as printed (13:29-30, 16:9-20, 13:14), read as the checker's
    range ending reads it (a hyphen or U+2013, an optional a or b)."""
    m = BARE.fullmatch(ref)
    if not m:
        raise ValueError("a bare reference %r not in the checker's form" % ref)
    c, v, e1, e2 = m.group(1), m.group(2), m.group(3), m.group(4)
    start = (int(c), int(v))
    if e1 is None:
        return start, start
    return start, ((int(c), int(e1)) if e2 is None else (int(e1), int(e2)))


def unplaced_bare(g, address):
    """(claim, bare ref) for every bare reference no book was found for whose chapter and verse cover the address."""
    cv, out = chapter_verse(address), []
    for e in g.edges:
        if e["kind"] != "cites":
            continue
        for b in e["bare"]:
            if b["placed"]:
                continue
            a, z = bare_cv(b["ref"])
            if a <= cv <= z:
                out.append((g.nodes[e["members"][0]], b))
    return sorted(out, key=lambda x: x[0]["number"])


def citing(g, address):
    out = []
    for e in g.edges_of(address, "cites"):
        claim = g.nodes[e["members"][0]]
        role = e["roles"][e["members"].index(address)]
        refs = [b["ref"] for b in e["bare"] if address in b["placed"]]
        out.append((claim, role, refs))
    return sorted(out, key=lambda x: x[0]["number"])


def quoting(g, address):
    out = []
    for e in g.edges_of(address, "quotes"):
        out.append((g.nodes[e["members"][0]], e))
    return sorted(out, key=lambda x: (x[0]["number"], x[1]["n"]))


def need_verse(g, address):
    n = g.nodes.get(address)
    if n is None or n["kind"] != "verse":
        print("no verse node %s in %s" % (address, rel(g.path)))
        return None
    return n


def rel(path):
    return os.path.relpath(path, GOSPELS).replace("\\", "/")


# ============ The four questions ============

def q_claims_citing(g, address):
    if need_verse(g, address) is None:
        return 1
    found = citing(g, address)
    print("claims citing %s: %d" % (address, len(found)))
    for claim, role, refs in found:
        how = "by a book-named reference" if role == "cited" else "by the bare reference %s, placed in this book by a " \
              "quotation found there" % " and ".join(refs)
        print("%s  [%s]" % (claim_name(claim), how))
        for p in claim["confidence"]:
            print("    %s: %s" % (marks_of(p), p["text"]))
    loose = unplaced_bare(g, address)
    if loose:
        print("bare references with this chapter and verse that name no book (not counted above; each may mean this "
              "verse or another book's):")
        for claim, b in loose:
            print("    Claim %d: %s%s" % (claim["number"], b["ref"], " (quotations point to %s)" % ", ".join(b["books"])
                                        if b["books"] else ""))
    return 0


def q_disputed_quotes(g):
    rows, quotes = [], set()
    for e in g.edges:
        if e["kind"] != "quotes":
            continue
        claim = g.nodes[e["members"][0]]
        for a, role in zip(e["members"], e["roles"]):
            if role == "found-in" and g.variant_count(a):
                rows.append((claim["number"], e["n"], a, e, g.variant_count(a)))
                quotes.add((claim["number"], e["n"]))
    rows.sort(key=lambda r: (r[0], r[1]))
    total = sum(1 for e in g.edges if e["kind"] == "quotes")
    print("claim quotations found in a verse with at least one variant unit: %d of %d quotations, %d (quotation, "
          "verse) pairs" % (len(quotes), total, len(rows)))
    print("(the quotations are in the BSB; a variant unit is a place where the SBLGNT apparatus reports the Greek "
          "editions differ in that verse, not necessarily in the quoted words)")
    print("(the Ketiv/Qere pairs of the WLC are not counted: a pair is the Masoretic note of a written and a read form "
          "in the one codex, not editions that disagree; verse <address> lists them)")
    for number, n, a, e, k in rows:
        print("Claim %d, quotation %d [%s]: \"%s\" | %s: %d variant unit%s" % (
            number, n, e["verdict"], eight(e["quotation"]), a, k, "" if k == 1 else "s"))
    return 0


def q_finding(g, n):
    f = [x for x in g.of_kind("finding") if x["number"] == n]
    if not f:
        print("no finding %d in %s" % (n, rel(g.path)))
        return 1
    f = f[0]
    print("Finding %d: %s (class %s, %s)" % (f["number"], f["class_as_written"], f["class"], f["status"]))
    print("    cell %s" % f["id"])
    for e in g.edges_of(f["id"], "targets"):
        for t in e["targets"]:
            target = g.nodes[e["members"][t["member"]]]
            what = claim_name(target) if target["kind"] == "claim" else "the document %s" % target["path"]
            place = (", at " + t["place"]) if t["place"] else ""
            print("targets %s%s (basis: %s) -> %s" % (t["target"], place, ", ".join(t["basis"]), what))
    return 0


def q_verse(g, address):
    v = need_verse(g, address)
    if v is None:
        return 1
    print("verse %s (%s)" % (address, rel(g.path)))
    for w, cid in sorted(v["cells"].items()):
        print("    %s verse cell %s%s" % (w, cid, " (printed empty)" if w in v.get("empty", []) else ""))
    # run B2: the wlc cells the verse map places at this English verse (HYPERGRAPH.md section 3), in Hebrew order
    heb = v.get("wlc_cells", [])
    for cid in heb:
        print("    wlc verse cell %s%s" % (cid, " (one of %d Hebrew verses the map places here)" % len(heb)
                                       if len(heb) > 1 else ""))
    # run B3: the Ketiv/Qere pairs (wlc variant nodes), printed where the verse has Hebrew; ids and places only,
    # the Ketiv and Qere themselves are in texts/cells/qere-wlc.jsonl
    pairs = g.variants_at(address, HEBREW)
    if heb or pairs:
        print("Ketiv/Qere pairs at this address (wlc): %d" % len(pairs))
        for var in pairs:
            print("    Hebrew %s word %d  variant cell %s" % (var["heb_address"], var["position"], var["id"]))
        if pairs:
            book, c, v = address.rsplit(".", 2)
            print("    (the written and the read form are in the cells; python -I -B tools/verse.py %s %s:%s --qere "
                  "prints them)" % (book, c, v))
    att = g.variants_at(address, APPARATUS)
    print("variant units at this address (SBLGNT apparatus): %d" % len(att))
    for var in att:
        print("    unit %d  variant cell %s" % (var["unit"], var["id"]))
    if not g.of_kind("claim"):
        print("(this graph file holds no claims)")
        return 0
    found = citing(g, address)
    print("claims citing it: %d" % len(found))
    for claim, role, refs in found:
        print("    %s  [%s]" % (claim_name(claim), role + (" " + " and ".join(refs) if refs else "")))
    for claim, b in unplaced_bare(g, address):
        print("    (Claim %d also has a bare %s: no book named, so it may be this verse or another book's)" % (
            claim["number"], b["ref"]))
    q = quoting(g, address)
    print("claim quotations found in it: %d" % len(q))
    for claim, e in q:
        print("    Claim %d, quotation %d [%s, %s]: \"%s\"" % (claim["number"], e["n"], e["verdict"], e["section"],
                                                           eight(e["quotation"])))
    return 0


def xref_to(edge):
    """The edge's to as the cell gives it: the one verse, or the range from the first to the last (run E)."""
    to = edge["members"][1:]
    return to[0] if len(to) == 1 else "%s-%s" % (to[0], to[-1])


def q_xrefs(address):
    """Run E: the xref edges of texts/cells/graph-xref.jsonl whose from is the address, then those whose to covers it,
    each list highest votes first (equal votes keep the file's order). Only lines that name the address are parsed."""
    try:
        with open(XREF, "rb") as f:
            text = f.read().decode("utf-8")
        if not text.endswith("\n"):
            raise ValueError("%s: no final LF" % XREF)
    except (OSError, ValueError) as e:
        print("query: cannot read the graph: %s" % e, file=sys.stderr)
        return 2
    lines = text.split("\n")[:-1]
    print("# %s, root %s" % (rel(XREF), root_of(lines)))
    needle = '"%s"' % address
    node, out_from, out_to = None, [], []
    for line in lines:
        if needle not in line:
            continue
        o = json.loads(line)
        if o["element"] == "node":
            node = o if o["id"] == address else node
        elif o["kind"] == "xref":
            if o["members"][0] == address:
                out_from.append(o)
            if address in o["members"][1:]:
                out_to.append(o)
    if node is None or node["kind"] != "verse":
        print("no verse node %s in %s" % (address, rel(XREF)))
        return 1
    print("cross references at %s: each is imported judgment, not a claim of the text (the label on every line)"
          % address)
    for side, found, arrow in (("from", out_from, "->"), ("to", out_to, "<-")):
        found.sort(key=lambda e: -e["votes"])
        print("%s %s: %d, highest votes first" % (side, address, len(found)))
        for e in found:
            other = xref_to(e) if side == "from" else "%s (its to: %s)" % (e["members"][0], xref_to(e))
            print("    %s %s  votes %d  cell %s  [%s]" % (arrow, other, e["votes"], e["cell"], e["label"]))
    return 0


LEMMA_HELP = """query.py lemma <lemma or number>: the verses where a lemma stands (run F1; texts/HYPERGRAPH.md section 14).

    python -B tools/query.py lemma βασιλεία     a Greek lemma, exactly as MorphGNT writes it (Unicode NFC)
    python -B tools/query.py lemma H430         every Hebrew lemma part with the Strong's-based number 430 (430 and h430 too)
    python -B tools/query.py lemma H1254a       one Hebrew lemma part exactly, with its letter ("1254 a" quoted also works)
    python -B tools/query.py lemma c            a one-letter prefix part of the OSHB lemmas

Reads only texts/cells/lemma-greek.jsonl or texts/cells/lemma-hebrew.jsonl, views that tools/build_graph.py writes from
the word cells. Prints the file's root, then for each lemma node found its words and verses, then one line per verse
in canonical order: the address (Hebrew verses in Hebrew numbering, with the BSB address the map gives where it
differs), the number of the lemma's words there. A lemma is imported judgment, the source's analysis, not a claim of
the text. Exit 0 on an answer, 1 when no lemma matches, 2 on a bad file. --public changes nothing: both views are
public."""
HEBREW_NUMBER = re.compile(r"^[Hh]?(\d+)(?:\s*([a-z]|\+))?$")


def q_lemma(args):
    """Run F1: the lemma nodes that match, from the lemma view of their language."""
    if not args or args[0] in ("-h", "--help"):
        print(LEMMA_HELP)
        return 0
    import unicodedata
    term = unicodedata.normalize("NFC", " ".join(args)).strip()
    m = HEBREW_NUMBER.match(term)
    hebrew = bool(m) or re.fullmatch(r"[a-z]", term) is not None
    path = LEMMA_VIEWS["hebrew" if hebrew else "greek"]
    try:
        with open(path, "rb") as f:
            text = f.read().decode("utf-8")
        if not text.endswith("\n"):
            raise ValueError("%s: no final LF" % path)
        lines = text.split("\n")[:-1]
        nodes = [json.loads(l) for l in lines]
    except (OSError, ValueError) as e:
        print("query: cannot read the lemma view: %s" % e, file=sys.stderr)
        return 2
    print("# %s, root %s" % (rel(path), root_of(lines)))
    if m and m.group(2):
        want = "%s%s" % (m.group(1), "+" if m.group(2) == "+" else " " + m.group(2))
        found = [n for n in nodes if n["id"] == want]
    elif m:
        found = [n for n in nodes if n.get("number") == m.group(1)]
    else:
        found = [n for n in nodes if n["id"] == term]
    if not found:
        print("no lemma %s in %s" % (term, rel(path)))
        return 1
    for n in found:
        print("lemma %s%s (witness %s, %s): %d words in %d %sverses; imported judgment, not a claim of the text" % (
            n["id"], ", Strong's number H%s" % n["number"] if n.get("number") else "", n["witness"], n["license"],
            n["occurrences"], n["verse_count"], "Hebrew " if hebrew else ""))
        for v in n["verses"]:
            if hebrew:
                heb, eng, count = v
                print("    %s%s  %d" % (heb, "" if eng == heb else " (BSB %s)" % eng if eng else " (no BSB verse placed)",
                                        count))
            else:
                print("    %s  %d" % (v[0], v[1]))
    return 0


STRONGS_HELP = """query.py strongs <number>: one Strong's dictionary entry and where it stands (run F2; texts/HYPERGRAPH.md section 15).

    python -B tools/query.py strongs G932     the Greek entry 932 (also g932, G0932)
    python -B tools/query.py strongs H430     the Hebrew entry 430

It prints the lexicon cell (texts/cells/lexicon-strongs-greek.jsonl or lexicon-strongs-hebrew.jsonl): its id, its
fields and its label, since a dictionary entry is imported judgment, not a claim of the text. Then, with each file's
root: for a Greek entry, every node of texts/cells/greek-lemma-strongs.jsonl whose candidates include it (linked, or
ambiguous and so linked to none), or (since run F3) that the BSB tables' pairing links to it, and for each linked lemma
its verses from texts/cells/lemma-greek.jsonl; for a Hebrew entry, every node of texts/cells/lemma-hebrew.jsonl whose
number is the entry's (1254 a and 1254 b for H1254), with its verses. Like english (run F3), and unlike the other
commands, it reads cells (the lexicon cells); --public changes nothing, since every file it reads is public."""
STRONGS_NUMBER = re.compile(r"^([HhGg])0*([1-9][0-9]*)$")


def read_view(path):
    """(lines, nodes) of a view file, every line one JSON object."""
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    if not text.endswith("\n"):
        raise ValueError("%s: no final LF" % path)
    lines = text.split("\n")[:-1]
    return lines, [json.loads(l) for l in lines]


def q_strongs(args):
    """Run F2: one lexicon cell, the link view nodes (Greek) or lemma parts (Hebrew) that name it, and their verses."""
    if not args or args[0] in ("-h", "--help"):
        print(STRONGS_HELP)
        return 0
    m = STRONGS_NUMBER.match(" ".join(args).strip())
    if len(args) != 1 or not m:
        print("query: strongs takes one number, such as G932 or H430 (query.py strongs --help)", file=sys.stderr)
        return 2
    letter = m.group(1).upper()
    number = letter + m.group(2)
    try:
        lex_lines, cells = read_view(LEXICONS[letter])
        paths = [LINK_VIEW, LEMMA_VIEWS["greek"]] if letter == "G" else [LEMMA_VIEWS["hebrew"]]
        views = [read_view(p) for p in paths]
    except (OSError, ValueError) as e:
        print("query: cannot read the lexicon cells or a view: %s" % e, file=sys.stderr)
        return 2
    cell = next((c for c in cells if c.get("number") == number), None)
    print("# %s, %d lexicon cells" % (rel(LEXICONS[letter]), len(cells)))
    for p, (lines, _) in zip(paths, views):
        print("# %s, root %s" % (rel(p), root_of(lines)))
    if cell is None:
        print("no entry %s in %s" % (number, rel(LEXICONS[letter])))
        return 1
    print("entry %s (witness %s, cell %s): %s" % (number, cell["witness"], cell["id"], cell["label"]))
    for field in ("lemma", "transliteration", "pronunciation", "derivation", "definition", "kjv_definition"):
        if field in cell:
            print("    %s: %s" % (field, cell[field] if cell[field] is not None else "(none in the source)"))
    if letter == "G":
        links = [n for n in views[0][1] if number in (c[0] for c in n["candidates"])
                 or (n.get("rule") == "bsb-tables" and n["strongs"] == number)]  # run F3: rule bsb-tables too
        lemmas = {n["id"]: n for n in views[1][1]}
        if not links:
            print("no MorphGNT lemma has this entry among its candidates in %s" % rel(LINK_VIEW))
        for n in links:
            if n["status"] == "linked":
                v = lemmas[n["id"]]
                print("lemma %s, linked%s: %d words in %d verses (witness %s; licenses: %s); imported judgment, not a "
                      "claim of the text" % (n["id"], " by the BSB tables' pairing (run F3), not by spelling"
                                             if n.get("rule") == "bsb-tables" else "", v["occurrences"],
                                             v["verse_count"], v["witness"], n["license"]))
                for a, count in v["verses"]:
                    print("    %s  %d" % (a, count))
            else:
                print("lemma %s, ambiguous: it matches %s, so it is linked to none (%d words)" % (
                    n["id"], ", ".join(c[0] for c in n["candidates"]), n["occurrences"]))
    else:
        parts = [n for n in views[0][1] if n.get("number") == m.group(2)]
        if not parts:
            print("no OSHB lemma part has the number %s in %s" % (m.group(2), rel(LEMMA_VIEWS["hebrew"])))
        for n in parts:
            print("lemma part %s (witness %s, %s): %d words in %d Hebrew verses; imported judgment, not a claim of the "
                  "text" % (n["id"], n["witness"], n["license"], n["occurrences"], n["verse_count"]))
            for heb, eng, count in n["verses"]:
                print("    %s%s  %d" % (heb, "" if eng == heb else " (BSB %s)" % eng if eng else " (no BSB verse placed)",
                                        count))
    return 0


ENGLISH_HELP = """query.py english <word or phrase> <address>: which Hebrew or Greek word stands behind an English word of a BSB
verse (run F3; texts/cells/CELLS.md section 17).

    python -B tools/query.py english loved John.3.16          one word
    python -B tools/query.py english "one and only" John.3.16  a phrase (several words also work unquoted)

The address is in the cell form (John.3.16). It reads cells, like strongs: the link cells of the verse
(texts/cells/links-bsb-tables.jsonl), its bsb verse cell (the text the spans count in) and the word cells the link cells
name (texts/cells/words-morphgnt.jsonl or words-oshb.jsonl), with the root of the link cells' witness. It prints every
link cell whose English span holds the word or phrase (as whole words, case ignored): the span, the word cell (its
text, lemma and morphology, its place), the Strong's number as the BSB translation tables give it, both cell ids and
the label, since the alignment is the BSB translators' judgment, imported as given, not a claim of the text. Exit 0 on
an answer, 1 when the verse has no link cell or no span holds the word, 2 on bad arguments. --public changes nothing:
every file it reads is public."""
LINKS = os.path.join(GOSPELS, "texts", "cells", "links-bsb-tables.jsonl")  # run F3: the link cells
LINKS_WITNESS = os.path.join(GOSPELS, "texts", "cells", "witness-bsb-tables.json")
ADDRESS = re.compile(r"^([1-3]?[A-Za-z]+)\.([1-9][0-9]*)\.([1-9][0-9]*)$")


def cells_at(path, address):
    """The cells of a .jsonl cell file whose address is the one asked, in file order (only lines naming it are parsed)."""
    needle, out = '"address":"%s"' % address, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if needle in line:
                c = json.loads(line)
                if c.get("address") == address:
                    out.append(c)
    return out


def q_english(args):
    """Run F3: the link cells of one verse whose English span holds the word, each with the word behind it."""
    if not args or args[0] in ("-h", "--help"):
        print(ENGLISH_HELP)
        return 0
    if len(args) < 2 or not ADDRESS.match(args[-1]):
        print("query: english takes a word or phrase and an address, such as: english loved John.3.16 "
              "(query.py english --help)", file=sys.stderr)
        return 2
    phrase, address = " ".join(args[:-1]).strip(), args[-1]
    try:
        with open(LINKS_WITNESS, encoding="utf-8") as f:
            witness = json.load(f)
        verse = cells_at(os.path.join(GOSPELS, "texts", "cells", "verses-bsb.jsonl"), address)
        links = cells_at(LINKS, address)
    except (OSError, ValueError) as e:
        print("query: cannot read the link cells: %s" % e, file=sys.stderr)
        return 2
    print("# %s, witness %s, %d link cells, root %s" % (rel(LINKS), witness["id"], witness["link_count"],
                                                          witness["root"]))
    if not verse:
        print("no BSB verse %s" % address)
        return 1
    text = verse[0]["text"]
    print("%s [B] %s" % (address, text))
    if not links:
        why = {x["address"]: x["why"] for x in witness["verses_without_links"]}.get(address, "no link cell")
        print("no link cell at %s: %s" % (address, why))
        return 1
    ids = {c["word"] for c in links}
    with open(os.path.join(GOSPELS, "texts", "books.json"), encoding="utf-8") as f:
        testament = {x["id"]: x["testament"] for x in json.load(f)["books"]}
    name = "words-morphgnt.jsonl" if testament[ADDRESS.match(address).group(1)] == "NT" else "words-oshb.jsonl"
    words = {c["id"]: c for c in cells_at(os.path.join(GOSPELS, "texts", "cells", name), address) if c["id"] in ids}
    want = re.compile(r"(?<!\w)%s(?!\w)" % r"\s+".join(re.escape(w) for w in phrase.split()), re.IGNORECASE)
    hits = [c for c in links if c["span"] and want.search(text[c["span"][0]:c["span"][1]])]
    if not hits:
        where = "it stands in the verse, but in no span of a link cell" if want.search(text) else "not in the verse"
        print("no English span of %s holds %r (%s)" % (address, phrase, where))
        return 1
    for c in hits:
        w = words[c["word"]]
        span = text[c["span"][0]:c["span"][1]]
        if w["witness"] == "morphgnt":
            what = "Greek word %d %s (lemma %s, %s %s)" % (w["position"], w["text"], w["lemma"], w["pos"], w["parsing"])
        else:
            what = "Hebrew word %d %s of Hebrew %s (lemma %s, morph %s)" % (w["position"], w["text"], w["heb_address"],
                                                                          w["lemma"], w["morph"])
        print("%r (characters %d to %d) <- %s; Strong's %s as the tables give it" % (
            span, c["span"][0], c["span"][1], what, c["strongs"] or "none"))
        print("    link cell %s, word cell %s (witness %s)" % (c["id"], w["id"], w["witness"]))
        print("    %s" % c["label"])
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv = [a for a in sys.argv[1:] if a != "--public"]
    if argv[:1] == ["lemma"]:  # run F1: before argparse, so every older invocation prints exactly what it printed
        return q_lemma(argv[1:])
    if argv[:1] == ["strongs"]:  # run F2: likewise
        return q_strongs(argv[1:])
    if argv[:1] == ["english"]:  # run F3: likewise
        return q_english(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--public", action="store_true", help="read texts/cells/graph-public.jsonl")
    ap.add_argument("command", choices=("claims-citing", "disputed-quotes", "finding", "verse", "xrefs"))
    ap.add_argument("arg", nargs="?")
    args = ap.parse_args()
    if (args.command == "disputed-quotes") != (args.arg is None):
        ap.error("claims-citing, finding, verse and xrefs take one argument; disputed-quotes takes none")
    if args.command == "xrefs":  # run E: its own file, read before (and instead of) the study or public graph
        return q_xrefs(args.arg)
    try:
        g = Graph(PUBLIC if args.public else STUDY)
    except (OSError, ValueError, KeyError) as e:
        print("query: cannot read the graph: %s" % e, file=sys.stderr)
        return 2
    print("# %s, root %s" % (rel(g.path), g.root))
    if args.command != "verse" and not g.of_kind("claim"):
        print("(this graph file holds no claims or findings; the study graph, read without --public, has them)")
        return 0
    if args.command == "claims-citing":
        return q_claims_citing(g, args.arg)
    if args.command == "disputed-quotes":
        return q_disputed_quotes(g)
    if args.command == "finding":
        if not args.arg.isdigit():
            ap.error("finding takes a number")
        return q_finding(g, int(args.arg))
    return q_verse(g, args.arg)


if __name__ == "__main__":
    sys.exit(main())
