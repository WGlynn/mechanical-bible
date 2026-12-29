#!/usr/bin/env python3
"""Build the witness, verse and variant cells from the texts on disk (spec: texts/cells/CELLS.md).

Standard library only. Deterministic: running it twice writes byte-identical files.

    python tools/build_cells.py                    build texts/cells/ outputs; a witness whose id changed
                                                   is recorded in ledger.jsonl, which needs --reason
    python tools/build_cells.py --reason "TEXT"    the reason written on the ledger lines this build appends
    python tools/build_cells.py --verify           recompute everything from the texts, compare with the
                                                   cell files and replay the ledger; exit 0 on match, 1 on
                                                   mismatch
    python tools/build_cells.py --report           print checks: BSB counts and empty flags against
                                                   books.json, SBLGNT addresses against BSB addresses,
                                                   variant cells per book, wlc cells and their addresses,
                                                   qere cells per book and by shape, xref cells and their ranges,
                                                   word cells, lexicon cells and the Hebrew numbers they resolve,
                                                   link cells, and the Septuagint verse cells and their map

Variant cells (run D2, CELLS.md section 11): one per unit of the SBLGNT apparatus, in
texts/cells/variants-sblgnt.jsonl; their root is in the sblgnt-apparatus witness cell.

Hebrew verse cells (run B1, CELLS.md section 12): witness wlc, one per verse of texts/wlc/<id>.txt in Hebrew
numbering (heb_address), each with its English address from texts/versification/heb-to-eng.json (null where the
map gives none), in texts/cells/verses-wlc.jsonl; their root is in the wlc witness cell.

Qere cells (run B2, CELLS.md section 13): one per Ketiv/Qere pair of texts/wlc-morph/<id>.jsonl, in
texts/cells/qere-wlc.jsonl, attached to the verse (address and heb_address); their root is in the wlc witness cell
(qere_count, qere_root), which since run B2 also hashes the 39 morph files they come from.

Cross reference cells (run E, CELLS.md section 14): one per line of the openbible.info file
texts/_raw/openbible-xref/unzipped/cross_references.txt (which must equal the one member of the downloaded zip beside
it), kind xref, scope public, each with the fixed label that says it is imported judgment, not a claim of the text, in
texts/cells/xref-openbible.jsonl; their count and root are in the openbible-xref witness cell.

Word cells (run F1, CELLS.md section 15): kind word, one per word, each with a scope field and a label that says its
lemma and morphology are imported judgment, not a claim of the text. Witness oshb-morph: every word of the Hebrew verses
in texts/wlc-morph/<id>.jsonl (texts/cells/words-oshb.jsonl), with the OSHB's lemma (Strong's-based numbers) and
morphology; the words of each verse must rebuild its wlc verse cell's text exactly, or the build stops. Witness
morphgnt: the words of MorphGNT's SBLGNT (texts/_raw/morphgnt, checked against the git blob ids of the commit's
listing) with their lemma, part of speech and parsing (texts/cells/words-morphgnt.jsonl), for each verse whose words,
joined, reproduce its sblgnt verse cell's text (U+2019 read as U+02BC, the elision mark); the other verses are listed in
the witness. MorphGNT's lemmas and parsing are CC BY-SA 3.0: every file built from them carries that license.

Lexicon cells (run F2, CELLS.md section 16): kind lexicon, one per entry of the Open Scriptures Strong's dictionaries
(texts/_raw/strongs, checked against the git blob ids of the commit's tree listing): witness strongs-hebrew (H1 to
H8674, texts/cells/lexicon-strongs-hebrew.jsonl) and witness strongs-greek (G1 to G5624,
texts/cells/lexicon-strongs-greek.jsonl). Each cell has the entry's number and fields as the source gives them (Unicode
NFC), a scope field and the fixed label that says it is imported judgment, a Strong's dictionary entry, not a claim of
the text. The files state their terms as CC-BY-SA (version not stated): every file built from them carries CC BY-SA.
Since run F3 the label's year is the one each file's own comment states (Hebrew 1894, Greek 1890).

Link cells (run F3, CELLS.md section 17): kind link, one per row of the BSB translation tables
(texts/_raw/bsb-tables/bsb_tables.tsv, pinned by its sha256) that has a Hebrew, Aramaic or Greek word, in each verse
whose rows' English, joined, reproduces its bsb verse cell and whose words line up with the word cells (oshb-morph or
morphgnt) by surface form or Strong's number; witness bsb-tables (public domain), texts/cells/links-bsb-tables.jsonl.
Each cell has the English as the tables give it, its span in the verse text, the word cell it lines up with, the
tables' Strong's number, a scope field and the fixed label that says it is imported judgment, the BSB translators'
word alignment, not a claim of the text. The verses without link cells are listed in the witness, each with why.

Septuagint verse cells (run C, CELLS.md section 18): witness lxx-first1kgreek, one per verse div of H. B. Swete's
The Old Testament in Greek as First1KGreek digitized it (texts/_raw/lxx-first1kgreek, 55 TEI files checked against the
git blob ids of the commit's tree listing; CC BY-SA 4.0, so every file built from them carries that license), in
texts/cells/verses-lxx-first1kgreek.jsonl: the source's own numbering in lxx_address, and an English (BSB) address only
where a chapter passes the stated check (run B1's anchor check, with Greek words) and the verse passes the verse test
(its own English verse scores strictly higher with it than any other within three of its number, and it holds no
printed verse number); null everywhere else. Text the source
numbers by no verse (psalm titles) is a cell with verse 0. The witness records the works, the rules, every candidate
chapter's scores and the measured noise of the digitization.

Exit 2 on any input that does not have the expected shape (the build fails loud, never guesses).
"""
import argparse
import decimal
import hashlib
import json
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

GOSPELS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTS = os.path.join(GOSPELS, "texts")
OUT = os.path.join(TEXTS, "cells")
SPENT = os.path.join(OUT, "spent")

# ============ Witness metadata (copied from texts/README.md; "unknown" where it says nothing) ============

SBLGNT_ATTRIBUTION = ("SBL Greek New Testament (SBLGNT), Michael W. Holmes, editor. Copyright 2010 by the Society "
                      "of Biblical Literature and Logos Bible Software. Licensed under a Creative Commons "
                      "Attribution 4.0 International License (https://creativecommons.org/licenses/by/4.0/). "
                      "Source: https://github.com/LogosBible/SBLGNT.")
SBLGNT_FETCH_DATE = "2026-11-04 (Matt, Mark, Luke, John); 2026-11-09 (the other 23 books)"
SBLGNT_FETCH_NOTE = ("the other 23 books were copied from the clone at texts/_raw/sblgnt, made 2026-11-09 10:31 CT "
                     "(its git reflog line) at commit d7f35adca9ec410e1d1499c63b4dd989d76c8d4d; the four Gospel "
                     "files of 2026-11-04 match the same files in that clone (the Greek byte for byte, the "
                     "apparatus except line endings)")

# The Hebrew witness (run B1, CELLS.md section 12). The attribution is the line LICENSE.md in the download prescribes,
# word for word; the license note quotes the same file.
WLC_ATTRIBUTION = ("Original work of the Open Scriptures Hebrew Bible available at "
                   "https://github.com/openscriptures/morphhb")
WLC_LICENSE_NOTE = ("LICENSE.md in the download (copied to texts/wlc/LICENSE.md) says: 'This work is based on *The "
                    "Westminster Leningrad Codex*, which is in the public domain.' It licenses the work CC BY 4.0, "
                    "prescribes the line in the attribution field, and adds: 'You do not have to comply with the "
                    "license for elements of the material in the public domain or where your use is permitted by an "
                    "applicable exception or limitation.' The texts here are extracted from the OSHB's OSIS files, so "
                    "they carry the CC BY 4.0 terms and the attribution line")
WLC_SOURCE_NOTE = ("texts/wlc/<id>.txt and texts/wlc-morph/<id>.jsonl are extracted from the OSIS files by "
                   "tools/import_wlc.py (CELLS.md section 12); each verse cell's address comes from "
                   "texts/versification/heb-to-eng.json, made by tools/build_verse_map.py from the source's VerseMap.xml "
                   "and the texts; the qere cells come from the notes in the morph files (CELLS.md section 13). Run B1 "
                   "wrote and ran the two tools as texts/B1-baseline/scripts/import_wlc.py and build_versemap.py; run B2 "
                   "moved them to tools/, and a rebuild with them gives the same files byte for byte")
WLC_FETCH_NOTE = ("texts/_raw/morphhb holds the files as downloaded on 2026-11-09 (every file dated 10:31 CT). It is "
                  "not a git clone: it has no .git folder and no README, so no upstream commit is recorded and none "
                  "can be recovered from disk. The OSIS headers name the text WLC version 4.20 (revision dated "
                  "2016.03.03) and date the morphology releases 2017.12.10 to 2019.1.13. texts/wlc/source-sha256.txt "
                  "holds the sha256 of each downloaded file read")

# The cross references (run E, CELLS.md section 14). Read from the download as it is (texts/_raw/openbible-xref): the
# license sentence is quoted word for word from the page that links the data, read 2026-11-09 19:31 CT.
XREF = "openbible-xref"
XREF_ZIP = "_raw/openbible-xref/cross-references.zip"
XREF_MEMBER = "cross_references.txt"
XREF_TXT = "_raw/openbible-xref/unzipped/cross_references.txt"
XREF_PAGE = "_raw/openbible-xref/cross-references-page.html"
XREF_LABEL = "imported judgment: crowd-voted cross reference (openbible.info), not a claim of the text"
XREF_HEADER = ("From Verse", "To Verse", "Votes")
XREF_VERSE = re.compile(r"^([1-3]?[A-Za-z]+)\.([1-9][0-9]*)\.([1-9][0-9]*)$")
XREF_VOTES = re.compile(r"^(?:0|-?[1-9][0-9]*)$")
XREF_LICENSE_TEXT = ("Unless otherwise indicated, all content is licensed under a Creative Commons Attribution "
                     "License.")
XREF_LICENSE_NOTE = ("The sentence stands on https://www.openbible.info/labs/cross-references/, the page that links the "
                     "download, read 2026-11-09 19:31 CT (2026-11-10T01:31:37Z); its HTML is kept as "
                     "_raw/openbible-xref/cross-references-page.html, listed in files. Its words 'Creative Commons "
                     "Attribution License' link to http://creativecommons.org/licenses/by/4.0/ (rel=license), so the "
                     "license is recorded as CC BY 4.0. The data file's first line ends '#www.openbible.info CC-BY "
                     "2026-11-09'. The page also says: 'This data draws primarily from public-domain sources, especially "
                     "the Treasury of Scripture Knowledge, which provides most of the data. It also includes data (to "
                     "seed the initial votes) from my Topical Bible and Twitter Bible Search.' Its notice that Scripture "
                     "quotations are taken from the ESV concerns quotations on the site: the data file holds verse "
                     "references and votes only (measured: printable ASCII, three fields per line)")
XREF_ATTRIBUTION = ("Cross references from Bible Cross References, OpenBible.info, "
                    "https://www.openbible.info/labs/cross-references/ (data: "
                    "https://a.openbible.info/data/cross-references.zip, votes as of 2026-11-09), licensed under a "
                    "Creative Commons Attribution License (CC BY 4.0, http://creativecommons.org/licenses/by/4.0/). "
                    "Changed: each pair is kept as given, a range is also listed as the verses it covers, and the pairs "
                    "are rearranged into cells.")
XREF_ATTRIBUTION_NOTE = ("The page prescribes no attribution wording and names no person or copyright holder for the "
                         "data. The line gives what CC BY 4.0 asks for, from memory (the legal code was not read in "
                         "run E): the creator as the page names itself, a link to the material, the license with a "
                         "link, and a note of the changes")
XREF_FETCH_NOTE = ("The zip was fetched 2026-11-09 19:31:58 CT (2026-11-10T01:31:58Z), 1,984,024 bytes; the server gave "
                   "Last-Modified Mon, 09 Nov 2026 09:17:44 GMT and ETag 40c449d6beed8878f78bc4ad8216cd2e (the HTTP "
                   "headers of both fetches are kept beside it in _raw/openbible-xref/). It holds one member, "
                   "cross_references.txt (zip date 2026-11-09 09:17:42), extracted byte for byte to "
                   "_raw/openbible-xref/unzipped/; the builder checks that the two are equal. The file is regenerated "
                   "upstream (it was last modified the day it was fetched), so its votes are a snapshot; a later "
                   "download may differ")
XREF_SOURCE_NOTE = ("Each line of cross_references.txt after the first is one xref cell (CELLS.md section 14): the from "
                    "verse, the to verse or range as given, the verses the range covers, the votes as given, the scope "
                    "public and the fixed label. The file's book ids are the books.json ids (all 66), so every "
                    "reference is taken as given, in the English numbering of the verse cells; nothing is renumbered")

# The Hebrew words (run F1, CELLS.md section 15): the lemma and morph attributes the OSHB puts on each word of the WLC,
# read from texts/wlc-morph (tools/import_wlc.py keeps them there as given).
OSHB = "oshb-morph"
OSHB_LABEL = ("imported judgment: morpheme division, lemma (Strong's-based number) and morphology as the OSHB gives them, "
              "not a claim of the text")
OSHB_PART = r"(?:[a-z]|[0-9]+(?: [a-z]|\+)?)"  # one lemma part: a prefix letter, or a number with an optional suffix
OSHB_LEMMA = re.compile("^%s(?:/%s)*$" % (OSHB_PART, OSHB_PART))
OSHB_MORPH = re.compile(r"^[HA][^\s/]+(?:/[^\s/]+)*$")
OSHB_ID = re.compile(r"^[0-9A-Za-z]{5}$")
OSHB_WORD_KEYS = {"t", "text", "lemma", "morph", "id", "n", "type", "marks", "space"}  # tools/import_wlc.py's word keys
VERSE_SEGS, LAYOUT_SEGS = ("x-maqqef", "x-sof-pasuq", "x-paseq"), ("x-pe", "x-samekh", "x-reversednun")
OSHB_LICENSE_NOTE = ("The OSHB's LICENSE.md (texts/wlc/LICENSE.md, hashed by the wlc witness) licenses the work CC BY 4.0 "
                     "and prescribes the attribution line. Every OSIS book file says what the two attributes are: its "
                     "header declares <workPrefix path=\"//w/@lemma\" osisWork=\"Strong\"/>, the work \"A Concise "
                     "Dictionary of the Words in the Hebrew Bible\" by James Strong (1894; refSystem Dict.Strongs), and "
                     "<workPrefix path=\"//w/@morph\" osisWork=\"OSHM\"/>, the Open Scriptures Hebrew Morphology (rights: "
                     "Creative Commons Attribution 4.0). So a lemma is the OSHB's Strong's-based number for each part of "
                     "the word. The files on disk do not explain the one-letter parts (b, c, d, i, k, l, m, s), the letter "
                     "after a number (1254 a) or a final + (1177+); the cells keep them as given")
OSHB_SOURCE_NOTE = ("One word cell per word (w element) of each verse of texts/wlc-morph/<id>.jsonl, which "
                    "tools/import_wlc.py extracted from the OSIS files (CELLS.md section 12.2): the word's text with the "
                    "OSHB's morpheme divider / kept (NFC), its lemma and morph as given, its type (x-ketiv for a Ketiv "
                    "word) and marks (large, small or suspended letters, NFC) where given, and the OSHB's word id. Its "
                    "position counts the verse's words from 1, as the qere cells do (CELLS.md section 13.2, rule 6). The "
                    "attribute n and the words inside notes (the Qere readings, with lemmas of their own) are not copied. "
                    "Each verse's words, with the divider removed and the source's segments and spaces, rebuild the text "
                    "of its wlc verse cell exactly (checked on every build); checked_against names that witness")

# The Greek words (run F1, CELLS.md section 15): MorphGNT's SBLGNT, downloaded at one commit into texts/_raw/morphgnt.
MGNT = "morphgnt"
MGNT_DIR = "_raw/morphgnt"
MGNT_COMMIT = "aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d"
MGNT_FILE = re.compile(r"^([0-9]{2})-[0-9A-Za-z]+-morphgnt\.txt$")
# bcv, part of speech, parsing code, text (with punctuation), word (punctuation stripped), normalized word, lemma
MGNT_LINE = re.compile(r"^([0-9]{2})([0-9]{2})([0-9]{2}) ([A-Z][-A-Z]) ([-0-9A-Z]{8}) (\S+) (\S+) (\S+) (\S+)$")
MGNT_PROVENANCE = ("README.md", "api-commit.json", "api-contents.json")
# The elision mark: MorphGNT writes U+2019 RIGHT SINGLE QUOTATION MARK, the publisher's files (the sblgnt verse cells)
# U+02BC MODIFIER LETTER APOSTROPHE. The comparison reads the first as the second; the cells keep MorphGNT's.
MGNT_ELISION = ("’", "ʼ")
MGNT_LABEL = ("imported judgment: lemma, part of speech and parsing as MorphGNT gives them (CC BY-SA 3.0), not a claim "
              "of the text")
MGNT_NO_LINE = "no MorphGNT line has this address"
MGNT_DIFFERS = "MorphGNT's words, joined, are not the text of the sblgnt verse cell"
MGNT_RULE = ("For each sblgnt verse cell: the text field of the MorphGNT lines with its address, in file order, joined "
             "by one space, with U+2019 RIGHT SINGLE QUOTATION MARK read as U+02BC MODIFIER LETTER APOSTROPHE (the "
             "elision mark, written one way by MorphGNT and the other by the publisher's files), must equal the "
             "verse cell's text; only then does the verse get word cells, which keep MorphGNT's characters as given. "
             "Every other verse is listed in verses_without_words")
MGNT_LICENSE_TEXT = ("The SBLGNT text itself is subject to the [SBLGNT EULA](http://sblgnt.com/license/) and the "
                     "morphological parsing and lemmatization is made available under a "
                     "[CC-BY-SA License](http://creativecommons.org/licenses/by-sa/3.0/).")
MGNT_LICENSE_NOTE = ("license_text is lines 7 to 9 of the repository's README.md (listed in files), joined by one space, "
                     "read 2026-11-09 20:26 CT (2026-11-10T02:26Z); the repository has no LICENSE file. What MorphGNT "
                     "adds, the lemmas, parts of speech and parsing codes, is licensed CC BY-SA 3.0 (the link is to "
                     "creativecommons.org/licenses/by-sa/3.0/). ShareAlike: every file built from it carries the same "
                     "license, CC BY-SA 3.0: texts/cells/words-morphgnt.jsonl, this witness cell, and the view "
                     "texts/cells/lemma-greek.jsonl, whose every line names the license too. The text itself: the README "
                     "says it is subject to the SBLGNT EULA, the SBLGNT's license of 2010 (the page was not read in run "
                     "F1, which had the network for MorphGNT only). The base holds the SBLGNT text under CC BY 4.0 from "
                     "the publisher's own repository (the sblgnt witness), and word cells are made only for the verses "
                     "whose MorphGNT words reproduce those verse cells (alignment_rule), so their text is that text. "
                     "Scope: PROTOCOL.md section 4 lists the public sources and does not name CC BY-SA; the scope field "
                     "public is run F1's reading that CC BY-SA 3.0 allows publication with attribution and ShareAlike, "
                     "for the session to confirm")
MGNT_ATTRIBUTION = ("Tauber, J. K., ed. (2017) _MorphGNT: SBLGNT Edition_. Version 6.12 [Data set]. "
                    "https://github.com/morphgnt/sblgnt DOI: 10.5281/zenodo.376200 (the citation the README gives; the "
                    "files are of the later commit " + MGNT_COMMIT + ", 2024-01-21). Lemmas, parts of speech and parsing "
                    "licensed CC BY-SA 3.0 (http://creativecommons.org/licenses/by-sa/3.0/). Changed: each word is copied "
                    "as given into a cell with its verse address and its position; verses whose words do not reproduce "
                    "the SBLGNT verse cells are left out. The Greek text is the SBLGNT: " + SBLGNT_ATTRIBUTION)
MGNT_SOURCE_NOTE = ("One word cell per line of the MorphGNT file of each New Testament book (the n-th file, 61-Mt to "
                    "87-Re, is the n-th New Testament book of books.json, and the first two digits of each line must be "
                    "n), for the verses that pass alignment_rule: its address (books.json id, chapter and verse from "
                    "the line's bcv field), its position in the verse from 1, and the six other fields as given (text, "
                    "word, normalized, lemma, pos, parsing). NFC changes none of them (checked). checked_against names "
                    "the sblgnt witness whose verse cells the words reproduce")
MGNT_FETCH_NOTE = ("Fetched 2026-11-10T02:27:23Z to 02:27:41Z (2026-11-09 20:27 CT) into the new, empty folder "
                   "texts/_raw/morphgnt: api-repo.json, api-commit.json, api-contents.json (the listing of the commit's "
                   "root tree) and api-tags.json from api.github.com, then each file of the listing from "
                   "https://raw.githubusercontent.com/morphgnt/sblgnt/" + MGNT_COMMIT + "/<name>, with the HTTP headers "
                   "beside them. Commit " + MGNT_COMMIT + " (2024-01-21, 'Merge pull request #68 from "
                   "gwd/out/20230506-corrections'; the newest tag, 6.12, is the earlier commit a2afca0e). The builder "
                   "checks every file against the git blob id and size the listing gives, so the files are the "
                   "commit's blobs byte for byte. Not a git clone")

# The Strong's dictionaries (run F2, CELLS.md section 16): the Open Scriptures JSON edition, downloaded at one commit
# into texts/_raw/strongs. One lexicon cell per entry; the label is fixed per witness. Its year is the one the file's
# own top comment states (run F3: the Hebrew file says 1894, the Greek file 1890), checked on every build.
STRONGS_DIR = "_raw/strongs"
STRONGS_COMMIT = "0acd2f251c2d35ff8db2dece4e0593979d3ac223"
STRONGS_HEB, STRONGS_GRK = "strongs-hebrew", "strongs-greek"
STRONGS_LABEL = "imported judgment: Strong's %s dictionary entry (Open Scriptures edition), not a claim of the text"
STRONGS_PROVENANCE = ("api-commit.json", "api-tree.json", "package.json")
STRONGS_LICENSE = "CC BY-SA (no version stated)"
# Per witness: the file, its JavaScript variable, the letter of its numbers, the exact text after the JSON object, the
# line of the top comment that states the terms, the line that states the year (its number and exact text) and the
# year, and the cell's fields in order, each with the source's key.
STRONGS = {
    STRONGS_HEB: {"file": "hebrew/strongs-hebrew-dictionary.js", "var": "strongsHebrewDictionary", "letter": "H",
                  "tail": ";\n\nmodule.exports = strongsHebrewDictionary;\n", "license_line": 9,
                  "year": "1894", "year_line": (5, " * 1894"),
                  "fields": (("lemma", "lemma"), ("transliteration", "xlit"), ("pronunciation", "pron"),
                             ("derivation", "derivation"), ("definition", "strongs_def"),
                             ("kjv_definition", "kjv_def"))},
    STRONGS_GRK: {"file": "greek/strongs-greek-dictionary.js", "var": "strongsGreekDictionary", "letter": "G",
                  "tail": "; module.exports = strongsGreekDictionary;", "license_line": 11,
                  "year": "1890", "year_line": (7, " *" + " " * 34 + "1890"),
                  "fields": (("lemma", "lemma"), ("transliteration", "translit"), ("derivation", "derivation"),
                             ("definition", "strongs_def"), ("kjv_definition", "kjv_def"))},
}
STRONGS_KEYS = (STRONGS_HEB, STRONGS_GRK)
STRONGS_LICENSE_TEXT = {STRONGS_HEB: "Copyright 2010, Open Scriptures. CC-BY-SA. Derived from XML.",
                        STRONGS_GRK: "Copyright 2009, Open Scriptures. CC-BY-SA. Derived from XML."}
STRONGS_XML_TERMS = {
    STRONGS_HEB: "hebrew/StrongHebrewG.xml, whose OSIS header gives <rights>Public Domain</rights> for the works "
                 "Strong and G (and, for a third work it keys by the gloss attribute, the Theological Wordbook of "
                 "the Old Testament, a copyright of 1980; nothing of it is in the JS file or the cells)",
    STRONGS_GRK: "greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml (Ulrik Petersen's XML, version 1.4), whose "
                 "prologue says \"Public Domain -- Copy Freely\"",
}


def strongs_license_note(key):
    spec = STRONGS[key]
    return ("license_text is line %d of the comment at the top of %s/%s (listed in files; the whole comment is "
            "source_header), without its leading ' * ', read 2026-11-09 21:31 CT (2026-11-10T03:31Z) from the file's "
            "first 6,144 bytes before the file was downloaded whole. The repository has no license of its own: no "
            "LICENSE or README file in the commit's tree (api-tree.json), no license field in package.json, and the "
            "GitHub API reports none. Its other files state other terms: the XML this file is derived from is %s; "
            "strongs-dictionary.xhtml and build.pl say GPL 3.0. Strong's own text is public domain. The terms of this "
            "file are honored as it states them: CC-BY-SA, so attribution and ShareAlike; the version is not stated "
            "(that a statement of %s means 3.0 is a reading, not on disk). ShareAlike: every file built from these "
            "cells carries CC BY-SA too: texts/cells/lexicon-%s.jsonl, this witness cell%s. Scope public: the reading "
            "of CC BY-SA the session confirmed for MorphGNT's CC BY-SA 3.0 (PROTOCOL.md section 4)" % (
                spec["license_line"], STRONGS_DIR, spec["file"], STRONGS_XML_TERMS[key],
                "2010" if key == STRONGS_HEB else "2009", key,
                ", and the view texts/cells/greek-lemma-strongs.jsonl, which also carries MorphGNT's CC BY-SA 3.0"
                if key == STRONGS_GRK else ""))


def strongs_source_note(key):
    spec = STRONGS[key]
    return ("One lexicon cell per entry of the JSON object in %s/%s (CELLS.md section 16): number is the entry's key as "
            "given; each field of source_fields is the value of the source key it names, in Unicode NFC and otherwise "
            "as given (a leading space is kept), or null where the entry has no such key. Cells in the order of the "
            "number. The builder checks the file against the git blob id and size the commit's tree listing gives, and "
            "that it is exactly a comment /** ... */, two LF, 'var %s = ', one JSON object (no key given twice), and "
            "the tail %r" % (STRONGS_DIR, spec["file"], spec["var"], spec["tail"]))


STRONGS_FETCH_NOTE = ("Fetched 2026-11-10T03:30:45Z to 03:33:23Z by the server's Date headers (2026-11-09 21:30 to 21:33 "
                      "CT) into the new, empty folder texts/_raw/strongs: api-repo.json, api-commit.json and api-tree.json "
                      "(the recursive listing of the commit's tree) from api.github.com; package.json, index.js and the "
                      "Greek XML's README.txt; the first 6,144 bytes of six files (license-probe/), to read their terms "
                      "before the download; then the two JS files and the two XML files whole, each from "
                      "https://raw.githubusercontent.com/openscriptures/strongs/" + STRONGS_COMMIT + "/<path>, with the "
                      "HTTP headers beside them (headers/). Commit " + STRONGS_COMMIT + " (2021-07-15, 'Merge pull request "
                      "#8 from openscriptures/fix/breading-typo'), the newest on master. Not a git clone")
STRONGS_ATTRIBUTION = {
    STRONGS_HEB: ("Strong's Hebrew dictionary: James Strong, A Concise Dictionary of the Words in the Hebrew Bible, with "
                  "their Renderings in the King James Version (the file gives 1894). JSON version: Copyright 2010, Open "
                  "Scriptures, CC-BY-SA (no version stated), https://github.com/openscriptures/strongs, "
                  "hebrew/strongs-hebrew-dictionary.js at commit " + STRONGS_COMMIT + " (2021-07-15); its XML e-text "
                  "from a source by David Instone-Brewer (www.2LetterLookup.com), with editing, corrections and Unicode "
                  "transliterations by David Troidl. Changed: each entry copied into a cell with its number, every value "
                  "as given in Unicode NFC, the keys renamed as source_fields gives"),
    STRONGS_GRK: ("Strong's Greek dictionary: James Strong, Dictionary of Greek Words taken from Strong's Exhaustive "
                  "Concordance (1890). JSON version: Copyright 2009, Open Scriptures, CC-BY-SA (no version stated), "
                  "https://github.com/openscriptures/strongs, greek/strongs-greek-dictionary.js at commit "
                  + STRONGS_COMMIT + " (2021-07-15); derived from the XML version prepared in 2006 by Ulrik Petersen "
                  "(http://ulrikp.org). Changed: each entry copied into a cell with its number, every value as given in "
                  "Unicode NFC, the keys renamed as source_fields gives"),
}

WITNESS_META = {
    "bsb": {
        "name": "Berean Standard Bible (BSB)",
        "license": "public domain (dedicated by the Berean Bible Translation Committee)",
        "source": "https://bereanbible.com/bsb.txt",
        "fetch_date": "unknown",
        "fetch_note": "texts/README.md gives no download date for bsb/bsb-full.txt; it says the "
                      "four Gospel files were extracted from it on 2026-11-04, so it was fetched "
                      "on or before that day",
    },
    "sblgnt": {
        "name": "SBL Greek New Testament (SBLGNT): Michael W. Holmes, The Greek New Testament: "
                "SBL Edition (2010)",
        "license": "CC BY 4.0",
        "attribution": SBLGNT_ATTRIBUTION,
        "source": "https://github.com/LogosBible/SBLGNT (data/sblgnt/text)",
        "fetch_date": SBLGNT_FETCH_DATE,
        "fetch_note": SBLGNT_FETCH_NOTE,
    },
    "wlc": {
        "name": "Westminster Leningrad Codex (WLC 4.20) in the Open Scriptures Hebrew Bible encoding (OSHB)",
        "license": "CC BY 4.0",
        "license_note": WLC_LICENSE_NOTE,
        "attribution": WLC_ATTRIBUTION,
        "source": "https://github.com/openscriptures/morphhb (the OSIS book files and VerseMap.xml)",
        "source_note": WLC_SOURCE_NOTE,
        "fetch_date": "2026-11-09",
        "fetch_note": WLC_FETCH_NOTE,
    },
    "sblgnt-apparatus": {
        "name": "SBLGNT apparatus (variation units comparing SBLGNT with WH, Treg, NIV, RP)",
        "license": "CC BY 4.0",
        "attribution": SBLGNT_ATTRIBUTION,
        "source": "https://github.com/LogosBible/SBLGNT (data/sblgntapp/text)",
        "source_note": "texts/README.md records no source for the four Gospel apparatus files of "
                       "2026-11-04; runs P0 and A found their content equal to data/sblgntapp/text/<Book>.txt "
                       "in the clone at texts/_raw/sblgnt except line endings (CRLF on disk, LF in the "
                       "clone). The other 23 were copied from that clone with LF converted to CRLF",
        "fetch_date": SBLGNT_FETCH_DATE,
        "fetch_note": SBLGNT_FETCH_NOTE,
    },
    XREF: {
        "name": "Bible Cross References, OpenBible.info (cross_references.txt, votes as of 2026-11-09)",
        "license": "CC BY 4.0",
        "license_text": XREF_LICENSE_TEXT,
        "license_note": XREF_LICENSE_NOTE,
        "attribution": XREF_ATTRIBUTION,
        "attribution_note": XREF_ATTRIBUTION_NOTE,
        "source": "https://a.openbible.info/data/cross-references.zip (the link 'Download all the cross-reference "
                  "data' on https://www.openbible.info/labs/cross-references/)",
        "source_note": XREF_SOURCE_NOTE,
        "fetch_date": "2026-11-09",
        "fetch_note": XREF_FETCH_NOTE,
    },
    OSHB: {
        "name": "Open Scriptures Hebrew Bible morphology: the lemma (Strong's-based) and morph of each word of the WLC",
        "scope": "public",
        "license": "CC BY 4.0",
        "license_note": OSHB_LICENSE_NOTE,
        "attribution": WLC_ATTRIBUTION,
        "source": "https://github.com/openscriptures/morphhb (the lemma and morph attributes of the OSIS book files)",
        "source_note": OSHB_SOURCE_NOTE,
        "fetch_date": "2026-11-09",
        "fetch_note": WLC_FETCH_NOTE,
    },
    MGNT: {
        "name": "MorphGNT: SBLGNT Edition (J. K. Tauber, ed.): lemma, part of speech and parsing of each word of the "
                "SBL Greek New Testament",
        "scope": "public",
        "license": "CC BY-SA 3.0",
        "license_text": MGNT_LICENSE_TEXT,
        "license_note": MGNT_LICENSE_NOTE,
        "attribution": MGNT_ATTRIBUTION,
        "source": "https://github.com/morphgnt/sblgnt (commit " + MGNT_COMMIT + ")",
        "source_note": MGNT_SOURCE_NOTE,
        "fetch_date": "2026-11-09",
        "fetch_note": MGNT_FETCH_NOTE,
        "commit": MGNT_COMMIT,
        "alignment_rule": MGNT_RULE,
    },
}
for _key, _name in ((STRONGS_HEB, "Strong's Hebrew dictionary (Open Scriptures JSON edition): A Concise Dictionary of "
                                  "the Words in the Hebrew Bible, by James Strong"),
                    (STRONGS_GRK, "Strong's Greek dictionary (Open Scriptures JSON edition): Dictionary of Greek Words "
                                  "taken from Strong's Exhaustive Concordance, by James Strong")):
    WITNESS_META[_key] = {
        "name": _name,
        "scope": "public",
        "license": STRONGS_LICENSE,
        "license_text": STRONGS_LICENSE_TEXT[_key],
        "license_note": strongs_license_note(_key),
        "attribution": STRONGS_ATTRIBUTION[_key],
        "source": "https://github.com/openscriptures/strongs (commit %s, %s)" % (STRONGS_COMMIT, STRONGS[_key]["file"]),
        "source_note": strongs_source_note(_key),
        "source_fields": {field: srckey for field, srckey in STRONGS[_key]["fields"]},
        "fetch_date": "2026-11-09",
        "fetch_note": STRONGS_FETCH_NOTE,
        "commit": STRONGS_COMMIT,
    }

# The BSB translation tables (run F3, CELLS.md section 17): one row per Hebrew, Aramaic or Greek word, in the BSB's
# English order, with the English the translators set against it. Downloaded once into texts/_raw/bsb-tables; the
# publisher keeps no repository for it, so the file is pinned by its sha256. One link cell per row with a word, in each
# verse whose English the rows reproduce and whose words line up with the word cells; the label is fixed.
BSBT = "bsb-tables"
BSBT_DIR = "_raw/bsb-tables"
BSBT_TSV = BSBT_DIR + "/bsb_tables.tsv"
BSBT_SHA256 = "aa2a9a0f004d015738cd1839c7c56c3be2549e0d4f4537090c2017268c223c60"  # measured at the download
BSBT_PAGES = tuple(BSBT_DIR + "/pages/" + n for n in ("berean.bible-licensing.htm", "berean.bible-terms.htm",
                                                       "berean.bible-downloads.htm"))
BSBT_HEADER = ("Heb Sort", "Greek Sort", "BSB Sort", "Verse", "Language", "WLC / Nestle Base TR RP WH NE NA SBL",
               "WLC / Nestle Base {TR} ⧼RP⧽ (WH) \u2329NE\u232a [NA] ‹SBL› [[ECM]]", "Translit",
               "Parsing", "Parsing", "Str Heb", "Str Grk", "VerseId", "Hdg", "Crossref", "Par", "Space", "begQ",
               " BSB version ", "pnc", "endQ", "footnotes", "End text")
(BT_HEB_SORT, BT_GRK_SORT, BT_BSB_SORT, BT_VERSE, BT_LANG, BT_WORD, BT_STR_HEB, BT_STR_GRK, BT_VERSE_ID, BT_BEGQ,
 BT_ENGLISH, BT_PNC, BT_ENDQ, BT_END) = (0, 1, 2, 3, 4, 5, 10, 11, 12, 17, 18, 19, 20, 22)
BSBT_LABEL = "imported judgment: the BSB translators' word alignment, not a claim of the text"
# The English join (CELLS.md section 17.3). The one begQ value that is a printed verse number (the 1 of a psalm's first
# verse after its title), the tables' marks for a word with no English of its own (a whole token: -, vvv or . . .), the
# bracketed closing quotes of End text, and the brackets and braces of supplied words are not verse text.
BSBT_REFTEXT = "<span class=|reftext|><a href=|#|><b>1</b></a></span>"
BSBT_TAG = re.compile(r"<[^>]*>")
BSBT_MARK = re.compile(r"(?:^|(?<=[ (]))(?:-|vvv|\. \. \.)(?=$|[ )])")
BSBT_END_QUOTES = "[’’]"
BSBT_ENGLISH_RULE = (
    "For each VerseId, its rows in file order (the BSB's English order); each row gives five pieces, in order: begQ, "
    "BSB version (the English), pnc, endQ, End text. A piece is cleaned: the begQ value " + BSBT_REFTEXT + " (a printed "
    "verse number) removed; every other HTML tag <...> removed, its content kept; the End text value [’’] "
    "(bracketed closing quotes) dropped; in the English only, the whole tokens -, vvv and . . . (the tables' marks for "
    "a word with no English of its own, delimited by a space, a parenthesis or the field's ends) removed; the brackets "
    "[ ] and braces { } removed (their words kept); runs of whitespace made one space; the spaces at an em dash removed; "
    "the space after ( “ ‘ and before , . ; : ? ! ) ” ’ removed; the ends stripped; Unicode NFC. "
    "The non-empty pieces of all the rows, joined by one space and cleaned once more, must equal the text of the bsb "
    "verse cell. The pieces must also stand in that text one after another, with nothing or one space between two; "
    "that walk gives each row's English its span")
BSBT_ALIGNMENT_RULE = (
    "In a verse whose English reproduces, the rows that have a word (column 'WLC / Nestle Base TR RP WH NE NA SBL'), "
    "ordered by Heb Sort (Hebrew and Aramaic rows, a number with an optional decimal part) or Greek Sort (Greek rows), "
    "must be as many as the word cells with the verse's address (oshb-morph in the Old Testament, morphgnt in the New, "
    "in file order), and the n-th row must line up with the n-th word cell: their surface forms are equal, or their "
    "Strong's numbers are. Surface, Hebrew: Unicode NFC; the sof pasuq and anything after it (the section marks the "
    "tables append) removed; the OSHB's morpheme divider /, the maqaf, the paseq and spaces removed; the cantillation "
    "accents U+0591 to U+05AF removed (the points kept). Surface, Greek: the MorphGNT word (punctuation stripped) and "
    "the tables' word, each in NFC, with U+2019 read as U+02BC, every character that is not a letter, a digit or U+02BC "
    "removed, the grave accent read as the acute, and letter case folded. Strong's, Hebrew: the tables' Str Heb equals "
    "the digits of a numbered part of the OSHB lemma (CELLS.md 16.5). Strong's, Greek: the tables' Str Grk equals the "
    "number of the one Strong's Greek lexicon cell whose lemma equals the MorphGNT lemma after run F2's spelling rule "
    "(NFC, the doubled rho with breathings read as plain rho rho; CELLS.md 16.6), recomputed here from the lexicon "
    "cells so that the link cells depend on no view. Any verse that fails gets no link cell and is listed with the "
    "reason; nothing is lined up by a guess")
BSBT_LICENSE_TEXT = (
    "berean.bible/terms.htm: \"The Berean Bible and Majority Bible texts are officially dedicated to the public domain "
    "as of April 30, 2023.\" \"All uses are freely permitted.\" \"By definition all public domain materials may be "
    "freely reproduced, integrated, and adapted for both free and commercial resources.\" berean.bible/licensing.htm: "
    "\"The Berean Bible and Majority Bible texts are officially placed into the public domain as of April 30, 2023.\" "
    "\"Licensing is not required for any use.\"")
BSBT_LICENSE_NOTE = (
    "Read 2026-11-10T04:32:39Z to 04:33:39Z (2026-11-09 22:32 to 22:33 CT) before the download, from the pages "
    "bereanbible.com links as Free Licensing and Free Downloads (kept in pages/ and hashed in files). The tables file "
    "states no terms of its own (its first 8,192 bytes, read first: a header row and data rows). The downloads page "
    "lists BSB Translation Tables (xlsx and tsv) under 'Berean Standard Bible (Current, updated to 3rd Printing)', and "
    "the files are on bereanbible.com. Reading: the dedication of the Berean Bible texts covers the tables offered "
    "with them. Scope public. The terms page also asks that 'derivative works that vary from the official text' not "
    "use the Berean name: the link cells copy the tables' English as given and change no word of the BSB")
BSBT_ATTRIBUTION = (
    "The Holy Bible, Berean Standard Bible, BSB is produced in cooperation with Bible Hub, Discovery Bible, "
    "OpenBible.com, and the Berean Bible Translation Committee. This text of God's Word has been dedicated to the "
    "public domain. (Attribution 'appreciated but not required', berean.bible/terms.htm.) Word alignment from the BSB "
    "Translation Tables, https://bereanbible.com/bsb_tables.tsv (Last-Modified 2026-10-27). Changed: each row with a "
    "Hebrew, Aramaic or Greek word copied into a link cell with its English, its Strong's number and the word cell it "
    "lines up with")
BSBT_FETCH_NOTE = (
    "Fetched 2026-11-10T04:34:10Z (2026-11-09 22:34 CT) by HTTPS GET of https://bereanbible.com/bsb_tables.tsv into "
    "the new, empty folder texts/_raw/bsb-tables (made 04:32:26Z): 85,525,369 bytes, the Content-Length; Last-Modified "
    "Tue, 27 Oct 2026 22:59:58 GMT; sha256 " + BSBT_SHA256 + ", which the build checks. HTTP headers in headers/. The "
    "pages read for the license are in pages/. Not a git repository: the publisher keeps none for this file, so the "
    "sha256 is the only pin")
BSBT_SOURCE_NOTE = (
    "Columns read: Heb Sort, Greek Sort, BSB Sort, Verse, Language, 'WLC / Nestle Base TR RP WH NE NA SBL' (the word), "
    "Str Heb, Str Grk, VerseId, begQ, BSB version, pnc, endQ, End text. Not read: the bracketed text column, Translit, "
    "the two Parsing columns, Hdg, Crossref, Par, Space, footnotes. One link cell per row with a word, in a verse that "
    "passes english_rule and alignment_rule: english is the BSB version field as given (NFC), span its code point "
    "offsets [start, end] in the bsb verse cell's text by english_rule (null when the row has no English text of its "
    "own), word the id of the word cell it lines up with, source_word the tables' word as given (NFC), strongs the "
    "tables' number with H (Str Heb) or G (Str Grk) before it (null when the column is empty), bsb_sort the row's BSB "
    "Sort. The tables' marks -, vvv and . . . stay in english as given; the code merges no rows")
WITNESS_META[BSBT] = {
    "name": "BSB Translation Tables (Berean Standard Bible): the translators' table of each Hebrew, Aramaic and Greek "
            "word with its English",
    "scope": "public",
    "license": "public domain (the Berean Bible texts, dedicated April 30, 2023)",
    "license_text": BSBT_LICENSE_TEXT,
    "license_note": BSBT_LICENSE_NOTE,
    "attribution": BSBT_ATTRIBUTION,
    "source": "https://bereanbible.com/bsb_tables.tsv (listed on https://berean.bible/downloads.htm)",
    "source_note": BSBT_SOURCE_NOTE,
    "fetch_date": "2026-11-09",
    "fetch_note": BSBT_FETCH_NOTE,
    "english_rule": BSBT_ENGLISH_RULE,
    "alignment_rule": BSBT_ALIGNMENT_RULE,
}

# ============ The Septuagint: witness lxx-first1kgreek (run C, CELLS.md section 18) ============

LXX = "lxx-first1kgreek"
LXX_DIR = "_raw/lxx-first1kgreek"
LXX_COMMIT = "ed91552c52530c8f5a3ddf2dd767e899372a804c"
LXX_TREE = LXX_DIR + "/api-tree-tlg0527.json"
LXX_PROVENANCE = tuple(LXX_DIR + "/" + n for n in ("api-commit.json", "api-tree-tlg0527.json", "license.md",
                                                     "zenodo.json", "README.md"))
TEI = "{http://www.tei-c.org/ns/1.0}"
# Each Swete work: (TLG work number, the key lxx_address uses, the English counterpart). The file is
# tlg<n>/tlg0527.tlg<n>.1st1K-grc1.xml, except where LXX_GRC2 says 1st1K-grc2: Sirach's 1st1K-grc1 file is J. H. A.
# Hart's Ecclesiasticus (1909), not Swete. The counterpart is a books.json id, ids joined by + (2 Esdras is Ezra and
# Nehemiah), or None: then the work's cells keep lxx_address only. Ecclesiastes (030) has no text file at this commit;
# the numbers 007, 009 and 022 do not exist in tlg0527.
LXX_WORKS = (
    ("001", "Gen", "Gen"), ("002", "Exod", "Exod"), ("003", "Lev", "Lev"), ("004", "Num", "Num"),
    ("005", "Deut", "Deut"), ("006", "Josh", "Josh"), ("008", "Judg", "Judg"), ("010", "Ruth", "Ruth"),
    ("011", "1Kgdms", "1Sam"), ("012", "2Kgdms", "2Sam"), ("013", "3Kgdms", "1Kgs"), ("014", "4Kgdms", "2Kgs"),
    ("015", "1Chr", "1Chr"), ("016", "2Chr", "2Chr"), ("017", "1Esd", None), ("018", "2Esd", "Ezra+Neh"),
    ("019", "Esth", "Esth"), ("020", "Jdt", None), ("021", "Tob", None), ("023", "1Macc", None),
    ("024", "2Macc", None), ("025", "3Macc", None), ("026", "4Macc", None), ("027", "Ps", "Ps"),
    ("028", "Odes", None), ("029", "Prov", "Prov"), ("031", "Song", "Song"), ("032", "Job", "Job"),
    ("033", "Wis", None), ("034", "Sir", None), ("035", "PsSol", None), ("036", "Hos", "Hos"),
    ("037", "Amos", "Amos"), ("038", "Mic", "Mic"), ("039", "Joel", "Joel"), ("040", "Obad", "Obad"),
    ("041", "Jonah", "Jonah"), ("042", "Nah", "Nah"), ("043", "Hab", "Hab"), ("044", "Zeph", "Zeph"),
    ("045", "Hag", "Hag"), ("046", "Zech", "Zech"), ("047", "Mal", "Mal"), ("048", "Isa", "Isa"),
    ("049", "Jer", "Jer"), ("050", "Bar", None), ("051", "Lam", "Lam"), ("052", "EpJer", None),
    ("053", "Ezek", "Ezek"), ("054", "SusOG", None), ("055", "SusTh", None), ("056", "DanOG", "Dan"),
    ("057", "DanTh", "Dan"), ("058", "BelOG", None), ("059", "BelTh", None))
LXX_GRC2 = {"034"}
LXX_LICENSE_TEXT = "Available under a Creative Commons Attribution-ShareAlike 4.0 International License"
LXX_LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
LXX_EDITOR = "Henry Barclay Swete"
LXX_EDITOR_FORMS = (LXX_EDITOR, LXX_EDITOR + " D.D.")  # the two ways the 55 sourceDescs write it (measured)
LXX_NUMBERED = re.compile(r"^[1-9][0-9]*$")  # a numbered verse or chapter; anything else (35a, prologue) is a label
LXX_LABEL = re.compile(r"^[^\s.]+$")
LXX_UNNUMBERED = "0"  # this base's label for text numbered by no verse (or no chapter); the files never use 0
# The verse map (CELLS.md 18.4): run B1's anchor check (tools/verse_map_anchors.py) with Greek words for Hebrew words.
LXX_WINDOW, LXX_MIN_CO, LXX_MIN_DICE = 4, 3, 0.3
LXX_VERSE_REACH = 3  # the verse test (CELLS.md 18.4): the English verses within this many of a verse's own number
LXX_PRINTED_NUMBER = re.compile(r"\(\s*[0-9]+\s*\)")  # Swete's (n): a verse of another numbering begins here
LXX_NOT_GREEK = re.compile("[^α-ω]+")
LXX_EN_WORD = re.compile("[A-Za-z]+")
LXX_LICENSE_NOTE = (
    "Each of the 55 TEI files says in its teiHeader (publicationStmt, availability, licence with the target "
    "https://creativecommons.org/licenses/by-sa/4.0/): '" + LXX_LICENSE_TEXT + "'. Every build checks that sentence "
    "and target in every file. The repository's license.md (listed in files) is the CC BY-SA 4.0 legal text, and its "
    ".zenodo.json (saved as zenodo.json) says CC-BY-SA-4.0. ShareAlike: a file that copies this text (these verse "
    "cells, this witness, and any published file that joins them with other material) must be offered under CC BY-SA "
    "4.0 too. The scope field says public: PROTOCOL.md section 4 does not yet list this source, so that placement is "
    "run C's reading of the license, for the session to confirm. The source survey is texts/C-sources.md.")
LXX_ATTRIBUTION = (
    "Henry Barclay Swete, ed., The Old Testament in Greek according to the Septuagint (Cambridge University Press; "
    "the volumes digitized: vol. 1, 1901; vol. 2, 1896; vol. 3, 1905). Digital text: First1KGreek (the First Thousand "
    "Years of Greek project), Open Greek and Latin, University of Leipzig, corrected and encoded by Digital Divide "
    "Data, https://github.com/OpenGreekAndLatin/First1KGreek (data/tlg0527), commit " + LXX_COMMIT + ", DOI "
    "10.5281/zenodo.596723, licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Changes made "
    "here: the verse text is extracted from the TEI files (notes and headings left out, whitespace runs made one "
    "space, Unicode NFC), and an English (BSB) verse address is added where a stated check places one.")
LXX_FETCH_NOTE = (
    "Fetched 2026-11-10T06:18:59Z to 06:19:16Z (00:18 to 00:19 CT) into the new, empty folder "
    "texts/_raw/lxx-first1kgreek by texts/C-baseline/scripts/download.py: from the GitHub API the commit "
    "(api-commit.json) and the tree of data/tlg0527 at the commit (api-tree-tlg0527.json); from "
    "raw.githubusercontent.com at the commit the repository's license.md, README.md and .zenodo.json (saved as "
    "zenodo.json), every __cts__.xml under data/tlg0527 and the 55 Swete text files; the HTTP headers of each in "
    "headers/. Every build checks each text file it reads against the git blob id and size the tree gives.")
LXX_SOURCE_NOTE = (
    "OpenGreekAndLatin/First1KGreek at commit " + LXX_COMMIT + " (2026-10-27). One TEI file per Swete work (works): "
    "1st1K-grc1, except Sirach, whose Swete text is 1st1K-grc2 (its 1st1K-grc1 file is J. H. A. Hart, Ecclesiasticus, "
    "1909). Not used: that Hart file, and the tlg048 files other than 1st1K-grc1 (R. R. Ottley, The Book of Isaiah "
    "according to the Septuagint, 1904). Every build checks that each file used names " + LXX_EDITOR + " as the "
    "editor in its sourceDesc. Ecclesiastes (tlg030) has no text file at this commit, only its catalog entry "
    "(tlg030/__cts__.xml in the download), so it has no cells. lxx_address uses the keys of works, chosen by run C; "
    "the source's own work id is the tlg URN beside each key.")
LXX_EXTRACTION_RULE = (
    "One cell per verse div (a div with subtype verse) of each file's edition div, in document order. Its text is "
    "every text node inside the div, in document order, leaving out note elements (the footnote apparatus and the "
    "margin sigla), head elements (headings) and any verse div nested in it (Psalm 129:4 to 8 stand inside 129:3; each "
    "is its own cell, after its parent); every run of whitespace (Python's str.split) is made one space and the ends "
    "are stripped; then the verse rule of CELLS.md section 4 (Unicode NFC). Text inside every other element is kept "
    "as given, del included. lxx_address is <key>.<chapter n>.<verse n> with the n attributes exactly as the file "
    "gives them (so 35a, prologue, iva). The Letter of Jeremiah has no chapter div; its chapter is written 1. Text "
    "that stands in a chapter before its first verse div, numbered by no verse (psalm titles, the Isaiah oracle "
    "headings, all of Ode 14), is one cell with verse 0; text before the first chapter div of a work (the prologue of "
    "Sirach) has chapter 0 and verse 0. 0 is this base's label, never the source's. Text anywhere else outside a verse "
    "div stops the build.")
LXX_MAP_RULE = (
    "address is the English (BSB) verse the LXX verse lines up with, or null. It says where the verse stands, not that "
    "the two verses hold the same words: their edges can differ. It is set only for a numbered verse (verse "
    "n 1, 2, 3 and so on) of a chapter the rule maps. A work's English counterpart is named in works (none for the "
    "books with no Hebrew or Protestant English counterpart). A chapter is a candidate when its n is a number and its "
    "numbered verses are exactly 1 to n in order. It maps to the English chapter of the counterpart with the same "
    "number, one less or one more (for 2 Esdras the English chapters run Ezra 1 to 10, then Nehemiah 1 to 13), when "
    "exactly one of those three has n verses and passes the anchor check at both ends; LXX verse v is then English "
    "verse v of that chapter, unless the verse test leaves it out. The verse test: a verse keeps its address only if "
    "its text holds no number in parentheses (Swete's mark that a verse of another numbering begins inside it), and "
    "its own English verse scores strictly higher with it than every other English verse within three of its number "
    "in that chapter (the score of the anchor check, below; a tie loses). Lettered verses (35a), verse 0 cells, the "
    "verses the verse test leaves out and every verse of every other chapter keep address null. chapters records each "
    "candidate chapter's outcome and scores, and the verses the verse test leaves out.")
LXX_ANCHOR_DOC = (
    "Run B1's check (tools/verse_map_anchors.py), with Greek words for Hebrew words. Greek words: NFD, combining marks "
    "removed, lowercased, final sigma read as sigma, cut at every character outside U+03B1 to U+03C9. English words: "
    "runs of A to Z, lowercased unless two or more capitals. Training pairs: the LXX and BSB verses of the same number "
    "in every candidate chapter whose English chapter of the same number has as many verses. Dice(g, e) = 2 co / "
    "(n(g) + n(e)) over the training pairs outside the English book being checked; an anchor is co >= min_co and Dice "
    ">= min_dice. The score of an LXX verse against an English verse is the number of its Greek words (each "
    "occurrence) with an anchor among the English verse's words. At each end of the English chapter (its first "
    "window verses, then its last), the LXX verses of the same numbers are scored against the English verse of their "
    "own number, the one before and the one after (across chapter boundaries within the English book), each summed "
    "over the window. The end passes when the own sum is at least 1 and higher than both shifted sums. A chapter "
    "record writes each end's three sums in the order before, own, after.")
LXX_QUALITY_NOTE = (
    "The digital text is OCR corrected by a vendor (Digital Divide Data), and errors remain; nothing here checked it "
    "against the printed page. For example Gen 1:11 reads κόρπιμον where Gen 1:12 has κάρπιμον, and Psalm 129:3 reads "
    "ἀνομίαςς. Marks of the page also stand inside verse text in places: Roman chapter numbers and manuscript sigla "
    "from the margin, apparatus digits, the signs § and ¶, and the hyphen of a word broken at a printed line end (its "
    "two halves are kept as given, a space between them). noise counts the verse cells holding each kind of mark. The "
    "cells keep the text as the files give it: nothing is corrected.")

WITNESS_META[LXX] = {
    "name": "H. B. Swete, The Old Testament in Greek according to the Septuagint, as digitized by First1KGreek "
            "(Open Greek and Latin, University of Leipzig)",
    "license": "CC BY-SA 4.0",
    "license_text": LXX_LICENSE_TEXT,
    "license_note": LXX_LICENSE_NOTE,
    "attribution": LXX_ATTRIBUTION,
    "source": "https://github.com/OpenGreekAndLatin/First1KGreek (data/tlg0527)",
    "source_note": LXX_SOURCE_NOTE,
    "commit": LXX_COMMIT,
    "fetch_date": "2026-11-10",
    "fetch_note": LXX_FETCH_NOTE,
    "extraction_rule": LXX_EXTRACTION_RULE,
    "map_rule": LXX_MAP_RULE,
    "quality_note": LXX_QUALITY_NOTE,
    "scope": "public",
}

WITNESS_ORDER = ("bsb", "sblgnt", "sblgnt-apparatus", "wlc", XREF, OSHB, MGNT, STRONGS_HEB, STRONGS_GRK, BSBT,
                 LXX)
# The verse map (run B1): every Hebrew verse, its English address or null, and the rule that gave it.
VERSE_MAP = "versification/heb-to-eng.json"
MAP_RULES = ("a", "b", "c")
# The first ledger lines, as written by run P0 (CELLS.md section 9). --verify checks they are still there.
P0_GENESIS = (
    "f742c3b9d7dbd615858e5e1b75d4b0584c0c412aef5e6beddb8de9e4f0b7a945",
    "3ec3310f4f79d5dbdc7eb7c6df7b56d638f41520e1b57019273f519c9b8e0085",
    "316a4498794d13a628ff9f19ee220b479d5694ded85ad7684149ff69e0c2fb04",
)
P0_REASON = "P0 genesis"
TRAILING = " \t\r"  # the only characters stripped from the end of a text (CELLS.md, text rule)
BSB_REF = re.compile(r"^(.+) ([1-9][0-9]*):([1-9][0-9]*)$")
GREEK_REF = re.compile(r"^(\S+) ([1-9][0-9]*):([1-9][0-9]*)$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
# The apparatus (CELLS.md section 11). The sigla a reading can end with, as printed; measured in run D2 these 13
# are every one the 27 files use. Tokens are split at each run of spaces and no-break spaces (U+00A0).
SIGLA = ("WH", "Treg", "NIV", "RP", "NA28", "NA27", "TR", "WHmarg", "Tregmarg", "WHapp", "Holmes", "Greeven",
         "\u27e6WH\u27e7")
APP_WS = re.compile("[ \u00a0]+")
# The verse number that opens the first unit of a block: 13, 1:5, 7-8 or 2:1-3 (the range dash is U+2013).
APP_MARKER = re.compile(r"^([1-9][0-9]*)(?::([1-9][0-9]*))?(?:\u2013[1-9][0-9]*(?::[1-9][0-9]*)?)?$")
BULLET = "\u2022"
LATIN = re.compile("[A-Za-z]")


class ShapeError(Exception):
    pass


# ============ Hashing rules ============

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def cell_id(cell):
    body = {k: v for k, v in cell.items() if k != "id"}
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def with_id(cell):
    out = dict(cell)
    out["id"] = cell_id(cell)
    return out


def norm_text(raw, where):
    text = unicodedata.normalize("NFC", raw).rstrip(TRAILING)
    if text and text[-1].isspace():
        raise ShapeError("%s: text ends in whitespace outside the stripped set: U+%04X"
                         % (where, ord(text[-1])))
    return text


def merkle_root(ids):
    if not ids:
        raise ShapeError("Merkle root of an empty list is undefined")
    level = [bytes.fromhex(i) for i in ids]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest()
                 for i in range(0, len(level), 2)]
    return level[0].hex()


def file_sha256(rel):
    with open(os.path.join(TEXTS, rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ============ Reading the texts ============

def load_books():
    with open(os.path.join(TEXTS, "books.json"), "rb") as f:
        return json.loads(f.read().decode("utf-8"))["books"]


def read_lines(rel):
    """UTF-8, no BOM, lines split at LF; one empty segment after the final LF is dropped."""
    with open(os.path.join(TEXTS, rel), "rb") as f:
        data = f.read().decode("utf-8")
    if data.startswith("\ufeff"):
        raise ShapeError("%s: starts with a byte order mark" % rel)
    lines = data.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for n, line in enumerate(lines, 1):
        if line.rstrip(TRAILING) == "" and "\t" not in line:
            raise ShapeError("%s line %d: blank line" % (rel, n))
    return lines


def verse_cell(witness, book, chapter, verse, raw, where):
    text = norm_text(raw, where)
    return {
        "kind": "verse",
        "witness": witness,
        "address": "%s.%d.%d" % (book["id"], chapter, verse),
        "text": text,
        "empty": text == "",
    }


def bsb_cells(books):
    keyed = []
    for book in books:
        rel = book["file"]
        for n, line in enumerate(read_lines(rel), 1):
            where = "%s line %d" % (rel, n)
            if "\t" not in line:
                raise ShapeError("%s: no TAB" % where)
            ref, raw = line.split("\t", 1)
            m = BSB_REF.match(ref)
            if not m or m.group(1) != book["bsb_label"]:
                raise ShapeError("%s: reference %r does not match label %r"
                                 % (where, ref, book["bsb_label"]))
            c, v = int(m.group(2)), int(m.group(3))
            keyed.append(((book["order"], c, v), verse_cell("bsb", book, c, v, raw, where)))
    return finish(keyed, "bsb")


def sblgnt_cells(books):
    keyed, titles = [], {}
    for book in books:
        rel = book["greek"]
        if not rel:
            continue
        lines = read_lines(rel)
        if not lines or "\t" in lines[0]:
            raise ShapeError("%s: first line is not a title line" % rel)
        titles[book["id"]] = norm_text(lines[0], rel + " line 1")
        for n, line in enumerate(lines[1:], 2):
            where = "%s line %d" % (rel, n)
            if "\t" not in line:
                raise ShapeError("%s: no TAB (only line 1 may be a title)" % where)
            ref, raw = line.split("\t", 1)
            m = GREEK_REF.match(ref)
            if not m or m.group(1) != book["id"]:
                raise ShapeError("%s: reference %r does not match book id %r"
                                 % (where, ref, book["id"]))
            c, v = int(m.group(2)), int(m.group(3))
            keyed.append(((book["order"], c, v), verse_cell("sblgnt", book, c, v, raw, where)))
    return finish(keyed, "sblgnt"), titles


def finish(keyed, witness):
    keyed.sort(key=lambda kc: kc[0])
    for a, b in zip(keyed, keyed[1:]):
        if a[0] == b[0]:
            raise ShapeError("%s: duplicate address %s" % (witness, b[1].get("heb_address") or b[1]["address"]))
    return [with_id(cell) for _, cell in keyed]


# ============ The Hebrew: wlc verse cells (CELLS.md section 12) ============

def verse_map(bsb):
    """heb_address -> English address or None, from texts/versification/heb-to-eng.json. Every entry must have the
    documented shape, and every English address must be a BSB verse cell's address."""
    with open(os.path.join(TEXTS, VERSE_MAP), "rb") as f:
        data = json.loads(f.read().decode("utf-8"))
    bsb_addrs = {c["address"] for c in bsb}
    out = {}
    for n, r in enumerate(data.get("verses", []), 1):
        heb, eng, rule = r.get("heb"), r.get("eng"), r.get("rule")
        if not isinstance(heb, str) or rule not in MAP_RULES or not (eng is None or isinstance(eng, str)):
            raise ShapeError("%s entry %d: not {heb, eng, rule}" % (VERSE_MAP, n))
        if heb in out:
            raise ShapeError("%s: %s listed twice" % (VERSE_MAP, heb))
        if (rule == "c" or "split" in r) and eng is not None:
            raise ShapeError("%s: %s is rule c or split but has an English address" % (VERSE_MAP, heb))
        if rule != "c" and eng is None and "split" not in r:
            raise ShapeError("%s: %s is mapped by rule %s but has no English address" % (VERSE_MAP, heb, rule))
        if eng is not None and eng not in bsb_addrs:
            raise ShapeError("%s: %s maps to %s, which is no BSB verse" % (VERSE_MAP, heb, eng))
        out[heb] = eng
    return out


def wlc_cells(books, bsb):
    """One cell per Hebrew verse line of texts/wlc/<id>.txt (books.json `hebrew`), in Hebrew numbering: heb_address
    always, address in English numbering from the verse map (null where the map gives none). The map must list
    exactly the verses of the files."""
    eng_of = verse_map(bsb)
    keyed, nfc_changed = [], 0
    for book in books:
        rel = book.get("hebrew")
        if not rel:
            continue
        for n, line in enumerate(read_lines(rel), 1):
            where = "%s line %d" % (rel, n)
            if "\t" not in line:
                raise ShapeError("%s: no TAB" % where)
            ref, raw = line.split("\t", 1)
            m = GREEK_REF.match(ref)
            if not m or m.group(1) != book["id"]:
                raise ShapeError("%s: reference %r does not match book id %r" % (where, ref, book["id"]))
            c, v = int(m.group(2)), int(m.group(3))
            text = norm_text(raw, where)
            nfc_changed += text != raw
            heb = "%s.%d.%d" % (book["id"], c, v)
            if heb not in eng_of:
                raise ShapeError("%s: %s is not in %s" % (where, heb, VERSE_MAP))
            keyed.append(((book["order"], c, v), {
                "kind": "verse",
                "witness": "wlc",
                "heb_address": heb,
                "address": eng_of[heb],
                "text": text,
                "empty": text == "",
            }))
    cells = finish(keyed, "wlc")
    if len(cells) != len(eng_of):
        raise ShapeError("%s lists %d Hebrew verses, the files have %d" % (VERSE_MAP, len(eng_of), len(cells)))
    return cells, nfc_changed


# ============ The Ketiv and Qere: qere cells (run B2, CELLS.md section 13) ============

QERE_NOTE = {"type": "variant"}  # the attrs of every note that holds a Qere (measured: all 1,260 such notes)
QERE_RDG = {"type": "x-qere"}
QERE_SEGS = ("x-maqqef", "x-paseq")  # the only segs a Qere reading holds (measured)
KETIV = "x-ketiv"


def morph_path(book):
    """texts/wlc-morph/<id>.jsonl, the morph file beside a book's texts/wlc/<id>.txt."""
    rel = book["hebrew"]
    if rel != "wlc/%s.txt" % book["id"]:
        raise ShapeError("books.json: %s hebrew is %r, not wlc/%s.txt" % (book["id"], rel, book["id"]))
    return "wlc-morph/%s.jsonl" % book["id"]


def one_string(content, where):
    if not (isinstance(content, list) and len(content) == 1 and isinstance(content[0], str) and content[0]):
        raise ShapeError("%s: expected one string, got %r" % (where, content))
    return content[0]


def qere_text(rdg, where):
    """The Qere reading as the source gives it. The morph file keeps the rdg's children but not the whitespace
    between them, so it is put back by the rule the source follows in all its Qere readings (measured against the
    OSIS files in run B2): one space between two words; none beside a maqaf; one space before a paseq that follows a
    word, unless the paseq ends the reading; none after a paseq. The morpheme divider "/" is removed, as in the verse
    text (CELLS.md section 12.2). An empty rdg (a Ketiv that is not read) gives ""."""
    kinds, texts = [], []
    for el in rdg["content"]:
        if not isinstance(el, dict):
            raise ShapeError("%s: text directly inside the Qere reading: %r" % (where, el))
        if el.get("tag") == "w":
            kinds.append("w")
        elif el.get("tag") == "seg" and el.get("attrs") == {"type": el["attrs"].get("type")} \
                and el["attrs"].get("type") in QERE_SEGS:
            kinds.append(el["attrs"]["type"])
        else:
            raise ShapeError("%s: unexpected element in a Qere reading: %r" % (where, el))
        texts.append(one_string(el.get("content"), where).replace("/", ""))
    out = []
    for i, (k, t) in enumerate(zip(kinds, texts)):
        if i and kinds[i - 1] == "w" and (k == "w" or (k == "x-paseq" and i + 1 < len(kinds))):
            out.append(" ")
        out.append(t)
    return "".join(out)


def ketiv_render(tokens):
    """The Ketiv words (and Ketiv maqafs) of a pair as the verse has them, "/" kept: for checking the catchWord."""
    return "".join(t["text"] + (" " if t["space"] and i + 1 < len(tokens) else "") for i, t in enumerate(tokens))


def qere_cells(books, hebrew):
    """One cell per Ketiv/Qere pair, from the notes of texts/wlc-morph/<id>.jsonl (CELLS.md section 13). The morph
    file must have one line per Hebrew verse, in the order of the wlc verse cells. A pair is a note whose attrs are
    {"type": "variant"} holding one rdg of type x-qere; its Ketiv is the run of words typed x-ketiv (with the maqafs
    typed x-ketiv) since the verse began or since the previous pair, and the note's catchWord must give exactly those
    words. A pair with no Ketiv word (a Qere that is read where nothing is written) has no catchWord, and a Ketiv
    word must belong to a pair."""
    address = {c["heb_address"]: c["address"] for c in hebrew}
    order = [c["heb_address"] for c in hebrew]
    keyed, seen, k = [], set(), 0
    for book in books:
        if not book.get("hebrew"):
            continue
        rel = morph_path(book)
        for n, line in enumerate(read_lines(rel), 1):
            where = "%s line %d" % (rel, n)
            try:
                v = json.loads(line)
            except ValueError:
                raise ShapeError("%s: not JSON" % where)
            if not isinstance(v, dict) or set(v) != {"heb_address", "tokens"} or canonical(v) != line:
                raise ShapeError("%s: not a canonical {heb_address, tokens} line" % where)
            heb = v["heb_address"]
            if k >= len(order) or order[k] != heb:
                raise ShapeError("%s: %s is not the next wlc verse (%s)" % (where, heb, order[k] if k < len(order) else "none"))
            k += 1
            words, pending = 0, []
            for t in v["tokens"]:
                kind = t.get("t")
                if kind == "w":
                    words += 1
                    if t.get("type") == KETIV:
                        pending.append(dict(t, word=words))
                    elif "type" in t:
                        raise ShapeError("%s: a word of type %r" % (where, t["type"]))
                    continue
                if kind == "seg":
                    if t.get("subType") == KETIV:
                        if not pending:
                            raise ShapeError("%s: a Ketiv maqaf with no Ketiv word before it" % where)
                        pending.append(t)
                    continue
                if kind != "note":
                    raise ShapeError("%s: a token of kind %r" % (where, kind))
                rdgs = [c for c in t["content"] if isinstance(c, dict) and c.get("tag") == "rdg"
                        and c.get("attrs") == QERE_RDG]
                if t["attrs"] != QERE_NOTE:
                    if rdgs:
                        raise ShapeError("%s: a Qere reading in a note of another kind: %r" % (where, t["attrs"]))
                    continue
                cws = [c for c in t["content"] if isinstance(c, dict) and c.get("tag") == "catchWord"]
                if len(rdgs) != 1 or len(cws) > 1 or len(t["content"]) != len(rdgs) + len(cws) \
                        or any(c.get("attrs") != {} for c in cws):
                    raise ShapeError("%s: a variant note is not one Qere reading and at most one catchWord" % where)
                if pending:
                    if not cws:
                        raise ShapeError("%s: Ketiv words with no catchWord in their note" % where)
                    catch = one_string(cws[0]["content"], where)
                    # compared with the divider "/" removed on both sides: the catchWord leaves it out once (Jer 48:44)
                    if catch.replace("/", "") != ketiv_render(pending).replace("/", ""):
                        raise ShapeError("%s: the catchWord %r is not the Ketiv words %r" % (where, catch, ketiv_render(pending)))
                    position, ketiv = pending[0]["word"], catch.replace("/", "")
                elif cws:
                    raise ShapeError("%s: a catchWord with no Ketiv word before it" % where)
                else:
                    position, ketiv = words + 1, ""
                pending = []
                qere = qere_text(rdgs[0], where)
                cell = {
                    "kind": "variant",
                    "witness": "wlc",
                    "address": address[heb],
                    "heb_address": heb,
                    "position": position,
                    "ketiv": unicodedata.normalize("NFC", ketiv),
                    "qere": unicodedata.normalize("NFC", qere),
                }
                for f in ("ketiv", "qere"):
                    if cell[f] != cell[f].strip() or "  " in cell[f] or re.search(r"[\t\r\n]", cell[f]):
                        raise ShapeError("%s: the %s has stray whitespace: %r" % (where, f, cell[f]))
                if not cell["ketiv"] and not cell["qere"]:
                    raise ShapeError("%s: a pair with neither Ketiv nor Qere" % where)
                if (heb, position) in seen:
                    raise ShapeError("%s: two pairs at word %d" % (where, position))
                seen.add((heb, position))
                c, vv = heb.split(".")[1:]
                keyed.append(((book["order"], int(c), int(vv), position), cell))
            if pending:
                raise ShapeError("%s: Ketiv words with no Qere note after them" % where)
    if k != len(order):
        raise ShapeError("the morph files have %d verse lines, the wlc cells %d" % (k, len(order)))
    keyed.sort(key=lambda kc: kc[0])
    return [with_id(cell) for _, cell in keyed]


# ============ Hebrew word cells: oshb-morph (run F1, CELLS.md section 15) ============

def oshb_word_cells(books, hebrew):
    """One word cell per word (t "w") of texts/wlc-morph/<id>.jsonl, in the order of the wlc verse cells, then of the
    words in the verse. Each verse's tokens must first rebuild the verse's text by the rule tools/import_wlc.py writes
    the text files with (a word's text with "/" removed; the maqaf, sof pasuq and paseq segments; nothing for the
    section marks pe and samekh, the inverted nun and the notes; one space after a token the source follows with
    whitespace; runs of spaces made one, the ends stripped), and that text, by the verse rule (NFC), must be the text of
    the wlc verse cell; any difference stops the build."""
    by_heb = {c["heb_address"]: c for c in hebrew}
    order = [c["heb_address"] for c in hebrew]
    out, k = [], 0
    for book in books:
        if not book.get("hebrew"):
            continue
        rel = morph_path(book)
        for n, line in enumerate(read_lines(rel), 1):
            where = "%s line %d" % (rel, n)
            try:
                v = json.loads(line)
            except ValueError:
                raise ShapeError("%s: not JSON" % where)
            if not isinstance(v, dict) or set(v) != {"heb_address", "tokens"}:
                raise ShapeError("%s: not a {heb_address, tokens} line" % where)
            heb = v["heb_address"]
            if k >= len(order) or order[k] != heb:
                raise ShapeError("%s: %s is not the next wlc verse" % (where, heb))
            k += 1
            verse = by_heb[heb]
            parts, position = [], 0
            for t in v["tokens"]:
                kind = t.get("t")
                if kind == "w":
                    if set(t) - OSHB_WORD_KEYS or not {"text", "lemma", "morph", "id", "space"} <= set(t):
                        raise ShapeError("%s: a word with keys %s" % (where, sorted(t)))
                    position += 1
                    w = "%s word %d" % (where, position)
                    if not isinstance(t["text"], str) or not t["text"] or re.search(r"\s", t["text"]):
                        raise ShapeError("%s: a word text that is empty or holds whitespace" % w)
                    if not isinstance(t["lemma"], str) or not OSHB_LEMMA.match(t["lemma"]):
                        raise ShapeError("%s: lemma %r is not parts joined by /" % (w, t["lemma"]))
                    if not isinstance(t["morph"], str) or not OSHB_MORPH.match(t["morph"]) \
                            or not isinstance(t["id"], str) or not OSHB_ID.match(t["id"]):
                        raise ShapeError("%s: morph %r or id %r of an unexpected shape" % (w, t["morph"], t["id"]))
                    if t.get("type") not in (None, KETIV):
                        raise ShapeError("%s: a word of type %r" % (w, t.get("type")))
                    marks = t.get("marks")
                    if marks is not None:
                        if not (isinstance(marks, list) and marks and all(
                                isinstance(m, list) and len(m) == 2 and all(isinstance(x, str) for x in m)
                                for m in marks)):
                            raise ShapeError("%s: marks of an unexpected shape" % w)
                        marks = [[m[0], unicodedata.normalize("NFC", m[1])] for m in marks]
                    parts.append(t["text"].replace("/", ""))
                    out.append(with_id({
                        "kind": "word",
                        "witness": OSHB,
                        "scope": "public",
                        "heb_address": heb,
                        "address": verse["address"],
                        "position": position,
                        "text": unicodedata.normalize("NFC", t["text"]),
                        "lemma": t["lemma"],
                        "morph": t["morph"],
                        "type": t.get("type"),
                        "marks": marks,
                        "source_id": t["id"],
                        "label": OSHB_LABEL,
                    }))
                elif kind == "seg":
                    if t.get("type") in VERSE_SEGS:
                        parts.append(t["text"])
                    elif t.get("type") not in LAYOUT_SEGS:
                        raise ShapeError("%s: a segment of type %r" % (where, t.get("type")))
                elif kind != "note":
                    raise ShapeError("%s: a token of kind %r" % (where, kind))
                if t.get("space"):
                    parts.append(" ")
            if not position:
                raise ShapeError("%s: a verse with no word" % where)
            rebuilt = norm_text(re.sub(" +", " ", "".join(parts)).strip(" "), where)
            if rebuilt != verse["text"]:
                raise ShapeError("%s: the words of %s do not rebuild its wlc verse cell's text" % (where, heb))
    if k != len(order):
        raise ShapeError("the morph files have %d verse lines, the wlc cells %d" % (k, len(order)))
    return out


# ============ Greek word cells: morphgnt (run F1, CELLS.md section 15) ============

def morphgnt_files(books):
    """The 27 book files of texts/_raw/morphgnt, each paired with its books.json entry (the n-th file, by its number
    61 to 87, is the n-th New Testament book), after checking every file the build reads against the git blob id and
    size that api-contents.json (the commit's root listing) gives. Returns [(rel path, book)], provenance rel paths."""
    folder = os.path.join(TEXTS, MGNT_DIR)
    with open(os.path.join(folder, "api-contents.json"), "rb") as f:
        listing = json.loads(f.read().decode("utf-8"))
    if not isinstance(listing, list) or not all(isinstance(t, dict) for t in listing):
        raise ShapeError("%s/api-contents.json: not a listing" % MGNT_DIR)
    blobs = {t.get("name"): (t.get("sha"), t.get("size")) for t in listing if t.get("type") == "file"}
    names = sorted(n for n in os.listdir(folder) if MGNT_FILE.match(n))
    nt = sorted((b for b in books if b["testament"] == "NT"), key=lambda b: b["order"])
    if [int(MGNT_FILE.match(n).group(1)) for n in names] != list(range(61, 61 + len(nt))):
        raise ShapeError("%s: the book files are not numbered 61 to %d, one each" % (MGNT_DIR, 60 + len(nt)))
    if sorted(n for n in blobs if MGNT_FILE.match(n)) != names:
        raise ShapeError("%s: the book files are not the ones the commit's listing names" % MGNT_DIR)
    for n in names + ["README.md"]:
        with open(os.path.join(folder, n), "rb") as f:
            data = f.read()
        if n not in blobs or blobs[n] != (hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest(), len(data)):
            raise ShapeError("%s/%s: not the git blob the commit's listing gives" % (MGNT_DIR, n))
    return [("%s/%s" % (MGNT_DIR, n), b) for n, b in zip(names, nt)], ["%s/%s" % (MGNT_DIR, n) for n in MGNT_PROVENANCE]


def morphgnt_word_cells(books, greek):
    """One word cell per MorphGNT line, for each sblgnt verse cell whose words reproduce its text (MGNT_RULE), in the
    canonical order of the verse cells, then file order. Returns (cells, the verses without words, files read)."""
    pairs, provenance = morphgnt_files(books)
    lines_at, seen_order = {}, []
    for rel, book in pairs:
        n_book = int(MGNT_FILE.match(os.path.basename(rel)).group(1)) - 60
        with open(os.path.join(TEXTS, rel), "rb") as f:
            data = f.read()
        if data.startswith(b"\xef\xbb\xbf") or b"\r" in data or not data.endswith(b"\n"):
            raise ShapeError("%s: a byte order mark, a CR, or no final LF" % rel)
        last = None
        for n, line in enumerate(data.decode("utf-8").split("\n")[:-1], 1):
            where = "%s line %d" % (rel, n)
            m = MGNT_LINE.match(line)
            if not m:
                raise ShapeError("%s: not 'bcv pos parsing text word normalized lemma'" % where)
            if int(m.group(1)) != n_book:
                raise ShapeError("%s: book number %s in the file of book %d" % (where, m.group(1), n_book))
            if any(unicodedata.normalize("NFC", x) != x for x in m.groups()[5:]):
                raise ShapeError("%s: a field that NFC would change" % where)
            a = "%s.%d.%d" % (book["id"], int(m.group(2)), int(m.group(3)))
            if a != last:
                if a in lines_at:
                    raise ShapeError("%s: the lines of %s are not together" % (where, a))
                lines_at[a], last = [], a
                seen_order.append(a)
            lines_at[a].append(m)
    addresses = {c["address"] for c in greek}
    stray = [a for a in seen_order if a not in addresses]
    if stray:
        raise ShapeError("%s: lines at addresses with no sblgnt verse cell: %s" % (MGNT_DIR, ", ".join(stray[:10])))
    out, without = [], []
    for c in greek:
        ms = lines_at.get(c["address"])
        if ms is None:
            without.append({"address": c["address"], "why": MGNT_NO_LINE})
            continue
        if unicodedata.normalize("NFC", " ".join(m.group(6) for m in ms)).replace(*MGNT_ELISION) != c["text"]:
            without.append({"address": c["address"], "why": MGNT_DIFFERS})
            continue
        for i, m in enumerate(ms, 1):
            out.append(with_id({
                "kind": "word",
                "witness": MGNT,
                "scope": "public",
                "address": c["address"],
                "position": i,
                "text": m.group(6),
                "word": m.group(7),
                "normalized": m.group(8),
                "lemma": m.group(9),
                "pos": m.group(4),
                "parsing": m.group(5),
                "label": MGNT_LABEL,
            }))
    return out, without, [rel for rel, _ in pairs] + provenance


# ============ Lexicon cells: the Strong's dictionaries (run F2, CELLS.md section 16) ============

def strongs_files():
    """Check every file of texts/_raw/strongs the build reads against the git blob id and size that api-tree.json (the
    recursive listing of the pinned commit's tree) gives, and that api-commit.json and the listing are of that commit.
    Returns the rel paths of the provenance files."""
    folder = os.path.join(TEXTS, STRONGS_DIR)
    with open(os.path.join(folder, "api-tree.json"), "rb") as f:
        tree = json.loads(f.read().decode("utf-8"))
    with open(os.path.join(folder, "api-commit.json"), "rb") as f:
        commit = json.loads(f.read().decode("utf-8"))
    if not isinstance(tree, dict) or tree.get("sha") != STRONGS_COMMIT or tree.get("truncated") is not False \
            or not isinstance(tree.get("tree"), list) or not isinstance(commit, dict) \
            or commit.get("sha") != STRONGS_COMMIT:
        raise ShapeError("%s: api-tree.json and api-commit.json are not the whole listing of commit %s"
                         % (STRONGS_DIR, STRONGS_COMMIT))
    blobs = {t.get("path"): (t.get("sha"), t.get("size")) for t in tree["tree"]
             if isinstance(t, dict) and t.get("type") == "blob"}
    for rel in [STRONGS[k]["file"] for k in STRONGS] + ["package.json"]:
        with open(os.path.join(folder, rel), "rb") as f:
            data = f.read()
        if blobs.get(rel) != (hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest(), len(data)):
            raise ShapeError("%s/%s: not the git blob the commit's listing gives" % (STRONGS_DIR, rel))
    return ["%s/%s" % (STRONGS_DIR, n) for n in STRONGS_PROVENANCE]


def no_key_twice(rel):
    """An object_pairs_hook for json: a JSON object that gives one key twice stops the build (json keeps the last)."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(set(keys)) != len(keys):
            raise ShapeError("%s: a JSON object gives a key twice" % rel)
        return dict(items)
    return pairs


def strongs_source(key):
    """(rel path, the top comment, the entries as a dict in file order) of one Strong's JS file, which must be exactly:
    no BOM and no CR; a comment /** ... */; two LF; 'var <name> = '; one JSON object with no key given twice; the
    tail. The comment's license line must be the recorded license_text."""
    spec = STRONGS[key]
    rel = "%s/%s" % (STRONGS_DIR, spec["file"])
    with open(os.path.join(TEXTS, rel), "rb") as f:
        data = f.read()
    if data.startswith(b"\xef\xbb\xbf") or b"\r" in data:
        raise ShapeError("%s: a byte order mark or a CR" % rel)
    text = data.decode("utf-8")
    end = text.find("*/")
    if not text.startswith("/**") or end < 0:
        raise ShapeError("%s: does not begin with a comment /** ... */" % rel)
    header, rest = text[:end + 2], text[end + 2:]
    lines = header.split("\n")
    if len(lines) < spec["license_line"] or lines[spec["license_line"] - 1] != " * " + STRONGS_LICENSE_TEXT[key]:
        raise ShapeError("%s: line %d of the comment is not the recorded license_text" % (rel, spec["license_line"]))
    n_year, year_text = spec["year_line"]  # run F3: the label's year must be the one this file's comment states
    if len(lines) < n_year or lines[n_year - 1] != year_text or not year_text.endswith(" " + spec["year"]):
        raise ShapeError("%s: line %d of the comment does not state the year %s of the label" % (rel, n_year,
                                                                                               spec["year"]))
    prefix = "\n\nvar %s = " % spec["var"]
    if not rest.startswith(prefix):
        raise ShapeError("%s: after the comment, not two LF and %r" % (rel, prefix.strip()))
    try:
        obj, n = json.JSONDecoder(object_pairs_hook=no_key_twice(rel)).raw_decode(rest, len(prefix))
    except ValueError as e:
        raise ShapeError("%s: not one JSON object after %r (%s)" % (rel, prefix.strip(), e))
    if rest[n:] != spec["tail"]:
        raise ShapeError("%s: after the JSON object, %r instead of %r" % (rel, rest[n:n + 60], spec["tail"]))
    if not isinstance(obj, dict):
        raise ShapeError("%s: the value of %s is not a JSON object" % (rel, spec["var"]))
    return rel, header, obj


def lexicon_cells(key):
    """One lexicon cell per entry of the Strong's JS file of the witness, in the order of the number. Every key must
    be the letter and a number without a leading zero; every entry an object of strings whose keys are among the
    source keys of the witness's fields, with a lemma that is not blank. Returns (cells, rel path, top comment)."""
    spec = STRONGS[key]
    rel, header, obj = strongs_source(key)
    known = {src for _, src in spec["fields"]}
    number = re.compile("^%s([1-9][0-9]*)$" % spec["letter"])
    keyed = []
    for k, entry in obj.items():
        m = number.match(k)
        if not m:
            raise ShapeError("%s: the key %r is not %s and a number" % (rel, k, spec["letter"]))
        if not isinstance(entry, dict) or set(entry) - known or not all(isinstance(v, str) for v in entry.values()):
            raise ShapeError("%s: entry %s is not an object of strings with the keys %s" % (rel, k, sorted(known)))
        if not entry.get("lemma", "").strip():
            raise ShapeError("%s: entry %s has no lemma" % (rel, k))
        cell = {"kind": "lexicon", "witness": key, "scope": "public", "number": k}
        for field, src in spec["fields"]:
            cell[field] = unicodedata.normalize("NFC", entry[src]) if src in entry else None
        cell["label"] = STRONGS_LABEL % spec["year"]
        keyed.append((int(m.group(1)), cell))
    keyed.sort(key=lambda kc: kc[0])
    return [with_id(c) for _, c in keyed], rel, header


# ============ Link cells: the BSB translation tables (run F3, CELLS.md section 17) ============

def bsbt_rows(books, bsb):
    """The rows of texts/_raw/bsb-tables/bsb_tables.tsv, grouped by verse: [(address, [rows])] in file order, which must
    be the canonical order of the bsb verse cells, one group per bsb verse cell. The file must have the recorded sha256,
    no BOM, CRLF line ends only, the recorded header, and 23 fields on every row; any other shape stops the build."""
    with open(os.path.join(TEXTS, BSBT_TSV), "rb") as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != BSBT_SHA256:
        raise ShapeError("%s: not the file downloaded in run F3 (sha256 differs)" % BSBT_TSV)
    if data.startswith(b"\xef\xbb\xbf") or not data.endswith(b"\r\n") or data.count(b"\r") != data.count(b"\r\n") \
            or data.count(b"\n") != data.count(b"\r\n"):
        raise ShapeError("%s: a byte order mark, or a line end that is not CRLF" % BSBT_TSV)
    lines = data.decode("utf-8").split("\r\n")[:-1]
    if tuple(lines[0].split("\t")) != BSBT_HEADER:
        raise ShapeError("%s: the header row is not the recorded one" % BSBT_TSV)
    label = {b["bsb_label"]: b["id"] for b in books}
    groups, last_sort = [], -1
    for n, line in enumerate(lines[1:], 2):
        r = line.split("\t")
        where = "%s line %d" % (BSBT_TSV, n)
        if len(r) != len(BSBT_HEADER):
            raise ShapeError("%s: %d fields" % (where, len(r)))
        if r[BT_VERSE_ID]:
            m = re.match(r"^(.+) ([1-9][0-9]*):([1-9][0-9]*)$", r[BT_VERSE_ID])
            if not m or m.group(1) not in label:
                raise ShapeError("%s: VerseId %r is not a BSB label, chapter and verse" % (where, r[BT_VERSE_ID]))
            groups.append(("%s.%s.%s" % (label[m.group(1)], m.group(2), m.group(3)), []))
        elif not groups:
            raise ShapeError("%s: a row before the first VerseId" % where)
        if r[BT_VERSE] != str(len(groups)) or not r[BT_BSB_SORT].isdigit():
            raise ShapeError("%s: Verse is not the number of its VerseId, or BSB Sort is not a number" % where)
        if any(r[BT_WORD:]) or r[BT_LANG] != "z":  # the one row of language z is blank
            if r[BT_LANG] not in ("Hebrew", "Aramaic", "Greek"):
                raise ShapeError("%s: language %r" % (where, r[BT_LANG]))
        if any(r[BT_WORD:BT_VERSE_ID]) or any(r[BT_VERSE_ID + 1:]):  # a row with content: in BSB Sort order
            if int(r[BT_BSB_SORT]) <= last_sort:
                raise ShapeError("%s: BSB Sort does not increase" % where)
            last_sort = int(r[BT_BSB_SORT])
        if r[BT_WORD]:
            greek = r[BT_LANG] == "Greek"
            sort_ok = (r[BT_HEB_SORT] == "999999" and r[BT_GRK_SORT].isdigit()) if greek else (
                re.match(r"^[0-9]+(?:\.[0-9]+)?$", r[BT_HEB_SORT]) and r[BT_GRK_SORT] == "0")
            strongs_ok = (not r[BT_STR_HEB] and re.match(r"^(?:[1-9][0-9]*)?$", r[BT_STR_GRK])) if greek else (
                not r[BT_STR_GRK] and re.match(r"^(?:[1-9][0-9]*)?$", r[BT_STR_HEB]))
            if not sort_ok or not strongs_ok:
                raise ShapeError("%s: Heb Sort, Greek Sort or a Strong's column of an unexpected shape" % where)
        groups[-1][1].append(r)
    if [a for a, _ in groups] != [c["address"] for c in bsb]:
        raise ShapeError("%s: the VerseIds are not the bsb verse cells' addresses in canonical order" % BSBT_TSV)
    return groups


def bsbt_clean(s, english=False):
    """One piece of the English join, cleaned (BSBT_ENGLISH_RULE)."""
    s = BSBT_TAG.sub("", s.replace(BSBT_REFTEXT, ""))
    if s == BSBT_END_QUOTES:
        return ""
    if english:
        s = BSBT_MARK.sub("", s.strip())
    s = re.sub(r"[\[\]{}]", "", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(" ?\u2014 ?", "\u2014", s)
    s = re.sub("([(“‘]) ", r"\1", s)
    s = re.sub(" ([,.;:?!)”’])", r"\1", s)
    return unicodedata.normalize("NFC", s.strip())


def bsbt_spans(rows, text):
    """The English join of one verse's rows (BSBT_ENGLISH_RULE): the span [start, end] in the verse text of each row's
    English, or None for a row with no English text of its own; or None when the rows do not reproduce the text."""
    pieces = [[bsbt_clean(r[BT_BEGQ]), bsbt_clean(r[BT_ENGLISH], True), bsbt_clean(r[BT_PNC]), bsbt_clean(r[BT_ENDQ]),
               bsbt_clean(r[BT_END])] for r in rows]
    if bsbt_clean(" ".join(p for ps in pieces for p in ps if p)) != text:
        return None
    spans, cursor = [], 0
    for ps in pieces:
        span = None
        for i, p in enumerate(ps):
            if not p:
                continue
            k = text.find(p, cursor)
            if k < 0 or text[cursor:k] not in ("", " "):
                return None
            if i == 1:
                span = [k, k + len(p)]
            cursor = k + len(p)
        spans.append(span)
    return spans if text[cursor:] == "" else None


def hebrew_surface(s):
    """A Hebrew word for the lineup (BSBT_ALIGNMENT_RULE): NFC; the sof pasuq U+05C3 and what follows it removed; the
    divider /, the maqaf U+05BE, the paseq U+05C0, spaces and the cantillation accents U+0591 to U+05AF removed."""
    s = re.sub("\u05c3.*$", "", unicodedata.normalize("NFC", s))
    return unicodedata.normalize("NFC", re.sub("[/\u05be\u05c0 \u0591-\u05af]", "", s))


def greek_surface(s):
    """A Greek word for the lineup (BSBT_ALIGNMENT_RULE): NFC; U+2019 read as U+02BC; every character that is not a
    letter, a digit or U+02BC removed; the grave U+0300 read as the acute U+0301; case folded."""
    s = unicodedata.normalize("NFC", s).replace("\u2019", "\u02bc")
    s = unicodedata.normalize("NFD", re.sub("[^\\w\u02bc]", "", s)).replace("\u0300", "\u0301")
    return unicodedata.normalize("NFC", s).casefold()


def greek_spelling_key(lemma):
    """Run F2's spelling rule (CELLS.md 16.6; tools/build_graph.py link_key): NFC, then the doubled rho with
    breathings U+1FE4 U+1FE5 read as plain rho rho U+03C1 U+03C1."""
    return unicodedata.normalize("NFC", lemma).replace("\u1fe4\u1fe5", "\u03c1\u03c1")


def link_cells(books, bsb, hwords, gwords, greek_lexicon):
    """One link cell per row with a word, in each verse that passes BSBT_ENGLISH_RULE and BSBT_ALIGNMENT_RULE, in the
    order of the rows. Returns (cells, the verses with no link cell and why, the number of rows read)."""
    groups = bsbt_rows(books, bsb)
    text = {c["address"]: c["text"] for c in bsb}
    testament = {b["id"]: b["testament"] for b in books}
    words = {}
    for c in hwords + gwords:
        if c["address"] is not None:
            words.setdefault(c["address"], []).append(c)
    by_key = {}
    for c in greek_lexicon:
        by_key.setdefault(greek_spelling_key(c["lemma"]), []).append(c["number"])
    out, without = [], []
    for a, rows in groups:
        spans = bsbt_spans(rows, text[a])
        ws = words.get(a, [])
        with_word = [(r, s) for r, s in zip(rows, spans or [None] * len(rows)) if r[BT_WORD]]
        why = None
        if spans is None:
            why = "the tables' English, joined, is not the text of the bsb verse cell"
        elif not with_word and not ws:
            why = "no word: the tables give the verse no Hebrew or Greek word, and no word cell has its address"
        elif not ws:
            why = "no word cell has this address"
        elif len(with_word) != len(ws):
            why = "the tables give %d words, the word cells %d" % (len(with_word), len(ws))
        if why:
            without.append({"address": a, "why": why})
            continue
        ot = testament[a.split(".")[0]] == "OT"
        sort_col = BT_HEB_SORT if ot else BT_GRK_SORT
        with_word.sort(key=lambda rs: decimal.Decimal(rs[0][sort_col]))
        if len({rs[0][sort_col] for rs in with_word}) != len(with_word):
            raise ShapeError("%s: two rows of %s share a sort number" % (BSBT_TSV, a))
        cells = []
        for n, ((r, span), w) in enumerate(zip(with_word, ws), 1):
            if ot:
                same = hebrew_surface(r[BT_WORD]) == hebrew_surface(w["text"])
                nums = {m.group(1) for m in (re.match(r"^([0-9]+)", p) for p in w["lemma"].split("/")) if m}
                strongs = bool(r[BT_STR_HEB]) and r[BT_STR_HEB] in nums
            else:
                same = greek_surface(r[BT_WORD]) == greek_surface(w["word"])
                nums = by_key.get(greek_spelling_key(w["lemma"]), [])
                strongs = bool(r[BT_STR_GRK]) and nums == ["G" + r[BT_STR_GRK]]
            if not (same or strongs):
                why = ("word %d of the tables (%s, Strong's %s) does not line up with word cell %d (%s): neither the "
                       "surface form nor the Strong's number agrees" % (
                           n, unicodedata.normalize("NFC", r[BT_WORD]), r[BT_STR_HEB] or r[BT_STR_GRK] or "none",
                           w["position"], w["text"]))
                break
            num = ("H" + r[BT_STR_HEB]) if r[BT_STR_HEB] else (("G" + r[BT_STR_GRK]) if r[BT_STR_GRK] else None)
            cells.append((int(r[BT_BSB_SORT]), {
                "kind": "link",
                "witness": BSBT,
                "scope": "public",
                "address": a,
                "bsb_sort": int(r[BT_BSB_SORT]),
                "english": unicodedata.normalize("NFC", r[BT_ENGLISH]),
                "span": span,
                "word": w["id"],
                "source_word": unicodedata.normalize("NFC", r[BT_WORD]),
                "strongs": num,
                "label": BSBT_LABEL,
            }))
        if why:
            without.append({"address": a, "why": why})
            continue
        out.extend(with_id(c) for _, c in sorted(cells, key=lambda sc: sc[0]))
    return out, without, sum(len(rows) for _, rows in groups)


# ============ The apparatus: variant cells (CELLS.md section 11) ============

def read_apparatus(rel):
    """Lines of an apparatus file: UTF-8, no BOM, split at LF, one empty piece after the final LF dropped, one CR
    at the end of a line removed (the files have CRLF line ends). A CR anywhere else stops the build: tools/verse.py
    reads in text mode, where a lone CR would also end a line, and the two readers must agree."""
    with open(os.path.join(TEXTS, rel), "rb") as f:
        data = f.read().decode("utf-8")
    if data.startswith("\ufeff"):
        raise ShapeError("%s: starts with a byte order mark" % rel)
    lines = data.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = []
    for n, line in enumerate(lines, 1):
        if line.endswith("\r"):
            line = line[:-1]
        if "\r" in line:
            raise ShapeError("%s line %d: a CR inside the line" % (rel, n))
        out.append(line)
    return out


def app_readings(side, where):
    """The readings on one side of the ']': split after each siglum that has ';' attached ("Treg;"), so a Greek
    question mark (';' on a Greek word) never splits. In each reading, the run of sigla at its end are its witnesses
    and the tokens before them, joined by one space, are its text."""
    groups, cur = [], []
    for t in (t for t in APP_WS.split(side) if t):
        if t.endswith(";") and t[:-1] in SIGLA:
            cur.append(t[:-1])
            groups.append(cur)
            cur = []
        else:
            cur.append(t)
    groups.append(cur)
    if any(not g for g in groups):
        raise ShapeError("%s: an empty reading" % where)
    out = []
    for g in groups:
        k = len(g)
        while k and g[k - 1] in SIGLA:
            k -= 1
        out.append({"text": " ".join(g[:k]), "witnesses": g[k:]})
    return out


def variant_cell(book, c, v, unit, body, where, greek_addrs, bsb_addrs):
    # raw is the line exactly, line end removed, in NFC; unlike verse text, trailing spaces are kept.
    raw = unicodedata.normalize("NFC", body)
    if raw.count("]") != 1:
        raise ShapeError("%s: a unit line must have exactly one ']'" % where)
    left, right = raw.split("]")
    tokens = [t for t in APP_WS.split(left) if t]
    if not tokens:
        raise ShapeError("%s: nothing before the ']'" % where)
    marker = tokens[0]
    if unit == 1:
        m = APP_MARKER.match(marker)
        if not m:
            raise ShapeError("%s: the first unit of a block does not start with a verse number" % where)
        first = (int(m.group(1)), int(m.group(2))) if m.group(2) else (c, int(m.group(1)))
        if first != (c, v):
            raise ShapeError("%s: verse number %r does not match the header %d:%d" % (where, marker, c, v))
    elif marker != BULLET:
        raise ShapeError("%s: a unit after the first does not start with a bullet" % where)
    lemma = app_readings(" ".join(tokens[1:]), where)
    if len(lemma) != 1:
        raise ShapeError("%s: more than one reading before the ']'" % where)
    others = app_readings(right, where)
    regular = all(r["witnesses"] and not LATIN.search(r["text"]) for r in lemma + others)
    address = "%s.%d.%d" % (book["id"], c, v)
    return {
        "kind": "variant",
        "witness": "sblgnt-apparatus",
        "address": address,
        "unit": unit,
        "marker": marker,
        "raw": raw,
        "sblgnt_reading": lemma[0],
        "other_readings": others,
        "regular": regular,
        "verse_in_sblgnt": address in greek_addrs,
        "verse_in_bsb": address in bsb_addrs,
    }


def variant_cells(books, greek, bsb):
    """One cell per apparatus unit. A file is a title line, a blank line, then blocks: a header '<bsb_label> c:v',
    one line per unit, and a blank line (or the end of the file). These are the blocks tools/verse.py's apparatus
    command reads; anything else stops the build."""
    greek_addrs = {x["address"] for x in greek}
    bsb_addrs = {x["address"] for x in bsb}
    keyed = []
    for book in books:
        rel = book["apparatus"]
        if not rel:
            continue
        lines = read_apparatus(rel)
        if len(lines) < 2 or not lines[0].strip() or "]" in lines[0] or lines[1] != "":
            raise ShapeError("%s: expected a title line, then a blank line" % rel)
        header = re.compile(r"^%s ([1-9][0-9]*):([1-9][0-9]*)$" % re.escape(book["bsb_label"]))
        key, prev, unit = None, None, 0
        for n, line in enumerate(lines[2:], 3):
            where = "%s line %d" % (rel, n)
            if line == "":
                if key is None:
                    raise ShapeError("%s: a blank line where a header was expected" % where)
                if not unit:
                    raise ShapeError("%s: a header with no units" % where)
                key = None
                continue
            if not line.strip(" \u00a0\t"):
                raise ShapeError("%s: a line of only whitespace" % where)
            if key is None:
                m = header.match(line)
                if not m:
                    raise ShapeError("%s: expected a header '%s c:v', got %r" % (where, book["bsb_label"], line))
                key = (int(m.group(1)), int(m.group(2)))
                if prev is not None and key <= prev:
                    raise ShapeError("%s: header %d:%d repeated or out of order" % (where, key[0], key[1]))
                prev, unit = key, 0
                continue
            unit += 1
            keyed.append(((book["order"], key[0], key[1], unit),
                          variant_cell(book, key[0], key[1], unit, line, where, greek_addrs, bsb_addrs)))
        if key is not None and not unit:
            raise ShapeError("%s: a header with no units at the end of the file" % rel)
    keyed.sort(key=lambda kc: kc[0])
    return [with_id(cell) for _, cell in keyed]


# ============ Cross references: openbible.info (run E, CELLS.md section 14) ============

def xref_source():
    """The bytes of the data file: the extracted file, which must equal the one member of the downloaded zip."""
    with open(os.path.join(TEXTS, XREF_TXT), "rb") as f:
        data = f.read()
    with zipfile.ZipFile(os.path.join(TEXTS, XREF_ZIP)) as z:
        names = z.namelist()
        if names != [XREF_MEMBER]:
            raise ShapeError("%s holds %r, not the one member %s" % (XREF_ZIP, names, XREF_MEMBER))
        if z.read(XREF_MEMBER) != data:
            raise ShapeError("%s is not byte for byte the member %s of %s" % (XREF_TXT, XREF_MEMBER, XREF_ZIP))
    return data


def xref_cells(books, bsb, greek):
    """One xref cell per line of the data file after its header, in canonical order (from, then the first and the
    last verse of to). Every reference must be a verse cell address (BSB or SBLGNT); a range must run forward, and it
    covers the verse cell addresses from its first end to its last, inclusive, in canonical order. Returns (cells,
    header fields)."""
    text = xref_source().decode("utf-8")
    where = XREF_TXT
    if text.startswith("\ufeff") or not text.endswith("\n"):
        raise ShapeError("%s: a byte order mark, or no final LF" % where)
    bad = sorted({c for c in text if not (" " <= c <= "~" or c in "\t\n")})
    if bad:
        raise ShapeError("%s: characters outside printable ASCII, TAB and LF: %r" % (where, bad[:10]))
    lines = text.split("\n")[:-1]
    header = lines[0].split("\t")
    if len(header) != 4 or tuple(header[:3]) != XREF_HEADER or not header[3].startswith("#"):
        raise ShapeError("%s line 1: not the header From Verse, To Verse, Votes, #<note>" % where)
    order = {b["id"]: b["order"] for b in books}
    addrs = sorted({c["address"] for c in bsb} | {c["address"] for c in greek},
                   key=lambda a: (order[a.split(".")[0]], int(a.split(".")[1]), int(a.split(".")[2])))
    pos = {a: i for i, a in enumerate(addrs)}

    def verse(ref, n):
        m = XREF_VERSE.match(ref)
        if not m or m.group(1) not in order:
            raise ShapeError("%s line %d: %r is not <book id>.<chapter>.<verse> with a books.json id" % (where, n, ref))
        if ref not in pos:
            raise ShapeError("%s line %d: %s is no verse cell address (BSB or SBLGNT)" % (where, n, ref))
        return pos[ref]

    keyed, seen = [], set()
    for n, line in enumerate(lines[1:], 2):
        f = line.split("\t")
        if len(f) != 3:
            raise ShapeError("%s line %d: not three TAB-separated fields" % (where, n))
        frm, to, votes = f
        if not XREF_VOTES.match(votes):
            raise ShapeError("%s line %d: votes %r are not an integer in plain form" % (where, n, votes))
        i = verse(frm, n)
        ends = to.split("-")
        if len(ends) == 1:
            first = last = verse(to, n)
        elif len(ends) == 2:
            first, last = verse(ends[0], n), verse(ends[1], n)
            if first >= last:
                raise ShapeError("%s line %d: the range %s does not run forward" % (where, n, to))
        else:
            raise ShapeError("%s line %d: %r is not a verse or a range of two verses" % (where, n, to))
        if (frm, to) in seen:
            raise ShapeError("%s line %d: the pair %s, %s is given twice" % (where, n, frm, to))
        seen.add((frm, to))
        keyed.append(((i, first, last), {
            "kind": "xref",
            "witness": XREF,
            "scope": "public",
            "from": frm,
            "to": to,
            "to_verses": addrs[first:last + 1],
            "votes": int(votes),
            "label": XREF_LABEL,
        }))
    keyed.sort(key=lambda kc: kc[0])
    return [with_id(cell) for _, cell in keyed], header


# ============ The Septuagint: lxx-first1kgreek verse cells (run C, CELLS.md section 18) ============

def lxx_files():
    """[(TLG number, key, English counterpart, path relative to texts/)], each file checked against the git blob id
    and size the tree listing gives (texts/_raw/lxx-first1kgreek/api-tree-tlg0527.json)."""
    with open(os.path.join(TEXTS, LXX_TREE), "rb") as f:
        tree = json.loads(f.read().decode("utf-8"))
    if tree.get("truncated") is not False:
        raise ShapeError("%s: the tree listing is truncated or has no truncated field" % LXX_TREE)
    blobs = {x["path"]: x for x in tree.get("tree", []) if x.get("type") == "blob"}
    with open(os.path.join(TEXTS, LXX_DIR, "api-commit.json"), "rb") as f:
        if json.loads(f.read().decode("utf-8")).get("sha") != LXX_COMMIT:
            raise ShapeError("%s/api-commit.json is not commit %s" % (LXX_DIR, LXX_COMMIT))
    out = []
    for num, key, eng in LXX_WORKS:
        path = "tlg%s/tlg0527.tlg%s.1st1K-%s.xml" % (num, num, "grc2" if num in LXX_GRC2 else "grc1")
        x = blobs.get(path)
        rel = LXX_DIR + "/" + path
        if x is None:
            raise ShapeError("%s is not in the tree listing" % path)
        with open(os.path.join(TEXTS, rel), "rb") as f:
            data = f.read()
        if len(data) != x["size"] or hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != x["sha"]:
            raise ShapeError("%s: not the blob %s of the tree listing" % (rel, x["sha"]))
        out.append((num, key, eng, rel))
    return out


def lxx_is_div(el, subtype):
    return el.tag == TEI + "div" and el.get("subtype") == subtype


def lxx_collect(el, out):
    """Append to out the text inside el in document order, leaving out note and head elements and verse divs; the
    tail of a left-out element stays, since it stands outside the element."""
    if el.text:
        out.append(el.text)
    for c in el:
        if c.tag not in (TEI + "note", TEI + "head") and not lxx_is_div(c, "verse"):
            lxx_collect(c, out)
        if c.tail:
            out.append(c.tail)


def lxx_split(container, subtype):
    """(text of container before its first child div of this subtype, text after it), outside those divs, with notes
    and heads left out and whitespace runs made one space."""
    before, after = [container.text or ""], []
    cur = before
    for c in container:
        if lxx_is_div(c, subtype):
            cur = after
        elif c.tag not in (TEI + "note", TEI + "head"):
            lxx_collect(c, cur)
        if c.tail:
            cur.append(c.tail)
    return " ".join("".join(before).split()), " ".join("".join(after).split())


def lxx_header(root, rel):
    """The work's title from titleStmt, after checking the license statement and the editor of the source."""
    head = root.find(TEI + "teiHeader")
    lic = head.find("%sfileDesc/%spublicationStmt/%savailability/%slicence" % (TEI, TEI, TEI, TEI)) if head is not None else None
    if lic is None or " ".join("".join(lic.itertext()).split()) != LXX_LICENSE_TEXT \
            or lic.get("target") != LXX_LICENSE_URL:
        raise ShapeError("%s: the teiHeader does not carry the CC BY-SA 4.0 statement and target" % rel)
    if head is None:
        raise ShapeError("%s: no teiHeader" % rel)
    src = head.find("%sfileDesc/%ssourceDesc" % (TEI, TEI))
    names = [" ".join("".join(e.itertext()).split()) for e in src.iter(TEI + "editor")] if src is not None else []
    if not any(n in LXX_EDITOR_FORMS for n in names):
        raise ShapeError("%s: its sourceDesc does not name %s as editor" % (rel, LXX_EDITOR))
    title = head.find("%sfileDesc/%stitleStmt/%stitle" % (TEI, TEI, TEI))
    return unicodedata.normalize("NFC", " ".join("".join(title.itertext()).split())) if title is not None else None


def lxx_rows(rel, key):
    """[(chapter label, verse label, raw text)] of one file in document order (CELLS.md 18.2)."""
    root = ET.parse(os.path.join(TEXTS, rel)).getroot()
    title = lxx_header(root, rel)
    body = root.find("%stext/%sbody" % (TEI, TEI))
    eds = [c for c in body] if body is not None else []
    if len(eds) != 1 or eds[0].tag != TEI + "div" or eds[0].get("type") != "edition":
        raise ShapeError("%s: the body is not one edition div" % rel)
    ed = eds[0]
    rows = []

    def label(s, what):
        if not s or not LXX_LABEL.match(s) or s == LXX_UNNUMBERED:
            raise ShapeError("%s: %s n=%r is not a usable label" % (rel, what, s))
        return s

    def verses(container, chapter):
        for v in container.iter(TEI + "div"):
            if not lxx_is_div(v, "verse"):
                continue
            text, after = lxx_split(v, "verse")
            if after:
                raise ShapeError("%s: %s.%s.%s has text after a verse div nested in it" % (rel, key, chapter,
                                                                                         v.get("n")))
            rows.append((chapter, label(v.get("n"), "verse"), text))

    chapters = [c for c in ed if lxx_is_div(c, "chapter")]
    if chapters:
        if any(lxx_is_div(c, "verse") for c in ed):
            raise ShapeError("%s: verse divs beside chapter divs in the edition div" % rel)
        pre, post = lxx_split(ed, "chapter")
        if post:
            raise ShapeError("%s: text outside the chapter divs after the first one: %r" % (rel, post[:60]))
        if pre:
            rows.append((LXX_UNNUMBERED, LXX_UNNUMBERED, pre))
        for ch in chapters:
            c = label(ch.get("n"), "chapter")
            pre, post = lxx_split(ch, "verse")
            if post:
                raise ShapeError("%s: chapter %s has text outside its verse divs after the first: %r"
                                 % (rel, c, post[:60]))
            if pre:
                rows.append((c, LXX_UNNUMBERED, pre))
            verses(ch, c)
    else:
        pre, post = lxx_split(ed, "verse")
        if post:
            raise ShapeError("%s: text outside the verse divs after the first one: %r" % (rel, post[:60]))
        if pre:
            rows.append(("1", LXX_UNNUMBERED, pre))
        verses(ed, "1")
    n_divs = sum(1 for v in ed.iter(TEI + "div") if lxx_is_div(v, "verse"))
    if sum(1 for r in rows if r[1] != LXX_UNNUMBERED) != n_divs:
        raise ShapeError("%s: %d verse divs, %d read (a verse div stands where the rule does not look)"
                         % (rel, n_divs, sum(1 for r in rows if r[1] != LXX_UNNUMBERED)))
    return title, rows


def lxx_greek_words(text):
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return [w for w in LXX_NOT_GREEK.split(bare.lower().replace("ς", "σ")) if w]


def lxx_english_words(text):
    return {w if len(w) >= 2 and w.isupper() else w.lower() for w in LXX_EN_WORD.findall(text)}


class LxxLexicon:
    """Dice association of Greek and English words over the training pairs, one English book left out: the method of
    tools/verse_map_anchors.py (run B1), with Greek words for Hebrew words. Counted sparsely: for a Greek word, the
    English words of the training pairs that hold it, once, then per book; the counts and so every anchor are the same
    as with B1's bitmasks (co, n(g) and n(e) are the same integers, over the pairs outside the book)."""

    def __init__(self, pairs):
        self.pe, self.pbook, self.where = [], [], {}
        self.ng, self.ne, self.ngb, self.neb = {}, {}, {}, {}
        for i, (book, g, e) in enumerate(pairs):
            gs, es = set(lxx_greek_words(g)), lxx_english_words(e)
            self.pe.append(es)
            self.pbook.append(book)
            nb, eb = self.ngb.setdefault(book, {}), self.neb.setdefault(book, {})
            for w in gs:
                self.where.setdefault(w, []).append(i)
                self.ng[w] = self.ng.get(w, 0) + 1
                nb[w] = nb.get(w, 0) + 1
            for w in es:
                self.ne[w] = self.ne.get(w, 0) + 1
                eb[w] = eb.get(w, 0) + 1
        self.cand, self.anchors, self.scores, self.gtok, self.etok = {}, {}, {}, {}, {}

    def anchor_set(self, g, book):
        """The English words that are an anchor of Greek word g outside book: co >= 3 and Dice >= 0.3."""
        key = (g, book)
        if key not in self.anchors:
            if g not in self.cand:
                tot = {}
                for i in self.where.get(g, ()):
                    for e in self.pe[i]:
                        tot[e] = tot.get(e, 0) + 1
                keep = {e: n for e, n in tot.items() if n >= LXX_MIN_CO}
                byb = {}
                for i in self.where.get(g, ()):
                    c = byb.setdefault(self.pbook[i], {})
                    for e in self.pe[i]:
                        if e in keep:
                            c[e] = c.get(e, 0) + 1
                self.cand[g] = (keep, byb)
            keep, byb = self.cand[g]
            inb, nb, eb = byb.get(book, {}), self.ngb.get(book, {}), self.neb.get(book, {})
            ng = self.ng.get(g, 0) - nb.get(g, 0)
            out = set()
            for e, n in keep.items():
                co = n - inb.get(e, 0)
                if co >= LXX_MIN_CO and 2 * co / (ng + self.ne[e] - eb.get(e, 0)) >= LXX_MIN_DICE:
                    out.add(e)
            self.anchors[key] = frozenset(out)
        return self.anchors[key]

    def score(self, gtext, etext, book):
        """The number of Greek words of gtext (each occurrence) with an anchor among the English words of etext."""
        key = (gtext, etext, book)
        if key not in self.scores:
            if gtext not in self.gtok:
                self.gtok[gtext] = lxx_greek_words(gtext)
            if etext not in self.etok:
                self.etok[etext] = lxx_english_words(etext)
            ew = self.etok[etext]
            self.scores[key] = sum(1 for g in self.gtok[gtext] if not self.anchor_set(g, book).isdisjoint(ew))
        return self.scores[key]


def lxx_map(works, rows, bsb):
    """(English address by lxx_address, chapter records, number of training pairs): CELLS.md 18.4."""
    eng = {}
    for c in bsb:
        b, ch, v = c["address"].split(".")
        eng.setdefault(b, {})[(int(ch), int(v))] = c["text"]
    ekeys = {b: sorted(d) for b, d in eng.items()}
    eidx = {b: {k: i for i, k in enumerate(ks)} for b, ks in ekeys.items()}
    chapters = []  # (key, chapter label, {verse number: text} or None when not a candidate, why, English sequence)
    for num, key, counterpart in works:
        if counterpart is None:
            continue
        seq = [(b, c) for b in counterpart.split("+") for c in sorted({k[0] for k in eng[b]})]
        order, by = [], {}
        for c, v, t in rows[key]:
            if c not in by:
                order.append(c)
                by[c] = []
            by[c].append((v, t))
        for c in order:
            nums = [(int(v), t) for v, t in by[c] if LXX_NUMBERED.match(v)]
            if not LXX_NUMBERED.match(c):
                chapters.append((key, c, None, "the chapter n is not a number", seq))
            elif not nums or [n for n, _ in nums] != list(range(1, len(nums) + 1)):
                chapters.append((key, c, None, "its numbered verses are not 1 to n in order", seq))
            else:
                chapters.append((key, c, dict(nums), None, seq))
    pairs = []
    for key, c, texts, _, seq in chapters:
        if texts is None or int(c) > len(seq):
            continue
        b, ec = seq[int(c) - 1]
        if sum(1 for k in eng[b] if k[0] == ec) == len(texts):
            pairs += [(b, texts[v], eng[b][(ec, v)]) for v in range(1, len(texts) + 1)]
    lex = LxxLexicon(pairs)

    def window(b, keys, texts):
        sums = []
        for d in (-1, 0, 1):
            tot = 0
            for ek in keys:
                j = eidx[b][ek] + d
                if 0 <= j < len(ekeys[b]):
                    tot += lex.score(texts[ek[1]], eng[b][ekeys[b][j]], b)
            sums.append(tot)
        return sums, sums[1] >= 1 and sums[1] > sums[0] and sums[1] > sums[2]

    address, records = {}, []
    for key, c, texts, why, seq in chapters:
        rec = {"lxx": "%s.%s" % (key, c), "eng": None}
        if texts is None:
            rec["why"] = why
            records.append(rec)
            continue
        n, cands, passing = len(texts), [], []
        rec["numbered_verses"] = n
        for d in (-1, 0, 1):
            j = int(c) - 1 + d
            if not 0 <= j < len(seq):
                continue
            b, ec = seq[j]
            ne = sum(1 for k in eng[b] if k[0] == ec)
            if ne != n:
                cands.append("%s.%d: %d verses" % (b, ec, ne))
                continue
            (s1, p1), (s2, p2) = (window(b, [(ec, v) for v in range(1, min(LXX_WINDOW, n) + 1)], texts),
                                  window(b, [(ec, v) for v in range(max(1, n - LXX_WINDOW + 1), n + 1)], texts))
            cands.append("%s.%d: %d verses; first %s; last %s; %s" % (
                b, ec, ne, " ".join(map(str, s1)), " ".join(map(str, s2)), "passes" if p1 and p2 else "fails"))
            if p1 and p2:
                passing.append((b, ec))
        rec["candidates"] = cands
        if len(passing) == 1:
            b, ec = passing[0]
            rec["eng"] = "%s.%d" % (b, ec)
            left_out = []
            for v in range(1, n + 1):
                if LXX_PRINTED_NUMBER.search(texts[v]):
                    left_out.append("%d: its text holds a printed verse number in parentheses" % v)
                    continue
                own = lex.score(texts[v], eng[b][(ec, v)], b)
                beat = [(u, s) for u in range(max(1, v - LXX_VERSE_REACH), min(n, v + LXX_VERSE_REACH) + 1)
                        if u != v for s in [lex.score(texts[v], eng[b][(ec, u)], b)] if s >= own]
                if beat:
                    u, s = max(beat, key=lambda x: (x[1], -abs(x[0] - v), -x[0]))
                    left_out.append("%d: own %d; English verse %d scores %d" % (v, own, u, s))
                else:
                    address["%s.%s.%d" % (key, c, v)] = "%s.%d.%d" % (b, ec, v)
            if left_out:
                rec["verse_test_left_out"] = left_out
        else:
            rec["why"] = ("more than one candidate passes" if passing else
                          "no candidate with as many verses passes the check at both ends"
                          if any(x.endswith("fails") for x in cands) else "no candidate has as many verses"
                          if cands else "the counterpart has no chapter with this number or one next to it")
        records.append(rec)
    return address, records, len(pairs)


def lxx_cells(bsb):
    """The lxx-first1kgreek verse cells in canonical order (LXX_WORKS order, then document order), the files the
    witness hashes, and the witness's other fields."""
    files = lxx_files()
    rows, works, nfc_changed = {}, [], 0
    for num, key, eng, rel in files:
        title, rows[key] = lxx_rows(rel, key)
        works.append({"key": key, "tlg": "urn:cts:greekLit:tlg0527.tlg%s" % num, "file": rel, "title": title,
                      "english": eng})
    address, records, n_pairs = lxx_map([(n, k, e) for n, k, e, _ in files], rows, bsb)
    cells, seen = [], set()
    for num, key, eng, rel in files:
        for c, v, raw in rows[key]:
            a = "%s.%s.%s" % (key, c, v)
            if a in seen:
                raise ShapeError("%s: duplicate address %s" % (LXX, a))
            seen.add(a)
            text = norm_text(raw, a)
            nfc_changed += text != raw
            cells.append(with_id({"kind": "verse", "witness": LXX, "lxx_address": a, "address": address.get(a),
                                  "text": text, "empty": text == ""}))
    noise = {
        "latin_letter": sum(1 for x in cells if re.search("[A-Za-z]", x["text"])),
        "digit": sum(1 for x in cells if re.search("[0-9²³¹⁰-⁹]", x["text"])),
        "hyphen_minus": sum(1 for x in cells if "-" in x["text"]),
        "section_or_pilcrow": sum(1 for x in cells if "§" in x["text"] or "¶" in x["text"]),
        "square_bracket": sum(1 for x in cells if "[" in x["text"] or "]" in x["text"]),
        "control_character": sum(1 for x in cells if any(unicodedata.category(ch) == "Cc" for ch in x["text"])),
    }
    extra = {
        "works": works,
        "verses_mapped": sum(1 for x in cells if x["address"] is not None),
        "verses_unmapped": sum(1 for x in cells if x["address"] is None),
        "anchor_check": {"window": LXX_WINDOW, "min_co": LXX_MIN_CO, "min_dice": LXX_MIN_DICE,
                         "verse_reach": LXX_VERSE_REACH, "training_pairs": n_pairs, "doc": LXX_ANCHOR_DOC},
        "chapters": records,
        "noise": noise,
    }
    return cells, [rel for _, _, _, rel in files] + list(LXX_PROVENANCE), extra, nfc_changed


# ============ Building every output in memory ============

def witness_cell(key, files, verses=None, extra=None):
    cell = {"kind": "witness", "witness": key}
    cell.update(WITNESS_META[key])
    cell["files"] = {rel: file_sha256(rel) for rel in files}
    if verses is not None:
        cell["verse_count"] = len(verses)
        cell["root"] = merkle_root([v["id"] for v in verses])
    if extra:
        cell.update(extra)
    return with_id(cell)


def jsonl(cells):
    return "".join(canonical(c) + "\n" for c in cells).encode("utf-8")


def pretty(cell):
    return (json.dumps(cell, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def compute(with_hebrew=False):
    """Every output except the ledger, which is history and cannot be recomputed from the texts. Returns
    (books, bsb verse cells, sblgnt verse cells, the four witness cells, outputs by file name, variant cells), and
    with with_hebrew also (wlc verse cells, how many of them NFC changed)."""
    books = load_books()
    bsb = bsb_cells(books)
    greek, titles = sblgnt_cells(books)
    w_bsb = witness_cell("bsb", [b["file"] for b in books] + ["bsb/bsb-full.txt"], bsb)
    w_gr = witness_cell("sblgnt", [b["greek"] for b in books if b["greek"]], greek,
                        {"titles": titles})
    variants = variant_cells(books, greek, bsb)
    w_app = witness_cell("sblgnt-apparatus", [b["apparatus"] for b in books if b["apparatus"]], None,
                         {"variant_count": len(variants), "root": merkle_root([v["id"] for v in variants])})
    hebrew, nfc_changed = wlc_cells(books, bsb)
    qere = qere_cells(books, hebrew)
    w_heb = witness_cell("wlc", [b["hebrew"] for b in books if b.get("hebrew")]
                         + [morph_path(b) for b in books if b.get("hebrew")]
                         + ["wlc/LICENSE.md", "wlc/source-sha256.txt", VERSE_MAP], hebrew,
                         {"qere_count": len(qere), "qere_root": merkle_root([q["id"] for q in qere])})
    xrefs, header = xref_cells(books, bsb, greek)
    w_xref = witness_cell(XREF, [XREF_PAGE, XREF_ZIP, XREF_TXT], None,
                          {"xref_count": len(xrefs), "root": merkle_root([x["id"] for x in xrefs]),
                           "source_header": header})
    hwords = oshb_word_cells(books, hebrew)
    w_oshb = witness_cell(OSHB, [morph_path(b) for b in books if b.get("hebrew")], None,
                          {"word_count": len(hwords), "root": merkle_root([x["id"] for x in hwords]),
                           "checked_against": {"wlc": w_heb["id"]}})
    gwords, gwithout, gfiles = morphgnt_word_cells(books, greek)
    w_mgnt = witness_cell(MGNT, gfiles, None,
                          {"word_count": len(gwords), "root": merkle_root([x["id"] for x in gwords]),
                           "verses_with_words": len({x["address"] for x in gwords}),
                           "verses_without_words": gwithout, "checked_against": {"sblgnt": w_gr["id"]}})
    lexicons, w_lex = {}, []
    provenance = strongs_files()
    for key in STRONGS_KEYS:
        cells, rel, header = lexicon_cells(key)
        lexicons[key] = cells
        w_lex.append(witness_cell(key, [rel] + provenance, None,
                                  {"entry_count": len(cells), "root": merkle_root([x["id"] for x in cells]),
                                   "source_header": header}))
    # run F3: the link cells, from the BSB translation tables, checked against the bsb verse cells and the word cells
    links, lwithout, nrows = link_cells(books, bsb, hwords, gwords, lexicons[STRONGS_GRK])
    w_bsbt = witness_cell(BSBT, [BSBT_TSV] + list(BSBT_PAGES), None, {
        "row_count": nrows, "link_count": len(links), "root": merkle_root([x["id"] for x in links]),
        "verses_with_links": len({x["address"] for x in links}), "verses_without_links": lwithout,
        "checked_against": {"bsb": w_bsb["id"], OSHB: w_oshb["id"], MGNT: w_mgnt["id"],
                            STRONGS_GRK: w_lex[STRONGS_KEYS.index(STRONGS_GRK)]["id"]}})
    # run C: the Septuagint verse cells; their English addresses rest on the bsb verse cells
    lxx, lxx_rels, lxx_extra, lxx_nfc = lxx_cells(bsb)
    w_lxx = witness_cell(LXX, lxx_rels, lxx, dict(lxx_extra, checked_against={"bsb": w_bsb["id"]}))
    outputs = {
        "verses-bsb.jsonl": jsonl(bsb),
        "verses-sblgnt.jsonl": jsonl(greek),
        "variants-sblgnt.jsonl": jsonl(variants),
        "verses-wlc.jsonl": jsonl(hebrew),
        "qere-wlc.jsonl": jsonl(qere),
        "witness-bsb.json": pretty(w_bsb),
        "witness-sblgnt.json": pretty(w_gr),
        "witness-sblgnt-apparatus.json": pretty(w_app),
        "witness-wlc.json": pretty(w_heb),
        "xref-openbible.jsonl": jsonl(xrefs),
        "witness-openbible-xref.json": pretty(w_xref),
        "words-oshb.jsonl": jsonl(hwords),
        "witness-oshb-morph.json": pretty(w_oshb),
        "words-morphgnt.jsonl": jsonl(gwords),
        "witness-morphgnt.json": pretty(w_mgnt),
    }
    for key, w in zip(STRONGS_KEYS, w_lex):
        outputs["lexicon-%s.jsonl" % key] = jsonl(lexicons[key])
        outputs["witness-%s.json" % key] = pretty(w)
    outputs["links-%s.jsonl" % BSBT] = jsonl(links)
    outputs["witness-%s.json" % BSBT] = pretty(w_bsbt)
    outputs["verses-%s.jsonl" % LXX] = jsonl(lxx)
    outputs["witness-%s.json" % LXX] = pretty(w_lxx)
    out = (books, bsb, greek, (w_bsb, w_gr, w_app, w_heb, w_xref, w_oshb, w_mgnt) + tuple(w_lex) + (w_bsbt, w_lxx),
           outputs, variants)
    return out + (hebrew, nfc_changed, qere, xrefs, hwords, gwords, gwithout, lexicons, links,
                  lwithout, lxx, lxx_nfc, w_lxx) if with_hebrew else out


# ============ The ledger (CELLS.md section 8) ============

def ledger_line(op, cell, reason):
    return canonical({"op": op, "cell": cell, "reason": reason}) + "\n"


def read_ledger():
    """Returns (raw bytes, entries) for ledger.jsonl, or (None, []) if there is none. Checks every line's
    shape: canonical JSON of exactly {op, cell, reason}, op produce or spend, cell 64 lowercase hex."""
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
        if (not isinstance(e, dict) or set(e) != {"op", "cell", "reason"} or e["op"] not in ("produce", "spend")
                or not isinstance(e["cell"], str) or not HEX64.match(e["cell"])
                or not isinstance(e["reason"], str) or not e["reason"]):
            raise ShapeError("ledger.jsonl line %d: not a ledger line {op, cell, reason}" % n)
        if canonical(e) + "\n" != line + "\n":
            raise ShapeError("ledger.jsonl line %d: not in canonical JSON" % n)
        entries.append(e)
    return raw, entries


def replay(entries):
    """The live set after the ledger: every produced cell not spent. A cell produced twice, or spent while
    not live, stops the build."""
    live, seen = [], set()
    for n, e in enumerate(entries, 1):
        if e["op"] == "produce":
            if e["cell"] in seen:
                raise ShapeError("ledger.jsonl line %d: cell %s produced a second time" % (n, e["cell"]))
            seen.add(e["cell"])
            live.append(e["cell"])
        else:
            if e["cell"] not in live:
                raise ShapeError("ledger.jsonl line %d: spends %s, which is not live" % (n, e["cell"]))
            live.remove(e["cell"])
    return live


def witness_on_disk(key):
    """The witness cell now in texts/cells/witness-<key>.json as (bytes, cell), or (None, None)."""
    path = os.path.join(OUT, "witness-%s.json" % key)
    if not os.path.exists(path):
        return None, None
    with open(path, "rb") as f:
        raw = f.read()
    cell = json.loads(raw.decode("utf-8"))
    if cell.get("id") != cell_id(cell) or cell.get("witness") != key or cell.get("kind") != "witness":
        raise ShapeError("witness-%s.json: its id does not match its content, or it is not the %s witness"
                         % (key, key))
    return raw, cell


def genesis_ok(entries):
    """True when the first three ledger lines are the P0 genesis lines."""
    genesis = [ledger_line("produce", c, P0_REASON) for c in P0_GENESIS]
    return [ledger_line(e["op"], e["cell"], e["reason"]) for e in entries[:3]] == genesis


def plan_ledger(witnesses, entries, reason):
    """Ledger lines to append and spent cells to keep, so the live set becomes the computed witnesses."""
    if not genesis_ok(entries):
        raise ShapeError("ledger.jsonl: the first three lines are not the P0 genesis lines")
    live = replay(entries)
    append, keep = [], {}
    for w in sorted(witnesses, key=lambda c: WITNESS_ORDER.index(c["witness"])):
        if w["id"] in live:
            continue
        raw, old = witness_on_disk(w["witness"])
        if old is not None:
            if old["id"] not in live:
                raise ShapeError("witness-%s.json holds %s, which the ledger does not have live; the build "
                                 "cannot tell which cell the new one replaces" % (w["witness"], old["id"]))
            append.append(ledger_line("spend", old["id"], reason))
            keep[old["id"]] = raw
            live.remove(old["id"])
        append.append(ledger_line("produce", w["id"], reason))
        live.append(w["id"])
    extra = set(live) - {w["id"] for w in witnesses}
    if extra:
        raise ShapeError("ledger.jsonl has live cells that are no current witness: %s" % ", ".join(sorted(extra)))
    if append and not reason:
        changed = ", ".join(sorted({json.loads(l)["cell"][:12] for l in append}))
        raise ShapeError("witness cells changed (%s); give --reason \"...\" for the ledger lines" % changed)
    return append, keep


# ============ Modes ============

def write_atomic(path, data):
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def build(reason):
    _, bsb, greek, witnesses, outputs, _ = compute()
    ledger_raw, entries = read_ledger()
    if ledger_raw is None:
        if not reason:
            raise ShapeError("ledger.jsonl is missing. It is history and cannot be recomputed: restore it, or "
                             "give --reason to start a new store with genesis lines")
        append, keep = [ledger_line("produce", w["id"], reason) for w in witnesses], {}
        ledger_raw = b""
    else:
        append, keep = plan_ledger(witnesses, entries, reason)
    os.makedirs(OUT, exist_ok=True)
    # Order matters for a run cut off midway: spent copies first, then the ledger, then the cells, so a
    # second run finds the new ids live and only rewrites the cell files.
    for old_id, raw in sorted(keep.items()):
        os.makedirs(SPENT, exist_ok=True)
        path = os.path.join(SPENT, old_id + ".json")
        if os.path.exists(path):
            with open(path, "rb") as f:
                if f.read() != raw:
                    raise ShapeError("spent/%s.json exists with other content" % old_id)
            continue
        write_atomic(path, raw)
    if append:
        write_atomic(os.path.join(OUT, "ledger.jsonl"), ledger_raw + "".join(append).encode("utf-8"))
    for name in sorted(outputs):
        write_atomic(os.path.join(OUT, name), outputs[name])
    for w in witnesses:
        count = ("verses %s" % w["verse_count"]) if "verse_count" in w else (
            ("variants %s" % w["variant_count"]) if "variant_count" in w else (
                ("xrefs %s" % w["xref_count"]) if "xref_count" in w else (
                    ("entries %s" % w["entry_count"]) if "entry_count" in w else (
                        ("links %s" % w["link_count"]) if "link_count" in w else "words %s" % w["word_count"]))))
        print("%-17s id %s  %s  root %s" % (w["witness"], w["id"], count, w["root"]))
    for line in append:
        print("ledger + %s" % line.rstrip("\n"))
    return 0


def verify():
    _, _, _, witnesses, outputs, _ = compute()
    bad = 0
    for name in sorted(outputs):
        path = os.path.join(OUT, name)
        if not os.path.exists(path):
            print("MISSING  %s" % name)
            bad += 1
            continue
        with open(path, "rb") as f:
            have = f.read()
        want = outputs[name]
        if have == want:
            print("OK        %s" % name)
            continue
        bad += 1
        print("MISMATCH  %s" % name)
        if name.endswith(".jsonl"):
            hl, wl = have.decode("utf-8").splitlines(), want.decode("utf-8").splitlines()
            if len(hl) != len(wl):
                print("    line count: file %d, recomputed %d" % (len(hl), len(wl)))
            diffs = [i for i in range(min(len(hl), len(wl))) if hl[i] != wl[i]]
            for i in diffs[:10]:
                c = json.loads(wl[i])
                if c["kind"] == "xref":
                    print("    line %d differs: recomputed cross reference from %s to %s" % (i + 1, c["from"], c["to"]))
                    continue
                if c["kind"] == "lexicon":
                    print("    line %d differs: recomputed entry %s" % (i + 1, c["number"]))
                    continue
                if c["kind"] == "link":
                    print("    line %d differs: recomputed link at %s, BSB Sort %d" % (i + 1, c["address"],
                                                                                    c["bsb_sort"]))
                    continue
                if c["kind"] == "verse" and "lxx_address" in c:
                    print("    line %d differs: recomputed LXX %s (English %s)" % (i + 1, c["lxx_address"],
                                                                                 c["address"]))
                    continue
                print("    line %d differs: recomputed address %s%s"
                      % (i + 1, ("Hebrew %s" % c["heb_address"]) if "heb_address" in c else c["address"],
                         " unit %d" % c["unit"] if "unit" in c else
                         (" word %d" % c["position"] if "position" in c else "")))
            if len(diffs) > 10:
                print("    ... %d differing lines in all" % len(diffs))
        else:
            try:
                old = json.loads(have.decode("utf-8"))
                for rel, sha in sorted(old.get("files", {}).items()):
                    if not os.path.exists(os.path.join(TEXTS, rel)):
                        print("    text file gone: %s" % rel)
                    elif file_sha256(rel) != sha:
                        print("    text file changed: %s" % rel)
                new = json.loads(want.decode("utf-8")).get("files", {})
                added = sorted(set(new) - set(old.get("files", {})))
                if added:
                    print("    text files new to this witness (%d): %s" % (len(added), ", ".join(added)))
                if old.get("id") != cell_id(old):
                    print("    the file's id does not match its own content")
            except ValueError:
                print("    not valid JSON")
    problems = verify_ledger(witnesses)
    for p in problems:
        print("    " + p)
    bad += bool(problems)
    print("verify: %s" % ("match" if not bad else "%d file(s) mismatch" % bad))
    return 1 if bad else 0


def verify_ledger(witnesses):
    """Problems with ledger.jsonl and spent/, as text lines; prints the OK or MISMATCH line itself."""
    try:
        raw, entries = read_ledger()
        if raw is None:
            print("MISSING  ledger.jsonl")
            return ["no ledger"]
        problems = []
        if not genesis_ok(entries):
            problems.append("the first three lines are not the P0 genesis lines")
        live = replay(entries)
        want = sorted(w["id"] for w in witnesses)
        if sorted(live) != want:
            problems.append("live cells %s, recomputed witnesses %s"
                            % (", ".join(sorted(live)), ", ".join(want)))
        spent = [e["cell"] for e in entries if e["op"] == "spend"]
        for c in spent:
            path = os.path.join(SPENT, c + ".json")
            if not os.path.exists(path):
                problems.append("spent cell %s has no copy in spent/" % c)
                continue
            with open(path, "rb") as f:
                cell = json.loads(f.read().decode("utf-8"))
            if cell.get("id") != c or cell_id(cell) != c:
                problems.append("spent/%s.json does not hash to its name" % c)
    except ShapeError as e:
        problems = [str(e)]
        entries, spent = [], []
    if problems:
        print("MISMATCH  ledger.jsonl")
    else:
        print("OK        ledger.jsonl  (%d lines; %d spent cells, each with its copy in spent/; live = the %d "
              "recomputed witnesses)" % (len(entries), len(spent), len(witnesses)))
    return problems


def report():
    (books, bsb, greek, witnesses, _, variants, hebrew, nfc_changed, qere, xrefs, hwords, gwords,
     gwithout, lexicons, links, lwithout, lxx, lxx_nfc, w_lxx) = compute(with_hebrew=True)
    fails = 0
    print("== Check 1: BSB verse cells against books.json")
    by_book = {}
    for c in bsb:
        by_book.setdefault(c["address"].split(".")[0], []).append(c)
    total_expected = 0
    for b in books:
        cells = by_book.get(b["id"], [])
        want = ["%s.%d.%d" % (b["id"], ch, v)
                for ch, n in enumerate(b["verses_per_chapter"], 1) for v in range(1, n + 1)]
        total_expected += b["verses"]
        got = [c["address"] for c in cells]
        empties = sorted(c["address"] for c in cells if c["empty"])
        want_empty = sorted("%s.%s" % (b["id"], e.replace(":", ".")) for e in b["empty_in_bsb"])
        problems = []
        if len(cells) != b["verses"]:
            problems.append("count %d, books.json verses %d" % (len(cells), b["verses"]))
        if got != want:
            problems.append("addresses differ from verses_per_chapter")
        if empties != want_empty:
            problems.append("empty %s, books.json empty_in_bsb %s" % (empties, want_empty))
        if problems:
            fails += 1
            print("  %s: %s" % (b["id"], "; ".join(problems)))
    n_empty = sum(c["empty"] for c in bsb)
    with open(os.path.join(TEXTS, "books.json"), "rb") as f:
        header_total = json.loads(f.read().decode("utf-8"))["verses_count"]
    print("  books %d, verse cells %d, sum of books.json verses %d, books.json verses_count %d"
          % (len(by_book), len(bsb), total_expected, header_total))
    if len(bsb) != header_total:
        fails += 1
    print("  empty cells %d: %s" % (n_empty, ", ".join(c["address"] for c in bsb if c["empty"])))
    print("  books with a problem: %d" % fails)

    print("== Check 2: SBLGNT addresses against BSB addresses (books with Greek)")
    greek_books = [b["id"] for b in books if b["greek"]]
    bsb_by = {c["address"]: c for c in bsb if c["address"].split(".")[0] in greek_books}
    gr_by = {c["address"]: c for c in greek}
    order = {c["address"]: i for i, c in enumerate(bsb)}
    only_gr = [a for a in (c["address"] for c in greek) if a not in bsb_by]
    only_bsb = sorted((a for a in bsb_by if a not in gr_by), key=order.get)
    print("  SBLGNT verse cells %d, BSB verse cells in the same books %d"
          % (len(greek), len(bsb_by)))
    per_book = {}
    for c in greek:
        per_book[c["address"].split(".")[0]] = per_book.get(c["address"].split(".")[0], 0) + 1
    print("  SBLGNT verse cells per book: %s" % ", ".join("%s %d" % (b, per_book[b]) for b in greek_books))
    print("  in SBLGNT, not in BSB (%d): %s" % (len(only_gr), ", ".join(only_gr) or "none"))
    print("  in BSB, not in SBLGNT (%d): %s" % (len(only_bsb), ", ".join(
        "%s%s" % (a, " (BSB empty)" if bsb_by[a]["empty"] else " (BSB has text)")
        for a in only_bsb) or "none"))
    empty_both = [a for a in bsb_by if bsb_by[a]["empty"] and a in gr_by]
    print("  BSB empty but present in SBLGNT (%d): %s" % (len(empty_both),
          ", ".join(empty_both) or "none"))

    print("== Check 3: variant cells (apparatus units) per book")
    units, verses = {}, {}
    for c in variants:
        b = c["address"].split(".")[0]
        units[b] = units.get(b, 0) + 1
        verses.setdefault(b, set()).add(c["address"])
    app_books = [b["id"] for b in books if b["apparatus"]]
    print("  units per book: %s" % ", ".join("%s %d" % (b, units.get(b, 0)) for b in app_books))
    print("  verses with at least one unit, per book: %s"
          % ", ".join("%s %d" % (b, len(verses.get(b, ()))) for b in app_books))
    print("  total: %d units at %d verses" % (len(variants), sum(len(s) for s in verses.values())))
    irregular = ["%s unit %d" % (c["address"], c["unit"]) for c in variants if not c["regular"]]
    print("  not regular (%d): %s" % (len(irregular), ", ".join(irregular) or "none"))
    for key in ("verse_in_sblgnt", "verse_in_bsb"):
        miss = []
        for c in variants:
            if not c[key] and c["address"] not in miss:
                miss.append(c["address"])
        print("  addresses whose units have %s false (%d): %s" % (key, len(miss), ", ".join(miss) or "none"))

    print("== Check 4: wlc verse cells (Hebrew numbering) and their English addresses")
    heb_books = [b for b in books if b.get("hebrew")]
    per, mapped = {}, {}
    for c in hebrew:
        b = c["heb_address"].split(".")[0]
        per[b] = per.get(b, 0) + 1
        mapped[b] = mapped.get(b, 0) + (c["address"] is not None)
    print("  wlc verse cells %d in %d books; with an English address %d; address null %d"
          % (len(hebrew), len(heb_books), sum(mapped.values()), len(hebrew) - sum(mapped.values())))
    print("  per book (cells, with an address): %s" % ", ".join(
        "%s %d %d" % (b["id"], per.get(b["id"], 0), mapped.get(b["id"], 0)) for b in heb_books))
    differ = [c["heb_address"] for c in hebrew if c["address"] is not None and c["address"] != c["heb_address"]]
    print("  with an English address that differs from the Hebrew one: %d" % len(differ))
    ot_bsb = [c["address"] for c in bsb if c["address"].split(".")[0] in {b["id"] for b in heb_books}]
    have = {c["address"] for c in hebrew if c["address"] is not None}
    print("  BSB Old Testament verses that no wlc cell has as its address: %d" % sum(a not in have for a in ot_bsb))
    print("  verse cells whose text NFC changed (the text file keeps the source order): %d" % nfc_changed)

    print("== Check 5: qere cells (Ketiv/Qere pairs, run B2)")
    per, verses = {}, set()
    for c in qere:
        b = c["heb_address"].split(".")[0]
        per[b] = per.get(b, 0) + 1
        verses.add(c["heb_address"])
    print("  qere cells %d at %d Hebrew verses; per book: %s" % (len(qere), len(verses), ", ".join(
        "%s %d" % (b["id"], per[b["id"]]) for b in heb_books if b["id"] in per)))
    print("  books with none: %s" % (", ".join(b["id"] for b in heb_books if b["id"] not in per) or "none"))
    words = lambda s: len(re.split("[ \u05be]", s)) if s else 0
    shapes = {}
    for c in qere:
        key = "Ketiv %d word(s), Qere %d word(s)" % (words(c["ketiv"]), words(c["qere"]))
        shapes[key] = shapes.get(key, 0) + 1
    print("  by shape (words split at a space or a maqaf): %s" % "; ".join(
        "%s %d" % kv for kv in sorted(shapes.items(), key=lambda kv: -kv[1])))
    print("  no Ketiv (read, not written): %s" % ", ".join(
        "%s word %d" % (c["heb_address"], c["position"]) for c in qere if not c["ketiv"]))
    print("  no Qere (written, not read): %s" % ", ".join(
        "%s word %d" % (c["heb_address"], c["position"]) for c in qere if not c["qere"]))
    print("  address null (the verse has no English address): %d" % sum(c["address"] is None for c in qere))

    print("== Check 6: xref cells (openbible.info cross references, run E)")
    bsb_addr = {c["address"]: c["empty"] for c in bsb}
    ranges = [x for x in xrefs if "-" in x["to"]]

    def book_ch(a):
        return tuple(a.split(".")[:2])
    across_books = [x for x in ranges if book_ch(x["to_verses"][0])[0] != book_ch(x["to_verses"][-1])[0]]
    across_ch = [x for x in ranges if book_ch(x["to_verses"][0])[0] == book_ch(x["to_verses"][-1])[0]
                 and book_ch(x["to_verses"][0]) != book_ch(x["to_verses"][-1])]
    print("  xref cells %d from %d verses; to one verse %d, to a range %d (within a chapter %d, across chapters %d, "
          "across books %d); to addresses after expansion %d" % (
              len(xrefs), len({x["from"] for x in xrefs}), len(xrefs) - len(ranges), len(ranges),
              len(ranges) - len(across_ch) - len(across_books), len(across_ch), len(across_books),
              sum(len(x["to_verses"]) for x in xrefs)))
    print("  ranges across books (%d): %s" % (len(across_books), ", ".join(
        "%s to %s" % (x["from"], x["to"]) for x in across_books) or "none"))
    nobsb = [(x["from"], x["to"], e) for x in xrefs for e in [x["from"]] + x["to"].split("-") if e not in bsb_addr]
    print("  references at an address the BSB lacks (an SBLGNT verse number) (%d): %s" % (
        len(nobsb), ", ".join("%s (from %s to %s)" % (e, a, b) for a, b, e in nobsb) or "none"))
    inner = [(x["from"], x["to"], a) for x in ranges for a in x["to_verses"][1:-1] if a not in bsb_addr]
    print("  ranges covering such an address inside them (%d): %s" % (
        len(inner), ", ".join("%s (from %s to %s)" % (a, f, t) for f, t, a in inner) or "none"))
    empty = [e for x in xrefs for e in [x["from"]] + x["to"].split("-") if bsb_addr.get(e)]
    print("  references at a verse the BSB prints empty: %d" % len(empty))
    print("  ranges that cover their own from verse: %d" % sum(x["from"] in x["to_verses"] for x in ranges))
    votes = [x["votes"] for x in xrefs]
    print("  votes: min %d, max %d; negative %d, zero %d" % (min(votes), max(votes), sum(v < 0 for v in votes),
                                                            votes.count(0)))

    print("== Check 7: word cells (run F1)")
    per = {}
    for c in hwords:
        b = c["heb_address"].split(".")[0]
        per[b] = per.get(b, 0) + 1
    parts = [p for c in hwords for p in c["lemma"].split("/")]
    print("  Hebrew (oshb-morph): %d word cells at %d Hebrew verses; English address null %d; Ketiv words %d; with "
          "marks %d; Aramaic morphology (A) %d" % (
              len(hwords), len({c["heb_address"] for c in hwords}), sum(c["address"] is None for c in hwords),
              sum(c["type"] == KETIV for c in hwords), sum(c["marks"] is not None for c in hwords),
              sum(c["morph"].startswith("A") for c in hwords)))
    print("  Hebrew per book: %s" % ", ".join("%s %d" % (b["id"], per[b["id"]]) for b in heb_books))
    print("  Hebrew lemma parts %d, distinct %d (with a number %d: digits only %d, digits and a letter %d, digits and "
          "+ %d; one letter %d)" % (
              len(parts), len(set(parts)), len({p for p in parts if p[0].isdigit()}),
              len({p for p in parts if p.isdigit()}), len({p for p in parts if " " in p}),
              len({p for p in parts if p.endswith("+")}), len({p for p in parts if not p[0].isdigit()})))
    per = {}
    for c in gwords:
        b = c["address"].split(".")[0]
        per[b] = per.get(b, 0) + 1
    print("  Greek (morphgnt): %d word cells at %d of %d sblgnt verses; distinct lemmas %d; elision mark U+2019 in %d "
          "words" % (len(gwords), len({c["address"] for c in gwords}), len(greek), len({c["lemma"] for c in gwords}),
                     sum(MGNT_ELISION[0] in c["text"] for c in gwords)))
    print("  Greek per book: %s" % ", ".join("%s %d" % (b["id"], per[b["id"]]) for b in books if b["greek"]))
    for why in (MGNT_NO_LINE, MGNT_DIFFERS):
        these = [x["address"] for x in gwithout if x["why"] == why]
        print("  verses without words, %s (%d): %s" % (why, len(these), ", ".join(these) or "none"))

    print("== Check 8: lexicon cells (Strong's dictionaries, run F2)")
    for key in STRONGS_KEYS:
        cells = lexicons[key]
        spec = STRONGS[key]
        _, _, obj = strongs_source(key)
        nums = [int(c["number"][1:]) for c in cells]
        absent = sorted(set(range(1, max(nums) + 1)) - set(nums))
        print("  %s: %d entries, %s%d to %s%d; numbers absent (%d): %s" % (
            key, len(cells), spec["letter"], min(nums), spec["letter"], max(nums), len(absent),
            ", ".join(str(n) for n in absent) or "none"))
        print("    per field (source key): entries without it / values NFC changed: %s" % "; ".join(
            "%s (%s) %d / %d" % (field, src, sum(src not in e for e in obj.values()),
                                 sum(src in e and unicodedata.normalize("NFC", e[src]) != e[src] for e in obj.values()))
            for field, src in spec["fields"]))
        shared = {}
        for c in cells:
            shared.setdefault(c["lemma"], []).append(c["number"])
        shared = {l: n for l, n in shared.items() if len(n) > 1}
        print("    lemmas shared by several entries: %d lemmas, %d entries" % (len(shared),
                                                                            sum(map(len, shared.values()))))
    if STRONGS_HEB in lexicons:
        have = {c["number"] for c in lexicons[STRONGS_HEB]}
        parts = {}
        for c in hwords:
            for p in c["lemma"].split("/"):
                m = re.match(r"^([0-9]+)", p)
                if m:
                    parts.setdefault(p, [m.group(1), 0])[1] += 1
        unresolved = sorted((p for p, (d, _) in parts.items() if "H" + d not in have),
                            key=lambda p: (int(parts[p][0]), p))
        print("  Hebrew lemma parts with a number in the oshb-morph word cells: %d distinct (%d with a letter or +), "
              "%d distinct numbers; resolved by their digits to the lexicon cell H<digits>: %d; unresolved (%d): %s" % (
                  len(parts), sum(not p.isdigit() for p in parts), len({d for d, _ in parts.values()}),
                  len(parts) - len(unresolved), len(unresolved), ", ".join(unresolved) or "none"))
        print("  Hebrew entries no word's lemma part uses: %d" % len(have - {"H" + d for d, _ in parts.values()}))
    print("== Check 9: link cells (the BSB translation tables, run F3)")
    testament = {b["id"]: b["testament"] for b in books}
    for t in ("OT", "NT"):
        verses = [c["address"] for c in bsb if testament[c["address"].split(".")[0]] == t]
        linked = {c["address"] for c in links if testament[c["address"].split(".")[0]] == t}
        why = {}
        for x in lwithout:
            if testament[x["address"].split(".")[0]] == t:
                k = re.sub(r"[0-9]+", "N", x["why"].split(" (")[0].split(":")[0] if x["why"].startswith("word ")
                           else x["why"])
                why[k] = why.get(k, 0) + 1
        n = sum(testament[c["address"].split(".")[0]] == t for c in links)
        print("  %s: %d bsb verses; with link cells %d (%d link cells, %d with an English span); without %d: %s" % (
            t, len(verses), len(linked), n,
            sum(c["span"] is not None for c in links if testament[c["address"].split(".")[0]] == t),
            len(verses) - len(linked), "; ".join("%s %d" % kv for kv in sorted(why.items())) or "none"))
    linked = {c["address"] for c in links}
    at = sum(c["address"] in linked for c in hwords + gwords)
    if len({c["word"] for c in links}) != len(links) or at != len(links):
        print("  FAIL: %d link cells name %d word cells; the linked verses have %d" % (
            len(links), len({c["word"] for c in links}), at))
        fails += 1
    else:
        print("  every word cell of a linked verse is named by exactly one link cell (%d)" % at)
    fails += lxx_report(books, bsb, lxx, lxx_nfc, w_lxx)
    return 1 if fails else 0


def lxx_report(books, bsb, lxx, lxx_nfc, w):
    """Check 10 (run C): the Septuagint verse cells per work, their English addresses, the map and the noise."""
    print("== Check 10: lxx-first1kgreek verse cells (run C)")
    per = {}
    for c in lxx:
        k = c["lxx_address"].split(".")[0]
        r = per.setdefault(k, [0, 0, 0, 0, 0])
        v = c["lxx_address"].split(".")[2]
        r[0] += 1
        r[1] += bool(LXX_NUMBERED.match(v))
        r[2] += v == LXX_UNNUMBERED
        r[3] += c["address"] is not None
        r[4] += c["empty"]
    print("  verse cells %d in %d works; numbered %d, lettered %d, verse 0 %d; with an English address %d; empty %d; "
          "NFC changed %d" % (len(lxx), len(per), sum(r[1] for r in per.values()),
                              sum(r[0] - r[1] - r[2] for r in per.values()), sum(r[2] for r in per.values()),
                              sum(r[3] for r in per.values()), sum(r[4] for r in per.values()), lxx_nfc))
    eng = {x["key"]: x["english"] for x in w["works"]}
    print("  per work (cells, numbered, lettered, verse 0, mapped; English counterpart): %s" % "; ".join(
        "%s %d %d %d %d %d %s" % (k, r[0], r[1], r[0] - r[1] - r[2], r[2], r[3], eng[k] or "none")
        for k, r in per.items()))
    recs = w["chapters"]
    why = {}
    for r in recs:
        if r["eng"] is None:
            why[r["why"]] = why.get(r["why"], 0) + 1
    shifted = [r for r in recs if r["eng"] is not None and r["eng"].split(".")[1] != r["lxx"].split(".")[1]]
    print("  chapters of works with a counterpart %d: mapped %d (to an English chapter of another number %d), unmapped "
          "%d: %s" % (len(recs), len(recs) - sum(why.values()), len(shifted), sum(why.values()),
                      "; ".join("%s %d" % kv for kv in sorted(why.items()))))
    print("  mapped to another chapter number: %s" % ", ".join("%s>%s" % (r["lxx"], r["eng"]) for r in shifted))
    test = [r for r in recs if r.get("verse_test_left_out")]
    print("  verse test: in %d of the mapped chapters it leaves out %d verses (verses of mapped chapters %d, with an "
          "address %d)" % (len(test), sum(len(r["verse_test_left_out"]) for r in test),
                           sum(r["numbered_verses"] for r in recs if r["eng"] is not None),
                           sum(1 for c in lxx if c["address"] is not None)))
    have = {c["address"] for c in lxx if c["address"] is not None}
    ot = [b["id"] for b in books if b["testament"] == "OT"]
    left = [b for b in ot if not any(a.startswith(b + ".") for a in have)]
    print("  English Old Testament books with no LXX verse placed: %s" % (", ".join(left) or "none"))
    bsb_ot = [c["address"] for c in bsb if c["address"].split(".")[0] in ot]
    print("  BSB Old Testament verses with at least one LXX verse placed: %d of %d" % (
        sum(a in have for a in bsb_ot), len(bsb_ot)))
    print("  noise (verse cells holding each kind of mark): %s" % ", ".join("%s %d" % kv for kv in w["noise"].items()))
    bad = [c["lxx_address"] for c in lxx if c["address"] is not None and c["address"] not in set(bsb_ot)]
    if bad:
        print("  FAIL: English addresses that are no BSB Old Testament verse: %s" % ", ".join(bad[:20]))
        return 1
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verify", action="store_true")
    g.add_argument("--report", action="store_true")
    ap.add_argument("--reason", default="", help="reason for the ledger lines a build appends")
    args = ap.parse_args()
    try:
        if args.verify:
            return verify()
        if args.report:
            return report()
        return build(args.reason)
    except ShapeError as e:
        print("build_cells: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
