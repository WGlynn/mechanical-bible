#!/usr/bin/env python
"""Split texts/bsb/bsb-full.txt (the whole Berean Standard Bible) into one file per book and write texts/books.json.

Usage: python -I split_bsb.py

Output files keep the format of the four Gospel files made on 2026-11-04: texts/bsb/<id>.txt, the BSB's own
verse lines copied byte for byte (`Genesis 1:1<TAB>text`), CRLF line endings, no BOM, no header lines.
<id> is the short OSIS-style id (Gen, Exod, 1Sam, Ps, Matt, 1Cor, Rev), the same ids the SBLGNT and
morphhb source files use.

Safety: a book file that already exists is never rewritten. If its bytes equal the slice, it is left alone;
if they differ, the script stops with an error. So the four Gospel files cannot change.
Self-check: the 66 slices concatenated, plus the three header lines, must rebuild bsb-full.txt exactly.

books.json records, per book in canonical order: id, full name, the BSB's own label, the names verse.py accepts,
testament, chapter count, verses per chapter, verse total, verses the BSB prints empty, and which Greek, apparatus
and Hebrew files are on disk (null where none). All counts are computed from the file, none typed by hand.

The hebrew field (run B2). Run B1 set "hebrew" to "wlc/<id>.txt" for the 39 Old Testament books
(texts/B1-baseline/scripts/set_hebrew_field.py) but did not change this script, which still wrote null there, so a
rerun would have set every hebrew field back to null. It now fills the field the way it fills greek and apparatus:
"wlc/<id>.txt" when texts/wlc/<id>.txt exists, else null. That is exactly what B1 set (proof in
texts/B2-baseline/: a rerun leaves books.json byte-identical).
"""
import os, re, sys, json

sys.stdout.reconfigure(encoding="utf-8")
TEXTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "texts"))
FULL = os.path.join(TEXTS, "bsb", "bsb-full.txt")

# (id, full name, label used in bsb-full.txt, extra accepted names). The id, full name and label are accepted too.
# Numbered books also accept a Roman-numeral form (I Samuel), added below. Lookup ignores case, spaces and dots.
OT = [
    ("Gen", "Genesis", "Genesis", ["Ge", "Gn"]),
    ("Exod", "Exodus", "Exodus", ["Ex", "Exo"]),
    ("Lev", "Leviticus", "Leviticus", ["Lv"]),
    ("Num", "Numbers", "Numbers", ["Nu", "Nm"]),
    ("Deut", "Deuteronomy", "Deuteronomy", ["Dt", "Deu"]),
    ("Josh", "Joshua", "Joshua", ["Jos"]),
    ("Judg", "Judges", "Judges", ["Jdg", "Jg"]),
    ("Ruth", "Ruth", "Ruth", ["Ru"]),
    ("1Sam", "1 Samuel", "1 Samuel", ["1 Sam", "1 Sm"]),
    ("2Sam", "2 Samuel", "2 Samuel", ["2 Sam", "2 Sm"]),
    ("1Kgs", "1 Kings", "1 Kings", ["1 Kgs", "1 Ki"]),
    ("2Kgs", "2 Kings", "2 Kings", ["2 Kgs", "2 Ki"]),
    ("1Chr", "1 Chronicles", "1 Chronicles", ["1 Chr", "1 Chron"]),
    ("2Chr", "2 Chronicles", "2 Chronicles", ["2 Chr", "2 Chron"]),
    ("Ezra", "Ezra", "Ezra", ["Ezr"]),
    ("Neh", "Nehemiah", "Nehemiah", ["Ne"]),
    ("Esth", "Esther", "Esther", ["Est"]),
    ("Job", "Job", "Job", []),
    ("Ps", "Psalms", "Psalm", ["Psa", "Pss"]),
    ("Prov", "Proverbs", "Proverbs", ["Pr", "Prv"]),
    ("Eccl", "Ecclesiastes", "Ecclesiastes", ["Ecc", "Eccles", "Qoh", "Qoheleth"]),
    ("Song", "Song of Solomon", "Song of Solomon", ["Song of Songs", "Canticles", "Cant"]),
    ("Isa", "Isaiah", "Isaiah", []),
    ("Jer", "Jeremiah", "Jeremiah", []),
    ("Lam", "Lamentations", "Lamentations", ["La"]),
    ("Ezek", "Ezekiel", "Ezekiel", ["Eze", "Ezk"]),
    ("Dan", "Daniel", "Daniel", ["Dn", "Da"]),
    ("Hos", "Hosea", "Hosea", ["Ho"]),
    ("Joel", "Joel", "Joel", ["Jl"]),
    ("Amos", "Amos", "Amos", []),
    ("Obad", "Obadiah", "Obadiah", ["Ob"]),
    ("Jonah", "Jonah", "Jonah", ["Jnh"]),
    ("Mic", "Micah", "Micah", []),
    ("Nah", "Nahum", "Nahum", []),
    ("Hab", "Habakkuk", "Habakkuk", []),
    ("Zeph", "Zephaniah", "Zephaniah", ["Zep"]),
    ("Hag", "Haggai", "Haggai", ["Hg"]),
    ("Zech", "Zechariah", "Zechariah", ["Zec"]),
    ("Mal", "Malachi", "Malachi", []),
]
NT = [
    ("Matt", "Matthew", "Matthew", ["Mt", "Mat"]),
    ("Mark", "Mark", "Mark", ["Mk", "Mrk"]),
    ("Luke", "Luke", "Luke", ["Lk", "Luk"]),
    ("John", "John", "John", ["Jn", "Jhn"]),
    ("Acts", "Acts", "Acts", ["Act"]),
    ("Rom", "Romans", "Romans", ["Ro", "Rm"]),
    ("1Cor", "1 Corinthians", "1 Corinthians", ["1 Cor", "1 Co"]),
    ("2Cor", "2 Corinthians", "2 Corinthians", ["2 Cor", "2 Co"]),
    ("Gal", "Galatians", "Galatians", ["Ga"]),
    ("Eph", "Ephesians", "Ephesians", []),
    ("Phil", "Philippians", "Philippians", ["Php", "Pp"]),
    ("Col", "Colossians", "Colossians", []),
    ("1Thess", "1 Thessalonians", "1 Thessalonians", ["1 Thess", "1 Th"]),
    ("2Thess", "2 Thessalonians", "2 Thessalonians", ["2 Thess", "2 Th"]),
    ("1Tim", "1 Timothy", "1 Timothy", ["1 Tim", "1 Ti"]),
    ("2Tim", "2 Timothy", "2 Timothy", ["2 Tim", "2 Ti"]),
    ("Titus", "Titus", "Titus", ["Tit"]),
    ("Phlm", "Philemon", "Philemon", ["Phm", "Philem"]),
    ("Heb", "Hebrews", "Hebrews", []),
    ("Jas", "James", "James", ["Jm"]),
    ("1Pet", "1 Peter", "1 Peter", ["1 Pet", "1 Pt"]),
    ("2Pet", "2 Peter", "2 Peter", ["2 Pet", "2 Pt"]),
    ("1John", "1 John", "1 John", ["1 Jn"]),
    ("2John", "2 John", "2 John", ["2 Jn"]),
    ("3John", "3 John", "3 John", ["3 Jn"]),
    ("Jude", "Jude", "Jude", ["Jud"]),
    ("Rev", "Revelation", "Revelation", ["Rv", "Revelations", "Apocalypse"]),
]
ROMAN = {"1": "I", "2": "II", "3": "III"}


def norm_name(s):
    return re.sub(r"[\s._]", "", s).lower()


def main():
    raw = open(FULL, "rb").read()
    if not raw.startswith(b"\xef\xbb\xbf"):
        raise SystemExit("bsb-full.txt: expected a UTF-8 BOM")
    lines = raw[3:].split(b"\r\n")
    if lines[-1] != b"":
        raise SystemExit("bsb-full.txt: expected a final CRLF")
    lines = lines[:-1]
    header, body = lines[:3], lines[3:]
    if header[2] != b"Verse\tBerean Standard Bible":
        raise SystemExit("bsb-full.txt: third line is not the column header")

    table = [(t, "OT") for t in OT] + [(t, "NT") for t in NT]
    label_to_idx = {t[2]: i for i, (t, _) in enumerate(table)}
    slices = [[] for _ in table]
    verses = [[] for _ in table]
    empty = [[] for _ in table]
    last = -1
    for ln in body:
        m = re.match(r"^(.+?) (\d+):(\d+)\t(.*)$", ln.decode("utf-8"))
        if not m:
            raise SystemExit(f"bsb-full.txt: not a verse line: {ln[:80]!r}")
        i = label_to_idx.get(m.group(1))
        if i is None:
            raise SystemExit(f"bsb-full.txt: unknown book label {m.group(1)!r}")
        if i < last:
            raise SystemExit(f"bsb-full.txt: book {m.group(1)} out of canonical order")
        last = i
        c, v = int(m.group(2)), int(m.group(3))
        slices[i].append(ln + b"\r\n")
        verses[i].append((c, v))
        if not m.group(4).strip():
            empty[i].append(f"{c}:{v}")

    # numbering must be 1..N chapters, 1..M verses, no gaps, no repeats
    books, written, unchanged = [], 0, 0
    for i, ((bid, name, label, extra), testament) in enumerate(table):
        keys = verses[i]
        if not keys:
            raise SystemExit(f"no verses for {label}")
        nch = max(c for c, _ in keys)
        per = [0] * nch
        for c, v in keys:
            per[c - 1] += 1
        if keys != [(c, v) for c in range(1, nch + 1) for v in range(1, per[c - 1] + 1)]:
            raise SystemExit(f"{label}: chapter/verse numbering has a gap, repeat or misorder")
        data = b"".join(slices[i])
        path = os.path.join(TEXTS, "bsb", bid + ".txt")
        if os.path.exists(path):
            if open(path, "rb").read() != data:
                raise SystemExit(f"{path} exists and differs from the slice; refusing to overwrite")
            unchanged += 1
        else:
            with open(path, "wb") as f:
                f.write(data)
            written += 1
        aliases = [bid, name] + ([label] if label != name else []) + extra
        num = re.match(r"^([123]) (.+)$", name)
        if num:
            aliases.append(f"{ROMAN[num.group(1)]} {num.group(2)}")
        seen, uniq = set(), []
        for a in aliases:
            if norm_name(a) not in seen:
                seen.add(norm_name(a)); uniq.append(a)
        greek = f"sblgnt/{bid}.txt" if os.path.exists(os.path.join(TEXTS, "sblgnt", bid + ".txt")) else None
        app = f"sblgnt-apparatus/{bid}.txt" if os.path.exists(os.path.join(TEXTS, "sblgnt-apparatus", bid + ".txt")) else None
        heb = f"wlc/{bid}.txt" if os.path.exists(os.path.join(TEXTS, "wlc", bid + ".txt")) else None  # run B2
        books.append({"order": i + 1, "id": bid, "name": name, "bsb_label": label, "testament": testament,
                      "aliases": uniq, "file": f"bsb/{bid}.txt", "greek": greek, "apparatus": app, "hebrew": heb,
                      "chapters": nch, "verses": len(keys), "verses_per_chapter": per, "empty_in_bsb": empty[i]})

    # aliases must be unambiguous across books
    owner = {}
    for b in books:
        for a in b["aliases"]:
            k = norm_name(a)
            if k in owner and owner[k] != b["id"]:
                raise SystemExit(f"alias {a!r} names both {owner[k]} and {b['id']}")
            owner[k] = b["id"]

    # self-check: the slices rebuild the source exactly
    rebuilt = b"\xef\xbb\xbf" + b"".join(h + b"\r\n" for h in header) + b"".join(
        open(os.path.join(TEXTS, b["file"]), "rb").read() for b in books)
    if rebuilt != raw:
        raise SystemExit("self-check FAILED: the 66 book files do not rebuild bsb-full.txt")

    total = sum(b["verses"] for b in books)
    meta = {"source": "texts/bsb/bsb-full.txt, Berean Standard Bible, public domain (https://bereanbible.com/bsb.txt)",
            "made_by": "tools/split_bsb.py", "versification": "English (the BSB's traditional verse numbers)",
            "books_count": len(books), "chapters_count": sum(b["chapters"] for b in books), "verses_count": total,
            "ot_verses": sum(b["verses"] for b in books if b["testament"] == "OT"),
            "nt_verses": sum(b["verses"] for b in books if b["testament"] == "NT")}
    out = "{\n" + "".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in meta.items())
    out += '  "books": [\n' + ",\n".join("    " + json.dumps(b, ensure_ascii=False) for b in books) + "\n  ]\n}\n"
    json.loads(out)
    with open(os.path.join(TEXTS, "books.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print(f"{len(books)} books, {meta['chapters_count']} chapters, {total} verses "
          f"(OT {meta['ot_verses']}, NT {meta['nt_verses']}); book files written {written}, already present and identical {unchanged}; "
          f"self-check: the 66 files plus the 3 header lines rebuild bsb-full.txt byte for byte")


if __name__ == "__main__":
    main()
