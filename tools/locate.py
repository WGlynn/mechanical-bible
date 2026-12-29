#!/usr/bin/env python
"""Run D locator: given a quotation, return every verse address where it occurs, with the verse cell ids.
Standard library only. Imported by tools/check_quotes.py (--locate, --index); it has no command line of its own.

Input: the verse cells of texts/cells/ (CELLS.md), not the text files: verses-bsb.jsonl (31,102 cells) and
verses-sblgnt.jsonl (7,939 cells), and the witness ids in witness-bsb.json and witness-sblgnt.json.

How a quotation is matched (CELLS.md, section 10):
1. The quotation gets Unicode NFC, then the checker's own norm() (curly double and single quotes straightened,
   every run of whitespace made one space, ends stripped). check_quotes.py passes its norm() in, so the
   straightening is the checker's, not a copy of it. NFC turns U+037E into ";" and U+0387 into U+00B7, as in the cells.
2. A quotation containing a Greek letter is searched in the SBLGNT cells; any other in the BSB cells.
3. Each witness is laid out book by book: within a book, the norm() of every non-empty verse text in canonical
   order, joined by one space (so a quotation can run across verses, and across a chapter boundary); books are
   separated by a line feed, which no normalized quotation contains, so no match runs from one book into the next.
   Empty verse cells (the 16 the BSB prints empty) add no text; a match that runs across one lists it in its cells.
4. A match is a plain substring match, as in the checker (no word boundaries, no ellipsis handling), and every
   occurrence is reported, overlapping ones included. Each occurrence becomes one Hit: the first and last verse it
   touches and the (address, id) of every verse cell from the first to the last, in canonical order.
5. Run P2: the quotation is also searched with the case of its first letter flipped, and nothing else changed. A
   quotation that begins mid-sentence often lowercases a verse that begins with a capital ("this is My body"
   against Luke 22:19 "This is My body"). The first letter is the first character that is a letter; when flipping
   it gives no single different character, only the quotation as written is searched.

Hebrew (run B2, CELLS.md section 13.5). A quotation with no Greek letter and at least one Hebrew letter is searched
in the wlc verse cells (verses-wlc.jsonl, 23,213 cells), exactly as a Greek one is searched in the SBLGNT: NFC and
norm() on the quotation (NFC puts its points and accents in the cells' order, CELLS.md section 12.3), the cells joined
book by book in canonical Hebrew order, a plain substring match. Hebrew has no case, so step 5 adds nothing. The cells
hold the Ketiv (the written form), so a quotation that prints a Qere is not found there. The wlc cells are read only
when a Hebrew quotation comes, so nothing else about a run without one changes, and `witness_id` still lists only
bsb and sblgnt, the witnesses an index records (the wlc witness id is in `hebrew_witness_id`). A Hit of the wlc:
  - cells: (heb_address, cell id) for every Hebrew verse it touches, in Hebrew order; heb_address is the key of a wlc
    cell (an English address can belong to several Hebrew verses, CELLS.md section 12.4);
  - first and last: the English (chapter, verse) of its first and last cell (the cells' `address`), so a reference,
    which is in English numbering, is compared with the English verses. In Hebrew order the English addresses never
    go down within a book (measured), so first <= last. When a cell it touches has no English address (Job 6, and the
    two Hebrew verses the BSB divides, Ps 13:6 and Isa 63:19), first and last are (0, 0), which lies inside no
    reference: such an occurrence is never IN-CITED;
  - label: the Hebrew address or range, with the English one after it when it differs ("Mal.3.23 (BSB Mal.4.5)").
"""
import io, json, os, unicodedata
from bisect import bisect_right

CELLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "texts", "cells")
WITNESSES = ("bsb", "sblgnt")
HEBREW = "wlc"  # run B2: read only when a quotation has a Hebrew letter
NO_PLACE = (0, 0)  # first and last of a wlc Hit that touches a cell with no English address: inside no reference


def has_greek_letter(s):
    return any(unicodedata.category(c).startswith("L") and unicodedata.name(c, "").startswith("GREEK") for c in s)


def has_hebrew_letter(s):
    return any(unicodedata.category(c).startswith("L") and unicodedata.name(c, "").startswith("HEBREW") for c in s)


class Hit:
    """One occurrence: witness, book id, first and last (chapter, verse), cells = [(address, cell id), ...]."""
    __slots__ = ("witness", "book", "first", "last", "cells", "english")

    def __init__(self, witness, book, first, last, cells, english=None):
        self.witness, self.book, self.first, self.last, self.cells = witness, book, first, last, cells
        self.english = english  # wlc only: the English label ("Mal.4.5", "Gen.1.1-Gen.1.2" or "none")

    def label(self):
        own = self.cells[0][0] if len(self.cells) == 1 else f"{self.cells[0][0]}-{self.cells[-1][0]}"
        if self.witness != HEBREW or self.english == own:
            return own
        return f"{own} (BSB {self.english})"

    def key(self):
        if self.witness == HEBREW:  # Hebrew addresses: two occurrences with no English place must stay two
            return (self.witness, self.book, self.cells[0][0], self.cells[-1][0])
        return (self.witness, self.book, self.first, self.last)


class Locator:
    def __init__(self, straighten, cells_dir=CELLS):
        """straighten: the checker's norm() function."""
        self.straighten = straighten
        self.cells_dir = cells_dir
        self.witness_id, self.text, self.starts, self.cell_at, self.cells = {}, {}, {}, {}, {}
        self.hebrew_witness_id, self.english = None, {}
        for w in WITNESSES:
            with io.open(os.path.join(cells_dir, f"witness-{w}.json"), encoding="utf-8") as f:
                self.witness_id[w] = json.load(f)["id"]
            cells = []
            with io.open(os.path.join(cells_dir, f"verses-{w}.jsonl"), encoding="utf-8") as f:
                for line in f:
                    c = json.loads(line)
                    book, ch, v = c["address"].rsplit(".", 2)
                    cells.append((book, int(ch), int(v), c["address"], c["id"], c["text"]))
            self.lay_out(w, cells)

    def load_hebrew(self):
        """The wlc verse cells, laid out like the others but keyed by heb_address (run B2); read once, when needed."""
        if HEBREW in self.text:
            return
        with io.open(os.path.join(self.cells_dir, f"witness-{HEBREW}.json"), encoding="utf-8") as f:
            self.hebrew_witness_id = json.load(f)["id"]
        cells = []
        with io.open(os.path.join(self.cells_dir, f"verses-{HEBREW}.jsonl"), encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                book, ch, v = c["heb_address"].rsplit(".", 2)
                cells.append((book, int(ch), int(v), c["heb_address"], c["id"], c["text"]))
                self.english[c["heb_address"]] = c["address"]
        self.lay_out(HEBREW, cells)

    def lay_out(self, w, cells):
        """Join the normalized texts of one witness's cells (step 3) and index where each cell starts."""
        parts, starts, cell_at, pos, prev_book = [], [], [], 0, None
        for i, (book, ch, v, address, cid, text) in enumerate(cells):
            t = self.straighten(text)
            if not t:
                continue
            if prev_book is not None:
                parts.append(" " if book == prev_book else "\n")
                pos += 1
            starts.append(pos)
            cell_at.append(i)
            parts.append(t)
            pos += len(t)
            prev_book = book
        self.text[w] = "".join(parts)
        self.starts[w], self.cell_at[w], self.cells[w] = starts, cell_at, cells

    def normalize(self, quotation):
        return self.straighten(unicodedata.normalize("NFC", quotation))

    def witness_for(self, normalized):
        if has_greek_letter(normalized):
            return "sblgnt"
        return HEBREW if has_hebrew_letter(normalized) else "bsb"

    @staticmethod
    def first_letter_flipped(q):
        """q with the case of its first letter flipped (step 5), or None when there is no such other form."""
        for k, c in enumerate(q):
            if c.isalpha():
                f = c.lower() if c.isupper() else c.upper()
                return q[:k] + f + q[k + 1:] if len(f) == 1 and f != c else None
        return None

    def locate(self, quotation):
        """Every occurrence of the quotation, as written or with its first letter's case flipped (step 5), as a list
        of Hit in canonical order (duplicates removed)."""
        q = self.normalize(quotation)
        if not q:
            return []
        w = self.witness_for(q)
        if w == HEBREW:
            self.load_hebrew()
        text, starts, cell_at, cells = self.text[w], self.starts[w], self.cell_at[w], self.cells[w]
        found = []
        for form in (q, self.first_letter_flipped(q)):
            if form is None:
                continue
            i = text.find(form)
            while i >= 0:
                found.append(i)
                i = text.find(form, i + 1)
        hits, seen = [], set()
        for i in sorted(found):  # both forms have the length of q
            a = cell_at[bisect_right(starts, i) - 1]
            z = cell_at[bisect_right(starts, i + len(q) - 1) - 1]
            if w == HEBREW:
                h = self.hebrew_hit(cells, a, z)
            else:
                h = Hit(w, cells[a][0], (cells[a][1], cells[a][2]), (cells[z][1], cells[z][2]),
                        [(cells[k][3], cells[k][4]) for k in range(a, z + 1)])
            if h.key() not in seen:
                seen.add(h.key())
                hits.append(h)
        return hits

    def hebrew_hit(self, cells, a, z):
        """A Hit of the wlc cells a to z (run B2): Hebrew addresses in cells, English chapter and verse in first and
        last, or NO_PLACE when a cell it touches has no English address."""
        span = [(cells[k][3], cells[k][4]) for k in range(a, z + 1)]
        eng = [self.english[h] for h, _ in span]
        if any(e is None for e in eng):
            first = last = NO_PLACE
            english = "none"
        else:
            first, last = tuple(map(int, eng[0].rsplit(".", 2)[1:])), tuple(map(int, eng[-1].rsplit(".", 2)[1:]))
            english = eng[0] if eng[0] == eng[-1] else f"{eng[0]}-{eng[-1]}"
        return Hit(HEBREW, cells[a][0], first, last, span, english)
