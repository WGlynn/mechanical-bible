"""The anchor check used by the verse map (run B1): does a Hebrew verse line up with an English (BSB) verse?

Written in run B1 as texts/B1-baseline/scripts/anchors.py (that copy is B1's record); moved here in run B2, unchanged.
Standard library only; loaded by tools/build_verse_map.py. Nothing here reads the morph files: the check uses only the
verse texts (texts/wlc/<id>.txt and the BSB book files).

Words.
  Hebrew: every combining mark (points, accents) is removed, then the text is cut at every character that is not a
  Hebrew letter (U+05D0 to U+05EA). Each piece is a word. A word also stands for the word without its first letter
  when that letter is one of the one-letter prefixes and conjunction (vav, he, bet, lamed, kaf, mem, shin) and at least
  three letters remain, and without its first two letters when it begins with vav and one of those prefixes and at least
  three letters remain. (So "and to Laban" also stands for "Laban".)
  English: the runs of the letters A to Z (either case) in the BSB text. A run of two or more capitals (LORD, GOD) is
  kept as it is; every other run is lowercased.

The lexicon is learned from the texts, not typed in. Training pairs: the Hebrew and BSB verses with the same address
in every chapter that VerseMap.xml does not touch (in either numbering) and whose Hebrew and BSB verse counts are
equal. For a Hebrew word form h and an English word e, over the training pairs outside the book being checked
(leave one book out, so a book is never checked with a lexicon learned from itself):
    co(h, e) = pairs containing both; n(h), n(e) = pairs containing each; Dice(h, e) = 2 co / (n(h) + n(e)).
An anchor between a Hebrew verse and an English verse is a Hebrew word (any of its forms) and an English word of the
English verse with co >= MIN_CO and Dice >= MIN_DICE. The score of a pair is the number of Hebrew words (counted once
each) that have an anchor in the English verse.

The check on one alignment: the score of the aligned pair is at least 1 and greater than the score of the same Hebrew
against each neighbouring English verse (the one before and the one after, across a chapter boundary within the book).
"""
import re
import unicodedata

MIN_CO = 3
MIN_DICE = 0.3
PREFIXES = set("והבלכמש")  # vav he bet lamed kaf mem shin
VAV = "ו"
NOT_LETTER = re.compile("[^א-ת]+")
EN_WORD = re.compile("[A-Za-z]+")


def hebrew_words(text):
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    out = []
    for w in NOT_LETTER.split(bare):
        if not w:
            continue
        forms = {w}
        if len(w) >= 4 and w[0] in PREFIXES:
            forms.add(w[1:])
        if len(w) >= 5 and w[0] == VAV and w[1] in PREFIXES:
            forms.add(w[2:])
        out.append(frozenset(forms))
    return out


def english_words(text):
    out = set()
    for w in EN_WORD.findall(text):
        out.add(w if len(w) >= 2 and w.isupper() else w.lower())
    return out


class Lexicon:
    """Bitmask indexes over the training pairs, so a leave-one-book-out count is one AND and a bit count."""

    def __init__(self, pairs):
        # pairs: list of (book id, hebrew text, english text)
        self.hmask, self.emask, self.bookmask = {}, {}, {}
        for i, (book, h, e) in enumerate(pairs):
            bit = 1 << i
            self.bookmask[book] = self.bookmask.get(book, 0) | bit
            for forms in hebrew_words(h):
                for f in forms:
                    self.hmask[f] = self.hmask.get(f, 0) | bit
            for w in english_words(e):
                self.emask[w] = self.emask.get(w, 0) | bit
        self.all = (1 << len(pairs)) - 1
        self.n_pairs = len(pairs)
        self._cache = {}

    def assoc(self, f, e, book):
        key = (f, e, book)
        if key in self._cache:
            return self._cache[key]
        keep = self.all & ~self.bookmask.get(book, 0)
        hm, em = self.hmask.get(f, 0) & keep, self.emask.get(e, 0) & keep
        co = (hm & em).bit_count()
        if co < MIN_CO:
            r = (co, 0.0)
        else:
            r = (co, 2 * co / (hm.bit_count() + em.bit_count()))
        self._cache[key] = r
        return r

    def anchors(self, heb_text, eng_text, book):
        """[(hebrew form, english word, co, dice)] for each Hebrew word that has an anchor (its best one)."""
        ew = sorted(english_words(eng_text))
        out = []
        for forms in hebrew_words(heb_text):
            best = None
            for f in sorted(forms):
                for e in ew:
                    co, d = self.assoc(f, e, book)
                    if co >= MIN_CO and d >= MIN_DICE and (best is None or (d, co) > (best[3], best[2])):
                        best = (f, e, co, round(d, 3))
            if best:
                out.append(best)
        return out
