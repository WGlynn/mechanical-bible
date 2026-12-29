#!/usr/bin/env python3
"""The gate (run P2; doc: texts/GATE.md): every check the protocol defines, one verdict per theme.

Standard library only. It calls the existing tools (as subprocesses, or their functions in this process) and
changes nothing on disk.

    python -B tools/gate.py <theme folder>           e.g. themes/01-kingdom-of-god
    python -B tools/gate.py --json <theme folder>    the same results as one JSON object
    python -B tools/gate.py --quiet <theme folder>   only the FAIL lines and the verdict

Checks, in this order (each prints PASS, WARN or FAIL; a WARN does not block):
 1. Text store: tools/build_cells.py --verify.
 2. Theme cells: tools/build_claims.py --verify, and the study's bytes against the live document cell.
 3. Index: tools/check_quotes.py --index <theme> --verify.
 4. Ledgers (texts/cells and the theme): every spend has a reason and a spent copy that hashes to its name;
    every produced cell is live or spent exactly once.
 5. Quotations in the synthesis document (the document cell's path): NOT-FOUND in a claim's TEXT fails.
 6. References: a book-named reference that does not resolve, in any .md file of the theme folder, fails.
 7. Rule 2: tools/build_claims.py --check; a claim without a confidence mark fails.
 8. Style: an em or en dash in the synthesis document fails.
 9. Locks: every cell has a scope (a text cell takes its witness's, from the license); a cell may not reference
    (by id) a cell of a narrower scope; the views (index.json and the graph files) hold nothing narrower than
    the scope of the export they are, and a graph edge joins no node narrower than itself (run I). The word cells
    of run F1 carry their own scope field, as the xref cells do, so the scope rule needs nothing new for them.
10. Graph: tools/build_graph.py --verify (run I); the graph files must be what the cells give, the cross reference
    view texts/cells/graph-xref.jsonl among them (run E), the lemma views texts/cells/lemma-greek.jsonl and
    texts/cells/lemma-hebrew.jsonl (run F1), and the Greek lemma to Strong's link view
    texts/cells/greek-lemma-strongs.jsonl (run F2).
Verdict: READY when no check fails, else NOT READY. Exit 0 only on READY; 1 on NOT READY; 2 on bad arguments.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
GOSPELS = os.path.dirname(TOOLS)
TEXT_CELLS = os.path.join(GOSPELS, "texts", "cells")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DASHES = {"\u2014": "em dash", "\u2013": "en dash"}
SHOW = 20  # detail lines shown per list

# Locks (PROTOCOL.md section 4). Rank: a cell may reference only cells of the same or a lower rank (a wider
# scope). curriculum and licensed share a rank: PROTOCOL.md does not say whether one may reference the other.
SCOPES = {"public": 0, "study": 1, "curriculum": 2, "licensed": 2}
# Text cells take their scope from their witness, because the witness records the license (PROTOCOL.md section 4,
# decided 2026-11-09). A witness cell in texts/cells without a scope field is public when the license it records is
# one of the open licenses section 4 lists (public domain, CC BY 4.0); a verse or variant cell without one takes its
# witness's scope. Any other cell without a scope fails check 9 (run I).
OPEN_LICENSES = ("public domain", "CC BY 4.0")
TEXT_KINDS = ("witness", "verse", "variant")
# Views: generated files, not cells in a ledger. Each is an export at one scope and may hold nothing narrower
# (PROTOCOL.md section 4). (store, file name, scope of the export.)
INDEX_VIEW_SCOPE = "study"  # the theme's index.json, a view of the theme folder
GRAPH_VIEWS = (("texts", "graph-public.jsonl", "public"), ("theme", "graph.jsonl", "study"),
               ("texts", "graph-xref.jsonl", "public"),  # run E: the cross reference view, public
               # run F1: the lemma views, public, lines of lemma nodes only (texts/HYPERGRAPH.md section 14)
               ("texts", "lemma-greek.jsonl", "public"), ("texts", "lemma-hebrew.jsonl", "public"),
               # run F2: the Greek lemma to Strong's link view, public, lines of strongs-link nodes only
               # (texts/HYPERGRAPH.md section 15)
               ("texts", "greek-lemma-strongs.jsonl", "public"))


# ============ Loading the existing tools ============

def load(name):
    """tools/<name>.py as a module, by path (so -I works too)."""
    spec = importlib.util.spec_from_file_location("gate_" + name, os.path.join(TOOLS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BC = None
BG = None


def graph_tool():
    """tools/build_graph.py (run I): its graph root, for the spent copies of graph files in check 4."""
    global BG
    if BG is None:
        BG = load("build_graph")
    return BG


def claims_tool():
    """tools/build_claims.py; its checker() loads tools/check_quotes.py with sys.argv emptied."""
    global BC
    if BC is None:
        BC = load("build_claims")
    return BC


def run_tool(*args):
    """(exit code, stdout lines, stderr lines) of python -B tools/<args>, run from the gospels folder."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-B", os.path.join(TOOLS, args[0])] + list(args[1:]),
                       cwd=GOSPELS, capture_output=True, env=env)
    return (p.returncode, p.stdout.decode("utf-8", "replace").splitlines(),
            p.stderr.decode("utf-8", "replace").splitlines())


def rel(path):
    return os.path.relpath(path, GOSPELS).replace("\\", "/")


def short(h):
    return h[:16] + "..."


def listed(items, n=SHOW):
    items = list(items)
    return items[:n] + (["... %d more" % (len(items) - n)] if len(items) > n else [])


def result(status, summary, details=()):
    return {"status": status, "summary": summary, "details": list(details)}


def tool_failure_lines(out, err):
    return [l for l in out if l.strip() and not l.startswith("OK")] + ["stderr: " + l for l in err if l.strip()]


# ============ The theme's document cell ============

def theme_ledger_entries(theme_dir):
    path = os.path.join(theme_dir, "cells", "ledger.jsonl")
    with open(path, "rb") as f:
        lines = f.read().decode("utf-8").split("\n")[:-1]
    return [json.loads(l) for l in lines]


def live_document_cell(theme_dir):
    """(document cell as on disk, live document id by the theme ledger, problems)."""
    problems = []
    path = os.path.join(theme_dir, "cells", "document.json")
    if not os.path.exists(path):
        return None, None, ["no document cell (cells/document.json)"]
    with open(path, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))
    if doc.get("id") != claims_tool().cell_id(doc):
        problems.append("cells/document.json: its id does not match its content")
    live = None
    for e in theme_ledger_entries(theme_dir):
        if e.get("file") == "document.json":
            live = e.get("cell") if e.get("op") == "produce" else None
    if live is None:
        problems.append("the theme ledger has no live document cell")
    elif live != doc.get("id"):
        problems.append("cells/document.json is %s, the live document cell is %s" % (
            short(str(doc.get("id"))), short(live)))
    return doc, live, problems


def synthesis_path(theme_dir):
    """The synthesis document named by the document cell; it must stand directly in the theme folder."""
    doc, _, _ = live_document_cell(theme_dir)
    if doc is None or not isinstance(doc.get("path"), str):
        raise RuntimeError("no document cell names the synthesis document")
    path = os.path.normpath(os.path.join(GOSPELS, doc["path"]))
    if os.path.normcase(os.path.dirname(path)) != os.path.normcase(os.path.normpath(theme_dir)):
        raise RuntimeError("the document cell's path %s is not in the theme folder" % doc["path"])
    return path


# ============ The checks ============

def check_text_store(theme_dir):
    code, out, err = run_tool("build_cells.py", "--verify")
    last = out[-1] if out else ""
    if code == 0 and last == "verify: match":
        ledger = [l for l in out if l.startswith("OK        ledger.jsonl")]
        return result("PASS", "build_cells.py --verify: match (%d cell files; ledger.jsonl %s)" % (
            sum(1 for l in out if l.startswith("OK")) - len(ledger),
            ledger[0].split("(", 1)[1].rstrip(")") if ledger else "checked"))
    return result("FAIL", "build_cells.py --verify: exit %d, %s" % (code, last or "no output"),
                  listed(tool_failure_lines(out[:-1], err)))


def check_theme_cells(theme_dir):
    bc = claims_tool()
    if os.path.normcase(os.path.normpath(theme_dir)) != os.path.normcase(os.path.normpath(bc.THEME_DIR)):
        return result("FAIL", "no claim-cell builder for this theme: tools/build_claims.py builds %s only"
                      % rel(bc.THEME_DIR))
    details = []
    doc, live, problems = live_document_cell(theme_dir)
    details += problems
    if doc is not None:
        path = os.path.normpath(os.path.join(GOSPELS, str(doc.get("path"))))
        if not os.path.exists(path):
            details.append("%s (the document cell's path) does not exist" % doc.get("path"))
        else:
            with open(path, "rb") as f:
                sha = hashlib.sha256(f.read()).hexdigest()
            if sha != doc.get("sha256"):
                details.append("%s: its bytes no longer match the live document cell (file sha256 %s, cell %s): "
                               "edited without a rebuild with --reason" % (
                                   os.path.basename(path), short(sha), short(str(doc.get("sha256")))))
    code, out, err = run_tool("build_claims.py", "--verify")
    last = out[-1] if out else ""
    if code != 0 or last != "verify: match":
        details.append("build_claims.py --verify: exit %d, %s" % (code, last or "no output"))
        details += tool_failure_lines(out[:-1], err)
    if details:
        return result("FAIL", details[0], listed(details[1:]))
    return result("PASS", "build_claims.py --verify: match; %s bytes = the live document cell %s" % (
        os.path.basename(doc["path"]), short(live)))


def check_index(theme_dir):
    code, out, err = run_tool("check_quotes.py", "--index", theme_dir, "--verify")
    first = out[0] if out else ""
    if code == 0 and first.startswith("index verify: match"):
        return result("PASS", first.replace("\\", "/").replace(GOSPELS.replace("\\", "/") + "/", ""))
    return result("FAIL", "check_quotes.py --index --verify: exit %d, %s" % (code, first or "no output"),
                  listed([l.strip() for l in out[1:] if l.strip()] + ["stderr: " + l for l in err if l.strip()]))


def ledger_problems(path, spent_dir, copy_name, copy_hash):
    """(problems, lines, spends) for one ledger."""
    name = rel(path)
    if not os.path.exists(path):
        return ["%s: missing" % name], 0, 0
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return ["%s: not UTF-8" % name], 0, 0
    if text and not text.endswith("\n"):
        return ["%s: no final LF" % name], 0, 0
    problems, produced, spent = [], {}, {}
    lines = text.split("\n")[:-1]
    for n, line in enumerate(lines, 1):
        try:
            e = json.loads(line)
        except ValueError:
            problems.append("%s line %d: not JSON" % (name, n))
            continue
        if not isinstance(e, dict) or e.get("op") not in ("produce", "spend") or not isinstance(e.get("cell"), str) \
                or not HEX64.match(e["cell"]):
            problems.append("%s line %d: not a ledger line {op, cell, reason}" % (name, n))
            continue
        cell, op = e["cell"], e["op"]
        reason = e.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            problems.append("%s line %d: %s of %s without a reason" % (name, n, op, short(cell)))
        if op == "produce":
            if cell in produced:
                problems.append("%s line %d: %s produced a second time (line %d)" % (name, n, short(cell),
                                                                                      produced[cell]))
            produced.setdefault(cell, n)
            continue
        if cell not in produced:
            problems.append("%s line %d: spends %s, never produced before it" % (name, n, short(cell)))
        elif cell in spent:
            problems.append("%s line %d: %s spent a second time (line %d)" % (name, n, short(cell), spent[cell]))
        spent.setdefault(cell, n)
        try:
            copy = os.path.join(spent_dir, copy_name(e))
        except KeyError:
            problems.append("%s line %d: no file named, so no spent copy can be found" % (name, n))
            continue
        if not os.path.exists(copy):
            problems.append("%s line %d: spent %s has no copy (%s)" % (name, n, short(cell), rel(copy)))
            continue
        with open(copy, "rb") as f:
            data = f.read()
        try:
            ok = copy_hash(e, data) == cell
        except Exception:
            ok = False
        if not ok:
            problems.append("%s line %d: the spent copy %s does not hash to its name" % (name, n, rel(copy)))
    return problems, len(lines), len(spent)


def check_ledgers(theme_dir):
    bc = claims_tool()

    graphs = {name for _, name, _ in GRAPH_VIEWS}

    # A ledger line for a graph file (run I) names the file; its spent copy is the old graph file, <cell>.jsonl,
    # and hashes to its name by the graph root rule (texts/HYPERGRAPH.md section 5).
    def text_name(e):
        return e["cell"] + (".jsonl" if e.get("file") in graphs else ".json")

    def text_hash(e, data):
        if e.get("file") in graphs:
            return graph_tool().graph_root(data)
        cell = json.loads(data.decode("utf-8"))
        return cell["id"] if cell.get("id") == bc.cell_id(cell) else None

    def theme_hash(e, data):
        if e["file"] in graphs:
            return graph_tool().graph_root(data)
        return bc.file_cell(e["file"], data)

    p1, n1, s1 = ledger_problems(os.path.join(TEXT_CELLS, "ledger.jsonl"), os.path.join(TEXT_CELLS, "spent"),
                                 text_name, text_hash)
    cells = os.path.join(theme_dir, "cells")
    p2, n2, s2 = ledger_problems(os.path.join(cells, "ledger.jsonl"), os.path.join(cells, "spent"),
                                 lambda e: bc.spent_name(e["file"], e["cell"]), theme_hash)
    problems = p1 + p2
    if problems:
        return result("FAIL", problems[0], listed(problems[1:]))
    return result("PASS", "texts/cells/ledger.jsonl %d lines, %d spends; %s %d lines, %d spends; every spend has "
                  "a reason and a copy that hashes to its name; every produced cell is live or spent once" % (
                      n1, s1, rel(os.path.join(cells, "ledger.jsonl")), n2, s2))


def claim_places(lines):
    """1-based line number -> (claim number, section label or "heading"), from build_claims.py's own parser."""
    bc = claims_tool()
    parts, claims = bc.structure(lines)
    places = {}
    for number, a, z in bc.claim_blocks(lines, claims, parts[1][0]):
        _, sections = bc.parse_block(lines[a:z], number)
        places[a + 1] = (number, "heading")
        for label, _, off in sections:
            places[a + off + 1] = (number, label)
    return places


def check_quotations(theme_dir):
    bc = claims_tool()
    cq = bc.checker()
    path = synthesis_path(theme_dir)
    _, text, lines = bc.read_doc_lines(path)
    places = claim_places(lines)
    with contextlib.redirect_stdout(io.StringIO()):
        loc = cq.load_locator()
    _, _, items = cq.analyse(text, loc, cq.NEAR_DEFAULT)
    counts = {v: 0 for v in cq.VERDICTS}
    in_text, outside = [], []
    for it in items:
        counts[it["verdict"]] += 1
        if it["verdict"] != "NOT-FOUND":
            continue
        place = places.get(it["line"])
        where = "Claim %d %s" % place if place else "outside the claims"
        line = 'L%d %s: "%s"' % (it["line"], where, it["text"][:100])
        (in_text if place and place[1] == "TEXT" else outside).append(line)
    name = os.path.basename(path)
    tally = ", ".join("%s %d" % (v, counts[v]) for v in cq.VERDICTS)
    if in_text:
        return result("FAIL", "%s: %d NOT-FOUND quotation(s) in a claim's TEXT (%d quotations: %s)" % (
            name, len(in_text), len(items), tally), listed(in_text) + ["also not found: " + l for l in listed(outside)])
    warn = []
    if counts["ELSEWHERE"] or counts["NO-REF"]:
        warn.append("ELSEWHERE %d and NO-REF %d (found, but not inside a reference on the same line)" % (
            counts["ELSEWHERE"], counts["NO-REF"]))
    if outside:
        warn.append("%d NOT-FOUND outside a claim's TEXT, listed below" % len(outside))
    summary = "%s: %d quotations (%s); none NOT-FOUND in a claim's TEXT" % (name, len(items), tally)
    if warn:
        return result("WARN", summary + "; " + "; ".join(warn), listed(outside))
    return result("PASS", summary)


def check_references(theme_dir):
    cq = claims_tool().checker()
    bad, total, docs, synth = [], 0, 0, None
    try:
        synth = os.path.basename(synthesis_path(theme_dir))
    except RuntimeError:
        pass
    synth_n = 0
    for name in sorted(os.listdir(theme_dir)):
        path = os.path.join(theme_dir, name)
        if not name.endswith(".md") or not os.path.isfile(path):
            continue
        docs += 1
        with open(path, "rb") as f:
            raw = f.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            bad.append("%s: not UTF-8, references not read" % name)
            continue
        refs, _ = cq.references(text)
        total += len(refs)
        if name == synth:
            synth_n = len(refs)
        for label, b, s, e in refs:
            why = cq.check(b, s, e)
            if why:
                bad.append("%s: %s (%s)" % (name, label, why))
    if bad:
        return result("FAIL", "%d book-named reference(s) do not resolve" % len(bad), listed(bad))
    return result("PASS", "{:,} book-named references in the {} .md files of the theme folder all resolve "
                  "({}: {:,})".format(total, docs, synth or "synthesis", synth_n))


TOTALS = re.compile(r"^== Totals over (\d+) claims: without a confidence mark (\d+); quotations not IN-CITED (\d+); "
                    r"settled sub-points (\d+), citing a verse in their own wording (\d+); flagged name sentences "
                    r"(\d+) \((\d+) pointing to a lens or file, (\d+) with no pointer\)$")


def check_rule2(theme_dir):
    bc = claims_tool()
    if os.path.normcase(os.path.normpath(theme_dir)) != os.path.normcase(os.path.normpath(bc.THEME_DIR)):
        return result("FAIL", "no type check for this theme: tools/build_claims.py --check reads %s only"
                      % rel(bc.THEME_DIR))
    code, out, err = run_tool("build_claims.py", "--check")
    m = [TOTALS.match(l) for l in out if TOTALS.match(l)]
    if code != 0 or len(m) != 1:
        return result("FAIL", "build_claims.py --check did not run to its totals line (exit %d)" % code,
                      listed(["stderr: " + l for l in err if l.strip()] + out[-3:]))
    claims, no_mark, _, settled, cite_own, names, names_file, names_none = map(int, m[0].groups())
    unmarked, current = [], None
    for l in out:
        if l.startswith("== Claim "):
            current = l.split(".", 1)[0][3:]
        elif l.strip() == "[1] confidence mark: NONE":
            unmarked.append(current)
    if no_mark or unmarked:
        return result("FAIL", "%d of %d claims without a confidence mark" % (no_mark, claims), unmarked)
    warn = []
    if settled - cite_own:
        warn.append("%d of %d settled sub-points cite no verse in their own words (they lean on the claim's TEXT)"
                    % (settled - cite_own, settled))
    if names:
        warn.append("%d tradition-name sentences without a same-sentence \"from memory\" label (%d point to a lens "
                    "or file, %d to nothing; a heuristic with false positives)" % (names, names_file, names_none))
    summary = "build_claims.py --check: all %d claims carry a confidence mark" % claims
    if warn:
        return result("WARN", summary + "; " + "; ".join(warn))
    return result("PASS", summary)


def check_style(theme_dir):
    path = synthesis_path(theme_dir)
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    found = []
    for n, line in enumerate(text.split("\n"), 1):
        for ch, what in DASHES.items():
            if ch in line:
                found.append("L%d: %d %s(es)" % (n, line.count(ch), what))
    name = os.path.basename(path)
    if found:
        total = sum(text.count(ch) for ch in DASHES)
        return result("FAIL", "%s: %d em or en dash(es)" % (name, total), listed(found))
    return result("PASS", "%s: no em or en dash" % name)


def cell_sources(theme_dir):
    """(store, path) of every file that holds cells: the .json and .jsonl files directly in texts/cells and in the
    theme's cells folder, the ledgers and the graph files (views, read by graph_sources) excepted; and the theme's
    index.json, a view read as one cell."""
    graphs = {name for _, name, _ in GRAPH_VIEWS}
    out = []
    for store, d in (("texts", TEXT_CELLS), ("theme", os.path.join(theme_dir, "cells"))):
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name)
            if name != "ledger.jsonl" and name not in graphs and name.endswith((".json", ".jsonl")) \
                    and os.path.isfile(p):
                out.append((store, p))
    p = os.path.join(theme_dir, "index.json")
    if os.path.isfile(p):
        out.append(("index", p))
    return out


def graph_sources(theme_dir):
    """(path, scope of the export) of each graph file of run I: texts/cells/graph-public.jsonl and
    <theme>/cells/graph.jsonl. A missing one is listed with scope None (check 10 says why it is missing)."""
    out = []
    for store, name, scope in GRAPH_VIEWS:
        d = TEXT_CELLS if store == "texts" else os.path.join(theme_dir, "cells")
        p = os.path.join(d, name)
        out.append((p, scope if os.path.isfile(p) else None))
    return out


def read_cells(path):
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    if path.endswith(".jsonl"):
        return [(n, json.loads(l)) for n, l in enumerate(text.split("\n"), 1) if l]
    return [(1, json.loads(text))]


def strings_in(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from strings_in(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings_in(v)


def open_license(text):
    return isinstance(text, str) and any(text == p or text.startswith(p + " ") for p in OPEN_LICENSES)


def scopeless_rule(store, c, witness_scope):
    """(scope, rule) for a cell without a scope field, or (None, why) when no decided rule gives it one."""
    if store == "texts" and c["kind"] == "witness":
        if open_license(c.get("license")):
            return "public", "witness"
        return None, "a witness cell recording the license %r, which PROTOCOL.md section 4 does not list as open" % (
            c.get("license"),)
    if store == "texts" and c["kind"] in ("verse", "variant"):
        w = c.get("witness")
        if witness_scope.get(w):
            return witness_scope[w], "text"
        return None, "a %s cell of the witness %r, which gives no scope here" % (c["kind"], w)
    return None, "carries no scope"


def check_graph_views(theme_dir, scope_of, problems):
    """The graph files: each line is a node or an edge with a scope no narrower than its file's; a node that names
    a cell carries that cell's scope; an edge joins only nodes of its own file and no node narrower than itself;
    every id a line holds references a cell no narrower than the line. Returns (summary parts, refs, pairs)."""
    parts, refs, pairs = [], 0, {}
    for path, fscope in graph_sources(theme_dir):
        name = rel(path)
        if fscope is None:
            parts.append("%s not present" % os.path.basename(path))
            continue
        try:
            lines = read_cells(path)
        except (UnicodeDecodeError, ValueError):
            problems.append("%s: not readable as graph lines (JSON)" % name)
            continue
        nodes, per, bad = {}, {}, []
        for n, l in lines:
            where = "%s line %d" % (name, n)
            if not isinstance(l, dict) or l.get("element") not in ("node", "edge") or not isinstance(l.get("kind"), str) \
                    or l.get("scope") not in SCOPES:
                bad.append("%s: not a graph node or edge with a known scope" % where)
                continue
            scope = l["scope"]
            per[scope] = per.get(scope, 0) + 1
            if SCOPES[scope] > SCOPES[fscope]:
                bad.append("%s: a %s %s %s in the %s export (PROTOCOL.md section 4: nothing is exported at a wider "
                           "scope than its own)" % (where, scope, l["kind"], l["element"], fscope))
            if l["element"] == "node":
                if not isinstance(l.get("id"), str) or l["id"] in nodes:
                    bad.append("%s: a node without an id, or a second node with the id %s" % (where, l.get("id")))
                    continue
                nodes[l["id"]] = scope
                if l.get("id_type") == "cell":
                    if l["id"] not in scope_of:
                        bad.append("%s: %s node %s names no cell of the store" % (where, l["kind"], short(l["id"])))
                    elif scope_of[l["id"]] != scope:
                        bad.append("%s: %s node %s has scope %s, its cell has %s" % (
                            where, l["kind"], short(l["id"]), scope, scope_of[l["id"]]))
                own = {l["id"]}
            else:
                members = l.get("members")
                if not isinstance(members, list) or not all(isinstance(m, str) for m in members):
                    bad.append("%s: an edge without a list of members" % where)
                    continue
                for m in members:
                    if m not in nodes:
                        bad.append("%s: the %s edge names %s, which is no node of this file" % (
                            where, l["kind"], m if len(m) < 64 else short(m)))
                    elif SCOPES[nodes[m]] > SCOPES[scope]:
                        bad.append("%s: a %s %s edge joins a %s node %s" % (
                            where, scope, l["kind"], nodes[m], m if len(m) < 64 else short(m)))
                own = set(members)
            for s in set(strings_in(l)) - own:
                if len(s) != 64 or s not in scope_of or not HEX64.match(s):
                    continue
                refs += 1
                pairs[(scope, scope_of[s])] = pairs.get((scope, scope_of[s]), 0) + 1
                if SCOPES[scope] < SCOPES[scope_of[s]]:
                    bad.append("%s: a %s %s references cell %s (scope %s)" % (
                        where, scope, l["kind"], short(s), scope_of[s]))
        problems += bad
        parts.append("{} ({} export, {:,} lines: {})".format(
            os.path.basename(path), fscope, len(lines),
            ", ".join("{} {:,}".format(s, per[s]) for s in SCOPES if s in per) or "none"))
    return parts, refs, pairs


def check_locks(theme_dir):
    problems, by_rule, cells, scope_of, per_scope = [], {}, [], {}, {s: 0 for s in SCOPES}
    loaded = []
    for store, path in cell_sources(theme_dir):
        try:
            loaded.append((store, path, read_cells(path)))
        except (UnicodeDecodeError, ValueError):
            problems.append("%s: not readable as cells (JSON)" % rel(path))
    # a text cell takes its witness's scope, so the witness cells are read first
    witness_scope, witness_field = {}, set()
    for store, path, items in loaded:
        for n, c in items:
            if store == "texts" and isinstance(c, dict) and c.get("kind") == "witness":
                scope = c.get("scope") if "scope" in c else scopeless_rule(store, c, {})[0]
                witness_scope[c.get("witness")] = scope if scope in SCOPES else None
                if "scope" in c:
                    witness_field.add(c.get("witness"))  # run F1: placed by its own field, not by the license rule
    views = []
    for store, path, items in loaded:
        for n, c in items:
            where = "%s%s" % (rel(path), " line %d" % n if path.endswith(".jsonl") else "")
            if not isinstance(c, dict) or not isinstance(c.get("kind"), str) or not isinstance(c.get("id"), str):
                problems.append("%s: not a cell (no kind or id)" % where)
                continue
            scope = c.get("scope")
            if store == "index" and c["kind"] == "index" and scope is None:
                views.append("index.json (a view of the theme folder: %s)" % INDEX_VIEW_SCOPE)
                scope_of[c["id"]] = INDEX_VIEW_SCOPE
                cells.append((where, c, INDEX_VIEW_SCOPE))
                continue
            if scope is None:
                scope, rule = scopeless_rule(store, c, witness_scope)
                if scope is None:
                    problems.append("%s: %s cell %s %s" % (where, c["kind"], short(c["id"]), rule))
                    continue
                by_rule[rule] = by_rule.get(rule, 0) + 1
            elif scope not in SCOPES:
                problems.append("%s: %s cell %s has an unknown scope %r" % (where, c["kind"], short(c["id"]), scope))
                continue
            if scope_of.get(c["id"], scope) != scope:
                problems.append("%s: cell %s appears with two scopes" % (where, short(c["id"])))
            scope_of[c["id"]] = scope
            per_scope[scope] += 1
            cells.append((where, c, scope))
    refs, pairs, crossings = 0, {}, []
    for where, c, scope in cells:
        for s in set(strings_in({k: v for k, v in c.items() if k != "id"})):
            if len(s) != 64 or s not in scope_of or not HEX64.match(s):
                continue
            target = scope_of[s]
            refs += 1
            pairs[(scope, target)] = pairs.get((scope, target), 0) + 1
            if SCOPES[scope] < SCOPES[target]:
                crossings.append("%s: %s cell %s (scope %s) references cell %s (scope %s)" % (
                    where, c["kind"], short(c["id"]), scope, short(s), target))
    graph_parts, graph_refs, graph_pairs = check_graph_views(theme_dir, scope_of, crossings)
    pair_text = ", ".join("{} to {} {:,}".format(a, b, n) for (a, b), n in sorted(pairs.items()))
    graph_pair_text = ", ".join("{} to {} {:,}".format(a, b, n) for (a, b), n in sorted(graph_pairs.items()))
    if crossings:
        problems.append("%d problem(s) with a lock (a wider scope referencing or exporting a narrower one, or a graph "
                        "line that cannot be placed)" % len(crossings))
        problems += crossings
    if problems:
        return result("FAIL", problems[0], listed(problems[1:]))
    n_cells = len(cells) - len(views)
    scopes_text = ", ".join("{} {:,}".format(s, per_scope[s]) for s in SCOPES)
    summary = "{:,} cells ({}); {:,} references by id ({}), none crosses a lock; views: {}; {}".format(
        n_cells, scopes_text, refs, pair_text or "none", ", ".join(views) or "no index.json",
        "; ".join(graph_parts))
    details = []
    if by_rule:
        details.append("{:,} text cells carry no scope field and take their witness's scope, from the license it "
                       "records (PROTOCOL.md section 4): {}".format(
                           sum(by_rule.values()), ", ".join("%s %s" % (w, s) for w, s in sorted(witness_scope.items())
                                                            if w not in witness_field)))
        if witness_field:
            # run F1: the two word witnesses are new, so like their word cells they carry a scope field
            details.append("witnesses with a scope field of their own, like the cells they produce: {}".format(
                ", ".join("%s %s" % (w, witness_scope[w]) for w in sorted(witness_field))))
    details.append("graph files: {:,} references by id from graph lines ({}); every edge joins nodes of its own file, "
                   "none narrower than itself".format(graph_refs, graph_pair_text or "none"))
    return result("PASS", summary, details)


def check_graph(theme_dir):
    bg = graph_tool()
    if os.path.normcase(os.path.normpath(theme_dir)) != os.path.normcase(os.path.normpath(bg.THEME_DIR)):
        return result("FAIL", "no graph builder for this theme: tools/build_graph.py builds %s only" % rel(bg.THEME_DIR))
    code, out, err = run_tool("build_graph.py", "--verify")
    last = out[-1] if out else ""
    if code != 0 or last != "verify: match":
        return result("FAIL", "build_graph.py --verify: exit %d, %s" % (code, last or "no output"),
                      listed([l.strip() for l in out[:-1] if l.strip() and not l.startswith(("OK", "PENDING"))]
                             + ["stderr: " + l for l in err if l.strip()]))
    ok = [re.sub(r"root ([0-9a-f]{16})[0-9a-f]{48}", lambda m: "root " + m.group(1) + "...", l.split(None, 1)[1])
          for l in out if l.startswith("OK") and ".jsonl  (" in l]
    # Run E: every graph file the gate reads as a view must be one that --verify recomputed and found matching, the
    # cross reference view texts/cells/graph-xref.jsonl included (and since run F1 the two lemma views, since run F2
    # the Greek lemma to Strong's link view, which are in GRAPH_VIEWS too); a builder that skipped one fails here.
    verified = {l.split()[1] for l in out if l.startswith("OK") and ".jsonl  (" in l}
    unverified = [rel(p) for p, _ in graph_sources(theme_dir) if rel(p) not in verified]
    if unverified:
        return result("FAIL", "build_graph.py --verify did not verify %s" % ", ".join(unverified))
    pending = [l.split(None, 1)[1] for l in out if l.startswith("PENDING")]
    summary = "build_graph.py --verify: match (%s)" % "; ".join(ok)
    if pending:
        # Decided 2026-11-09 (PROTOCOL.md section 5): the graph files are views, like index.json. They are
        # computed only from cells that are already in a ledger, and --verify recomputes them, so they get
        # no ledger line of their own.
        return result("PASS", summary + "; graphs are views, recomputed from ledgered cells (no ledger line by design)")
    return result("PASS", summary + "; both graph roots live in their ledgers")


CHECKS = (
    ("text store", check_text_store),
    ("theme cells", check_theme_cells),
    ("index", check_index),
    ("ledgers", check_ledgers),
    ("quotations", check_quotations),
    ("references", check_references),
    ("rule 2", check_rule2),
    ("style", check_style),
    ("locks", check_locks),
    ("graph", check_graph),
)


def run(theme_dir):
    out = []
    for n, (name, fn) in enumerate(CHECKS, 1):
        try:
            r = fn(theme_dir)
        except Exception as e:  # fail closed: a check that cannot run is a FAIL
            r = result("FAIL", "the check could not run: %s: %s" % (type(e).__name__, e))
        r.update({"check": n, "name": name})
        out.append(r)
    return out


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true", help="print the results as one JSON object")
    g.add_argument("--quiet", action="store_true", help="print only the FAIL lines and the verdict")
    ap.add_argument("theme", help="a theme folder, e.g. themes/01-kingdom-of-god")
    args = ap.parse_args()
    theme_dir = os.path.abspath(args.theme)
    themes = os.path.join(GOSPELS, "themes")
    if not os.path.isdir(theme_dir) or os.path.normcase(os.path.dirname(theme_dir)) != os.path.normcase(themes):
        print("gate: %s is not a theme folder of this tree (%s/<theme>)" % (args.theme, themes.replace("\\", "/")),
              file=sys.stderr)
        return 2
    results = run(theme_dir)
    ready = not any(r["status"] == "FAIL" for r in results)
    verdict = "READY" if ready else "NOT READY"
    if args.json:
        print(json.dumps({"theme": rel(theme_dir), "verdict": verdict,
                          "counts": {s: sum(r["status"] == s for r in results) for s in ("PASS", "WARN", "FAIL")},
                          "checks": [{k: r[k] for k in ("check", "name", "status", "summary", "details")}
                                     for r in results]}, ensure_ascii=False, indent=1))
    else:
        if not args.quiet:
            print("gate: %s" % rel(theme_dir))
        for r in results:
            if args.quiet and r["status"] != "FAIL":
                continue
            print("%d. %s %s: %s" % (r["check"], r["status"], r["name"], r["summary"]))
            for d in r["details"]:
                print("      " + d)
        print(verdict)
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
